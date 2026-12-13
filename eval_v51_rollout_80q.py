"""
eval_v51_rollout_80q.py
80-Quarter (20-Year) Closed-Loop Autoregressive Rollout Evaluator for AB-SFC v5.3.
"""
from __future__ import annotations
import argparse
from concurrent.futures import ProcessPoolExecutor
import copy
import json
import os
import random
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Tuple

from stress_test_v5_0 import HardenedMacroEconomyV51, inject_adversarial_policy
from build_dataset_v51 import (
    SYSTEM_PROMPT_V51,
    SCALES_V51_FULL,
    TARGET_KEYS_V51,
    compute_deltas_v51,
)
from eval_v51_benchmarks import (
    EvalExample,
    MinnesotaBVARForecaster,
    MultiTargetRidgeForecaster,
    DollarPriceRidge,
    classify_shock_quarter,
    extract_pred_json,
    load_jsonl_examples,
)

LEVEL_SCALES_V51: Dict[str, float] = {
    "unemployed": 25.0,
    "unfilled_vacancies": 18.0,
    "land_price_usd": 750.0,
    "house_price_usd": 550.0,
    "mortgages_total_k": 45.0,
    "foreclosures": 4.0,
    "inflation_ann_pct": 3.5,
    "capex_rd_k": 22.0,
    "bank_car_pct": 1.8,
    "med_frontier_tfp": 0.08,
    "economy_mean_tfp": 0.08,
}
ENDOGENOUS_LEVEL_KEYS: Tuple[str, ...] = tuple(LEVEL_SCALES_V51.keys())

HORIZON_BUCKETS: Tuple[Tuple[str, int, int], ...] = (
    ("H01-H04 (Yr 1)", 1, 4),
    ("H05-H12 (Yrs 2-3)", 5, 12),
    ("H13-H20 (Yrs 4-5)", 13, 20),
    ("H21-H40 (Yrs 6-10)", 21, 40),
    ("H41-H60 (Yrs 11-15)", 41, 60),
    ("H61-H80 (Yrs 16-20)", 61, 80),
)


@dataclass
class GroundTruthWorldTrajectory:
    world_id: str
    is_adversarial: bool
    initial_window_4q: List[Dict[str, Any]]
    announced_policies: List[Dict[str, float]]
    true_states: List[Dict[str, Any]]
    true_deltas: List[Dict[str, float]]
    mc_records: List[Dict[str, Any]] | None = None


def _rollout_world_worker(
    spec: Tuple[int, int, bool, int, int, int]
) -> GroundTruthWorldTrajectory:
    idx, n_normal_worlds, is_adv, horizon, warmup_qtrs, mc_runs = spec
    seed_base = 8000 + idx
    sim = HardenedMacroEconomyV51(world_seed=seed_base * 149, nat_seed=seed_base * 983)
    for _ in range(warmup_qtrs):
        sim.step_town()

    sim_t0 = copy.deepcopy(sim) if mc_runs > 0 else None
    init_win4 = copy.deepcopy(sim.history[-4:])
    policies: List[Dict[str, float]] = []
    states: List[Dict[str, Any]] = []
    deltas: List[Dict[str, float]] = []

    for h in range(1, horizon + 1):
        prev_s = sim.history[-1]
        if is_adv:
            adv_slot = ((idx - n_normal_worlds) % 4) * 15 + 2
            inject_adversarial_policy(sim, min(50, adv_slot), h)
        pol = copy.deepcopy(sim.announce_next_policy())
        curr_s, _ = sim.step_town()
        policies.append(pol)
        states.append(copy.deepcopy(curr_s))
        deltas.append(compute_deltas_v51(prev_s, curr_s, damping=1.0))

    mc_records: List[Dict[str, Any]] | None = None
    if mc_runs > 0 and sim_t0 is not None:
        clones = []
        for m in range(mc_runs):
            cl = copy.deepcopy(sim_t0)
            cl.rng = random.Random(seed_base * 10_007 + (m + 1) * 7_919)
            clones.append(cl)

        mc_records = []
        prev_ens_state = copy.deepcopy(init_win4[-1])
        for h in range(horizon):
            pol_h = policies[h]
            step_states = []
            for cl in clones:
                cl._pending_policy = dict(pol_h)
                cs, _ = cl.step_town()
                step_states.append(cs)

            ens_state: Dict[str, Any] = {
                "quarter": int(prev_ens_state["quarter"]) + 1,
                "fed_rate_pct": pol_h["announced_fed_rate_pct"],
                "top_tax_pct": pol_h["top_bracket_4_pct"],
            }
            for k in ENDOGENOUS_LEVEL_KEYS:
                prec = 4 if "tfp" in k else (2 if k in ("mortgages_total_k", "inflation_ann_pct", "capex_rd_k", "bank_car_pct") else 1)
                ens_state[k] = round(sum(float(s[k]) for s in step_states) / mc_runs, prec)

            ens_delta = compute_deltas_v51(prev_ens_state, ens_state, damping=1.0)
            viol = check_structural_domain_violations(ens_state, ens_delta)
            mc_records.append({
                "pred_state": ens_state,
                "pred_delta": ens_delta,
                "violations": viol,
                "parse_failed": False,
            })
            prev_ens_state = ens_state

    tag = f"adv_seed_{seed_base}" if is_adv else f"norm_seed_{seed_base}"
    return GroundTruthWorldTrajectory(tag, is_adv, init_win4, policies, states, deltas, mc_records)


def generate_80q_eval_worlds(
    n_normal_worlds: int = 16,
    n_adversarial_worlds: int = 8,
    horizon: int = 80,
    warmup_qtrs: int = 16,
    mc_runs: int = 8,
) -> List[GroundTruthWorldTrajectory]:
    total = n_normal_worlds + n_adversarial_worlds
    specs = [
        (idx, n_normal_worlds, idx >= n_normal_worlds, horizon, warmup_qtrs, mc_runs)
        for idx in range(total)
    ]
    workers = min(max(1, (os.cpu_count() or 4)), 10)
    with ProcessPoolExecutor(max_workers=workers) as pool:
        return list(pool.map(_rollout_world_worker, specs, chunksize=1))


def check_structural_domain_violations(raw_next_state: Dict[str, Any], pred_delta: Dict[str, float]) -> Dict[str, bool]:
    neg_stock = (
        raw_next_state["unemployed"] < -0.5
        or raw_next_state["unfilled_vacancies"] < -0.5
        or raw_next_state["land_price_usd"] <= 1.0
        or raw_next_state["house_price_usd"] <= 1.0
        or raw_next_state["mortgages_total_k"] < -0.5
        or raw_next_state["foreclosures"] < -0.5
        or raw_next_state["capex_rd_k"] < -0.5
        or raw_next_state["bank_car_pct"] < -0.1
    )
    tfp_decay = (pred_delta["d_mean_tfp"] < -1e-4) or (pred_delta["d_med_tfp"] < -1e-4)
    explosive = (
        abs(raw_next_state["inflation_ann_pct"]) > 250.0
        or raw_next_state["land_price_usd"] > 500_000.0
        or raw_next_state["unemployed"] > 1000.0
    )
    return {
        "negative_stock_violation": neg_stock,
        "tfp_decay_violation": tfp_decay,
        "explosive_divergence": explosive,
        "any_violation": (neg_stock or tfp_decay or explosive),
    }


def integrate_predicted_state(
    prev_state: Dict[str, Any],
    announced_pol: Dict[str, float],
    pred_delta: Dict[str, float] | None,
) -> Tuple[Dict[str, Any], Dict[str, float], Dict[str, bool], bool]:
    parse_failed = pred_delta is None
    d = pred_delta if pred_delta is not None else {k: 0.0 for k in TARGET_KEYS_V51}

    raw_next = {
        "quarter": int(prev_state["quarter"]) + 1,
        "fed_rate_pct": announced_pol["announced_fed_rate_pct"],
        "top_tax_pct": announced_pol["top_bracket_4_pct"],
        "unemployed": round(prev_state["unemployed"] + d["d_unemployed"], 1),
        "unfilled_vacancies": round(prev_state["unfilled_vacancies"] + d["d_vacancies"], 1),
        "land_price_usd": round(prev_state["land_price_usd"] * (1.0 + d["d_land_price_pct"] / 100.0), 1),
        "house_price_usd": round(prev_state["house_price_usd"] * (1.0 + d["d_house_price_pct"] / 100.0), 1),
        "mortgages_total_k": round(prev_state["mortgages_total_k"] + d["d_mortgages_k"], 2),
        "foreclosures": round(prev_state["foreclosures"] + d["d_foreclosures"], 1),
        "inflation_ann_pct": round(prev_state["inflation_ann_pct"] + d["d_inflation_pct"], 2),
        "capex_rd_k": round(prev_state["capex_rd_k"] + d["d_capex_rd_k"], 2),
        "bank_car_pct": round(prev_state["bank_car_pct"] + d["d_bank_car_pct"], 2),
        "med_frontier_tfp": round(prev_state["med_frontier_tfp"] + d["d_med_tfp"], 4),
        "economy_mean_tfp": round(prev_state["economy_mean_tfp"] + d["d_mean_tfp"], 4),
    }
    violations = check_structural_domain_violations(raw_next, d)

    safe_next = dict(raw_next)
    safe_next["land_price_usd"] = round(max(1.0, min(1_000_000.0, raw_next["land_price_usd"])), 1)
    safe_next["house_price_usd"] = round(max(1.0, min(1_000_000.0, raw_next["house_price_usd"])), 1)
    safe_next["inflation_ann_pct"] = round(max(-500.0, min(500.0, raw_next["inflation_ann_pct"])), 2)
    return safe_next, d, violations, parse_failed


def build_rollout_messages(window_4q: List[Dict[str, Any]], announced_pol: Dict[str, float]) -> List[Dict[str, str]]:
    user_txt = (
        f"TRAILING_4Q_STATE:\n{json.dumps(window_4q, indent=2)}\n\n"
        f"ANNOUNCED_NEXT_QUARTER_POLICY:\n{json.dumps(announced_pol, indent=2)}"
    )
    return [
        {"role": "system", "content": SYSTEM_PROMPT_V51},
        {"role": "user", "content": user_txt},
    ]


def rollout_tabular_forecaster(
    worlds: List[GroundTruthWorldTrajectory],
    ridge_model: MultiTargetRidgeForecaster | DollarPriceRidge | MinnesotaBVARForecaster | None,
    horizon: int,
) -> List[List[Dict[str, Any]]]:
    W = len(worlds)
    buffers = [copy.deepcopy(w.initial_window_4q) for w in worlds]
    all_records: List[List[Dict[str, Any]]] = [[] for _ in range(W)]
    zero_d = {k: 0.0 for k in TARGET_KEYS_V51}

    for h in range(horizon):
        if ridge_model is None:
            step_preds: List[Dict[str, float] | None] = [dict(zero_d) for _ in range(W)]
        else:
            synth_examples = []
            for w_idx, w in enumerate(worlds):
                pol = w.announced_policies[h]
                is_shk, tags = classify_shock_quarter(buffers[w_idx], pol)
                synth_examples.append(EvalExample(w_idx, [], buffers[w_idx], pol, dict(zero_d), is_shk, tags))
            step_preds = ridge_model.predict_all(synth_examples)

        for w_idx, w in enumerate(worlds):
            pol = w.announced_policies[h]
            next_state, used_d, viol, p_fail = integrate_predicted_state(buffers[w_idx][-1], pol, step_preds[w_idx])
            buffers[w_idx] = buffers[w_idx][1:] + [next_state]
            all_records[w_idx].append({
                "pred_state": next_state,
                "pred_delta": used_d,
                "violations": viol,
                "parse_failed": p_fail,
            })
    return all_records


def rollout_24b_vllm_synchronized(
    worlds: List[GroundTruthWorldTrajectory],
    base_model: str,
    grpo_lora_path: str | None,
    horizon: int,
    max_tokens: int = 896,
) -> Tuple[List[List[Dict[str, Any]]], List[List[Dict[str, Any]]] | None]:
    from transformers import AutoTokenizer
    from vllm import LLM, SamplingParams
    from vllm.lora.request import LoRARequest

    tokenizer = AutoTokenizer.from_pretrained(base_model)
    enable_lora = bool(grpo_lora_path and Path(grpo_lora_path).exists())
    llm = LLM(
        model=base_model,
        enable_lora=enable_lora,
        max_lora_rank=64,
        quantization="bitsandbytes",
        load_format="bitsandbytes",
        gpu_memory_utilization=0.85,
        max_model_len=3072,
    )
    sampling = SamplingParams(temperature=0.0, max_tokens=max_tokens)
    lora_req = LoRARequest("grpo_v53_rollout", 1, grpo_lora_path) if enable_lora else None

    def _run_single_policy(tag: str, req) -> List[List[Dict[str, Any]]]:
        W = len(worlds)
        buffers = [copy.deepcopy(w.initial_window_4q) for w in worlds]
        records: List[List[Dict[str, Any]]] = [[] for _ in range(W)]
        print(f"[vLLM 80Q Rollout] Running {horizon} horizons x {W} worlds for {tag}...")
        for h in range(horizon):
            prompts = [
                tokenizer.apply_chat_template(
                    build_rollout_messages(buffers[w_idx], worlds[w_idx].announced_policies[h]),
                    tokenize=False,
                    add_generation_prompt=True,
                )
                for w_idx in range(W)
            ]
            outs = llm.generate(prompts, sampling, lora_request=req, use_tqdm=False)
            for w_idx, o in enumerate(outs):
                pred_d, _ = extract_pred_json(o.outputs[0].text)
                pol = worlds[w_idx].announced_policies[h]
                next_s, used_d, viol, p_fail = integrate_predicted_state(buffers[w_idx][-1], pol, pred_d)
                buffers[w_idx] = buffers[w_idx][1:] + [next_s]
                records[w_idx].append({
                    "pred_state": next_s,
                    "pred_delta": used_d,
                    "violations": viol,
                    "parse_failed": p_fail,
                })
            if (h + 1) % 10 == 0:
                print(f"  -> Completed horizon Q+{h + 1}/{horizon} for {tag}")
        return records

    base_rec = _run_single_policy("Base Magistral-24B", None)
    grpo_rec = _run_single_policy("GRPO Magistral-24B", lora_req) if enable_lora else None
    return base_rec, grpo_rec


def summarize_80q_rollout(
    worlds: List[GroundTruthWorldTrajectory],
    records: List[List[Dict[str, Any]]],
    only_adversarial: bool | None = None,
) -> Dict[str, Any]:
    selected_indices = [
        i for i, w in enumerate(worlds)
        if (only_adversarial is None) or (w.is_adversarial == only_adversarial)
    ]
    if not selected_indices:
        return {}
    horizon = len(worlds[0].true_states)
    bucket_results: Dict[str, Dict[str, float]] = {}

    for b_name, h_start, h_end in HORIZON_BUCKETS:
        if h_start > horizon:
            continue
        lvl_errs, delta_errs = [], []
        sign_hits, sign_tot, viol_cnt, parse_ok, steps_cnt = 0, 0, 0, 0, 0

        for w_idx in selected_indices:
            w = worlds[w_idx]
            for h in range(h_start - 1, min(horizon, h_end)):
                rec = records[w_idx][h]
                true_s, true_d = w.true_states[h], w.true_deltas[h]
                pred_s, pred_d = rec["pred_state"], rec["pred_delta"]

                steps_cnt += 1
                parse_ok += int(not rec["parse_failed"])
                viol_cnt += int(rec["violations"]["any_violation"])

                l_err = sum(
                    abs(float(pred_s[k]) - float(true_s[k])) / LEVEL_SCALES_V51[k]
                    for k in ENDOGENOUS_LEVEL_KEYS
                ) / len(ENDOGENOUS_LEVEL_KEYS)
                lvl_errs.append(min(15.0, l_err))

                d_err = sum(
                    abs(pred_d[k] - true_d[k]) / SCALES_V51_FULL[k] for k in TARGET_KEYS_V51
                ) / len(TARGET_KEYS_V51)
                delta_errs.append(min(15.0, d_err))

                for k, s in SCALES_V51_FULL.items():
                    if abs(true_d[k]) >= 0.20 * s:
                        sign_tot += 1
                        if pred_d[k] != 0.0 and ((pred_d[k] > 0) == (true_d[k] > 0)):
                            sign_hits += 1

        bucket_results[b_name] = {
            "level_norm_mae": round(sum(lvl_errs) / max(1, len(lvl_errs)), 4),
            "delta_norm_mae": round(sum(delta_errs) / max(1, len(delta_errs)), 4),
            "sign_acc_pct": round(100.0 * sign_hits / max(1, sign_tot), 1),
            "violation_pct": round(100.0 * viol_cnt / max(1, steps_cnt), 1),
            "valid_json_pct": round(100.0 * parse_ok / max(1, steps_cnt), 1),
        }

    stable_quarters = horizon
    for h in range(horizon):
        h_err = sum(
            sum(
                abs(float(records[w_idx][h]["pred_state"][k]) - float(worlds[w_idx].true_states[h][k]))
                / LEVEL_SCALES_V51[k]
                for k in ENDOGENOUS_LEVEL_KEYS
            ) / len(ENDOGENOUS_LEVEL_KEYS)
            for w_idx in selected_indices
        ) / len(selected_indices)
        if h_err > 2.0:
            stable_quarters = h
            break

    return {
        "n_worlds": len(selected_indices),
        "stable_horizon_qtrs_under_2sigma": stable_quarters,
        "buckets": bucket_results,
    }


def print_80q_rollout_report(title: str, summaries: Dict[str, Dict[str, Any]]) -> None:
    print(f"\n{'=' * 106}\n {title}\n{'=' * 106}")
    b_labels = next((list(s["buckets"]) for s in summaries.values() if s), [])
    if not b_labels:
        return
    print(
        f"{'Forecaster':<24} | {'StableQ':>7} | "
        + " | ".join(f"{lbl.split()[0]:>9}" for lbl in b_labels)
        + f" | {'Last Sign%':>12} | {'Last Viol%':>12}"
    )
    print("-" * 106)
    for name, s in summaries.items():
        if s:
            b = s["buckets"]
            drift_cols = " | ".join(f"{b[lbl]['level_norm_mae']:>9.3f}" for lbl in b_labels)
            last_b = b[b_labels[-1]]
            print(
                f"{name:<24} | {s['stable_horizon_qtrs_under_2sigma']:>6}q | "
                f"{drift_cols} | {last_b['sign_acc_pct']:>11.1f}% | {last_b['violation_pct']:>11.1f}%"
            )


def main() -> None:
    parser = argparse.ArgumentParser(description="80-Quarter Autoregressive Rollout Benchmark (AB-SFC v5.3)")
    parser.add_argument("--train-file", default="data/train_sfc_v51.jsonl")
    parser.add_argument("--base-model", default="mistralai/Magistral-Small-2507")
    parser.add_argument("--grpo-lora", default="checkpoints/magistral_24b_sfc_grpo")
    parser.add_argument("--backend", choices=["vllm", "baselines_only"], default="vllm")
    parser.add_argument("--horizon", type=int, default=80)
    parser.add_argument("--normal-worlds", type=int, default=16)
    parser.add_argument("--adversarial-worlds", type=int, default=8)
    parser.add_argument("--mc-runs", type=int, default=8, help="Poledna Monte Carlo ABM ceiling runs K (0 to skip)")
    parser.add_argument("--out-json", default="results/eval_v51_rollout_80q.json")
    args = parser.parse_args()

    if not 1 <= args.horizon <= 80:
        parser.error("--horizon must be between 1 and 80 quarters")
    train_examples = load_jsonl_examples(Path(args.train_file))
    ridge = MultiTargetRidgeForecaster()
    ridge.fit(train_examples)

    bvar = MinnesotaBVARForecaster()
    bvar.fit(train_examples)

    if args.mc_runs > 0:
        print(f"[Poledna MC-{args.mc_runs}] Simulating {args.normal_worlds + args.adversarial_worlds} worlds x {args.horizon}q + {args.mc_runs}-run MC ABM ceiling...")
    worlds = generate_80q_eval_worlds(
        args.normal_worlds, args.adversarial_worlds, args.horizon, mc_runs=args.mc_runs
    )
    all_rollouts: Dict[str, List[List[Dict[str, Any]]]] = {}
    if args.mc_runs > 0 and all(w.mc_records is not None for w in worlds):
        all_rollouts[f"0. Poledna MC-{args.mc_runs} (Oracle)"] = [w.mc_records for w in worlds]  # type: ignore[misc]
    all_rollouts["1. Persistence (Frozen)"] = rollout_tabular_forecaster(worlds, None, args.horizon)
    all_rollouts["2. Ridge Autoregressive"] = rollout_tabular_forecaster(worlds, ridge, args.horizon)
    all_rollouts["2b. Ridge ($ prices)"] = rollout_tabular_forecaster(
        worlds, DollarPriceRidge(ridge, train_examples), args.horizon
    )
    all_rollouts["3. BVAR(4) Minnesota"] = rollout_tabular_forecaster(worlds, bvar, args.horizon)

    if args.backend == "vllm":
        base_rec, grpo_rec = rollout_24b_vllm_synchronized(
            worlds, args.base_model, args.grpo_lora, args.horizon
        )
        all_rollouts["4. Base Magistral-24B"] = base_rec
        if grpo_rec is not None:
            all_rollouts["5. GRPO Magistral-24B"] = grpo_rec

    report = {
        "normal_80q_worlds": {
            k: summarize_80q_rollout(worlds, rec, only_adversarial=False) for k, rec in all_rollouts.items()
        },
        "adversarial_zlb_volcker_80q_worlds": {
            k: summarize_80q_rollout(worlds, rec, only_adversarial=True) for k, rec in all_rollouts.items()
        },
    }
    print_80q_rollout_report(f"NORMAL HELD-OUT WORLDS ({args.horizon}-QUARTER LEVEL DRIFT)", report["normal_80q_worlds"])
    print_80q_rollout_report(f"ADVERSARIAL ZLB <-> 16% VOLCKER WORLDS ({args.horizon}Q DRIFT)", report["adversarial_zlb_volcker_80q_worlds"])

    out_p = Path(args.out_json)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"\nSaved {args.horizon}-quarter rollout report to {out_p}")


if __name__ == "__main__":
    main()
