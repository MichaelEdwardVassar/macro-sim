"""
run_structural_realism_s1.py
Experiment 8 — 18-World 100-Year (400-Quarter) First-Principles Structural Realism (Stage 1) Decomposition Study.

Design (6 Cells x 3 Matched Seeds [101, 202, 303] = 18 Century Worlds = 7,200 quarters):
  Common policy baseline across all 18 worlds:
    monetary_regime="ngdp_level", monetary_target_pct=4.0, top_tax_pct=35.0,
    tax_progressivity=1.0, reserve_req_pct=10.0, gov_spend_mult=1.00,
    market_clearing_treasury=True, coupled_spending=True (spending_coupling=1.0),
    fed_backstop=False, pay_ior=False, sterilize_ior=False,
    enable_vice_markets=True, vice_legal=False, staple_pantry_mult=2.0,
    food_price_extrapolation=False, init_fed_pct=4.5, nat_seed = 90000 + world_seed,
    horizon = 400 quarters (100 years).

  6 Causal Decomposition Cells:
    1. S0_legacy          : All 4 OFF (exact v5.7 / c076d80 baseline!)
    2. S1_rd_only         : Non-Rival R&D only (`rd_divide_by_capital=False`)
    3. S2_bea_only        : Empirical U.S. BEA Depreciation only (`use_bea_depreciation=True`)
    4. S3_futures_only    : Agricultural Grain Futures only (`enable_grain_futures=True`)
    5. S4_ma_auction_only : Going-Concern M&A + Multi-Buyer Auction only (`enable_going_concern_ma=True`)
    6. S5_all4_combined   : ALL 4 ON (New v5.8 Structural Realism Default!)

Outputs full structured JSON (with 100-year annual mean & per-seed trajectories,
Y10/Y25/Y50/Y75/Y100 checkpoints, and paired t-tests df=2 vs S0_legacy)
-> results/structural_realism_s1.json.

Usage:
  .venv/bin/python run_structural_realism_s1.py --workers 12 --out-json results/structural_realism_s1.json
"""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
import json
import math
import os
from pathlib import Path
import statistics
import time
from typing import Any, Dict, List, Tuple

from explorer_v53 import compute_gini, compute_period_life_expectancy_yrs
from run_ior_rrr_experiment import paired_ttest
from run_policy_grid import InstrumentedPolicyEconomyV53, _is_bad_float


MATCHED_SEEDS: List[int] = [101, 202, 303]
INIT_FED_RATE_PCT: float = 4.5
HORIZON_YEARS: int = 100
HORIZON_QUARTERS: int = HORIZON_YEARS * 4
CHECKPOINT_QUARTERS: List[int] = [40, 100, 200, 300, 400]

CELLS_SPEC: List[Dict[str, Any]] = [
    {
        "cell_id": "S0_legacy",
        "short_label": "Legacy (v5.7)",
        "label": "S0 — Legacy Baseline (v5.7 / All 4 OFF)",
        "color": "#94a3b8",
        "rd_divide_by_capital": True,
        "use_bea_depreciation": False,
        "enable_grain_futures": False,
        "enable_going_concern_ma": False,
    },
    {
        "cell_id": "S1_rd_only",
        "short_label": "+ Non-Rival R&D",
        "label": "S1 — Non-Rival R&D Only (Stop Dividing by Capital)",
        "color": "#38bdf8",
        "rd_divide_by_capital": False,
        "use_bea_depreciation": False,
        "enable_grain_futures": False,
        "enable_going_concern_ma": False,
    },
    {
        "cell_id": "S2_bea_only",
        "short_label": "+ BEA Depr",
        "label": "S2 — Empirical U.S. BEA Depreciation Only",
        "color": "#a78bfa",
        "rd_divide_by_capital": True,
        "use_bea_depreciation": True,
        "enable_grain_futures": False,
        "enable_going_concern_ma": False,
    },
    {
        "cell_id": "S3_futures_only",
        "short_label": "+ Grain Futures",
        "label": "S3 — Agricultural Grain Futures Market Only",
        "color": "#fbbf24",
        "rd_divide_by_capital": True,
        "use_bea_depreciation": False,
        "enable_grain_futures": True,
        "enable_going_concern_ma": False,
    },
    {
        "cell_id": "S4_ma_auction_only",
        "short_label": "+ M&A & Auction",
        "label": "S4 — Going-Concern M&A + Multi-Buyer Liquidation Only",
        "color": "#f472b6",
        "rd_divide_by_capital": True,
        "use_bea_depreciation": False,
        "enable_grain_futures": False,
        "enable_going_concern_ma": True,
    },
    {
        "cell_id": "S5_all4_combined",
        "short_label": "All 4 (v5.8 Default)",
        "label": "S5 — All 4 Combined (v5.8 Realism Default)",
        "color": "#34d399",
        "rd_divide_by_capital": False,
        "use_bea_depreciation": True,
        "enable_grain_futures": True,
        "enable_going_concern_ma": True,
    },
]

METRIC_KEYS: List[str] = [
    # Multi-Numeraire Real Prosperity
    "cpi_real_gdp_per_adult_end",
    "cpi_real_gdp_per_adult_avg",
    "real_output_per_adult_end",
    "real_output_per_adult_avg",
    "real_gdp_essentials_pa_end",
    "real_gdp_essentials_pa_avg",
    "gdp_in_staple_food_pa_end",
    "gdp_in_staple_food_pa_avg",
    "gdp_in_homes_pa_end",
    "gdp_in_homes_pa_avg",
    # Innovation & Productivity
    "mean_tfp_end",
    "med_frontier_tfp_end",
    "farm_frontier_tfp_end",
    # Longevity, Demographics & Food Stability
    "le_end_yrs",
    "le_median_yrs",
    "le_max_yrs",
    "souls_start",
    "souls_end",
    "souls_max",
    "adults_end",
    "pop_growth_pct",
    "births_total",
    "deaths_total",
    "famine_quarters",
    "food_price_yoy_std_pct",
    # Stage 1 Mechanism Telemetry (Futures, M&A, Liquidation)
    "futures_contracts_total",
    "futures_vol_total",
    "futures_adv_total_k",
    "going_concern_firm_acqs_total",
    "going_concern_indiv_acqs_total",
    "going_concern_acqs_total",
    "multi_buyer_liq_buyers_total",
    "salvage_recovery_avg_pct",
    "firm_liquidations_total",
    "active_firms_end",
    # Banking, Housing, Macro & Inequality
    "bank_failures_total",
    "wealth_gini_end",
    "top1_wealth_share_end_pct",
    "homeownership_end_pct",
    "unemp_rate_avg_pct",
    "corp_bond_yield_avg_pct",
    "pub_debt_gdp_end_pct",
    "cpi_inflation_cagr_pct",
    "ngdp_cagr_pct",
    "policy_rate_avg_pct",
    # Integrity
    "total_tx",
    "max_sfc_drift_cents",
    "nan_inf_count",
    "zombie_bank_qtrs",
    "ghost_zombie_qtrs",
]

STAT_METRICS: List[str] = [
    "cpi_real_gdp_per_adult_end",
    "real_output_per_adult_end",
    "real_gdp_essentials_pa_end",
    "gdp_in_staple_food_pa_end",
    "gdp_in_homes_pa_end",
    "mean_tfp_end",
    "med_frontier_tfp_end",
    "farm_frontier_tfp_end",
    "le_end_yrs",
    "le_median_yrs",
    "souls_end",
    "famine_quarters",
    "food_price_yoy_std_pct",
    "bank_failures_total",
    "going_concern_acqs_total",
    "going_concern_firm_acqs_total",
    "going_concern_indiv_acqs_total",
    "futures_vol_total",
    "salvage_recovery_avg_pct",
    "wealth_gini_end",
    "homeownership_end_pct",
    "cpi_inflation_cagr_pct",
    "ngdp_cagr_pct",
]

ANNUAL_TRAJ_FIELDS: List[str] = [
    "cpi_real_gdp_pa",
    "real_out_pa",
    "real_gdp_essentials_pa",
    "gdp_in_staple_food_pa",
    "gdp_in_homes_pa",
    "mean_tfp",
    "med_tfp",
    "farm_tfp",
    "le_yrs",
    "souls",
    "famine_cum",
    "staple_food_price_usd",
    "futures_vol_yr",
    "gc_acqs_cum",
    "bank_failures_cum",
    "wealth_gini",
    "homeownership_pct",
    "active_firms",
    "unemp_pct",
]

CHECKPOINT_FIELDS: List[str] = [
    "cpi_real_gdp_pa",
    "real_out_pa",
    "real_gdp_essentials_pa",
    "gdp_in_staple_food_pa",
    "gdp_in_homes_pa",
    "mean_tfp",
    "med_tfp",
    "farm_tfp",
    "le_yrs",
    "souls",
    "famine_cum",
    "gc_acqs_cum",
    "bank_failures_cum",
    "wealth_gini",
]


def _safe_float(x: float, cap: float = 1e15) -> float:
    if math.isnan(x):
        return 0.0
    if math.isinf(x):
        return cap if x > 0 else -cap
    return max(-cap, min(cap, x))


def _compute_wealth_stats(sim: InstrumentedPolicyEconomyV53, alive_list: List[Any]) -> Tuple[float, float]:
    if not alive_list:
        return 0.0, 0.0
    net_worths_usd = sorted(
        (
            sim.ledger.get(c.hid, "deposit")
            + sim.ledger.get(c.hid, "tbills")
            + sim.ledger.get(c.hid, "corp_bonds")
            + sim.ledger.get(c.hid, "loan_liab")
            + sim.ledger.get(c.hid, "mortgage_liab")
            + int((c.housing_stock + sum(c.extra_whole_homes) + c.rental_housing_stock) * sim.house_price_cents)
            + int(c.land_parcels * sim.land_price_cents)
        )
        / 100.0
        for c in alive_list
    )
    pos_nw = [max(0.0, w) for w in net_worths_usd]
    tot_pos_nw = sum(pos_nw)
    n_top1 = max(1, int(math.ceil(0.01 * len(pos_nw))))
    top1_share = (100.0 * sum(pos_nw[-n_top1:]) / max(1.0, tot_pos_nw)) if pos_nw else 0.0
    gini_val = compute_gini(net_worths_usd)
    return gini_val, top1_share


def run_s1_world(spec: Dict[str, Any]) -> Dict[str, Any]:
    cell_id = str(spec["cell_id"])
    rd_divide_by_capital = bool(spec["rd_divide_by_capital"])
    use_bea_depreciation = bool(spec["use_bea_depreciation"])
    enable_grain_futures = bool(spec["enable_grain_futures"])
    enable_going_concern_ma = bool(spec["enable_going_concern_ma"])
    world_seed = int(spec["world_seed"])
    nat_seed = int(spec.get("nat_seed", 90_000 + world_seed))
    quarters = int(spec.get("quarters", HORIZON_QUARTERS))

    t0 = time.perf_counter()
    try:
        sim = InstrumentedPolicyEconomyV53(
            world_seed=world_seed,
            nat_seed=nat_seed,
            init_reserve_req_pct=10.0,
            init_gov_spend_mult=1.00,
            market_clearing_treasury=True,
            coupled_spending=True,
            spending_coupling=1.0,
            fed_backstop=False,
            enable_vice_markets=True,
            vice_legal=False,
            pay_ior=False,
            monetary_regime="ngdp_level",
            monetary_target_pct=4.0,
            sterilize_ior=False,
            staple_pantry_mult=2.0,
            food_price_extrapolation=False,
            tax_progressivity=1.0,
            rd_divide_by_capital=rd_divide_by_capital,
            use_bea_depreciation=use_bea_depreciation,
            enable_grain_futures=enable_grain_futures,
            enable_going_concern_ma=enable_going_concern_ma,
        )
        sim.set_manual_policy(
            fed_rate_pct=INIT_FED_RATE_PCT,
            top_tax_pct=35.0,
            reserve_req_pct=10.0,
            gov_spend_mult=1.00,
            market_clearing_treasury=True,
            coupled_spending=True,
            spending_coupling=1.0,
            fed_backstop=False,
            enable_vice_markets=True,
            vice_legal=False,
            pay_ior=False,
            monetary_regime="ngdp_level",
            monetary_target_pct=4.0,
            sterilize_ior=False,
            staple_pantry_mult=2.0,
            food_price_extrapolation=False,
            tax_progressivity=1.0,
            rd_divide_by_capital=rd_divide_by_capital,
            use_bea_depreciation=use_bea_depreciation,
            enable_grain_futures=enable_grain_futures,
            enable_going_concern_ma=enable_going_concern_ma,
        )

        init_alive = [c for c in sim.citizens.values() if c.alive]
        known_alive_ids = {c.hid for c in init_alive}
        souls_start = len(init_alive) + sum(len(c.dependents_qtrs) for c in init_alive)
        souls_max = souls_start
        cpi_start = max(1e-6, float(sim.price_index))
        tail_start_q = max(1, quarters - 15)

        births_total = 0
        deaths_total = 0
        annual_le_samples: List[float] = []
        last_le_yr = 72.0
        last_gini_val, _ = _compute_wealth_stats(sim, init_alive)

        famine_quarters = 0
        futures_contracts_total = 0
        futures_vol_total = 0.0
        futures_adv_total_k = 0.0
        gc_firm_total = 0
        gc_indiv_total = 0
        mb_buyers_total = 0
        firm_liq_total = 0
        salvage_rec_samples: List[float] = []

        cpi_gdp_pa_q: List[float] = []
        real_out_pa_q: List[float] = []
        real_ess_pa_q: List[float] = []
        food_gdp_pa_q: List[float] = []
        homes_gdp_pa_q: List[float] = []
        staple_food_p_q: List[float] = []
        unemp_rate_q: List[float] = []
        corp_bond_yield_q: List[float] = []
        pol_rate_q: List[float] = []

        tail_cpi_gdp_pa: List[float] = []
        tail_real_out_pa: List[float] = []
        tail_real_ess_pa: List[float] = []
        tail_food_gdp_pa: List[float] = []
        tail_homes_gdp_pa: List[float] = []
        tail_pub_debt_gdp: List[float] = []
        tail_own: List[float] = []

        yr_buf: Dict[str, List[float]] = {
            "cpi_real_gdp_pa": [],
            "real_out_pa": [],
            "real_gdp_essentials_pa": [],
            "gdp_in_staple_food_pa": [],
            "gdp_in_homes_pa": [],
            "staple_food_price_usd": [],
            "homeownership_pct": [],
            "unemp_pct": [],
        }
        fut_vol_yr_acc = 0.0
        traj_annual: Dict[str, List[float]] = {k: [] for k in ANNUAL_TRAJ_FIELDS}
        checkpoints: Dict[str, Dict[str, float]] = {}

        ngdp_q4_k = 0.0
        max_sfc_drift_cents = 0
        nan_inf_count = 0
        zombie_bank_qtrs = 0
        ghost_zombie_qtrs = 0
        last_state: Dict[str, Any] = {}
        last_diag: Dict[str, Any] = {}

        for q in range(1, quarters + 1):
            state, diag = sim.step_town()
            last_state, last_diag = state, diag

            sim.validate_sfc()
            drift = abs(sum(sim.ledger.balances.values()))
            if drift > max_sfc_drift_cents:
                max_sfc_drift_cents = drift
            for v in state.values():
                if _is_bad_float(v):
                    nan_inf_count += 1
            for v in diag.values():
                if _is_bad_float(v):
                    nan_inf_count += 1
            if float(state["bank_car_pct"]) <= 0.01:
                zombie_bank_qtrs += 1
            if int(diag.get("ghost_zombies_active", 0)) > 0:
                ghost_zombie_qtrs += 1

            alive_c = [c for c in sim.citizens.values() if c.alive]
            cur_alive_ids = {c.hid for c in alive_c}
            deaths_total += len(known_alive_ids - cur_alive_ids)
            births_total += sum(1 for c in alive_c for ka in c.dependents_qtrs if ka == 0)
            known_alive_ids = cur_alive_ids

            n_adults = max(1, len(alive_c))
            n_kids = sum(len(c.dependents_qtrs) for c in alive_c)
            n_souls = len(alive_c) + n_kids
            if n_souls > souls_max:
                souls_max = n_souls

            ngdp_k_now = float(diag["ngdp_ann_k"])
            if q == 4:
                ngdp_q4_k = max(1e-6, ngdp_k_now)

            pol_rate_q.append(float(diag["policy_rate_pct"]))
            corp_bond_yield_q.append(float(diag["corp_bond_yield_pct"]))
            pub_gdp_now = float(diag["pub_debt_gdp_pct"])
            own_pct_now = float(diag["homeownership_pct"])

            cpi_gdp_pa = float(diag.get("cpi_real_gdp_per_adult_usd", 0.0))
            real_out_pa = (sim._q_real_out_base_cents / 100.0) / n_adults
            real_ess_pa = float(diag.get("real_gdp_essentials_pa", 0.0))
            food_gdp_pa = float(diag.get("gdp_in_staple_food_pa", 0.0))
            homes_gdp_pa = float(diag.get("gdp_in_homes_pa", 0.0))
            staple_fp_now = float(diag.get("staple_food_price_usd", 44.0))

            cpi_gdp_pa_q.append(cpi_gdp_pa)
            real_out_pa_q.append(real_out_pa)
            real_ess_pa_q.append(real_ess_pa)
            food_gdp_pa_q.append(food_gdp_pa)
            homes_gdp_pa_q.append(homes_gdp_pa)
            staple_food_p_q.append(staple_fp_now)

            working_age_c = [c for c in alive_c if not c.retired]
            labor_force = sum(
                1 for c in working_age_c
                if c.apprentice_in is None and (c.employed_at is not None or c.health >= 0.45)
            )
            u_rate = 100.0 * int(state["unemployed"]) / max(1, labor_force)
            unemp_rate_q.append(u_rate)

            mean_nutr = sum(c.nutrition for c in alive_c) / n_adults if alive_c else 0.0
            if mean_nutr < 0.85:
                famine_quarters += 1

            # Stage 1 mechanisms
            fc_q = int(diag.get("futures_contracts_cnt", 0))
            fv_q = float(diag.get("futures_deliv_u", 0.0))
            fa_q = float(diag.get("futures_adv_k", 0.0))
            futures_contracts_total += fc_q
            futures_vol_total += fv_q
            futures_adv_total_k += fa_q
            fut_vol_yr_acc += fv_q

            gc_firm_total += int(diag.get("going_concern_firm_acqs", 0))
            gc_indiv_total += int(diag.get("going_concern_indiv_acqs", 0))
            mb_buyers_total += int(diag.get("multi_buyer_liq_buyers", 0))
            firm_liq_total += int(diag.get("firm_liquidations", 0))
            salv_q = float(diag.get("salvage_recovery_pct", 0.0))
            if salv_q > 0.0:
                salvage_rec_samples.append(salv_q)

            med_tfp_now = float(state["med_frontier_tfp"])
            farm_tfp_now = round(1.0 + sim.intra_frontier["FOOD"] + sim.pub_cross_base["FOOD"], 4)
            mean_tfp_now = float(state["economy_mean_tfp"])

            yr_buf["cpi_real_gdp_pa"].append(cpi_gdp_pa)
            yr_buf["real_out_pa"].append(real_out_pa)
            yr_buf["real_gdp_essentials_pa"].append(real_ess_pa)
            yr_buf["gdp_in_staple_food_pa"].append(food_gdp_pa)
            yr_buf["gdp_in_homes_pa"].append(homes_gdp_pa)
            yr_buf["staple_food_price_usd"].append(staple_fp_now)
            yr_buf["homeownership_pct"].append(own_pct_now)
            yr_buf["unemp_pct"].append(u_rate)

            if q % 4 == 0:
                if alive_c:
                    le_yr = compute_period_life_expectancy_yrs(
                        alive_c,
                        med_frontier_tfp=med_tfp_now,
                        med_coverage=float(getattr(sim, "last_med_coverage", 1.0)),
                    )
                else:
                    le_yr = 18.0
                annual_le_samples.append(le_yr)
                last_le_yr = le_yr
                last_gini_val, _ = _compute_wealth_stats(sim, alive_c)
                gc_cum_now = gc_firm_total + gc_indiv_total

                traj_annual["cpi_real_gdp_pa"].append(round(statistics.mean(yr_buf["cpi_real_gdp_pa"]), 2))
                traj_annual["real_out_pa"].append(round(statistics.mean(yr_buf["real_out_pa"]), 2))
                traj_annual["real_gdp_essentials_pa"].append(round(statistics.mean(yr_buf["real_gdp_essentials_pa"]), 2))
                traj_annual["gdp_in_staple_food_pa"].append(round(statistics.mean(yr_buf["gdp_in_staple_food_pa"]), 2))
                traj_annual["gdp_in_homes_pa"].append(round(statistics.mean(yr_buf["gdp_in_homes_pa"]), 4))
                traj_annual["mean_tfp"].append(round(mean_tfp_now, 4))
                traj_annual["med_tfp"].append(round(med_tfp_now, 4))
                traj_annual["farm_tfp"].append(round(farm_tfp_now, 4))
                traj_annual["le_yrs"].append(round(last_le_yr, 2))
                traj_annual["souls"].append(int(n_souls))
                traj_annual["famine_cum"].append(int(famine_quarters))
                traj_annual["staple_food_price_usd"].append(round(statistics.mean(yr_buf["staple_food_price_usd"]), 2))
                traj_annual["futures_vol_yr"].append(round(fut_vol_yr_acc, 1))
                traj_annual["gc_acqs_cum"].append(int(gc_cum_now))
                traj_annual["bank_failures_cum"].append(int(diag["bank_failures_cum"]))
                traj_annual["wealth_gini"].append(round(last_gini_val, 4))
                traj_annual["homeownership_pct"].append(round(statistics.mean(yr_buf["homeownership_pct"]), 2))
                traj_annual["active_firms"].append(int(diag.get("active_firms", len(sim.firms))))
                traj_annual["unemp_pct"].append(round(statistics.mean(yr_buf["unemp_pct"]), 2))

                if q in CHECKPOINT_QUARTERS:
                    yr_key = f"Y{q // 4}"
                    checkpoints[yr_key] = {
                        "quarter": q,
                        "cpi_real_gdp_pa": traj_annual["cpi_real_gdp_pa"][-1],
                        "real_out_pa": traj_annual["real_out_pa"][-1],
                        "real_gdp_essentials_pa": traj_annual["real_gdp_essentials_pa"][-1],
                        "gdp_in_staple_food_pa": traj_annual["gdp_in_staple_food_pa"][-1],
                        "gdp_in_homes_pa": traj_annual["gdp_in_homes_pa"][-1],
                        "mean_tfp": traj_annual["mean_tfp"][-1],
                        "med_tfp": traj_annual["med_tfp"][-1],
                        "farm_tfp": traj_annual["farm_tfp"][-1],
                        "le_yrs": traj_annual["le_yrs"][-1],
                        "souls": traj_annual["souls"][-1],
                        "famine_cum": int(famine_quarters),
                        "gc_acqs_cum": int(gc_cum_now),
                        "bank_failures_cum": int(diag["bank_failures_cum"]),
                        "wealth_gini": traj_annual["wealth_gini"][-1],
                    }

                for bk in yr_buf:
                    yr_buf[bk].clear()
                fut_vol_yr_acc = 0.0

            if q >= tail_start_q:
                tail_cpi_gdp_pa.append(cpi_gdp_pa)
                tail_real_out_pa.append(real_out_pa)
                tail_real_ess_pa.append(real_ess_pa)
                tail_food_gdp_pa.append(food_gdp_pa)
                tail_homes_gdp_pa.append(homes_gdp_pa)
                tail_pub_debt_gdp.append(pub_gdp_now)
                tail_own.append(own_pct_now)

        # Compute YoY food-price volatility (4-quarter log-growth std dev in %)
        food_yoy_pcts: List[float] = []
        for idx_f in range(4, len(staple_food_p_q)):
            p_prev = max(1e-6, staple_food_p_q[idx_f - 4])
            p_cur = max(1e-6, staple_food_p_q[idx_f])
            food_yoy_pcts.append(100.0 * (p_cur / p_prev - 1.0))
        food_yoy_std = statistics.stdev(food_yoy_pcts) if len(food_yoy_pcts) >= 2 else 0.0

        alive_end = [c for c in sim.citizens.values() if c.alive]
        adults_end = len(alive_end)
        souls_end = adults_end + sum(len(c.dependents_qtrs) for c in alive_end)
        pop_growth_pct = 100.0 * (souls_end - souls_start) / max(1, souls_start)
        cpi_end = max(1e-6, float(sim.price_index))
        yrs_total = quarters / 4.0
        yrs_from_q4 = max(0.25, (quarters - 4) / 4.0)

        cpi_cagr_pct = 100.0 * ((cpi_end / cpi_start) ** (1.0 / yrs_total) - 1.0)
        ngdp_end_k = max(1e-6, float(last_diag["ngdp_ann_k"]))
        ngdp_cagr_pct = (
            100.0 * ((ngdp_end_k / ngdp_q4_k) ** (1.0 / yrs_from_q4) - 1.0)
            if ngdp_q4_k > 0.0
            else 0.0
        )

        gini_end, top1_share = _compute_wealth_stats(sim, alive_end)
        farm_tfp_end = round(1.0 + sim.intra_frontier["FOOD"] + sim.pub_cross_base["FOOD"], 4)

        metrics: Dict[str, Any] = {
            "cell_id": cell_id,
            "rd_divide_by_capital": rd_divide_by_capital,
            "use_bea_depreciation": use_bea_depreciation,
            "enable_grain_futures": enable_grain_futures,
            "enable_going_concern_ma": enable_going_concern_ma,
            "world_seed": world_seed,
            "nat_seed": nat_seed,
            "quarters": quarters,
            "runtime_sec": round(time.perf_counter() - t0, 2),
            # Multi-Numeraire Prosperity
            "cpi_real_gdp_per_adult_end": round(statistics.mean(tail_cpi_gdp_pa), 2),
            "cpi_real_gdp_per_adult_avg": round(statistics.mean(cpi_gdp_pa_q), 2),
            "real_output_per_adult_end": round(statistics.mean(tail_real_out_pa), 2),
            "real_output_per_adult_avg": round(statistics.mean(real_out_pa_q), 2),
            "real_gdp_essentials_pa_end": round(statistics.mean(tail_real_ess_pa), 2),
            "real_gdp_essentials_pa_avg": round(statistics.mean(real_ess_pa_q), 2),
            "gdp_in_staple_food_pa_end": round(statistics.mean(tail_food_gdp_pa), 2),
            "gdp_in_staple_food_pa_avg": round(statistics.mean(food_gdp_pa_q), 2),
            "gdp_in_homes_pa_end": round(statistics.mean(tail_homes_gdp_pa), 4),
            "gdp_in_homes_pa_avg": round(statistics.mean(homes_gdp_pa_q), 4),
            # Innovation
            "mean_tfp_end": round(float(last_state["economy_mean_tfp"]), 4),
            "med_frontier_tfp_end": round(float(last_state["med_frontier_tfp"]), 4),
            "farm_frontier_tfp_end": farm_tfp_end,
            # Longevity & Food
            "le_end_yrs": round(statistics.mean(annual_le_samples[-4:]), 2) if annual_le_samples else 0.0,
            "le_median_yrs": round(statistics.median(annual_le_samples), 2) if annual_le_samples else 0.0,
            "le_max_yrs": round(max(annual_le_samples), 2) if annual_le_samples else 0.0,
            "souls_start": int(souls_start),
            "souls_end": int(souls_end),
            "souls_max": int(souls_max),
            "adults_end": int(adults_end),
            "pop_growth_pct": round(pop_growth_pct, 2),
            "births_total": int(births_total),
            "deaths_total": int(deaths_total),
            "famine_quarters": int(famine_quarters),
            "food_price_yoy_std_pct": round(_safe_float(food_yoy_std, cap=1e4), 2),
            # Stage 1 Mechanisms
            "futures_contracts_total": int(futures_contracts_total),
            "futures_vol_total": round(futures_vol_total, 1),
            "futures_adv_total_k": round(futures_adv_total_k, 1),
            "going_concern_firm_acqs_total": int(gc_firm_total),
            "going_concern_indiv_acqs_total": int(gc_indiv_total),
            "going_concern_acqs_total": int(gc_firm_total + gc_indiv_total),
            "multi_buyer_liq_buyers_total": int(mb_buyers_total),
            "salvage_recovery_avg_pct": round(statistics.mean(salvage_rec_samples), 1) if salvage_rec_samples else 0.0,
            "firm_liquidations_total": int(firm_liq_total),
            "active_firms_end": int(last_diag.get("active_firms", len(sim.firms))),
            # Banking, Housing & Macro
            "bank_failures_total": int(last_diag["bank_failures_cum"]),
            "wealth_gini_end": round(gini_end, 4),
            "top1_wealth_share_end_pct": round(top1_share, 2),
            "homeownership_end_pct": round(statistics.mean(tail_own), 2),
            "unemp_rate_avg_pct": round(statistics.mean(unemp_rate_q), 2),
            "corp_bond_yield_avg_pct": round(statistics.mean(corp_bond_yield_q), 2),
            "pub_debt_gdp_end_pct": round(_safe_float(statistics.mean(tail_pub_debt_gdp), cap=1e5), 2),
            "cpi_inflation_cagr_pct": round(_safe_float(cpi_cagr_pct, cap=1e4), 3),
            "ngdp_cagr_pct": round(_safe_float(ngdp_cagr_pct, cap=1e4), 3),
            "policy_rate_avg_pct": round(_safe_float(statistics.mean(pol_rate_q), cap=1e4), 2),
            # Integrity
            "total_tx": int(sim.ledger.tx_seq),
            "max_sfc_drift_cents": int(max_sfc_drift_cents),
            "nan_inf_count": int(nan_inf_count),
            "zombie_bank_qtrs": int(zombie_bank_qtrs),
            "ghost_zombie_qtrs": int(ghost_zombie_qtrs),
            "checkpoints": checkpoints,
            "crashed": False,
            "error": None,
        }
        for k, v in metrics.items():
            if k != "checkpoints" and _is_bad_float(v):
                metrics["nan_inf_count"] += 1

        return {"metrics": metrics, "traj_annual": traj_annual}
    except Exception as exc:
        return {
            "metrics": {
                "cell_id": cell_id,
                "rd_divide_by_capital": rd_divide_by_capital,
                "use_bea_depreciation": use_bea_depreciation,
                "enable_grain_futures": enable_grain_futures,
                "enable_going_concern_ma": enable_going_concern_ma,
                "world_seed": world_seed,
                "quarters": quarters,
                "runtime_sec": round(time.perf_counter() - t0, 2),
                "total_tx": 0,
                "max_sfc_drift_cents": -1,
                "nan_inf_count": 0,
                "zombie_bank_qtrs": 0,
                "ghost_zombie_qtrs": 0,
                "checkpoints": {},
                "crashed": True,
                "error": repr(exc),
            },
            "traj_annual": {k: [] for k in ANNUAL_TRAJ_FIELDS},
        }


def _aggregate_cell(
    cell_spec: Dict[str, Any],
    items: List[Dict[str, Any]],
) -> Dict[str, Any]:
    rows = [it["metrics"] for it in items]
    ok_rows = [r for r in rows if not r.get("crashed", False)]
    means: Dict[str, float] = {}
    medians: Dict[str, float] = {}
    stds: Dict[str, float] = {}
    for mk in METRIC_KEYS:
        vals = [float(r[mk]) for r in ok_rows if mk in r]
        if vals:
            means[mk] = round(statistics.mean(vals), 4)
            medians[mk] = round(statistics.median(vals), 4)
            stds[mk] = round(statistics.stdev(vals), 4) if len(vals) >= 2 else 0.0
        else:
            means[mk] = 0.0
            medians[mk] = 0.0
            stds[mk] = 0.0

    # Aggregate annual trajectories
    traj_seeds: Dict[str, Dict[str, List[float]]] = {}
    for it in items:
        s_key = str(it["metrics"]["world_seed"])
        if not it["metrics"].get("crashed", False):
            traj_seeds[s_key] = it["traj_annual"]

    traj_mean: Dict[str, List[float]] = {}
    for fk in ANNUAL_TRAJ_FIELDS:
        series_list = [t[fk] for t in traj_seeds.values() if fk in t and t[fk]]
        if not series_list:
            traj_mean[fk] = []
            continue
        n_len = min(len(s) for s in series_list)
        prec = 4 if fk in ("mean_tfp", "med_tfp", "farm_tfp", "gdp_in_homes_pa", "wealth_gini") else 2
        traj_mean[fk] = [
            round(statistics.mean(s[i] for s in series_list), prec)
            for i in range(n_len)
        ]

    # Aggregate checkpoints
    cp_mean: Dict[str, Dict[str, float]] = {}
    for q_cp in CHECKPOINT_QUARTERS:
        yk = f"Y{q_cp // 4}"
        cp_rows = [r["checkpoints"][yk] for r in ok_rows if yk in r.get("checkpoints", {})]
        if cp_rows:
            cp_mean[yk] = {
                cf: round(statistics.mean(float(cr[cf]) for cr in cp_rows), 4)
                for cf in CHECKPOINT_FIELDS
                if cf in cp_rows[0]
            }

    return {
        **cell_spec,
        "n_worlds": len(rows),
        "n_ok": len(ok_rows),
        "mean": means,
        "median": medians,
        "std": stds,
        "checkpoints_mean": cp_mean,
        "traj_annual_mean": traj_mean,
        "traj_annual_seeds": traj_seeds,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Experiment 8: Stage 1 First-Principles Structural Realism 18-World Century Study")
    parser.add_argument("--workers", type=int, default=min(12, os.cpu_count() or 4))
    parser.add_argument("--quarters", type=int, default=HORIZON_QUARTERS)
    parser.add_argument("--out-json", type=str, default="results/structural_realism_s1.json")
    args = parser.parse_args()

    t_all = time.perf_counter()
    jobs: List[Dict[str, Any]] = []
    for cs in CELLS_SPEC:
        for seed in MATCHED_SEEDS:
            jobs.append({
                **cs,
                "world_seed": seed,
                "nat_seed": 90_000 + seed,
                "quarters": int(args.quarters),
            })

    print(
        f"Running Experiment 8 (Stage 1 Structural Realism): {len(CELLS_SPEC)} cells x {len(MATCHED_SEEDS)} paired seeds = "
        f"{len(jobs)} worlds x {args.quarters}q ({len(jobs) * args.quarters:,} quarters) on {args.workers} workers...",
        flush=True,
    )

    results_raw: List[Dict[str, Any]] = []
    with ProcessPoolExecutor(max_workers=max(1, args.workers)) as ex:
        for idx, res in enumerate(ex.map(run_s1_world, jobs), 1):
            m = res["metrics"]
            results_raw.append(res)
            print(
                f"  [{idx:02d}/{len(jobs)}] {m['cell_id']:<18} seed={m['world_seed']} "
                f"({m['runtime_sec']:5.1f}s) | CPI_Y=${m.get('cpi_real_gdp_per_adult_end', 0):7.0f} "
                f"Ess_Y=${m.get('real_gdp_essentials_pa_end', 0):7.0f} "
                f"TFP={m.get('mean_tfp_end', 0):.2f}x Med={m.get('med_frontier_tfp_end', 0):.2f}x "
                f"Farm={m.get('farm_frontier_tfp_end', 0):.2f}x | LE={m.get('le_end_yrs', 0):.1f}y "
                f"Souls={m.get('souls_end', 0)} Fam={m.get('famine_quarters', 0)} "
                f"BFail={m.get('bank_failures_total', 0)} GC={m.get('going_concern_acqs_total', 0)} "
                f"Fut={m.get('futures_vol_total', 0):.0f}u Drift=${m.get('max_sfc_drift_cents', -1)/100:.2f}",
                flush=True,
            )

    by_cell: Dict[str, List[Dict[str, Any]]] = {c["cell_id"]: [] for c in CELLS_SPEC}
    for it in results_raw:
        by_cell[it["metrics"]["cell_id"]].append(it)

    cells_agg: Dict[str, Any] = {}
    for cs in CELLS_SPEC:
        cid = cs["cell_id"]
        cells_agg[cid] = _aggregate_cell(cs, by_cell[cid])

    # Paired t-tests (every treatment cell vs S0_legacy across matched seeds 101, 202, 303)
    stats_out: Dict[str, Dict[str, Any]] = {}
    base_by_seed = {it["metrics"]["world_seed"]: it["metrics"] for it in by_cell["S0_legacy"]}
    for cs in CELLS_SPEC[1:]:
        cid = cs["cell_id"]
        treat_by_seed = {it["metrics"]["world_seed"]: it["metrics"] for it in by_cell[cid]}
        comp_key = f"{cid}_vs_S0_legacy"
        stats_out[comp_key] = {}
        for mk in STAT_METRICS:
            a_vals: List[float] = []
            b_vals: List[float] = []
            for s in MATCHED_SEEDS:
                if s in treat_by_seed and s in base_by_seed:
                    if not treat_by_seed[s].get("crashed") and not base_by_seed[s].get("crashed"):
                        a_vals.append(float(treat_by_seed[s][mk]))
                        b_vals.append(float(base_by_seed[s][mk]))
            if len(a_vals) >= 2:
                stats_out[comp_key][mk] = paired_ttest([a - b for a, b in zip(a_vals, b_vals)])
            else:
                stats_out[comp_key][mk] = {"mean_diff": 0.0, "t_stat": 0.0, "p_value": 1.0, "n": len(a_vals)}

    all_metrics = [it["metrics"] for it in results_raw]
    integrity = {
        "total_worlds": len(all_metrics),
        "crashed_worlds": sum(1 for m in all_metrics if m.get("crashed")),
        "max_sfc_drift_cents": max((int(m.get("max_sfc_drift_cents", 0)) for m in all_metrics), default=0),
        "total_nan_inf": sum(int(m.get("nan_inf_count", 0)) for m in all_metrics),
        "total_zombie_bank_qtrs": sum(int(m.get("zombie_bank_qtrs", 0)) for m in all_metrics),
        "total_ghost_zombie_qtrs": sum(int(m.get("ghost_zombie_qtrs", 0)) for m in all_metrics),
        "total_transactions": sum(int(m.get("total_tx", 0)) for m in all_metrics),
        "wall_time_sec": round(time.perf_counter() - t_all, 1),
    }

    out_doc = {
        "meta": {
            "experiment": "Experiment 8 — First-Principles Structural Realism (Stage 1)",
            "version": "v5.8",
            "policy_baseline": "NGDP Level 4.0%, Tax 35% (Standard p=1.0), RRR 10%, Market-Clearing Treasury, Coupling 1.0x, No Fed Backstop, IOR Off, 2x Staple Pantry",
            "horizon_years": int(args.quarters // 4),
            "horizon_quarters": int(args.quarters),
            "matched_seeds": MATCHED_SEEDS,
            "n_cells": len(CELLS_SPEC),
            "n_worlds": len(jobs),
            "integrity": integrity,
        },
        "cell_order": [c["cell_id"] for c in CELLS_SPEC],
        "cells": cells_agg,
        "stats": stats_out,
        "worlds": all_metrics,
    }

    out_p = Path(args.out_json)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(json.dumps(out_doc, indent=2), encoding="utf-8")
    print(f"\nSaved Experiment 8 results -> {out_p} ({out_p.stat().st_size:,} bytes)")
    print(f"Integrity: {integrity}", flush=True)

    print("\n=== 6-CELL CENTURY SUMMARY (Mean across matched seeds 101, 202, 303 @ Y100) ===")
    hdr = (
        f"{'Cell':<18} | {'CPI Y/Ad':>8} | {'Ess Y/Ad':>8} | {'Food/Ad':>7} | {'Homes/Ad':>8} | "
        f"{'TFP':>5} | {'Med':>5} | {'Farm':>5} | {'LE':>5} | {'Souls':>5} | {'Fam':>4} | "
        f"{'Foodσ':>5} | {'GC_MA':>5} | {'FutVol':>7} | {'BFail':>5} | {'Gini':>5}"
    )
    print(hdr)
    print("-" * len(hdr))
    for cs in CELLS_SPEC:
        cid = cs["cell_id"]
        m = cells_agg[cid]["mean"]
        print(
            f"{cid:<18} | ${m['cpi_real_gdp_per_adult_end']:7.0f} | ${m['real_gdp_essentials_pa_end']:7.0f} | "
            f"{m['gdp_in_staple_food_pa_end']:7.1f} | {m['gdp_in_homes_pa_end']:8.3f} | "
            f"{m['mean_tfp_end']:5.2f} | {m['med_frontier_tfp_end']:5.2f} | {m['farm_frontier_tfp_end']:5.2f} | "
            f"{m['le_end_yrs']:5.1f} | {m['souls_end']:5.0f} | {m['famine_quarters']:4.1f} | "
            f"{m['food_price_yoy_std_pct']:5.1f} | {m['going_concern_acqs_total']:5.0f} | "
            f"{m['futures_vol_total']:7.0f} | {m['bank_failures_total']:5.1f} | {m['wealth_gini_end']:5.3f}"
        )


if __name__ == "__main__":
    main()
