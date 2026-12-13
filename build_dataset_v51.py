"""
build_dataset_v51.py
Generates v5.3 multi-seed datasets under the canonical 11-key target schema:
  1. `data/train_sfc_v51.jsonl` (35% scheduled-sampling state perturbation + attractor targets).
  2. `data/train_episodes_4q_v51.jsonl` (4-quarter chained rollout episodes).
  3. `data/eval_sfc_v51.jsonl` (40 held-out worlds, 0% perturbation).
"""
from __future__ import annotations
from concurrent.futures import ProcessPoolExecutor
import copy
import json
import os
import random
from pathlib import Path
from typing import Any, Dict, List, Tuple

from clean_sfc_v5_3 import MacroEconomyV53
from stress_test_v5_0 import inject_adversarial_policy

SYSTEM_PROMPT_V51 = (
    "You are an Agent-Based Stock-Flow Consistent (AB-SFC v5.3) closed-economy world model. /think\n"
    "Given the trailing 4 quarters of macroeconomic state (which may contain slight prior forecast drift) "
    "and the ALREADY ANNOUNCED Federal Reserve policy rate and 4-bracket progressive tax schedule for next quarter, "
    "reason inside [THINK]...[/THINK] about:\n"
    "  1. Equilibrium error-correction, 8-quarter AR(1) learning, and HANK forward-guidance reactions to policy/volatility;\n"
    "  2. Order-book whole-home ask prices & quarters-on-market markdowns, rent-vs.-buy user-cost arbitrage, and leveraged BTL landlord mortgages;\n"
    "  3. Simultaneous Stone-Geary / CES consumption-leisure-savings allocation, mortal firms (liquidations + VC entrants), "
    "noisy logit supplier/bank competition, and absorptive R&D.\n"
    "Then output exact next-quarter deltas inside a ```json ... ``` block."
)

SCALES_V51_FULL: Dict[str, float] = {
    "d_unemployed": 7.5,
    "d_vacancies": 6.5,
    "d_land_price_pct": 6.0,
    "d_house_price_pct": 4.0,
    "d_mortgages_k": 5.0,
    "d_foreclosures": 2.0,
    "d_inflation_pct": 1.4,
    "d_capex_rd_k": 8.5,
    "d_bank_car_pct": 0.40,
    "d_med_tfp": 0.006,
    "d_mean_tfp": 0.005,
}
TARGET_KEYS_V51: Tuple[str, ...] = tuple(SCALES_V51_FULL.keys())

PERTURB_STD: Dict[str, float] = {
    "unemployed": 4.5,
    "unfilled_vacancies": 3.8,
    "land_price_usd": 65.0,
    "house_price_usd": 55.0,
    "mortgages_total_k": 3.2,
    "foreclosures": 1.0,
    "inflation_ann_pct": 0.85,
    "capex_rd_k": 4.5,
    "bank_car_pct": 0.25,
    "med_frontier_tfp": 0.003,
    "economy_mean_tfp": 0.0025,
}


def compute_deltas_v51(prev_anchor: Dict[str, Any], true_curr: Dict[str, Any], damping: float = 0.80) -> Dict[str, float]:
    def _pull(key: str, true_prev_val: float | None = None) -> float:
        curr_v = float(true_curr[key])
        anc_v = float(prev_anchor[key])
        if true_prev_val is None or damping >= 0.999:
            return curr_v - anc_v
        return (curr_v - true_prev_val) - damping * (anc_v - true_prev_val)

    tp = prev_anchor.get("_true_unperturbed")
    if tp is None:
        return {
            "d_unemployed": round(float(true_curr["unemployed"] - prev_anchor["unemployed"]), 2),
            "d_vacancies": round(float(true_curr["unfilled_vacancies"] - prev_anchor["unfilled_vacancies"]), 2),
            "d_land_price_pct": round(
                100.0 * (true_curr["land_price_usd"] - prev_anchor["land_price_usd"]) / max(1.0, prev_anchor["land_price_usd"]), 2
            ),
            "d_house_price_pct": round(
                100.0 * (true_curr["house_price_usd"] - prev_anchor["house_price_usd"]) / max(1.0, prev_anchor["house_price_usd"]), 2
            ),
            "d_mortgages_k": round(float(true_curr["mortgages_total_k"] - prev_anchor["mortgages_total_k"]), 2),
            "d_foreclosures": round(float(true_curr["foreclosures"] - prev_anchor["foreclosures"]), 2),
            "d_inflation_pct": round(float(true_curr["inflation_ann_pct"] - prev_anchor["inflation_ann_pct"]), 2),
            "d_capex_rd_k": round(float(true_curr["capex_rd_k"] - prev_anchor["capex_rd_k"]), 2),
            "d_bank_car_pct": round(float(true_curr["bank_car_pct"] - prev_anchor["bank_car_pct"]), 2),
            "d_med_tfp": round(max(0.0, float(true_curr["med_frontier_tfp"] - prev_anchor["med_frontier_tfp"])), 4),
            "d_mean_tfp": round(max(0.0, float(true_curr["economy_mean_tfp"] - prev_anchor["economy_mean_tfp"])), 4),
        }

    target_land = (
        tp["land_price_usd"]
        + (true_curr["land_price_usd"] - tp["land_price_usd"])
        - damping * (prev_anchor["land_price_usd"] - tp["land_price_usd"])
    )
    target_house = (
        tp["house_price_usd"]
        + (true_curr["house_price_usd"] - tp["house_price_usd"])
        - damping * (prev_anchor["house_price_usd"] - tp["house_price_usd"])
    )

    return {
        "d_unemployed": round(_pull("unemployed", tp["unemployed"]), 2),
        "d_vacancies": round(_pull("unfilled_vacancies", tp["unfilled_vacancies"]), 2),
        "d_land_price_pct": round(100.0 * (target_land - prev_anchor["land_price_usd"]) / max(1.0, prev_anchor["land_price_usd"]), 2),
        "d_house_price_pct": round(100.0 * (target_house - prev_anchor["house_price_usd"]) / max(1.0, prev_anchor["house_price_usd"]), 2),
        "d_mortgages_k": round(_pull("mortgages_total_k", tp["mortgages_total_k"]), 2),
        "d_foreclosures": round(_pull("foreclosures", tp["foreclosures"]), 2),
        "d_inflation_pct": round(_pull("inflation_ann_pct", tp["inflation_ann_pct"]), 2),
        "d_capex_rd_k": round(_pull("capex_rd_k", tp["capex_rd_k"]), 2),
        "d_bank_car_pct": round(_pull("bank_car_pct", tp["bank_car_pct"]), 2),
        "d_med_tfp": round(max(0.0, _pull("med_frontier_tfp", tp["med_frontier_tfp"])), 4),
        "d_mean_tfp": round(max(0.0, _pull("economy_mean_tfp", tp["economy_mean_tfp"])), 4),
    }


def perturb_window_4q(window_4q: List[Dict[str, Any]], rng: random.Random, scale_mult: float = 0.45) -> List[Dict[str, Any]]:
    noisy_win = copy.deepcopy(window_4q)
    true_anchor = copy.deepcopy(window_4q[-1])
    bias_dir = {k: rng.gauss(0.0, std * scale_mult) for k, std in PERTURB_STD.items()}

    for idx, ramp in enumerate((0.35, 0.55, 0.80, 1.00)):
        s = noisy_win[idx]
        for k, base_shift in bias_dir.items():
            val = float(s[k]) + base_shift * ramp + rng.gauss(0.0, PERTURB_STD[k] * 0.15)
            if k in ("unemployed", "unfilled_vacancies", "foreclosures"):
                s[k] = round(max(0.0, val), 1)
            elif k in ("land_price_usd", "house_price_usd"):
                s[k] = round(max(25.0, val), 1)
            elif k in ("mortgages_total_k", "capex_rd_k"):
                s[k] = round(max(0.0, val), 2)
            elif k == "bank_car_pct":
                s[k] = round(max(4.0, min(65.0, val)), 2)
            elif k in ("med_frontier_tfp", "economy_mean_tfp"):
                prev_tfp = noisy_win[idx - 1][k] if idx > 0 else 1.0
                s[k] = round(max(prev_tfp, val), 4)
            else:
                s[k] = round(val, 2)

    noisy_win[-1]["_true_unperturbed"] = true_anchor
    return noisy_win


def integrate_step_v51(prev_state: Dict[str, Any], pol: Dict[str, float], d: Dict[str, float]) -> Dict[str, Any]:
    return {
        "quarter": int(prev_state["quarter"]) + 1,
        "fed_rate_pct": pol["announced_fed_rate_pct"],
        "top_tax_pct": pol["top_bracket_4_pct"],
        "unemployed": round(max(0.0, min(1000.0, prev_state["unemployed"] + d["d_unemployed"])), 1),
        "unfilled_vacancies": round(max(0.0, min(600.0, prev_state["unfilled_vacancies"] + d["d_vacancies"])), 1),
        "land_price_usd": round(
            max(10.0, min(1_000_000.0, prev_state["land_price_usd"] * (1.0 + d["d_land_price_pct"] / 100.0))), 1
        ),
        "house_price_usd": round(
            max(10.0, min(1_000_000.0, prev_state["house_price_usd"] * (1.0 + d["d_house_price_pct"] / 100.0))), 1
        ),
        "mortgages_total_k": round(max(0.0, prev_state["mortgages_total_k"] + d["d_mortgages_k"]), 2),
        "foreclosures": round(max(0.0, prev_state["foreclosures"] + d["d_foreclosures"]), 1),
        "inflation_ann_pct": round(max(-200.0, min(300.0, prev_state["inflation_ann_pct"] + d["d_inflation_pct"])), 2),
        "capex_rd_k": round(max(0.0, prev_state["capex_rd_k"] + d["d_capex_rd_k"]), 2),
        "bank_car_pct": round(max(0.0, min(65.0, prev_state["bank_car_pct"] + d["d_bank_car_pct"])), 2),
        "med_frontier_tfp": round(
            max(prev_state["med_frontier_tfp"], prev_state["med_frontier_tfp"] + max(0.0, d["d_med_tfp"])), 4
        ),
        "economy_mean_tfp": round(
            max(prev_state["economy_mean_tfp"], prev_state["economy_mean_tfp"] + max(0.0, d["d_mean_tfp"])), 4
        ),
    }


def synthesize_cot_v51(
    win4: List[Dict[str, Any]], pol: Dict[str, float],
    deltas: Dict[str, float], diag: Dict[str, Any], perturbed: bool
) -> str:
    drift_note = (
        "Input state shows slight prior deviation from steady-state ratios; applying mean-reverting macro error-correction. "
        if perturbed else
        "Input state sits cleanly on the Stock-Flow Consistent trajectory. "
    )
    return (
        f"[THINK]\n"
        f"1. State & Forward-Guidance Assessment: {drift_note}Announced Fed rate={pol['announced_fed_rate_pct']}% "
        f"(fwd exp={diag.get('fwd_rate_exp_pct', pol['announced_fed_rate_pct'])}%), Top tax={pol['top_bracket_4_pct']}%.\n"
        f"2. Order-Book Housing, Rent-vs.-Buy & Leveraged BTL: Homeownership={diag['homeownership_pct']}% "
        f"({diag['first_time_homebuyers']} 20%-down buyers, {diag.get('rent_vs_buy_deferrals', 0)} rent-vs-buy deferrals, "
        f"{diag.get('whole_homes_resold', 0)} resales, {diag.get('unsold_home_listings', 0)} unsold @ {diag.get('avg_listing_dom_qtrs', 0.0)}q DOM, "
        f"{diag.get('btl_mortgages_new', 0)} BTL loans / {diag.get('btl_fire_sale_listings', 0)} BTL fire-sales; "
        f"{diag['active_tenants']} tenants @ ${diag['market_rent_usd']}/qtr, {diag['rental_vacancy_pct']}% vac). "
        f"Land {deltas['d_land_price_pct']:+.2f}%, Housing {deltas['d_house_price_pct']:+.2f}%, "
        f"Mortgages {deltas['d_mortgages_k']:+.2f}k, Foreclosures {deltas['d_foreclosures']:+.1f}, Bank CAR {deltas['d_bank_car_pct']:+.2f}%.\n"
        f"3. CES Allocation, Mortal Firms, Logit Choice & R&D: CES cons share={diag.get('luxury_mpc_pct', 35.0)}%, "
        f"durable luxury={diag.get('mean_luxury_goods_stock', 0.0)}u ({diag.get('used_luxury_resold_u', 0.0)}u used) + "
        f"{diag.get('luxury_services_u', 0.0)}u services, avg hours={diag.get('avg_work_hours_pct', 100.0)}%; "
        f"Firms={diag.get('active_firms', 180)} ({diag.get('firm_liquidations', 0)} liquidations, {diag.get('firm_entrants', 0)} VC entrants, "
        f"{diag.get('bank_switches', 0)} bank switches), Infra={diag.get('public_infra', 500.0)}, T-bills=${diag.get('tbills_private_k', 0.0)}k. "
        f"Unemployment {deltas['d_unemployed']:+.1f} vs vacancies {deltas['d_vacancies']:+.1f}; "
        f"{diag['rd_active_firms']} R&D firms lift Med TFP {deltas['d_med_tfp']:+.4f} and Mean TFP {deltas['d_mean_tfp']:+.4f}.\n"
        f"[/THINK]\n```json\n{json.dumps(deltas, indent=2)}\n```"
    )


def _simulate_world_worker(task: Tuple[int, int, int, int, bool, float, float]) -> Tuple[List[str], List[str]]:
    idx, s, total_seeds, quarters_per_world, make_ep4, perturb_prob, adversarial_share = task
    jitter_rng = random.Random(777_777 + s * 10_007)
    sim = MacroEconomyV53(world_seed=s * 131, nat_seed=s * 977)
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
        curr_state, diag = sim.step_town()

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
            "messages": msgs,
            "prompt": msgs,
            "completion_sft": synthesize_cot_v51(used_win4, announced, deltas, diag, do_perturb),
            "ground_truth": deltas,
            "is_perturbed": do_perturb,
        }
        rows_1step.append(json.dumps(row))

    if make_ep4:
        for start in range(0, quarters_per_world - 4, 2):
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
        out_1step=Path("data/train_sfc_v51.jsonl"),
        out_4q_episodes=Path("data/train_episodes_4q_v51.jsonl"),
        perturb_prob=0.35,
        adversarial_share=0.20,
    )
    generate_v51_datasets(
        seeds=range(1001, 1041),
        quarters_per_world=60,
        out_1step=Path("data/eval_sfc_v51.jsonl"),
        out_4q_episodes=None,
        perturb_prob=0.0,
        adversarial_share=0.15,
    )
