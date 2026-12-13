"""
build_dataset_v51.py
Generates 11-key or 15-key datasets in a separate versioned directory for each schema:
  1. `data/<format>/train_sfc_v51.jsonl` (35% scheduled-sampling state perturbation + attractor targets).
  2. `data/<format>/train_episodes_4q_v51.jsonl` (4-quarter chained rollout episodes).
  3. `data/<format>/eval_sfc_v51.jsonl` (40 held-out worlds, 0% perturbation).
"""
from __future__ import annotations
from concurrent.futures import ProcessPoolExecutor
import copy
import json
import math
import os
import random
import re
from pathlib import Path
from typing import Any, Dict, List, NamedTuple, Tuple

from clean_sfc_v5_3 import MacroEconomyV53
from stress_test_v5_0 import inject_adversarial_policy

SYSTEM_PROMPT_V51 = (
    "You are an Agent-Based Stock-Flow Consistent (AB-SFC v5.3) closed-economy world model. /think\n"
    "Given the trailing 4 quarters of macroeconomic state (which may contain slight prior forecast drift) "
    "and the ALREADY ANNOUNCED Federal Reserve policy rate and 4-bracket progressive tax schedule for next quarter, "
    "reason inside [THINK]...[/THINK] about:\n"
    "  1. Equilibrium error-correction if current stocks/flows sit off the macro attractor;\n"
    "  2. Whole-home resales/downsizing vs spare-room rentals, luxury housing trade-ups, and 20%-down (>=1.0u) homebuying;\n"
    "  3. Saturating durable luxury goods (with depreciation & resale) + experiential luxury services, luxury-driven fertility, "
    "endogenous leisure (working fewer hours near luxury saturation / high top taxes), and absorptive R&D.\n"
    "Then output exact next-quarter deltas inside a ```json ... ``` block."
)

# Select once at startup so spawned workers, training and evaluation agree.
SCHEMA = os.environ.get("SFC_FORECAST_SCHEMA", "v51")
if SCHEMA not in ("v51", "housing"):
    raise ValueError("SFC_FORECAST_SCHEMA must be v51 or housing")
FORMAT = f"{SCHEMA}-v2"
DATA_DIR = Path("data") / FORMAT
REPORT_DIR = Path("results") / FORMAT
CHECKPOINT_PREFIX = f"checkpoints/magistral_24b_sfc_{FORMAT}"
SIGN_THRESHOLD = 0.15


class Target(NamedTuple):
    level: str
    scale: float
    jitter: float
    terminal_scale: float
    rollout_scale: float
    digits: int = 2
    percent_change: bool = False


# State field, change scale, noise, 4Q and rollout level scales, precision of
# the state and whether the change is measured as a percentage.
TARGETS = {
    "d_unemployed": Target("unemployed", 7.5, 4.5, 15, 25, 1),
    "d_vacancies": Target("unfilled_vacancies", 6.5, 3.8, 12, 18, 1),
    "d_land_price_pct": Target("land_price_usd", 6, 65, 220, 750, 1, True),
    "d_house_price_pct": Target("house_price_usd", 4, 55, 140, 550, 1, True),
    "d_mortgages_k": Target("mortgages_total_k", 5, 3.2, 18, 45),
    "d_foreclosures": Target("foreclosures", 2, 1, 3, 4, 1),
    "d_inflation_pct": Target("inflation_ann_pct", 1.4, 0.85, 2.5, 3.5),
    "d_capex_rd_k": Target("capex_rd_k", 8.5, 4.5, 14, 22),
    "d_bank_car_pct": Target("bank_car_pct", 0.40, 0.25, 0.9, 1.8),
    "d_med_tfp": Target("med_frontier_tfp", 0.006, 0.003, 0.018, 0.08, 4),
    "d_mean_tfp": Target("economy_mean_tfp", 0.005, 0.0025, 0.015, 0.08, 4),
}
HOUSING_TARGETS = {
    "d_home_foreclosures": Target("home_foreclosures", 2, 1, 3, 4, 1),
    "d_firm_defaults": Target("firm_defaults", 2, 1, 3, 4, 1),
    "d_market_rent_usd": Target("market_rent_usd", 1, 0.5, 3, 5),
    "d_active_tenants": Target("active_tenants", 8, 4, 16, 25, 1),
    "d_first_time_homebuyers": Target("first_time_homebuyers", 3, 1.5, 5, 8, 1),
}
if SCHEMA == "housing":
    del TARGETS["d_foreclosures"]
    TARGETS.update(HOUSING_TARGETS)
SCALES_V51_FULL = {key: t.scale for key, t in TARGETS.items()}
TARGET_KEYS_V51 = tuple(TARGETS)
PERTURB_STD = {t.level: t.jitter for t in TARGETS.values()}
SYSTEM_PROMPT_V51 += (
    "\nUse exactly these numeric keys: " + ", ".join(TARGET_KEYS_V51)
    + ". Land and house price changes are percentages. All other changes are additive. "
    + ("Report rent in dollars per quarter. Separate home foreclosures from business defaults."
       if SCHEMA == "housing" else "The legacy foreclosures count includes business defaults.")
)


class ForecastEconomy(MacroEconomyV53):
    """Project diagnostics into the forecast history only for the housing format."""

    def step_town(self):
        state, diag = super().step_town()
        if SCHEMA == "housing":
            state = dict(state)
            del state["foreclosures"]
            for target in HOUSING_TARGETS.values():
                state[target.level] = diag[target.level]
            self.history[-1] = state
        return state, diag


def valid_prediction(obj: Any) -> bool:
    if not isinstance(obj, dict) or obj.keys() != TARGETS.keys():
        return False
    try:
        return all(type(v) in (int, float) and math.isfinite(v) for v in obj.values())
    except OverflowError:
        return False


def parse_pred_v51(text: str) -> Tuple[Dict[str, float] | None, bool]:
    has_cot = bool(re.search(r"(\[THINK\].*?\[/THINK\]|<think>.*?</think>)", text, flags=re.DOTALL))
    m = re.search(r"```json\s*(\{.*?\})\s*```", text, flags=re.DOTALL)
    if not m:
        candidates = re.findall(r"\{[^{}]*\"d_unemployed\"[^{}]*\}", text, flags=re.DOTALL)
        raw_json = candidates[-1] if candidates else None
    else:
        raw_json = m.group(1)

    if not raw_json:
        return None, has_cot
    try:
        obj = json.loads(raw_json)
        if valid_prediction(obj):
            return {k: float(obj[k]) for k in TARGET_KEYS_V51}, has_cot
    except (ValueError, OverflowError):
        pass
    return None, has_cot


def score_single_delta(pred: Dict[str, float] | None, has_cot: bool, truth: Dict[str, float]) -> float:
    if not valid_prediction(pred):
        return 0.0
    r_fmt = 0.15 if has_cot else 0.05
    mean_err = sum(abs(pred[k] - truth[k]) / SCALES_V51_FULL[k] for k in TARGET_KEYS_V51) / len(TARGET_KEYS_V51)
    r_acc = 0.60 * math.exp(-mean_err)

    hits, active = 0, 0
    for k, s in SCALES_V51_FULL.items():
        if abs(truth[k]) >= SIGN_THRESHOLD * s:
            active += 1
            if pred[k] != 0.0 and ((pred[k] > 0) == (truth[k] > 0)):
                hits += 1
    r_dir = 0.25 * (hits / active if active else 1.0)

    # A co-movement statistic is a diagnostic. Reward matching the simulation.
    return r_fmt + r_acc + r_dir


def compute_deltas_v51(prev_anchor: Dict[str, Any], true_curr: Dict[str, Any], damping: float = 0.80) -> Dict[str, float]:
    # Leave (1 - damping) of the anchor's error after one step.
    previous = prev_anchor.get("_true_unperturbed", prev_anchor)
    deltas = {}
    for key, target in TARGETS.items():
        field = target.level
        anchor = prev_anchor[field]
        change = true_curr[field] - previous[field] - damping * (anchor - previous[field])
        if target.percent_change:
            change = 100.0 * change / max(1.0, anchor)
        deltas[key] = round(change, max(2, target.digits))
    return deltas


def perturb_window_4q(window_4q: List[Dict[str, Any]], rng: random.Random, scale_mult: float = 0.45) -> List[Dict[str, Any]]:
    noisy_win = copy.deepcopy(window_4q)
    true_anchor = copy.deepcopy(window_4q[-1])
    bias_dir = {k: rng.gauss(0.0, std * scale_mult) for k, std in PERTURB_STD.items()}

    for idx, ramp in enumerate((0.35, 0.55, 0.80, 1.00)):
        s = noisy_win[idx]
        for k, base_shift in bias_dir.items():
            val = float(s[k]) + base_shift * ramp + rng.gauss(0.0, PERTURB_STD[k] * 0.15)
            if k in ("unemployed", "unfilled_vacancies", "foreclosures", "home_foreclosures",
                     "firm_defaults", "active_tenants", "first_time_homebuyers"):
                s[k] = round(max(0.0, val), 1)
            elif k in ("land_price_usd", "house_price_usd"):
                s[k] = round(max(25.0, val), 1)
            elif k in ("mortgages_total_k", "capex_rd_k", "bank_car_pct", "market_rent_usd"):
                s[k] = round(max(0.0, val), 2)
            elif k == "med_frontier_tfp":
                prev_tfp = noisy_win[idx - 1][k] if idx > 0 else 1.0
                s[k] = round(max(prev_tfp, val), 4)
            elif k == "economy_mean_tfp":
                s[k] = round(max(1.0, val), 4)
            else:
                s[k] = round(val, 2)

    noisy_win[-1]["_true_unperturbed"] = true_anchor
    return noisy_win


def raw_step_v51(prev_state: Dict[str, Any], pol: Dict[str, float], d: Dict[str, float]) -> Dict[str, Any]:
    state = {
        "quarter": int(prev_state["quarter"]) + 1,
        "fed_rate_pct": pol["announced_fed_rate_pct"],
        "top_tax_pct": pol["top_bracket_4_pct"],
    }
    for key, t in TARGETS.items():
        old = prev_state[t.level]
        value = old * (1.0 + d[key] / 100.0) if t.percent_change else old + d[key]
        state[t.level] = round(value, t.digits)
    return state


def feedback_state_v51(raw_next: Dict[str, Any]) -> Dict[str, Any]:
    """Apply common feedback constraints after measuring raw violations."""
    safe = dict(raw_next)
    for t in TARGETS.values():
        value = raw_next[t.level]
        if t.percent_change:
            value = max(1.0, min(1_000_000.0, value))
        elif t.level == "inflation_ann_pct":
            value = max(-500.0, min(500.0, value))
        elif t.level in ("med_frontier_tfp", "economy_mean_tfp"):
            value = max(1.0, value)
        else:
            value = max(0.0, value)
        safe[t.level] = value
    return safe


def integrate_step_v51(prev_state: Dict[str, Any], pol: Dict[str, float], d: Dict[str, float]) -> Dict[str, Any]:
    return feedback_state_v51(raw_step_v51(prev_state, pol, d))


def synthesize_cot_v51(win4: List[Dict[str, Any]], pol: Dict[str, float], deltas: Dict[str, float]) -> str:
    # Describe only visible history and announced policy before giving the targets.
    last = win4[-1]
    return (
        f"[THINK]\nThe announced rate is {pol['announced_fed_rate_pct']}% after {last['fed_rate_pct']}%. "
        f"The top bracket is {pol['top_bracket_4_pct']}%. The latest quarter has "
        f"{last['unemployed']} unemployed and {last['unfilled_vacancies']} vacancies. "
        f"The reference house price is {last['house_price_usd']} dollars. "
        "Use percentage changes for both prices and signed differences for the other fields.\n"
        f"[/THINK]\n```json\n{json.dumps(deltas, indent=2)}\n```"
    )


def _simulate_world_worker(task: Tuple[int, int, int, int, bool, float, float]) -> Tuple[List[str], List[str]]:
    idx, s, total_seeds, quarters_per_world, make_ep4, perturb_prob, adversarial_share = task
    jitter_rng = random.Random(777_777 + s * 10_007)
    sim = ForecastEconomy(world_seed=s * 131, nat_seed=s * 977)
    is_adv_world = (idx / max(1, total_seeds)) >= (1.0 - adversarial_share)

    for _ in range(16):
        sim.step_town()

    world_policies: List[Dict[str, float]] = []
    world_states: List[Dict[str, Any]] = copy.deepcopy(sim.history[-4:])
    rows_1step: List[str] = []
    rows_ep4: List[str] = []

    for q in range(1, quarters_per_world + 1):
        raw_win4 = copy.deepcopy(sim.history[-4:])
        if is_adv_world:
            inject_adversarial_policy(sim, (s % 50) + 1, q)
        announced = copy.deepcopy(sim.announce_next_policy())
        curr_state, _ = sim.step_town()

        world_policies.append(announced)
        world_states.append(copy.deepcopy(curr_state))

        do_perturb = (perturb_prob > 0.0) and (jitter_rng.random() < perturb_prob)
        used_win4 = perturb_window_4q(raw_win4, jitter_rng) if do_perturb else raw_win4
        deltas = compute_deltas_v51(used_win4[-1], curr_state, damping=0.80 if do_perturb else 1.0)
        used_win4[-1].pop("_true_unperturbed", None)

        user_txt = (
            f"TRAILING_4Q_STATE:\n{json.dumps(used_win4, indent=2)}\n\n"
            f"ANNOUNCED_NEXT_QUARTER_POLICY:\n{json.dumps(announced, indent=2)}"
        )
        msgs = [
            {"role": "system", "content": SYSTEM_PROMPT_V51},
            {"role": "user", "content": user_txt},
        ]
        row = {
            "forecast_format": FORMAT,
            "world_seed": s,
            "messages": msgs,
            "prompt": msgs,
            "completion_sft": synthesize_cot_v51(used_win4, announced, deltas),
            "ground_truth": deltas,
            "is_perturbed": do_perturb,
        }
        rows_1step.append(json.dumps(row))

    if make_ep4:
        for start in range(0, quarters_per_world - 3, 2):
            init_4q = copy.deepcopy(world_states[start: start + 4])
            if jitter_rng.random() < 0.40:
                init_4q = perturb_window_4q(init_4q, jitter_rng, scale_mult=0.40)
                init_4q[-1].pop("_true_unperturbed", None)

            pol_seq_4q = world_policies[start: start + 4]
            true_seq_4q = world_states[start + 4: start + 8]
            first_user = (
                f"TRAILING_4Q_STATE:\n{json.dumps(init_4q, indent=2)}\n\n"
                f"ANNOUNCED_NEXT_QUARTER_POLICY:\n{json.dumps(pol_seq_4q[0], indent=2)}"
            )
            ep_row = {
                "forecast_format": FORMAT,
                "world_seed": s,
                "prompt": [
                    {"role": "system", "content": SYSTEM_PROMPT_V51},
                    {"role": "user", "content": first_user},
                ],
                "init_window_4q": init_4q,
                "policies_4q": pol_seq_4q,
                "true_states_4q": true_seq_4q,
            }
            rows_ep4.append(json.dumps(ep_row))

    return rows_1step, rows_ep4


def generate_v51_datasets(
    seeds: range,
    quarters_per_world: int,
    out_1step: Path,
    out_4q_episodes: Path | None = None,
    perturb_prob: float = 0.35,
    adversarial_share: float = 0.20,
) -> None:
    out_1step.parent.mkdir(parents=True, exist_ok=True)
    if out_4q_episodes:
        out_4q_episodes.parent.mkdir(parents=True, exist_ok=True)
    n_1step, n_ep4 = 0, 0
    total_seeds = len(seeds)
    make_ep4 = out_4q_episodes is not None
    tasks = [
        (idx, s, total_seeds, quarters_per_world, make_ep4, perturb_prob, adversarial_share)
        for idx, s in enumerate(seeds)
    ]
    workers = min(max(1, (os.cpu_count() or 4)), 10)

    ep_fp = out_4q_episodes.open("w", encoding="utf-8") if out_4q_episodes else None
    with out_1step.open("w", encoding="utf-8") as fp:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            for rows_1s, rows_ep in pool.map(_simulate_world_worker, tasks, chunksize=4):
                for line in rows_1s:
                    fp.write(line + "\n")
                    n_1step += 1
                if ep_fp is not None:
                    for line in rows_ep:
                        ep_fp.write(line + "\n")
                        n_ep4 += 1

    if ep_fp is not None:
        ep_fp.close()
        print(f"Wrote {n_ep4:,} 4-quarter chained episodes -> {out_4q_episodes}")
    print(f"Wrote {n_1step:,} 1-step transitions (perturb_prob={perturb_prob}, workers={workers}) -> {out_1step}")


if __name__ == "__main__":
    generate_v51_datasets(
        seeds=range(1, 251),
        quarters_per_world=60,
        out_1step=DATA_DIR / "train_sfc_v51.jsonl",
        out_4q_episodes=DATA_DIR / "train_episodes_4q_v51.jsonl",
        perturb_prob=0.35,
        adversarial_share=0.20,
    )
    generate_v51_datasets(
        seeds=range(1001, 1041),
        quarters_per_world=60,
        out_1step=DATA_DIR / "eval_sfc_v51.jsonl",
        out_4q_episodes=None,
        perturb_prob=0.0,
        adversarial_share=0.15,
    )
