"""
run_rd_futures_experiment.py
Experiment 10 — 30-World 100-Year (400-Quarter) Non-Rival R&D Power Calibration
& "Joseph-in-Egypt" Deep Uncapped Multi-Quarter Grain Futures Study.

Design (10 Cells x 3 Matched Seeds {101, 202, 303} = 30 Paired Century Worlds = 12,000 quarters):
  Common v5.9 policy baseline across all 30 worlds:
    monetary_regime="ngdp_level", monetary_target_pct=4.0, top_tax_pct=35.0,
    tax_progressivity=1.0, reserve_req_pct=10.0, gov_spend_mult=1.00,
    market_clearing_treasury=True, coupled_spending=True (spending_coupling=1.0),
    fed_backstop=False, pay_ior=False, sterilize_ior=False,
    enable_vice_markets=True, vice_legal=False, staple_pantry_mult=2.0,
    food_price_extrapolation=False, init_fed_pct=4.5, nat_seed = 90000 + world_seed,
    ALL v5.8 Stage 1 + v5.9 Stage 2 defaults ON (rd_divide_by_capital=False,
    use_bea_depreciation=True, enable_going_concern_ma=True,
    enable_dynamic_banking=True, init_banks=4, enable_smooth_fiscal_school=True,
    enable_gig_clearing=True, enable_organic_dynamics=True, init_adults=1000).

  Block A (12 worlds) — R&D Power Sweep with Stage-1 Futures (enable_grain_futures=True, enable_deep_futures=False):
    1. A_rd25_fut1   (rd_power_mult=0.25)
    2. A_rd50_fut1   (rd_power_mult=0.50)
    3. A_rd75_fut1   (rd_power_mult=0.75)
    4. A_rd100_fut1  (rd_power_mult=1.00 — exact v5.9 benchmark!)

  Block B (12 worlds) — R&D Power Sweep with Deep Uncapped Joseph-in-Egypt Futures (enable_grain_futures=True, enable_deep_futures=True):
    5. B_rd25_deep   (rd_power_mult=0.25)
    6. B_rd50_deep   (rd_power_mult=0.50)
    7. B_rd75_deep   (rd_power_mult=0.75)
    8. B_rd100_deep  (rd_power_mult=1.00)

  Block C (6 worlds) — Pure No-Futures Counterfactual (enable_grain_futures=False, enable_deep_futures=False):
    9. C_rd25_nofut  (rd_power_mult=0.25)
   10. C_rd50_nofut  (rd_power_mult=0.50)

Outputs full structured JSON (with 100-year annual mean & per-seed trajectories,
Y10/Y25/Y50/Y75/Y100 checkpoints, paired t-tests, and Joseph-in-Egypt
averted-famine vs. wealth-concentration correlation/OLS regressions)
-> results/exp10_rd_futures_century.json.

Usage:
  .venv/bin/python run_rd_futures_experiment.py --workers 12 --out-json results/exp10_rd_futures_century.json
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
from run_ior_rrr_experiment import _student_t_two_sided_p, paired_ttest
from run_policy_grid import InstrumentedPolicyEconomyV53, _is_bad_float


MATCHED_SEEDS: List[int] = [101, 202, 303]
INIT_FED_RATE_PCT: float = 4.5
HORIZON_YEARS: int = 100
HORIZON_QUARTERS: int = HORIZON_YEARS * 4
CHECKPOINT_QUARTERS: List[int] = [40, 100, 200, 300, 400]

CELLS_SPEC: List[Dict[str, Any]] = [
    # Block A — Stage 1 Futures (enable_grain_futures=True, enable_deep_futures=False)
    {
        "cell_id": "A_rd25_fut1",
        "block": "A_stage1",
        "short_label": "R&D 25% · Stage-1 Fut",
        "label": "A1 — R&D Power 25% + Stage-1 Grain Futures (1q, Capped 1.04x)",
        "color": "#94a3b8",
        "seeds": MATCHED_SEEDS,
        "rd_power_mult": 0.25,
        "enable_grain_futures": True,
        "enable_deep_futures": False,
    },
    {
        "cell_id": "A_rd50_fut1",
        "block": "A_stage1",
        "short_label": "R&D 50% · Stage-1 Fut",
        "label": "A2 — R&D Power 50% + Stage-1 Grain Futures (1q, Capped 1.04x)",
        "color": "#60a5fa",
        "seeds": MATCHED_SEEDS,
        "rd_power_mult": 0.50,
        "enable_grain_futures": True,
        "enable_deep_futures": False,
    },
    {
        "cell_id": "A_rd75_fut1",
        "block": "A_stage1",
        "short_label": "R&D 75% · Stage-1 Fut",
        "label": "A3 — R&D Power 75% + Stage-1 Grain Futures (1q, Capped 1.04x)",
        "color": "#a78bfa",
        "seeds": MATCHED_SEEDS,
        "rd_power_mult": 0.75,
        "enable_grain_futures": True,
        "enable_deep_futures": False,
    },
    {
        "cell_id": "A_rd100_fut1",
        "block": "A_stage1",
        "short_label": "R&D 100% · v5.9 Base",
        "label": "A4 — R&D Power 100% + Stage-1 Grain Futures (Exact v5.9 Benchmark)",
        "color": "#c084fc",
        "seeds": MATCHED_SEEDS,
        "rd_power_mult": 1.00,
        "enable_grain_futures": True,
        "enable_deep_futures": False,
    },
    # Block B — Deep Uncapped Joseph-in-Egypt Futures (enable_grain_futures=True, enable_deep_futures=True)
    {
        "cell_id": "B_rd25_deep",
        "block": "B_deep",
        "short_label": "R&D 25% · Deep Fut",
        "label": "B1 — R&D Power 25% + Deep Uncapped Multi-Qtr Futures (Joseph-in-Egypt)",
        "color": "#fbbf24",
        "seeds": MATCHED_SEEDS,
        "rd_power_mult": 0.25,
        "enable_grain_futures": True,
        "enable_deep_futures": True,
    },
    {
        "cell_id": "B_rd50_deep",
        "block": "B_deep",
        "short_label": "R&D 50% · Deep Fut",
        "label": "B2 — R&D Power 50% + Deep Uncapped Multi-Qtr Futures (Joseph-in-Egypt)",
        "color": "#34d399",
        "seeds": MATCHED_SEEDS,
        "rd_power_mult": 0.50,
        "enable_grain_futures": True,
        "enable_deep_futures": True,
    },
    {
        "cell_id": "B_rd75_deep",
        "block": "B_deep",
        "short_label": "R&D 75% · Deep Fut",
        "label": "B3 — R&D Power 75% + Deep Uncapped Multi-Qtr Futures (Joseph-in-Egypt)",
        "color": "#2dd4bf",
        "seeds": MATCHED_SEEDS,
        "rd_power_mult": 0.75,
        "enable_grain_futures": True,
        "enable_deep_futures": True,
    },
    {
        "cell_id": "B_rd100_deep",
        "block": "B_deep",
        "short_label": "R&D 100% · Deep Fut",
        "label": "B4 — R&D Power 100% + Deep Uncapped Multi-Qtr Futures (Joseph-in-Egypt)",
        "color": "#38bdf8",
        "seeds": MATCHED_SEEDS,
        "rd_power_mult": 1.00,
        "enable_grain_futures": True,
        "enable_deep_futures": True,
    },
    # Block C — Pure No-Futures Counterfactual (enable_grain_futures=False, enable_deep_futures=False)
    {
        "cell_id": "C_rd25_nofut",
        "block": "C_nofut",
        "short_label": "R&D 25% · No Futures",
        "label": "C1 — R&D Power 25% + No Grain Futures (Pure Spot Counterfactual)",
        "color": "#f87171",
        "seeds": MATCHED_SEEDS,
        "rd_power_mult": 0.25,
        "enable_grain_futures": False,
        "enable_deep_futures": False,
    },
    {
        "cell_id": "C_rd50_nofut",
        "block": "C_nofut",
        "short_label": "R&D 50% · No Futures",
        "label": "C2 — R&D Power 50% + No Grain Futures (Pure Spot Counterfactual)",
        "color": "#fb923c",
        "seeds": MATCHED_SEEDS,
        "rd_power_mult": 0.50,
        "enable_grain_futures": False,
        "enable_deep_futures": False,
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
    "gdp_in_homes_pa_end",
    # Innovation & Productivity
    "mean_tfp_end",
    "med_frontier_tfp_end",
    "farm_frontier_tfp_end",
    # Longevity & Demographics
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
    # Food Security & Famine Attribution
    "famine_quarters",
    "supply_famine_quarters",
    "entitlement_famine_quarters",
    "raw_supply_shortage_qtrs",
    "food_price_yoy_std_pct",
    "real_out_pa_yoy_std_pct",
    # Warehouse Reserves, Futures Curve & Scarcity Clearing
    "warehouse_cover_avg_qtrs",
    "warehouse_cover_p90_qtrs",
    "warehouse_cover_max_qtrs",
    "futures_backlog_avg_u",
    "futures_qty_avg_u",
    "futures_deliv_total_u",
    "merchant_grain_sold_total_u",
    "scarcity_markup_avg",
    "scarcity_markup_max",
    "merchant_grain_profit_total_k",
    "cultivated_land_end",
    # Inequality & Joseph-in-Egypt Wealth Concentration
    "wealth_gini_end",
    "wealth_gini_avg",
    "top1_wealth_share_end_pct",
    "top1_wealth_share_avg_pct",
    "top10_wealth_share_end_pct",
    "top10_wealth_share_avg_pct",
    "homeownership_end_pct",
    # Macro & Banking Stability
    "unemp_rate_avg_pct",
    "active_banks_end",
    "bank_failures_total",
    "active_firms_end",
    "firm_liquidations_total",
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
    "famine_quarters",
    "supply_famine_quarters",
    "entitlement_famine_quarters",
    "food_price_yoy_std_pct",
    "warehouse_cover_avg_qtrs",
    "futures_backlog_avg_u",
    "scarcity_markup_avg",
    "merchant_grain_profit_total_k",
    "wealth_gini_end",
    "wealth_gini_avg",
    "top1_wealth_share_end_pct",
    "top1_wealth_share_avg_pct",
    "top10_wealth_share_end_pct",
    "top10_wealth_share_avg_pct",
    "mean_tfp_end",
    "med_frontier_tfp_end",
    "farm_frontier_tfp_end",
    "real_output_per_adult_end",
    "real_gdp_essentials_pa_end",
    "le_end_yrs",
    "le_median_yrs",
    "souls_end",
    "bank_failures_total",
]

ANNUAL_TRAJ_FIELDS: List[str] = [
    "real_out_pa",
    "real_gdp_essentials_pa",
    "mean_tfp",
    "med_tfp",
    "farm_tfp",
    "le_yrs",
    "souls",
    "famine_cum",
    "supply_famine_cum",
    "entitlement_famine_cum",
    "warehouse_cover_qtrs",
    "futures_backlog_u",
    "scarcity_markup",
    "merchant_profit_yr_k",
    "wealth_gini",
    "top1_wealth_share_pct",
    "top10_wealth_share_pct",
    "staple_food_price_usd",
    "bank_failures_cum",
]

CHECKPOINT_FIELDS: List[str] = [
    "real_out_pa",
    "real_gdp_essentials_pa",
    "mean_tfp",
    "med_tfp",
    "farm_tfp",
    "le_yrs",
    "souls",
    "famine_cum",
    "supply_famine_cum",
    "entitlement_famine_cum",
    "warehouse_cover_qtrs",
    "wealth_gini",
    "top1_wealth_share_pct",
    "top10_wealth_share_pct",
]


def _safe_float(x: float, cap: float = 1e15) -> float:
    if math.isnan(x):
        return 0.0
    if math.isinf(x):
        return cap if x > 0 else -cap
    return max(-cap, min(cap, x))


def _compute_wealth_stats(sim: InstrumentedPolicyEconomyV53, alive_list: List[Any]) -> Tuple[float, float, float]:
    if not alive_list:
        return 0.0, 0.0, 0.0
    net_worths_usd = sorted(sim._citizen_net_worth_cents(c) / 100.0 for c in alive_list)
    pos_nw = [max(0.0, w) for w in net_worths_usd]
    tot_pos_nw = sum(pos_nw)
    n_top1 = max(1, int(math.ceil(0.01 * len(pos_nw))))
    n_top10 = max(1, int(math.ceil(0.10 * len(pos_nw))))
    top1_share = (100.0 * sum(pos_nw[-n_top1:]) / max(1.0, tot_pos_nw)) if pos_nw else 0.0
    top10_share = (100.0 * sum(pos_nw[-n_top10:]) / max(1.0, tot_pos_nw)) if pos_nw else 0.0
    gini_val = compute_gini(net_worths_usd)
    return gini_val, top1_share, top10_share


def _ols_corr_stats(xs: List[float], ys: List[float]) -> Dict[str, Any]:
    n = min(len(xs), len(ys))
    if n < 3:
        return {
            "n": n, "r": 0.0, "r2": 0.0, "slope": 0.0, "intercept": 0.0,
            "t_stat": 0.0, "p_value": 1.0, "mean_x": 0.0, "mean_y": 0.0,
        }
    mx = statistics.mean(xs[:n])
    my = statistics.mean(ys[:n])
    sxx = sum((x - mx) ** 2 for x in xs[:n])
    syy = sum((y - my) ** 2 for y in ys[:n])
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs[:n], ys[:n]))
    if sxx <= 1e-12 or syy <= 1e-12:
        return {
            "n": n, "r": 0.0, "r2": 0.0, "slope": 0.0, "intercept": round(my, 5),
            "t_stat": 0.0, "p_value": 1.0, "mean_x": round(mx, 4), "mean_y": round(my, 5),
        }
    r = max(-1.0, min(1.0, sxy / math.sqrt(sxx * syy)))
    r2 = r * r
    slope = sxy / sxx
    intercept = my - slope * mx
    df = n - 2
    if abs(r) >= 1.0 - 1e-12:
        t_stat = math.copysign(1e6, r)
        p_val = 0.0
    else:
        t_stat = r * math.sqrt(df / max(1e-12, 1.0 - r2))
        p_val = _student_t_two_sided_p(t_stat, df)
    return {
        "n": n,
        "r": round(r, 4),
        "r2": round(r2, 4),
        "slope": round(slope, 6),
        "intercept": round(intercept, 5),
        "t_stat": round(t_stat, 3),
        "p_value": round(p_val, 5),
        "mean_x": round(mx, 4),
        "mean_y": round(my, 5),
    }


def run_exp10_world(spec: Dict[str, Any]) -> Dict[str, Any]:
    cell_id = str(spec["cell_id"])
    block = str(spec["block"])
    rd_power_mult = float(spec["rd_power_mult"])
    enable_grain_futures = bool(spec["enable_grain_futures"])
    enable_deep_futures = bool(spec["enable_deep_futures"])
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
            rd_divide_by_capital=False,
            rd_power_mult=rd_power_mult,
            use_bea_depreciation=True,
            enable_grain_futures=enable_grain_futures,
            enable_deep_futures=enable_deep_futures,
            enable_going_concern_ma=True,
            enable_dynamic_banking=True,
            init_banks=4,
            enable_smooth_fiscal_school=True,
            enable_gig_clearing=True,
            enable_organic_dynamics=True,
            init_adults=1000,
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
            rd_divide_by_capital=False,
            rd_power_mult=rd_power_mult,
            use_bea_depreciation=True,
            enable_grain_futures=enable_grain_futures,
            enable_deep_futures=enable_deep_futures,
            enable_going_concern_ma=True,
            enable_dynamic_banking=True,
            enable_smooth_fiscal_school=True,
            enable_gig_clearing=True,
            enable_organic_dynamics=True,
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
        annual_gini_samples: List[float] = []
        annual_top1_samples: List[float] = []
        annual_top10_samples: List[float] = []
        last_le_yr = 72.0

        famine_quarters = 0
        supply_famine_quarters = 0
        entitlement_famine_quarters = 0
        raw_supply_shortage_qtrs = 0
        firm_liq_total = 0

        cpi_gdp_pa_q: List[float] = []
        real_out_pa_q: List[float] = []
        real_ess_pa_q: List[float] = []
        food_gdp_pa_q: List[float] = []
        homes_gdp_pa_q: List[float] = []
        staple_food_p_q: List[float] = []
        unemp_rate_q: List[float] = []
        pol_rate_q: List[float] = []

        wh_cover_q: List[float] = []
        fut_backlog_q: List[float] = []
        fut_qty_q: List[float] = []
        fut_deliv_tot = 0.0
        merch_sold_tot = 0.0
        markups_pos_q: List[float] = []
        merch_profit_tot_k = 0.0

        tail_cpi_gdp_pa: List[float] = []
        tail_real_out_pa: List[float] = []
        tail_real_ess_pa: List[float] = []
        tail_food_gdp_pa: List[float] = []
        tail_homes_gdp_pa: List[float] = []
        tail_pub_debt_gdp: List[float] = []
        tail_own: List[float] = []

        yr_buf: Dict[str, List[float]] = {
            "real_out_pa": [],
            "real_gdp_essentials_pa": [],
            "warehouse_cover_qtrs": [],
            "futures_backlog_u": [],
            "scarcity_markup": [],
            "staple_food_price_usd": [],
        }
        merch_profit_yr_k = 0.0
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
            sup_flag = bool(diag.get("supply_famine_flag", False))
            if sup_flag:
                raw_supply_shortage_qtrs += 1
            if mean_nutr < 0.85:
                famine_quarters += 1
                if sup_flag:
                    supply_famine_quarters += 1
                else:
                    entitlement_famine_quarters += 1

            firm_liq_total += int(diag.get("firm_liquidations", 0))

            wh_cov = float(diag.get("merchant_grain_qtrs_cover", 0.0))
            bklog_u = float(diag.get("futures_open_backlog_u", 0.0))
            fq_u = float(diag.get("futures_qty_u", 0.0))
            fd_u = float(diag.get("futures_deliv_u", 0.0))
            ms_u = float(diag.get("merchant_grain_sold", 0.0))
            mkup_q = float(diag.get("merchant_grain_sell_markup", 0.0))
            mprof_k = float(diag.get("merchant_grain_profit_k", 0.0))

            wh_cover_q.append(wh_cov)
            fut_backlog_q.append(bklog_u)
            fut_qty_q.append(fq_u)
            fut_deliv_tot += fd_u
            merch_sold_tot += ms_u
            if mkup_q > 0.0:
                markups_pos_q.append(mkup_q)
            merch_profit_tot_k += mprof_k
            merch_profit_yr_k += mprof_k

            med_tfp_now = float(state["med_frontier_tfp"])
            mean_tfp_now = float(state["economy_mean_tfp"])
            farm_tfp_now = 1.0 + sim.intra_frontier["FOOD"] + sim.pub_cross_base["FOOD"]

            yr_buf["real_out_pa"].append(real_out_pa)
            yr_buf["real_gdp_essentials_pa"].append(real_ess_pa)
            yr_buf["warehouse_cover_qtrs"].append(wh_cov)
            yr_buf["futures_backlog_u"].append(bklog_u)
            if mkup_q > 0.0:
                yr_buf["scarcity_markup"].append(mkup_q)
            yr_buf["staple_food_price_usd"].append(staple_fp_now)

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
                gini_yr, top1_yr, top10_yr = _compute_wealth_stats(sim, alive_c)
                annual_gini_samples.append(gini_yr)
                annual_top1_samples.append(top1_yr)
                annual_top10_samples.append(top10_yr)

                traj_annual["real_out_pa"].append(round(statistics.mean(yr_buf["real_out_pa"]), 2))
                traj_annual["real_gdp_essentials_pa"].append(round(statistics.mean(yr_buf["real_gdp_essentials_pa"]), 2))
                traj_annual["mean_tfp"].append(round(mean_tfp_now, 4))
                traj_annual["med_tfp"].append(round(med_tfp_now, 4))
                traj_annual["farm_tfp"].append(round(farm_tfp_now, 4))
                traj_annual["le_yrs"].append(round(last_le_yr, 2))
                traj_annual["souls"].append(int(n_souls))
                traj_annual["famine_cum"].append(int(famine_quarters))
                traj_annual["supply_famine_cum"].append(int(supply_famine_quarters))
                traj_annual["entitlement_famine_cum"].append(int(entitlement_famine_quarters))
                traj_annual["warehouse_cover_qtrs"].append(round(statistics.mean(yr_buf["warehouse_cover_qtrs"]), 3))
                traj_annual["futures_backlog_u"].append(round(statistics.mean(yr_buf["futures_backlog_u"]), 1))
                traj_annual["scarcity_markup"].append(
                    round(statistics.mean(yr_buf["scarcity_markup"]), 3) if yr_buf["scarcity_markup"] else 0.0
                )
                traj_annual["merchant_profit_yr_k"].append(round(merch_profit_yr_k, 1))
                traj_annual["wealth_gini"].append(round(gini_yr, 4))
                traj_annual["top1_wealth_share_pct"].append(round(top1_yr, 2))
                traj_annual["top10_wealth_share_pct"].append(round(top10_yr, 2))
                traj_annual["staple_food_price_usd"].append(round(statistics.mean(yr_buf["staple_food_price_usd"]), 2))
                traj_annual["bank_failures_cum"].append(int(diag["bank_failures_cum"]))

                if q in CHECKPOINT_QUARTERS:
                    yr_key = f"Y{q // 4}"
                    checkpoints[yr_key] = {
                        "quarter": q,
                        "real_out_pa": traj_annual["real_out_pa"][-1],
                        "real_gdp_essentials_pa": traj_annual["real_gdp_essentials_pa"][-1],
                        "mean_tfp": traj_annual["mean_tfp"][-1],
                        "med_tfp": traj_annual["med_tfp"][-1],
                        "farm_tfp": traj_annual["farm_tfp"][-1],
                        "le_yrs": traj_annual["le_yrs"][-1],
                        "souls": traj_annual["souls"][-1],
                        "famine_cum": int(famine_quarters),
                        "supply_famine_cum": int(supply_famine_quarters),
                        "entitlement_famine_cum": int(entitlement_famine_quarters),
                        "warehouse_cover_qtrs": traj_annual["warehouse_cover_qtrs"][-1],
                        "wealth_gini": traj_annual["wealth_gini"][-1],
                        "top1_wealth_share_pct": traj_annual["top1_wealth_share_pct"][-1],
                        "top10_wealth_share_pct": traj_annual["top10_wealth_share_pct"][-1],
                    }

                for bk in yr_buf:
                    yr_buf[bk].clear()
                merch_profit_yr_k = 0.0

            if q >= tail_start_q:
                tail_cpi_gdp_pa.append(cpi_gdp_pa)
                tail_real_out_pa.append(real_out_pa)
                tail_real_ess_pa.append(real_ess_pa)
                tail_food_gdp_pa.append(food_gdp_pa)
                tail_homes_gdp_pa.append(homes_gdp_pa)
                tail_pub_debt_gdp.append(pub_gdp_now)
                tail_own.append(own_pct_now)

        # Compute YoY food-price volatility and YoY real output/adult volatility
        food_yoy_pcts: List[float] = []
        real_out_yoy_pcts: List[float] = []
        for idx_f in range(4, len(staple_food_p_q)):
            p_prev = max(1e-6, staple_food_p_q[idx_f - 4])
            p_cur = max(1e-6, staple_food_p_q[idx_f])
            food_yoy_pcts.append(100.0 * (p_cur / p_prev - 1.0))
            ro_prev = max(1e-6, real_out_pa_q[idx_f - 4])
            ro_cur = max(1e-6, real_out_pa_q[idx_f])
            real_out_yoy_pcts.append(100.0 * (ro_cur / ro_prev - 1.0))
        food_yoy_std = statistics.stdev(food_yoy_pcts) if len(food_yoy_pcts) >= 2 else 0.0
        real_out_yoy_std = statistics.stdev(real_out_yoy_pcts) if len(real_out_yoy_pcts) >= 2 else 0.0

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

        gini_end, top1_end, top10_end = _compute_wealth_stats(sim, alive_end)
        farm_tfp_end = round(1.0 + sim.intra_frontier["FOOD"] + sim.pub_cross_base["FOOD"], 4)
        wh_sorted = sorted(wh_cover_q)
        wh_p90 = wh_sorted[int(0.90 * (len(wh_sorted) - 1))] if wh_sorted else 0.0

        metrics: Dict[str, Any] = {
            "cell_id": cell_id,
            "block": block,
            "rd_power_mult": rd_power_mult,
            "enable_grain_futures": enable_grain_futures,
            "enable_deep_futures": enable_deep_futures,
            "world_seed": world_seed,
            "nat_seed": nat_seed,
            "quarters": quarters,
            "runtime_sec": round(time.perf_counter() - t0, 2),
            # Multi-Numeraire Real Prosperity
            "cpi_real_gdp_per_adult_end": round(statistics.mean(tail_cpi_gdp_pa), 2),
            "cpi_real_gdp_per_adult_avg": round(statistics.mean(cpi_gdp_pa_q), 2),
            "real_output_per_adult_end": round(statistics.mean(tail_real_out_pa), 2),
            "real_output_per_adult_avg": round(statistics.mean(real_out_pa_q), 2),
            "real_gdp_essentials_pa_end": round(statistics.mean(tail_real_ess_pa), 2),
            "real_gdp_essentials_pa_avg": round(statistics.mean(real_ess_pa_q), 2),
            "gdp_in_staple_food_pa_end": round(statistics.mean(tail_food_gdp_pa), 2),
            "gdp_in_homes_pa_end": round(statistics.mean(tail_homes_gdp_pa), 4),
            # Innovation & Productivity
            "mean_tfp_end": round(float(last_state["economy_mean_tfp"]), 4),
            "med_frontier_tfp_end": round(float(last_state["med_frontier_tfp"]), 4),
            "farm_frontier_tfp_end": farm_tfp_end,
            # Longevity & Demographics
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
            # Food Security & Famine Attribution
            "famine_quarters": int(famine_quarters),
            "supply_famine_quarters": int(supply_famine_quarters),
            "entitlement_famine_quarters": int(entitlement_famine_quarters),
            "raw_supply_shortage_qtrs": int(raw_supply_shortage_qtrs),
            "food_price_yoy_std_pct": round(_safe_float(food_yoy_std, cap=1e4), 2),
            "real_out_pa_yoy_std_pct": round(_safe_float(real_out_yoy_std, cap=1e4), 2),
            # Warehouse Reserves, Futures Curve & Scarcity Clearing
            "warehouse_cover_avg_qtrs": round(statistics.mean(wh_cover_q), 3) if wh_cover_q else 0.0,
            "warehouse_cover_p90_qtrs": round(wh_p90, 3),
            "warehouse_cover_max_qtrs": round(max(wh_cover_q), 3) if wh_cover_q else 0.0,
            "futures_backlog_avg_u": round(statistics.mean(fut_backlog_q), 1) if fut_backlog_q else 0.0,
            "futures_qty_avg_u": round(statistics.mean(fut_qty_q), 1) if fut_qty_q else 0.0,
            "futures_deliv_total_u": round(fut_deliv_tot, 1),
            "merchant_grain_sold_total_u": round(merch_sold_tot, 1),
            "scarcity_markup_avg": round(statistics.mean(markups_pos_q), 3) if markups_pos_q else 0.0,
            "scarcity_markup_max": round(max(markups_pos_q), 3) if markups_pos_q else 0.0,
            "merchant_grain_profit_total_k": round(merch_profit_tot_k, 1),
            "cultivated_land_end": round(float(last_diag.get("cultivated_land_parcels", sim.cultivated_land)), 1),
            # Inequality & Joseph-in-Egypt Wealth Concentration
            "wealth_gini_end": round(gini_end, 4),
            "wealth_gini_avg": round(statistics.mean(annual_gini_samples), 4) if annual_gini_samples else round(gini_end, 4),
            "top1_wealth_share_end_pct": round(top1_end, 2),
            "top1_wealth_share_avg_pct": round(statistics.mean(annual_top1_samples), 2) if annual_top1_samples else round(top1_end, 2),
            "top10_wealth_share_end_pct": round(top10_end, 2),
            "top10_wealth_share_avg_pct": round(statistics.mean(annual_top10_samples), 2) if annual_top10_samples else round(top10_end, 2),
            "homeownership_end_pct": round(statistics.mean(tail_own), 2),
            # Macro & Banking Stability
            "unemp_rate_avg_pct": round(statistics.mean(unemp_rate_q), 2),
            "active_banks_end": int(last_diag.get("active_banks_cnt", len(sim.banks))),
            "bank_failures_total": int(last_diag["bank_failures_cum"]),
            "active_firms_end": int(last_diag.get("active_firms", len(sim.firms))),
            "firm_liquidations_total": int(firm_liq_total),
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
                "block": block,
                "rd_power_mult": rd_power_mult,
                "enable_grain_futures": enable_grain_futures,
                "enable_deep_futures": enable_deep_futures,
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


def _aggregate_cell(cell_spec: Dict[str, Any], items: List[Dict[str, Any]]) -> Dict[str, Any]:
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
        prec = 4 if fk in ("mean_tfp", "med_tfp", "farm_tfp", "wealth_gini") else (3 if fk in ("warehouse_cover_qtrs", "scarcity_markup") else 2)
        traj_mean[fk] = [
            round(statistics.mean(s[i] for s in series_list), prec)
            for i in range(n_len)
        ]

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

    spec_clean = {k: v for k, v in cell_spec.items() if k != "seeds"}
    return {
        **spec_clean,
        "seeds": list(cell_spec["seeds"]),
        "n_worlds": len(rows),
        "n_ok": len(ok_rows),
        "mean": means,
        "median": medians,
        "std": stds,
        "checkpoints_mean": cp_mean,
        "traj_annual_mean": traj_mean,
        "traj_annual_seeds": traj_seeds,
    }


def _paired_comparison(
    pairs: List[Tuple[Dict[str, Any], Dict[str, Any]]],
    metric_keys: List[str],
) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for mk in metric_keys:
        diffs = [
            float(treat[mk]) - float(base[mk])
            for treat, base in pairs
            if (not treat.get("crashed")) and (not base.get("crashed")) and mk in treat and mk in base
        ]
        if len(diffs) >= 2:
            out[mk] = paired_ttest(diffs)
        else:
            out[mk] = {"mean_diff": 0.0, "t_stat": 0.0, "p_value": 1.0, "n": len(diffs)}
    return out


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Experiment 10: R&D Power Calibration (25-100%) & Deep Uncapped Joseph-in-Egypt Grain Futures (30 Paired Century Worlds)"
    )
    parser.add_argument("--workers", type=int, default=min(12, os.cpu_count() or 4))
    parser.add_argument("--quarters", type=int, default=HORIZON_QUARTERS)
    parser.add_argument("--out-json", type=str, default="results/exp10_rd_futures_century.json")
    args = parser.parse_args()

    t_all = time.perf_counter()
    jobs: List[Dict[str, Any]] = []
    # Launch high-R&D (heavier population) jobs first to keep all CPU workers evenly saturated!
    ordered_specs = sorted(CELLS_SPEC, key=lambda c: (-c["rd_power_mult"], not c["enable_deep_futures"], c["cell_id"]))
    for cs in ordered_specs:
        for seed in cs["seeds"]:
            jobs.append({
                **{k: v for k, v in cs.items() if k != "seeds"},
                "world_seed": seed,
                "nat_seed": 90_000 + seed,
                "quarters": int(args.quarters),
            })

    print(
        f"Running Experiment 10 (R&D Power Calibration + Deep Joseph-in-Egypt Futures): {len(CELLS_SPEC)} cells, "
        f"{len(jobs)} worlds x {args.quarters}q ({len(jobs) * args.quarters:,} quarters) on {args.workers} workers...",
        flush=True,
    )

    results_raw: List[Dict[str, Any]] = []
    with ProcessPoolExecutor(max_workers=max(1, args.workers)) as ex:
        for idx, res in enumerate(ex.map(run_exp10_world, jobs), 1):
            m = res["metrics"]
            results_raw.append(res)
            print(
                f"  [{idx:02d}/{len(jobs)}] {m['cell_id']:<14} s={m['world_seed']} ({m['runtime_sec']:5.1f}s) | "
                f"TFP={m.get('mean_tfp_end', 0):.2f} Med={m.get('med_frontier_tfp_end', 0):.2f} Farm={m.get('farm_frontier_tfp_end', 0):.2f} | "
                f"LE={m.get('le_end_yrs', 0):5.1f}y Souls={m.get('souls_end', 0):4d} | "
                f"Fam={m.get('famine_quarters', 0):2d}({m.get('supply_famine_quarters', 0):2d}S/{m.get('entitlement_famine_quarters', 0):2d}E) "
                f"Cov={m.get('warehouse_cover_avg_qtrs', 0):.2f}q(p90={m.get('warehouse_cover_p90_qtrs', 0):.2f}) "
                f"Mkup={m.get('scarcity_markup_avg', 0):.2f}x | "
                f"Gini={m.get('wealth_gini_end', 0):.3f} T1={m.get('top1_wealth_share_end_pct', 0):4.1f}% T10={m.get('top10_wealth_share_end_pct', 0):4.1f}% "
                f"BkF={m.get('bank_failures_total', 0):2d} Drift=${m.get('max_sfc_drift_cents', -1)/100:.2f}",
                flush=True,
            )

    by_cell: Dict[str, List[Dict[str, Any]]] = {c["cell_id"]: [] for c in CELLS_SPEC}
    for it in results_raw:
        by_cell[it["metrics"]["cell_id"]].append(it)
    for cid in by_cell:
        by_cell[cid].sort(key=lambda it: int(it["metrics"]["world_seed"]))

    cells_agg: Dict[str, Any] = {}
    for cs in CELLS_SPEC:
        cid = cs["cell_id"]
        cells_agg[cid] = _aggregate_cell(cs, by_cell[cid])

    def _cell_seed_map(cid: str) -> Dict[int, Dict[str, Any]]:
        return {int(it["metrics"]["world_seed"]): it["metrics"] for it in by_cell[cid]}

    # Paired t-tests (within each R&D level + pooled across all matched pairs)
    stats_out: Dict[str, Dict[str, Any]] = {}
    pair_specs = [
        ("B_rd25_deep_vs_A_rd25_fut1", [("B_rd25_deep", "A_rd25_fut1")]),
        ("B_rd50_deep_vs_A_rd50_fut1", [("B_rd50_deep", "A_rd50_fut1")]),
        ("B_rd75_deep_vs_A_rd75_fut1", [("B_rd75_deep", "A_rd75_fut1")]),
        ("B_rd100_deep_vs_A_rd100_fut1", [("B_rd100_deep", "A_rd100_fut1")]),
        ("B_rd25_deep_vs_C_rd25_nofut", [("B_rd25_deep", "C_rd25_nofut")]),
        ("B_rd50_deep_vs_C_rd50_nofut", [("B_rd50_deep", "C_rd50_nofut")]),
        ("A_rd25_fut1_vs_C_rd25_nofut", [("A_rd25_fut1", "C_rd25_nofut")]),
        ("A_rd50_fut1_vs_C_rd50_nofut", [("A_rd50_fut1", "C_rd50_nofut")]),
        (
            "B_all_deep_vs_A_all_fut1",
            [
                ("B_rd25_deep", "A_rd25_fut1"),
                ("B_rd50_deep", "A_rd50_fut1"),
                ("B_rd75_deep", "A_rd75_fut1"),
                ("B_rd100_deep", "A_rd100_fut1"),
            ],
        ),
        (
            "B_25_50_deep_vs_C_25_50_nofut",
            [("B_rd25_deep", "C_rd25_nofut"), ("B_rd50_deep", "C_rd50_nofut")],
        ),
        (
            "A_25_50_fut1_vs_C_25_50_nofut",
            [("A_rd25_fut1", "C_rd25_nofut"), ("A_rd50_fut1", "C_rd50_nofut")],
        ),
    ]
    for comp_key, cell_pairs in pair_specs:
        matched_pairs: List[Tuple[Dict[str, Any], Dict[str, Any]]] = []
        for c_treat, c_base in cell_pairs:
            tm = _cell_seed_map(c_treat)
            bm = _cell_seed_map(c_base)
            for s in MATCHED_SEEDS:
                if s in tm and s in bm:
                    matched_pairs.append((tm[s], bm[s]))
        stats_out[comp_key] = _paired_comparison(matched_pairs, STAT_METRICS)

    # Joseph-in-Egypt Hypothesis: Averted Famine Quarters vs. Delta Wealth Concentration (Gini, Top-1%, Top-10%)
    scatter_deep_vs_stage1: List[Dict[str, Any]] = []
    scatter_deep_vs_nofut: List[Dict[str, Any]] = []

    def _build_scatter_pts(
        cell_pairs: List[Tuple[str, str]],
        pair_type: str,
    ) -> List[Dict[str, Any]]:
        pts: List[Dict[str, Any]] = []
        for c_deep, c_base in cell_pairs:
            dm = _cell_seed_map(c_deep)
            bm = _cell_seed_map(c_base)
            for s in MATCHED_SEEDS:
                if s not in dm or s not in bm:
                    continue
                d_w, b_w = dm[s], bm[s]
                if d_w.get("crashed") or b_w.get("crashed"):
                    continue
                pts.append({
                    "pair_type": pair_type,
                    "deep_cell": c_deep,
                    "base_cell": c_base,
                    "rd_power_mult": float(d_w["rd_power_mult"]),
                    "seed": int(s),
                    "fam_base": int(b_w["famine_quarters"]),
                    "fam_deep": int(d_w["famine_quarters"]),
                    "averted_famines": int(b_w["famine_quarters"]) - int(d_w["famine_quarters"]),
                    "averted_supply_famines": int(b_w["supply_famine_quarters"]) - int(d_w["supply_famine_quarters"]),
                    "delta_entitlement_famines": int(d_w["entitlement_famine_quarters"]) - int(b_w["entitlement_famine_quarters"]),
                    "delta_gini_end": round(float(d_w["wealth_gini_end"]) - float(b_w["wealth_gini_end"]), 4),
                    "delta_gini_avg": round(float(d_w["wealth_gini_avg"]) - float(b_w["wealth_gini_avg"]), 4),
                    "delta_top1_end_pp": round(float(d_w["top1_wealth_share_end_pct"]) - float(b_w["top1_wealth_share_end_pct"]), 2),
                    "delta_top1_avg_pp": round(float(d_w["top1_wealth_share_avg_pct"]) - float(b_w["top1_wealth_share_avg_pct"]), 2),
                    "delta_top10_end_pp": round(float(d_w["top10_wealth_share_end_pct"]) - float(b_w["top10_wealth_share_end_pct"]), 2),
                    "delta_top10_avg_pp": round(float(d_w["top10_wealth_share_avg_pct"]) - float(b_w["top10_wealth_share_avg_pct"]), 2),
                    "delta_le_end": round(float(d_w["le_end_yrs"]) - float(b_w["le_end_yrs"]), 2),
                    "delta_souls_end": int(d_w["souls_end"]) - int(b_w["souls_end"]),
                    "delta_merch_profit_k": round(float(d_w["merchant_grain_profit_total_k"]) - float(b_w["merchant_grain_profit_total_k"]), 1),
                    "wh_cover_deep": float(d_w["warehouse_cover_avg_qtrs"]),
                    "markup_deep": float(d_w["scarcity_markup_avg"]),
                })
        return pts

    scatter_deep_vs_stage1 = _build_scatter_pts(
        [
            ("B_rd25_deep", "A_rd25_fut1"),
            ("B_rd50_deep", "A_rd50_fut1"),
            ("B_rd75_deep", "A_rd75_fut1"),
            ("B_rd100_deep", "A_rd100_fut1"),
        ],
        "deep_vs_stage1",
    )
    scatter_deep_vs_nofut = _build_scatter_pts(
        [("B_rd25_deep", "C_rd25_nofut"), ("B_rd50_deep", "C_rd50_nofut")],
        "deep_vs_nofut",
    )
    scatter_all = scatter_deep_vs_stage1 + scatter_deep_vs_nofut

    def _run_joseph_regs(pts: List[Dict[str, Any]]) -> Dict[str, Any]:
        av_f = [float(p["averted_famines"]) for p in pts]
        av_s = [float(p["averted_supply_famines"]) for p in pts]
        d_mp = [float(p["delta_merch_profit_k"]) for p in pts]
        return {
            "n_pairs": len(pts),
            "averted_famines_vs_delta_gini_end": _ols_corr_stats(av_f, [float(p["delta_gini_end"]) for p in pts]),
            "averted_famines_vs_delta_gini_avg": _ols_corr_stats(av_f, [float(p["delta_gini_avg"]) for p in pts]),
            "averted_famines_vs_delta_top1_end_pp": _ols_corr_stats(av_f, [float(p["delta_top1_end_pp"]) for p in pts]),
            "averted_famines_vs_delta_top1_avg_pp": _ols_corr_stats(av_f, [float(p["delta_top1_avg_pp"]) for p in pts]),
            "averted_famines_vs_delta_top10_end_pp": _ols_corr_stats(av_f, [float(p["delta_top10_end_pp"]) for p in pts]),
            "averted_famines_vs_delta_top10_avg_pp": _ols_corr_stats(av_f, [float(p["delta_top10_avg_pp"]) for p in pts]),
            "averted_supply_vs_delta_gini_end": _ols_corr_stats(av_s, [float(p["delta_gini_end"]) for p in pts]),
            "averted_supply_vs_delta_top1_end_pp": _ols_corr_stats(av_s, [float(p["delta_top1_end_pp"]) for p in pts]),
            "merch_profit_vs_delta_gini_end": _ols_corr_stats(d_mp, [float(p["delta_gini_end"]) for p in pts]),
            "merch_profit_vs_delta_top1_end_pp": _ols_corr_stats(d_mp, [float(p["delta_top1_end_pp"]) for p in pts]),
        }

    joseph_analysis = {
        "deep_vs_stage1": _run_joseph_regs(scatter_deep_vs_stage1),
        "deep_vs_nofut": _run_joseph_regs(scatter_deep_vs_nofut),
        "all_18_pairs": _run_joseph_regs(scatter_all),
        "scatter_points": scatter_all,
    }

    # Reorder worlds cleanly by cell_order then seed
    all_metrics: List[Dict[str, Any]] = []
    for cs in CELLS_SPEC:
        for it in by_cell[cs["cell_id"]]:
            all_metrics.append(it["metrics"])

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
            "experiment": "Experiment 10 — R&D Power Calibration (25–100%) & Deep Uncapped Grain Futures (Joseph-in-Egypt)",
            "version": "v5.9+",
            "policy_baseline": (
                "NGDP Level 4.0%, Tax 35% (Std p=1.0), RRR 10%, Market-Clearing Treasury, Coupling 1.0x, "
                "No Fed Backstop, IOR Off, 2x Staple Pantry, 4 Dynamic Banks, Smooth School/Fiscal, Gig Clearing, Organic Dynamics"
            ),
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
        "joseph_analysis": joseph_analysis,
        "worlds": all_metrics,
    }

    out_p = Path(args.out_json)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(json.dumps(out_doc, indent=2), encoding="utf-8")
    print(f"\nSaved Experiment 10 results -> {out_p} ({out_p.stat().st_size:,} bytes)")
    print(f"Integrity: {integrity}", flush=True)

    print("\n=== 10-CELL CENTURY SUMMARY (Y100 Means) ===")
    hdr = (
        f"{'Cell':<14} | {'TFP':>5} | {'Med':>4} | {'Frm':>4} | {'Y/Ad':>6} | {'Ess/Ad':>6} | "
        f"{'LE_e':>5} | {'LE_m':>4} | {'Souls':>5} | {'Fam(S/E)':>11} | {'Cov':>5} | {'Mkup':>5} | "
        f"{'MProf$k':>8} | {'Gini':>5} | {'T1%':>4} | {'T10%':>4} | {'BkF':>4}"
    )
    print(hdr)
    print("-" * len(hdr))
    for cs in CELLS_SPEC:
        cid = cs["cell_id"]
        m = cells_agg[cid]["mean"]
        fam_s = f"{m['famine_quarters']:4.1f}({m['supply_famine_quarters']:.0f}/{m['entitlement_famine_quarters']:.0f})"
        print(
            f"{cid:<14} | {m['mean_tfp_end']:5.2f} | {m['med_frontier_tfp_end']:4.2f} | {m['farm_frontier_tfp_end']:4.2f} | "
            f"${m['real_output_per_adult_end']:5.0f} | ${m['real_gdp_essentials_pa_end']:5.0f} | "
            f"{m['le_end_yrs']:5.1f} | {m['le_median_yrs']:4.1f} | {m['souls_end']:5.0f} | {fam_s:>11} | "
            f"{m['warehouse_cover_avg_qtrs']:4.2f}q | {m['scarcity_markup_avg']:4.2f}x | "
            f"{m['merchant_grain_profit_total_k']:+8.0f} | {m['wealth_gini_end']:5.3f} | "
            f"{m['top1_wealth_share_end_pct']:4.1f} | {m['top10_wealth_share_end_pct']:4.1f} | {m['bank_failures_total']:4.1f}"
        )

    print("\n=== JOSEPH-IN-EGYPT POOLED PAIRED TESTS & REGRESSIONS ===")
    for k_st in ("B_all_deep_vs_A_all_fut1", "B_25_50_deep_vs_C_25_50_nofut"):
        st = stats_out[k_st]
        print(f"  {k_st}:")
        for mk in ("famine_quarters", "supply_famine_quarters", "entitlement_famine_quarters", "warehouse_cover_avg_qtrs", "wealth_gini_end", "wealth_gini_avg", "top1_wealth_share_end_pct", "top10_wealth_share_end_pct", "bank_failures_total"):
            r = st[mk]
            print(f"    {mk:<28s}: diff={r['mean_diff']:+8.3f}  t={r['t_stat']:+6.2f}  p={r['p_value']:.4f} (n={r['n']})")
    for k_reg in ("deep_vs_stage1", "deep_vs_nofut", "all_18_pairs"):
        rg = joseph_analysis[k_reg]
        print(f"  OLS [{k_reg}, n={rg['n_pairs']}]:")
        for rk in ("averted_famines_vs_delta_gini_end", "averted_famines_vs_delta_gini_avg", "averted_famines_vs_delta_top1_end_pp", "averted_famines_vs_delta_top10_end_pp"):
            v = rg[rk]
            print(f"    {rk:<40s}: r={v['r']:+.3f} R2={v['r2']:.3f} slope={v['slope']:+.5f} p={v['p_value']:.4f}")


if __name__ == "__main__":
    main()
