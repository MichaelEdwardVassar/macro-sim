"""
eval_v51_benchmarks.py
11-Key AB-SFC v5.3+ 1-Step Benchmark Suite:
  0. Poledna et al. (2023) Conditional Monte Carlo ABM Ensemble Ceiling (K=8)
  1. Persistence (Δ=0)
  2. Multi-Target L2 Ridge Regression
  3. Litterman-Minnesota Bayesian VAR — BVARX(4)
  4. Base Magistral-24B
  5. GRPO Magistral-24B
"""
from __future__ import annotations
import argparse
from concurrent.futures import ProcessPoolExecutor
import copy
import json
import math
import os
import random
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np

from build_dataset_v51 import (
    SYSTEM_PROMPT_V51,
    SCALES_V51_FULL,
    TARGET_KEYS_V51,
    compute_deltas_v51,
)
from stress_test_v5_0 import HardenedMacroEconomyV51, inject_adversarial_policy

STATE_FEATURE_KEYS: Tuple[str, ...] = (
    "fed_rate_pct", "top_tax_pct", "unemployed", "unfilled_vacancies",
    "land_price_usd", "house_price_usd", "mortgages_total_k", "foreclosures",
    "inflation_ann_pct", "capex_rd_k", "bank_car_pct", "med_frontier_tfp", "economy_mean_tfp",
)

TARGET_TO_STATE_KEY: Dict[str, str] = {
    "d_unemployed": "unemployed",
    "d_vacancies": "unfilled_vacancies",
    "d_land_price_pct": "land_price_usd",
    "d_house_price_pct": "house_price_usd",
    "d_mortgages_k": "mortgages_total_k",
    "d_foreclosures": "foreclosures",
    "d_inflation_pct": "inflation_ann_pct",
    "d_capex_rd_k": "capex_rd_k",
    "d_bank_car_pct": "bank_car_pct",
    "d_med_tfp": "med_frontier_tfp",
    "d_mean_tfp": "economy_mean_tfp",
}


@dataclass
class EvalExample:
    idx: int
    messages: List[Dict[str, str]]
    window_4q: List[Dict[str, Any]]
    announced_policy: Dict[str, float]
    ground_truth: Dict[str, float]
    is_shock: bool
    shock_tags: List[str]


def parse_user_payload(user_content: str) -> Tuple[List[Dict[str, Any]], Dict[str, float]]:
    m_win = re.search(r"TRAILING_4Q_STATE:\s*(\[.*?\])\s*ANNOUNCED_NEXT_QUARTER_POLICY:", user_content, flags=re.DOTALL)
    m_pol = re.search(r"ANNOUNCED_NEXT_QUARTER_POLICY:\s*(\{.*?\})", user_content, flags=re.DOTALL)
    if not m_win or not m_pol:
        raise ValueError("Could not parse TRAILING_4Q_STATE or ANNOUNCED_NEXT_QUARTER_POLICY.")
    window_4q = json.loads(m_win.group(1))
    announced = {k: float(v) for k, v in json.loads(m_pol.group(1)).items() if isinstance(v, (int, float))}
    return window_4q, announced


def classify_shock_quarter(window_4q: List[Dict[str, Any]], announced: Dict[str, float]) -> Tuple[bool, List[str]]:
    prev = window_4q[-1]
    next_fed = announced["announced_fed_rate_pct"]
    next_tax = announced.get("top_bracket_4_pct", 38.0 * announced.get("announced_tax_mult", 1.0))
    d_fed = abs(next_fed - float(prev["fed_rate_pct"]))
    d_tax = abs(next_tax - float(prev["top_tax_pct"]))
    prev_car = float(prev["bank_car_pct"])

    tags: List[str] = []
    if next_fed <= 0.75:
        tags.append("ZLB_0.5%")
    if next_fed >= 13.5:
        tags.append("VOLCKER_16%")
    if d_fed >= 2.0:
        tags.append("FED_JUMP>=200bps")
    if d_tax >= 6.0:
        tags.append("TAX_SHIFT>=6%")
    if prev_car < 9.2:
        tags.append("BASEL_FDIC_CRUNCH")
    return (len(tags) > 0), tags


def load_jsonl_examples(path: Path, max_rows: int | None = None) -> List[EvalExample]:
    examples: List[EvalExample] = []
    selected = None
    if max_rows is not None:
        if max_rows < 1:
            raise ValueError("max_rows must be positive")
        # Sample across all world blocks. Vary the offset within each stratum
        # so a 1-in-4 budget does not always pick the same quarter of a year.
        with path.open("r", encoding="utf-8") as fp:
            nrows = sum(1 for _ in fp)
        if max_rows < nrows:
            rng = random.Random(2026)
            selected = {
                rng.randrange(i * nrows // max_rows, (i + 1) * nrows // max_rows)
                for i in range(max_rows)
            }
    with path.open("r", encoding="utf-8") as fp:
        for idx, line in enumerate(fp):
            if selected is not None and idx not in selected:
                continue
            row = json.loads(line)
            msgs = row.get("messages") or row.get("prompt")
            user_txt = next(m["content"] for m in msgs if m["role"] == "user")
            win4, pol = parse_user_payload(user_txt)
            truth = {k: float(row["ground_truth"][k]) for k in TARGET_KEYS_V51}
            is_shock, tags = classify_shock_quarter(win4, pol)
            examples.append(EvalExample(idx, msgs, win4, pol, truth, is_shock, tags))
    return examples


def _mc_1step_world_worker(
    spec: Tuple[int, int, int, int | None, int, bool],
    selected_quarters: frozenset[int] | None = None,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, float]]]:
    """Replay the full history and clone only the requested quarters."""
    world_seed, nat_seed, quarters, adv_regime_slot, mc_runs, build_eval_payloads = spec
    sim = HardenedMacroEconomyV51(world_seed=world_seed, nat_seed=nat_seed)
    for _ in range(16):
        sim.step_town()

    payloads: List[Dict[str, Any]] = []
    mc_preds: List[Dict[str, float]] = []

    for q in range(1, quarters + 1):
        win4 = [dict(x) for x in sim.history[-4:]]
        prev = dict(sim.history[-1])
        if adv_regime_slot is not None:
            inject_adversarial_policy(sim, adv_regime_slot, q)
        pol = dict(sim.announce_next_policy())

        selected = selected_quarters is None or q in selected_quarters
        if selected and mc_runs > 0:
            acc = {k: 0.0 for k in TARGET_KEYS_V51}
            for m in range(mc_runs):
                clone = copy.deepcopy(sim)
                clone.rng = random.Random(world_seed * 1009 + q * 131 + (m + 1) * 7919)
                clone._pending_policy = dict(pol)
                c_curr, _ = clone.step_town()
                c_d = compute_deltas_v51(prev, c_curr, damping=1.0)
                for k in TARGET_KEYS_V51:
                    acc[k] += c_d[k]
            mc_preds.append({k: round(acc[k] / mc_runs, 4) for k in TARGET_KEYS_V51})

        curr, _ = sim.step_town()
        if selected and build_eval_payloads:
            truth = compute_deltas_v51(prev, curr, damping=1.0)
            payloads.append({"win4": win4, "pol": pol, "truth": truth})

    return payloads, mc_preds


def synthesize_adversarial_v51_examples(
    num_worlds: int = 16,
    quarters_per_world: int = 40,
    mc_runs: int = 0,
) -> Tuple[List[EvalExample], List[Dict[str, float]]]:
    specs = []
    for offset in range(1, num_worlds + 1):
        seed_id = 5000 + offset
        regime_slot = min(50, ((offset - 1) % 4) * 15 + 2)
        specs.append((seed_id * 131, seed_id * 977, quarters_per_world, regime_slot, mc_runs, True))

    workers = min(max(1, (os.cpu_count() or 4)), 10)
    out: List[EvalExample] = []
    mc_all: List[Dict[str, float]] = []
    idx_counter = 100_000

    with ProcessPoolExecutor(max_workers=workers) as pool:
        for payloads, mc_w in pool.map(_mc_1step_world_worker, specs, chunksize=2):
            mc_all.extend(mc_w)
            for item in payloads:
                win4, pol, truth = item["win4"], item["pol"], item["truth"]
                user_txt = (
                    f"TRAILING_4Q_STATE:\n{json.dumps(win4, indent=2)}\n\n"
                    f"ANNOUNCED_NEXT_QUARTER_POLICY:\n{json.dumps(pol, indent=2)}"
                )
                msgs = [
                    {"role": "system", "content": SYSTEM_PROMPT_V51},
                    {"role": "user", "content": user_txt},
                ]
                is_shock, tags = classify_shock_quarter(win4, pol)
                out.append(EvalExample(idx_counter, msgs, win4, pol, truth, is_shock, tags))
                idx_counter += 1
    return out, mc_all


def compute_heldout_mc_ceiling(examples: List[EvalExample], mc_runs: int = 8) -> List[Dict[str, float]]:
    """Match the standard 40 x 60 held-out file by original row index, then verify every replay."""
    if not examples or mc_runs <= 0:
        return []
    by_world: Dict[int, Dict[int, EvalExample]] = {}
    for ex in examples:
        world, offset = divmod(ex.idx, 60)
        if not 0 <= world < 40:
            raise ValueError("MC replay needs the standard 40-world dataset or --mc-runs 0")
        by_world.setdefault(world, {})[offset + 1] = ex

    specs, selections = [], []
    for world, rows in by_world.items():
        seed = 1001 + world
        adv_slot = ((seed % 50) + 1) if world / 40 >= 1.0 - 0.15 else None
        specs.append((seed * 131, seed * 977, max(rows), adv_slot, mc_runs, True))
        selections.append(frozenset(rows))

    workers = min(len(specs), max(1, os.cpu_count() or 4), 10)
    predictions = {}
    with ProcessPoolExecutor(max_workers=workers) as pool:
        results = pool.map(_mc_1step_world_worker, specs, selections)
        for rows, (payloads, preds) in zip(by_world.values(), results, strict=True):
            for quarter, payload, pred in zip(sorted(rows), payloads, preds, strict=True):
                ex = rows[quarter]
                if (payload["win4"] != ex.window_4q or payload["pol"] != ex.announced_policy
                        or payload["truth"] != ex.ground_truth):
                    raise ValueError(
                        f"MC replay mismatch at row {ex.idx + 1}. Regenerate the standard dataset "
                        "with the same code and PYTHONHASHSEED or use --mc-runs 0."
                    )
                predictions[ex.idx] = pred
    return [predictions[ex.idx] for ex in examples]


def featurize_example(ex: EvalExample) -> np.ndarray:
    feats: List[float] = []
    for q_state in ex.window_4q:
        for k in STATE_FEATURE_KEYS:
            feats.append(float(q_state.get(k, 0.0)))
    q_last, q_prev = ex.window_4q[-1], ex.window_4q[-2]
    for k in STATE_FEATURE_KEYS:
        feats.append(float(q_last.get(k, 0.0)) - float(q_prev.get(k, 0.0)))

    next_fed = float(ex.announced_policy["announced_fed_rate_pct"])
    next_mult = float(ex.announced_policy.get("announced_tax_mult", 1.0))
    next_top = float(ex.announced_policy.get("top_bracket_4_pct", 38.0 * next_mult))
    feats.extend([
        next_fed, next_mult, next_top,
        next_fed - float(q_last["fed_rate_pct"]),
        next_top - float(q_last["top_tax_pct"]),
    ])
    return np.asarray(feats, dtype=np.float64)


class MultiTargetRidgeForecaster:
    def __init__(self, alphas: Tuple[float, ...] = (0.1, 1.0, 10.0, 50.0, 200.0)) -> None:
        self.alphas = alphas
        self.x_mean: np.ndarray | None = None
        self.x_std: np.ndarray | None = None
        self.weights: np.ndarray | None = None
        self.best_alpha: float = 10.0

    def fit(self, train_examples: List[EvalExample]) -> None:
        X = np.vstack([featurize_example(e) for e in train_examples])
        Y = np.asarray([[e.ground_truth[k] for k in TARGET_KEYS_V51] for e in train_examples], dtype=np.float64)

        self.x_mean = X.mean(axis=0, keepdims=True)
        self.x_std = np.where(X.std(axis=0, keepdims=True) < 1e-8, 1.0, X.std(axis=0, keepdims=True))
        Xs = (X - self.x_mean) / self.x_std
        Xb = np.hstack([Xs, np.ones((Xs.shape[0], 1), dtype=np.float64)])

        split = max(1, int(0.85 * len(Xb)))
        X_tr, X_va = Xb[:split], Xb[split:]
        Y_tr, Y_va = Y[:split], Y[split:]
        scale_vec = np.asarray([SCALES_V51_FULL[k] for k in TARGET_KEYS_V51], dtype=np.float64)

        eye = np.eye(Xb.shape[1], dtype=np.float64)
        eye[-1, -1] = 0.0

        best_err = float("inf")
        for alpha in self.alphas:
            W = np.linalg.solve(X_tr.T @ X_tr + alpha * eye, X_tr.T @ Y_tr)
            if len(X_va) > 0:
                norm_mae = float(np.mean(np.abs((X_va @ W) - Y_va) / scale_vec))
                if norm_mae < best_err:
                    best_err = norm_mae
                    self.best_alpha = alpha

        self.weights = np.linalg.solve(Xb.T @ Xb + self.best_alpha * eye, Xb.T @ Y)
        print(f"[Ridge] Fit on {len(train_examples):,} rows | Selected L2 alpha={self.best_alpha}")

    def predict_all(self, eval_examples: List[EvalExample]) -> List[Dict[str, float]]:
        assert self.weights is not None and self.x_mean is not None and self.x_std is not None
        X = np.vstack([featurize_example(e) for e in eval_examples])
        Xs = (X - self.x_mean) / self.x_std
        Xb = np.hstack([Xs, np.ones((Xs.shape[0], 1), dtype=np.float64)])
        preds = Xb @ self.weights
        return [{k: round(float(row[j]), 4) for j, k in enumerate(TARGET_KEYS_V51)} for row in preds]


class MinnesotaBVARForecaster:
    """
    4-Lag Bayesian VAR with Exogenous Policy Conditioning (BVARX-4) using a Litterman-Minnesota prior:
      - Quadratic lag-decay precision (`l^2` penalty for lag l in {1, 2, 3, 4}),
      - Cross-variable shrinkage (`theta_cross = 4.0x` tighter prior on cross-series lags vs own-series lags),
      - Weakly shrunk announced policy block (`Fed rate`, `Top tax`, policy jumps) and unpenalized intercept.
    """

    def __init__(
        self,
        lambdas: Tuple[float, ...] = (0.5, 2.0, 10.0, 40.0, 150.0, 500.0),
        cross_tightness: float = 4.0,
    ) -> None:
        self.lambdas = lambdas
        self.cross_tightness = cross_tightness
        self.x_mean: np.ndarray | None = None
        self.x_std: np.ndarray | None = None
        self.weights: np.ndarray | None = None
        self.best_lambda: float = 10.0

    def _prior_diag_for_target(self, target_key: str) -> np.ndarray:
        own_state_k = TARGET_TO_STATE_KEY[target_key]
        n_s = len(STATE_FEATURE_KEYS)
        penalties: List[float] = []
        # 4 lag blocks in chronological order [t-3 (lag 4), t-2 (lag 3), t-1 (lag 2), t (lag 1)]
        for block_idx in range(4):
            lag_l = 4 - block_idx
            lag_decay = float(lag_l ** 2)
            for s_k in STATE_FEATURE_KEYS:
                mult = 1.0 if s_k == own_state_k else self.cross_tightness
                penalties.append(mult * lag_decay)
        # First-difference momentum block (q_last - q_prev)
        for s_k in STATE_FEATURE_KEYS:
            penalties.append(0.75 if s_k == own_state_k else (0.65 * self.cross_tightness))
        # 5 exogenous announced policy features + 1 intercept
        penalties.extend([0.25] * 5)
        penalties.append(0.0)
        assert len(penalties) == 4 * n_s + n_s + 5 + 1
        return np.asarray(penalties, dtype=np.float64)

    def fit(self, train_examples: List[EvalExample]) -> None:
        X = np.vstack([featurize_example(e) for e in train_examples])
        Y = np.asarray([[e.ground_truth[k] for k in TARGET_KEYS_V51] for e in train_examples], dtype=np.float64)

        self.x_mean = X.mean(axis=0, keepdims=True)
        self.x_std = np.where(X.std(axis=0, keepdims=True) < 1e-8, 1.0, X.std(axis=0, keepdims=True))
        Xs = (X - self.x_mean) / self.x_std
        Xb = np.hstack([Xs, np.ones((Xs.shape[0], 1), dtype=np.float64)])

        split = max(1, int(0.85 * len(Xb)))
        X_tr, X_va = Xb[:split], Xb[split:]
        Y_tr, Y_va = Y[:split], Y[split:]
        scale_vec = np.asarray([SCALES_V51_FULL[k] for k in TARGET_KEYS_V51], dtype=np.float64)

        prior_diags = [self._prior_diag_for_target(tk) for tk in TARGET_KEYS_V51]
        xtx_tr = X_tr.T @ X_tr
        xty_tr = X_tr.T @ Y_tr

        best_err = float("inf")
        for lam in self.lambdas:
            W_cand = np.column_stack([
                np.linalg.solve(xtx_tr + lam * np.diag(prior_diags[j]), xty_tr[:, j])
                for j in range(len(TARGET_KEYS_V51))
            ])
            if len(X_va) > 0:
                norm_mae = float(np.mean(np.abs((X_va @ W_cand) - Y_va) / scale_vec))
                if norm_mae < best_err:
                    best_err = norm_mae
                    self.best_lambda = lam

        xtx_full = Xb.T @ Xb
        xty_full = Xb.T @ Y
        self.weights = np.column_stack([
            np.linalg.solve(xtx_full + self.best_lambda * np.diag(prior_diags[j]), xty_full[:, j])
            for j in range(len(TARGET_KEYS_V51))
        ])
        print(f"[Minnesota BVAR(4)] Fit on {len(train_examples):,} rows | Selected lambda={self.best_lambda}")

    def predict_all(self, eval_examples: List[EvalExample]) -> List[Dict[str, float]]:
        assert self.weights is not None and self.x_mean is not None and self.x_std is not None
        X = np.vstack([featurize_example(e) for e in eval_examples])
        Xs = (X - self.x_mean) / self.x_std
        Xb = np.hstack([Xs, np.ones((Xs.shape[0], 1), dtype=np.float64)])
        preds = Xb @ self.weights
        return [{k: round(float(row[j]), 4) for j, k in enumerate(TARGET_KEYS_V51)} for row in preds]


class DollarPriceRidge:
    """Keep the fitted ridge baseline except for two additive price targets."""

    prices = (("d_land_price_pct", "land_price_usd"), ("d_house_price_pct", "house_price_usd"))

    def __init__(self, ridge: MultiTargetRidgeForecaster, train_examples: List[EvalExample]) -> None:
        self.ridge = ridge
        x = self._design(train_examples)
        y = np.asarray([
            [e.ground_truth[k] * e.window_4q[-1][level] / 100 for k, level in self.prices]
            for e in train_examples
        ])
        penalty = np.eye(x.shape[1]) * ridge.best_alpha
        penalty[-1, -1] = 0.0
        self.weights = np.linalg.solve(x.T @ x + penalty, x.T @ y)

    def _design(self, examples: List[EvalExample]) -> np.ndarray:
        x = np.vstack([featurize_example(e) for e in examples])
        return np.column_stack(((x - self.ridge.x_mean) / self.ridge.x_std, np.ones(len(x))))

    def predict_all(self, examples: List[EvalExample]) -> List[Dict[str, float]]:
        preds = self.ridge.predict_all(examples)
        for pred, ex, changes in zip(preds, examples, self._design(examples) @ self.weights):
            for (k, level), change in zip(self.prices, changes):
                pred[k] = round(float(100 * change / max(1.0, ex.window_4q[-1][level])), 4)
        return preds


def predict_persistence(eval_examples: List[EvalExample]) -> List[Dict[str, float]]:
    zero_vec = {k: 0.0 for k in TARGET_KEYS_V51}
    return [dict(zero_vec) for _ in eval_examples]


def extract_pred_json(text: str) -> Tuple[Dict[str, float] | None, bool]:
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
        if all(k in obj and isinstance(obj[k], (int, float)) for k in TARGET_KEYS_V51):
            return {k: float(obj[k]) for k in TARGET_KEYS_V51}, has_cot
    except Exception:
        pass
    return None, has_cot


def run_24b_batched_inference(
    base_model: str,
    grpo_lora_path: str | None,
    examples: List[EvalExample],
    max_tokens: int = 896,
    backend: str = "vllm",
) -> Tuple[List[str], List[str]]:
    from transformers import AutoTokenizer
    from vllm import LLM, SamplingParams
    from vllm.lora.request import LoRARequest

    tokenizer = AutoTokenizer.from_pretrained(base_model)
    prompts = [
        tokenizer.apply_chat_template(ex.messages, tokenize=False, add_generation_prompt=True)
        for ex in examples
    ]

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
    base_outs = llm.generate(prompts, sampling)
    base_texts = [o.outputs[0].text for o in base_outs]

    grpo_texts: List[str] = []
    if enable_lora:
        lora_req = LoRARequest("grpo_v53_adapter", 1, grpo_lora_path)
        grpo_outs = llm.generate(prompts, sampling, lora_request=lora_req)
        grpo_texts = [o.outputs[0].text for o in grpo_outs]
    return base_texts, grpo_texts


def score_predictions(
    examples: List[EvalExample],
    preds: List[Dict[str, float] | None],
    cot_flags: List[bool] | None = None,
    is_llm: bool = False,
) -> Dict[str, Any]:
    if not examples:
        return {}
    n_total = len(examples)
    valid_json, sign_hits, sign_total, bev_ok, tfp_ok = 0, 0, 0, 0, 0
    norm_maes: List[float] = []
    per_key_err: Dict[str, List[float]] = {k: [] for k in TARGET_KEYS_V51}
    rlvr_scores: List[float] = []

    for i, (ex, pred) in enumerate(zip(examples, preds)):
        truth = ex.ground_truth
        has_cot = cot_flags[i] if cot_flags is not None else False
        if pred is None:
            rlvr_scores.append(0.0)
            norm_maes.append(2.50)
            for k in TARGET_KEYS_V51:
                per_key_err[k].append(2.50)
            continue

        valid_json += 1
        errs = [abs(pred[k] - truth[k]) / SCALES_V51_FULL[k] for k in TARGET_KEYS_V51]
        for k, e in zip(TARGET_KEYS_V51, errs):
            per_key_err[k].append(e)
        mean_err = sum(errs) / len(errs)
        norm_maes.append(mean_err)

        row_hits, row_active = 0, 0
        for k, s in SCALES_V51_FULL.items():
            if abs(truth[k]) >= 0.15 * s:
                row_active += 1
                sign_total += 1
                if pred[k] != 0.0 and ((pred[k] > 0) == (truth[k] > 0)):
                    row_hits += 1
                    sign_hits += 1

        is_bev = (pred["d_unemployed"] * pred["d_vacancies"]) <= 2.0
        is_tfp = (pred["d_mean_tfp"] >= -1e-4) and (pred["d_med_tfp"] >= -1e-4)
        bev_ok += int(is_bev)
        tfp_ok += int(is_tfp)

        r_fmt = (0.15 if has_cot else 0.05) if is_llm else 0.15
        r_acc = 0.45 * math.exp(-mean_err)
        r_dir = 0.25 * (row_hits / max(1, row_active))
        r_bev = 0.075 if is_bev else 0.0
        tfp_viol = max(0.0, -pred["d_mean_tfp"]) + max(0.0, -pred["d_med_tfp"])
        r_tfp = 0.075 * math.exp(-tfp_viol / 0.002)
        rlvr_scores.append(r_fmt + r_acc + r_dir + r_bev + r_tfp)

    return {
        "n": n_total,
        "valid_pct": round(100.0 * valid_json / n_total, 1),
        "norm_mae": round(sum(norm_maes) / n_total, 4),
        "sign_acc_pct": round(100.0 * sign_hits / max(1, sign_total), 1),
        "beveridge_pct": round(100.0 * bev_ok / max(1, valid_json), 1),
        "tfp_law_pct": round(100.0 * tfp_ok / max(1, valid_json), 1),
        "rlvr_reward": round(sum(rlvr_scores) / n_total, 4),
        "per_variable_norm_mae": {k: round(sum(v) / len(v), 3) for k, v in per_key_err.items()},
    }


def print_leaderboard(title: str, rows: Dict[str, Dict[str, Any]]) -> None:
    sample_n = next((v["n"] for v in rows.values() if v), 0)
    print(f"\n{'=' * 92}\n {title} (N = {sample_n:,} quarters)\n{'=' * 92}")
    print(
        f"{'Forecaster':<26} | {'Valid%':>6} | {'NormMAE (↓)':>11} | "
        f"{'SignAcc% (↑)':>12} | {'Beveridge%':>10} | {'TFP-Law%':>8} | {'RLVR (↑)':>8}"
    )
    print("-" * 92)
    for name, m in rows.items():
        if m:
            print(
                f"{name:<26} | {m['valid_pct']:>5.1f}% | {m['norm_mae']:>11.4f} | "
                f"{m['sign_acc_pct']:>11.1f}% | {m['beveridge_pct']:>9.1f}% | "
                f"{m['tfp_law_pct']:>7.1f}% | {m['rlvr_reward']:>8.4f}"
            )


def main() -> None:
    parser = argparse.ArgumentParser(description="AB-SFC v5.3 1-Step Benchmark Suite")
    parser.add_argument("--train-file", default="data/train_sfc_v51.jsonl")
    parser.add_argument("--eval-file", default="data/eval_sfc_v51.jsonl")
    parser.add_argument("--base-model", default="mistralai/Magistral-Small-2507")
    parser.add_argument("--grpo-lora", default="checkpoints/magistral_24b_sfc_grpo")
    parser.add_argument("--backend", choices=["vllm", "baselines_only"], default="vllm")
    parser.add_argument("--max-eval", type=int, default=600, help="Sample across the entire file (2400 for all standard rows)")
    parser.add_argument("--mc-runs", type=int, default=8, help="Poledna Monte Carlo ABM ceiling runs K (0 to skip)")
    parser.add_argument("--include-adversarial", action="store_true")
    parser.add_argument("--out-json", default="results/eval_v51_report.json")
    args = parser.parse_args()

    train_examples = load_jsonl_examples(Path(args.train_file))
    eval_examples = load_jsonl_examples(Path(args.eval_file), max_rows=args.max_eval)
    mc_preds_all: List[Dict[str, float]] = []
    if args.mc_runs > 0:
        print(f"[Poledna MC-{args.mc_runs}] Computing {args.mc_runs}-seed conditional ABM ceiling on held-out quarters...")
        mc_preds_all.extend(compute_heldout_mc_ceiling(eval_examples, mc_runs=args.mc_runs))

    if args.include_adversarial:
        adv, adv_mc = synthesize_adversarial_v51_examples(
            num_worlds=16, quarters_per_world=40, mc_runs=args.mc_runs
        )
        print(f"[Stress] Appended {len(adv):,} adversarial ZLB / 16% Volcker quarters.")
        eval_examples.extend(adv)
        if args.mc_runs > 0:
            mc_preds_all.extend(adv_mc)

    model_preds: Dict[str, Tuple[List[Dict[str, float] | None], List[bool] | None, bool]] = {}
    if args.mc_runs > 0:
        if len(mc_preds_all) != len(eval_examples):
            raise ValueError("Expected one Monte Carlo prediction per evaluation example")
        model_preds[f"0. Poledna MC-{args.mc_runs} Ceiling"] = (mc_preds_all, None, False)

    model_preds["1. Persistence (Δ=0)"] = (predict_persistence(eval_examples), None, False)

    ridge = MultiTargetRidgeForecaster()
    ridge.fit(train_examples)
    model_preds["2. Ridge Regression (L2)"] = (ridge.predict_all(eval_examples), None, False)

    bvar = MinnesotaBVARForecaster()
    bvar.fit(train_examples)
    model_preds["3. Minnesota BVAR(4)"] = (bvar.predict_all(eval_examples), None, False)

    dollar_ridge = DollarPriceRidge(ridge, train_examples)
    model_preds["2b. Ridge ($ prices)"] = (dollar_ridge.predict_all(eval_examples), None, False)

    if args.backend != "baselines_only":
        base_texts, grpo_texts = run_24b_batched_inference(
            args.base_model, args.grpo_lora, eval_examples, backend=args.backend
        )
        base_parsed = [extract_pred_json(t) for t in base_texts]
        model_preds["4. Base Magistral-24B"] = ([p for p, _ in base_parsed], [c for _, c in base_parsed], True)
        if grpo_texts:
            grpo_parsed = [extract_pred_json(t) for t in grpo_texts]
            model_preds["5. GRPO Magistral-24B"] = ([p for p, _ in grpo_parsed], [c for _, c in grpo_parsed], True)

    normal_idx = [i for i, e in enumerate(eval_examples) if not e.is_shock]
    shock_idx = [i for i, e in enumerate(eval_examples) if e.is_shock]

    def _subset(indices: List[int]) -> Dict[str, Dict[str, Any]]:
        sub_ex = [eval_examples[i] for i in indices]
        return {
            name: score_predictions(
                sub_ex,
                [preds[i] for i in indices],
                [cots[i] for i in indices] if cots is not None else None,
                is_llm=is_llm,
            )
            for name, (preds, cots, is_llm) in model_preds.items()
        }

    report = {
        "all_quarters": _subset(list(range(len(eval_examples)))),
        "normal_quarters": _subset(normal_idx),
        "extreme_shock_quarters": _subset(shock_idx),
    }

    print_leaderboard("ALL HELD-OUT QUARTERS", report["all_quarters"])
    print_leaderboard("NORMAL QUARTERS", report["normal_quarters"])
    print_leaderboard("EXTREME ZLB / 16% VOLCKER / BASEL-CRUNCH SHOCK QUARTERS", report["extreme_shock_quarters"])

    out_path = Path(args.out_json)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"\nSaved full JSON benchmark report to {out_path}")


if __name__ == "__main__":
    main()
