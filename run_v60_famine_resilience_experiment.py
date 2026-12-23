"""
run_v60_famine_resilience_experiment.py
Experiment 11 — 24-World 100-Year (400-Quarter) v6.0 Calibrated R&D + Complete
Natural Food-Resilience Agro-Ecosystem & Targeted Relief Study.

Design (8 Cells x 3 Matched Seeds {101, 202, 303} = 24 Paired Century Worlds = 9,600 quarters):
  Common v5.9 + Built-In Deep Futures baseline across all 24 worlds:
    monetary_regime="ngdp_level", monetary_target_pct=4.0, top_tax_pct=35.0,
    tax_progressivity=1.0, reserve_req_pct=10.0, gov_spend_mult=1.00,
    market_clearing_treasury=True, coupled_spending=True (spending_coupling=1.0),
    fed_backstop=False, pay_ior=False, sterilize_ior=False,
    enable_vice_markets=True, vice_legal=False, staple_pantry_mult=2.0,
    food_price_extrapolation=False, init_fed_pct=4.5, nat_seed = 90000 + world_seed,
    rd_divide_by_capital=False, use_bea_depreciation=True,
    enable_grain_futures=True, enable_deep_futures=True, enable_going_concern_ma=True,
    enable_dynamic_banking=True, init_banks=4, enable_smooth_fiscal_school=True,
    enable_gig_clearing=True, enable_organic_dynamics=True, init_adults=1000.

  Cells:
    1. V0_v510_ctrl      : rd_speed=1.0x, Deep Futures, all new v6.0 buffers OFF (= B_rd25_deep!)
    2. V1_livestock_feed : + Livestock Herds & Feed/Vice Diversion only
    3. V2_heirloom_cold  : + Heirloom Gardens + Consumer-Durables Cold Chain only
    4. V3_kin_forage_ffw : + Init 0.85q Warehouses + High-Corr (0.82) Shocks + Kin/Charity + Foraging + FFW only
    5. V4_v60_all        : ALL Natural & Private v6.0 Buffers Combined (rd_speed=1.0x — New v6.0 Default!)
    6. V5_v60_plus_relief: All v6.0 Buffers + Targeted Means-Tested Emergency Food Relief
    7. V6_v60_rd05       : Full v6.0 at 0.5x R&D Speed (slow-innovation stress test)
    8. V7_v60_rd20       : Full v6.0 at 2.0x R&D Speed (fast-innovation century)

Outputs full structured JSON (with 100-year annual trajectories, decade-by-decade famines,
Y1-20 vs Y21-100 split, full agro-ecosystem telemetry, checkpoints, and paired t-tests)
-> results/exp11_v60_famine_resilience.json.

Usage:
  .venv/bin/python run_v60_famine_resilience_experiment.py --workers 12 --out-json results/exp11_v60_famine_resilience.json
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
CHECKPOINT_QUARTERS: List[int] = [40, 80, 100, 200, 300, 400]

CELLS_SPEC: List[Dict[str, Any]] = [
    {
        "cell_id": "V0_v510_ctrl",
        "group": "baseline",
        "short_label": "V0 · v5.10 Ctrl (1.0×)",
        "label": "V0 — v5.10 Deep-Futures Control (R&D 1.0×, All New v6.0 Buffers OFF)",
        "color": "#94a3b8",
        "seeds": MATCHED_SEEDS,
        "rd_speed_mult": 1.0,
        "init_merchant_grain_qtrs": 0.0,
        "enable_v60_livestock": False,
        "enable_v60_heirloom": False,
        "enable_v60_cold_chain": False,
        "enable_v60_social_forage": False,
        "enable_targeted_food_relief": False,
    },
    {
        "cell_id": "V1_livestock_feed",
        "group": "ablation",
        "short_label": "V1 · +Livestock",
        "label": "V1 — + Livestock Herds, Milk/Wool, Feed & Vice-Brewing Diversion",
        "color": "#f59e0b",
        "seeds": MATCHED_SEEDS,
        "rd_speed_mult": 1.0,
        "init_merchant_grain_qtrs": 0.0,
        "enable_v60_livestock": True,
        "enable_v60_heirloom": False,
        "enable_v60_cold_chain": False,
        "enable_v60_social_forage": False,
        "enable_targeted_food_relief": False,
    },
    {
        "cell_id": "V2_heirloom_cold",
        "group": "ablation",
        "short_label": "V2 · +Heirloom+Cold",
        "label": "V2 — + Heirloom Gardens & Consumer-Durables Cold-Chain Spoilage",
        "color": "#a78bfa",
        "seeds": MATCHED_SEEDS,
        "rd_speed_mult": 1.0,
        "init_merchant_grain_qtrs": 0.0,
        "enable_v60_livestock": False,
        "enable_v60_heirloom": True,
        "enable_v60_cold_chain": True,
        "enable_v60_social_forage": False,
        "enable_targeted_food_relief": False,
    },
    {
        "cell_id": "V3_kin_forage_ffw",
        "group": "ablation",
        "short_label": "V3 · +Wh+Soc+Forage",
        "label": "V3 — + 0.85q Warehouses + Corr(0.82) Shocks + Kin/Charity + Foraging + FFW",
        "color": "#38bdf8",
        "seeds": MATCHED_SEEDS,
        "rd_speed_mult": 1.0,
        "init_merchant_grain_qtrs": 0.85,
        "enable_v60_livestock": False,
        "enable_v60_heirloom": False,
        "enable_v60_cold_chain": False,
        "enable_v60_social_forage": True,
        "enable_targeted_food_relief": False,
    },
    {
        "cell_id": "V4_v60_all",
        "group": "v60_full",
        "short_label": "V4 · v6.0 All (1.0×)",
        "label": "V4 — Full v6.0 Natural & Private Resilience Ecosystem (1.0× R&D Default)",
        "color": "#10b981",
        "seeds": MATCHED_SEEDS,
        "rd_speed_mult": 1.0,
        "init_merchant_grain_qtrs": 0.85,
        "enable_v60_livestock": True,
        "enable_v60_heirloom": True,
        "enable_v60_cold_chain": True,
        "enable_v60_social_forage": True,
        "enable_targeted_food_relief": False,
    },
    {
        "cell_id": "V5_v60_plus_relief",
        "group": "v60_full",
        "short_label": "V5 · v6.0 +Relief",
        "label": "V5 — Full v6.0 + Targeted Means-Tested Public Emergency Food Relief",
        "color": "#14b8a6",
        "seeds": MATCHED_SEEDS,
        "rd_speed_mult": 1.0,
        "init_merchant_grain_qtrs": 0.85,
        "enable_v60_livestock": True,
        "enable_v60_heirloom": True,
        "enable_v60_cold_chain": True,
        "enable_v60_social_forage": True,
        "enable_targeted_food_relief": True,
    },
    {
        "cell_id": "V6_v60_rd05",
        "group": "rd_sweep",
        "short_label": "V6 · v6.0 (0.5× R&D)",
        "label": "V6 — Full v6.0 at 0.5× R&D Speed (Slow-Innovation Stress Test)",
        "color": "#fb7185",
        "seeds": MATCHED_SEEDS,
        "rd_speed_mult": 0.5,
        "init_merchant_grain_qtrs": 0.85,
        "enable_v60_livestock": True,
        "enable_v60_heirloom": True,
        "enable_v60_cold_chain": True,
        "enable_v60_social_forage": True,
        "enable_targeted_food_relief": False,
    },
    {
        "cell_id": "V7_v60_rd20",
        "group": "rd_sweep",
        "short_label": "V7 · v6.0 (2.0× R&D)",
        "label": "V7 — Full v6.0 at 2.0× R&D Speed (Fast-Innovation Century)",
        "color": "#6366f1",
        "seeds": MATCHED_SEEDS,
        "rd_speed_mult": 2.0,
        "init_merchant_grain_qtrs": 0.85,
        "enable_v60_livestock": True,
        "enable_v60_heirloom": True,
        "enable_v60_cold_chain": True,
        "enable_v60_social_forage": True,
        "enable_targeted_food_relief": False,
    },
]

METRIC_KEYS: List[str] = [
    # Food Security & Famine Attribution (Full Century + Y1-20 vs Y21-100)
    "famine_quarters",
    "supply_famine_quarters",
    "entitlement_famine_quarters",
    "famine_y1_20",
    "famine_y21_100",
    "supply_famine_y1_20",
    "supply_famine_y21_100",
    "entitlement_famine_y1_20",
    "entitlement_famine_y21_100",
    "raw_supply_shortage_qtrs",
    "food_price_yoy_std_pct",
    "real_out_pa_yoy_std_pct",
    # Innovation & Productivity
    "mean_tfp_end",
    "med_frontier_tfp_end",
    "farm_frontier_tfp_end",
    # Multi-Numeraire Real Prosperity
    "cpi_real_gdp_per_adult_end",
    "cpi_real_gdp_per_adult_avg",
    "real_output_per_adult_end",
    "real_output_per_adult_avg",
    "real_gdp_essentials_pa_end",
    "real_gdp_essentials_pa_avg",
    "gdp_in_staple_food_pa_end",
    "gdp_in_homes_pa_end",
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
    # v6.0 Agro-Ecosystem & Food Resilience Buffers
    "spoil_food_perish_end_pct",
    "spoil_food_perish_avg_pct",
    "livestock_head_avg",
    "livestock_head_end",
    "livestock_slaughter_total_u",
    "livestock_milk_total_u",
    "feed_grain_diverted_total_u",
    "wool_rev_total_k",
    "heirloom_food_total_u",
    "heirloom_price_end_usd",
    "heirloom_converted_qtrs",
    "heirloom_remediating_qtrs",
    "foraging_food_total_u",
    "foraging_adults_avg",
    "ffw_food_total_u",
    "ffw_workers_avg",
    "kin_transfers_total_cnt",
    "private_charity_total_k",
    "targeted_food_relief_total_k",
    # Warehouse Reserves & Deep Futures
    "warehouse_cover_avg_qtrs",
    "warehouse_cover_y1_20_qtrs",
    "warehouse_cover_end_qtrs",
    "futures_backlog_avg_u",
    "scarcity_markup_avg",
    "merchant_grain_profit_total_k",
    "cultivated_land_end",
    # Inequality & Macro/Banking Stability
    "wealth_gini_end",
    "wealth_gini_avg",
    "top1_wealth_share_end_pct",
    "top1_wealth_share_avg_pct",
    "top10_wealth_share_end_pct",
    "homeownership_end_pct",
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
    "famine_y1_20",
    "famine_y21_100",
    "food_price_yoy_std_pct",
    "mean_tfp_end",
    "med_frontier_tfp_end",
    "farm_frontier_tfp_end",
    "real_output_per_adult_end",
    "real_gdp_essentials_pa_end",
    "le_end_yrs",
    "le_median_yrs",
    "souls_end",
    "spoil_food_perish_end_pct",
    "warehouse_cover_avg_qtrs",
    "wealth_gini_end",
    "top1_wealth_share_end_pct",
    "bank_failures_total",
]

ANNUAL_TRAJ_FIELDS: List[str] = [
    "famine_cum",
    "supply_famine_cum",
    "entitlement_famine_cum",
    "real_out_pa",
    "real_gdp_essentials_pa",
    "mean_tfp",
    "med_tfp",
    "farm_tfp",
    "le_yrs",
    "souls",
    "warehouse_cover_qtrs",
    "spoil_food_perish_pct",
    "livestock_head",
    "livestock_slaughter_yr_u",
    "livestock_milk_yr_u",
    "heirloom_food_yr_u",
    "heirloom_conv_qtrs_yr",
    "heirloom_rem_qtrs_yr",
    "foraging_yr_u",
    "ffw_yr_u",
    "kin_transfers_yr_cnt",
    "private_charity_yr_k",
    "targeted_relief_yr_k",
    "wealth_gini",
    "top1_wealth_share_pct",
    "staple_food_price_usd",
    "bank_failures_cum",
]

CHECKPOINT_FIELDS: List[str] = [
    "famine_cum",
    "supply_famine_cum",
    "entitlement_famine_cum",
    "real_out_pa",
    "real_gdp_essentials_pa",
    "mean_tfp",
    "med_tfp",
    "farm_tfp",
    "le_yrs",
    "souls",
    "spoil_food_perish_pct",
    "warehouse_cover_qtrs",
    "livestock_head",
    "wealth_gini",
    "top1_wealth_share_pct",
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


def run_exp11_world(spec: Dict[str, Any]) -> Dict[str, Any]:
    cell_id = str(spec["cell_id"])
    group = str(spec["group"])
    rd_speed_mult = float(spec["rd_speed_mult"])
    init_merchant_grain_qtrs = float(spec["init_merchant_grain_qtrs"])
    enable_v60_livestock = bool(spec["enable_v60_livestock"])
    enable_v60_heirloom = bool(spec["enable_v60_heirloom"])
    enable_v60_cold_chain = bool(spec["enable_v60_cold_chain"])
    enable_v60_social_forage = bool(spec["enable_v60_social_forage"])
    enable_targeted_food_relief = bool(spec["enable_targeted_food_relief"])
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
            rd_speed_mult=rd_speed_mult,
            use_bea_depreciation=True,
            enable_grain_futures=True,
            enable_deep_futures=True,
            enable_going_concern_ma=True,
            enable_dynamic_banking=True,
            init_banks=4,
            enable_smooth_fiscal_school=True,
            enable_gig_clearing=True,
            enable_organic_dynamics=True,
            init_adults=1000,
            init_merchant_grain_qtrs=init_merchant_grain_qtrs,
            enable_v60_livestock=enable_v60_livestock,
            enable_v60_heirloom=enable_v60_heirloom,
            enable_v60_cold_chain=enable_v60_cold_chain,
            enable_v60_social_forage=enable_v60_social_forage,
            enable_targeted_food_relief=enable_targeted_food_relief,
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
            rd_speed_mult=rd_speed_mult,
            use_bea_depreciation=True,
            enable_grain_futures=True,
            enable_deep_futures=True,
            enable_going_concern_ma=True,
            enable_dynamic_banking=True,
            enable_smooth_fiscal_school=True,
            enable_gig_clearing=True,
            enable_organic_dynamics=True,
            enable_v60_livestock=enable_v60_livestock,
            enable_v60_heirloom=enable_v60_heirloom,
            enable_v60_cold_chain=enable_v60_cold_chain,
            enable_v60_social_forage=enable_v60_social_forage,
            enable_targeted_food_relief=enable_targeted_food_relief,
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
        famine_y1_20 = 0
        famine_y21_100 = 0
        supply_famine_y1_20 = 0
        supply_famine_y21_100 = 0
        entitlement_famine_y1_20 = 0
        entitlement_famine_y21_100 = 0
        raw_supply_shortage_qtrs = 0
        decade_fam_tot = [0] * 10
        decade_fam_sup = [0] * 10
        decade_fam_ent = [0] * 10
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
        wh_cover_y1_20_q: List[float] = []
        fut_backlog_q: List[float] = []
        markups_pos_q: List[float] = []
        merch_profit_tot_k = 0.0

        # v6.0 agro-ecosystem accumulators
        spoil_perish_q: List[float] = []
        herd_q: List[float] = []
        slaughter_tot_u = 0.0
        milk_tot_u = 0.0
        feed_div_tot_u = 0.0
        wool_rev_tot_k = 0.0
        heir_food_tot_u = 0.0
        heir_conv_qtrs = 0
        heir_rem_qtrs = 0
        forage_tot_u = 0.0
        forage_adults_q: List[float] = []
        ffw_tot_u = 0.0
        ffw_workers_q: List[float] = []
        kin_tot_cnt = 0
        charity_tot_k = 0.0
        relief_tot_k = 0.0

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
            "spoil_food_perish_pct": [],
            "livestock_head": [],
            "staple_food_price_usd": [],
        }
        yr_sum = {
            "livestock_slaughter_yr_u": 0.0,
            "livestock_milk_yr_u": 0.0,
            "heirloom_food_yr_u": 0.0,
            "heirloom_conv_qtrs_yr": 0.0,
            "heirloom_rem_qtrs_yr": 0.0,
            "foraging_yr_u": 0.0,
            "ffw_yr_u": 0.0,
            "kin_transfers_yr_cnt": 0.0,
            "private_charity_yr_k": 0.0,
            "targeted_relief_yr_k": 0.0,
        }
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
            dec_idx = min(9, (q - 1) // 40)
            if mean_nutr < 0.85:
                famine_quarters += 1
                decade_fam_tot[dec_idx] += 1
                if q <= 80:
                    famine_y1_20 += 1
                else:
                    famine_y21_100 += 1
                if sup_flag:
                    supply_famine_quarters += 1
                    decade_fam_sup[dec_idx] += 1
                    if q <= 80:
                        supply_famine_y1_20 += 1
                    else:
                        supply_famine_y21_100 += 1
                else:
                    entitlement_famine_quarters += 1
                    decade_fam_ent[dec_idx] += 1
                    if q <= 80:
                        entitlement_famine_y1_20 += 1
                    else:
                        entitlement_famine_y21_100 += 1

            firm_liq_total += int(diag.get("firm_liquidations", 0))

            wh_cov = float(diag.get("merchant_grain_qtrs_cover", 0.0))
            bklog_u = float(diag.get("futures_open_backlog_u", 0.0))
            mkup_q = float(diag.get("merchant_grain_sell_markup", 0.0))
            mprof_k = float(diag.get("merchant_grain_profit_k", 0.0))
            wh_cover_q.append(wh_cov)
            if q <= 80:
                wh_cover_y1_20_q.append(wh_cov)
            fut_backlog_q.append(bklog_u)
            if mkup_q > 0.0:
                markups_pos_q.append(mkup_q)
            merch_profit_tot_k += mprof_k

            sp_p = float(diag.get("spoil_food_perish_pct", 25.0))
            hd_q = float(diag.get("livestock_total_head", 0.0))
            sl_q = float(diag.get("livestock_slaughter_meat_u", 0.0))
            mk_q = float(diag.get("livestock_milk_u", 0.0))
            fd_q = float(diag.get("feed_grain_diverted_u", 0.0))
            wl_q = float(diag.get("wool_rev_k", 0.0))
            hr_q = float(diag.get("heirloom_food_u", 0.0))
            hc_q = 1 if int(diag.get("heirloom_converted_farms", 0)) > 0 else 0
            hrm_q = 1 if int(diag.get("heirloom_remediating_farms", 0)) > 0 else 0
            fg_q = float(diag.get("foraging_food_u", 0.0))
            fga_q = float(diag.get("foraging_adults_cnt", 0))
            ffw_q = float(diag.get("ffw_food_u", 0.0))
            ffww_q = float(diag.get("ffw_workers_cnt", 0))
            kin_q = int(diag.get("kin_food_transfers_cnt", 0))
            ch_q = float(diag.get("private_charity_k", 0.0))
            rel_q = float(diag.get("targeted_food_relief_k", 0.0))

            spoil_perish_q.append(sp_p)
            herd_q.append(hd_q)
            slaughter_tot_u += sl_q
            milk_tot_u += mk_q
            feed_div_tot_u += fd_q
            wool_rev_tot_k += wl_q
            heir_food_tot_u += hr_q
            heir_conv_qtrs += hc_q
            heir_rem_qtrs += hrm_q
            forage_tot_u += fg_q
            forage_adults_q.append(fga_q)
            ffw_tot_u += ffw_q
            ffw_workers_q.append(ffww_q)
            kin_tot_cnt += kin_q
            charity_tot_k += ch_q
            relief_tot_k += rel_q

            med_tfp_now = float(state["med_frontier_tfp"])
            mean_tfp_now = float(state["economy_mean_tfp"])
            farm_tfp_now = 1.0 + sim.intra_frontier["FOOD"] + sim.pub_cross_base["FOOD"]

            yr_buf["real_out_pa"].append(real_out_pa)
            yr_buf["real_gdp_essentials_pa"].append(real_ess_pa)
            yr_buf["warehouse_cover_qtrs"].append(wh_cov)
            yr_buf["spoil_food_perish_pct"].append(sp_p)
            yr_buf["livestock_head"].append(hd_q)
            yr_buf["staple_food_price_usd"].append(staple_fp_now)

            yr_sum["livestock_slaughter_yr_u"] += sl_q
            yr_sum["livestock_milk_yr_u"] += mk_q
            yr_sum["heirloom_food_yr_u"] += hr_q
            yr_sum["heirloom_conv_qtrs_yr"] += hc_q
            yr_sum["heirloom_rem_qtrs_yr"] += hrm_q
            yr_sum["foraging_yr_u"] += fg_q
            yr_sum["ffw_yr_u"] += ffw_q
            yr_sum["kin_transfers_yr_cnt"] += kin_q
            yr_sum["private_charity_yr_k"] += ch_q
            yr_sum["targeted_relief_yr_k"] += rel_q

            if q >= tail_start_q:
                tail_cpi_gdp_pa.append(cpi_gdp_pa)
                tail_real_out_pa.append(real_out_pa)
                tail_real_ess_pa.append(real_ess_pa)
                tail_food_gdp_pa.append(food_gdp_pa)
                tail_homes_gdp_pa.append(homes_gdp_pa)
                tail_pub_debt_gdp.append(pub_gdp_now)
                tail_own.append(own_pct_now)

            if q % 4 == 0:
                if alive_c:
                    le_now = compute_period_life_expectancy_yrs(
                        alive_c,
                        med_frontier_tfp=med_tfp_now,
                        med_coverage=float(getattr(sim, "last_med_coverage", 1.0)),
                    )
                else:
                    le_now = 18.0
                last_le_yr = le_now
                annual_le_samples.append(le_now)
                gini_now, top1_now, top10_now = _compute_wealth_stats(sim, alive_c)
                annual_gini_samples.append(gini_now)
                annual_top1_samples.append(top1_now)
                annual_top10_samples.append(top10_now)

                ro_yr = statistics.mean(yr_buf["real_out_pa"])
                re_yr = statistics.mean(yr_buf["real_gdp_essentials_pa"])
                wh_yr = statistics.mean(yr_buf["warehouse_cover_qtrs"])
                sp_yr = statistics.mean(yr_buf["spoil_food_perish_pct"])
                hd_yr = statistics.mean(yr_buf["livestock_head"])
                fp_yr = statistics.mean(yr_buf["staple_food_price_usd"])

                traj_annual["famine_cum"].append(float(famine_quarters))
                traj_annual["supply_famine_cum"].append(float(supply_famine_quarters))
                traj_annual["entitlement_famine_cum"].append(float(entitlement_famine_quarters))
                traj_annual["real_out_pa"].append(round(_safe_float(ro_yr), 2))
                traj_annual["real_gdp_essentials_pa"].append(round(_safe_float(re_yr), 2))
                traj_annual["mean_tfp"].append(round(_safe_float(mean_tfp_now), 4))
                traj_annual["med_tfp"].append(round(_safe_float(med_tfp_now), 4))
                traj_annual["farm_tfp"].append(round(_safe_float(farm_tfp_now), 4))
                traj_annual["le_yrs"].append(round(_safe_float(le_now), 2))
                traj_annual["souls"].append(float(n_souls))
                traj_annual["warehouse_cover_qtrs"].append(round(_safe_float(wh_yr), 3))
                traj_annual["spoil_food_perish_pct"].append(round(_safe_float(sp_yr), 2))
                traj_annual["livestock_head"].append(round(_safe_float(hd_yr), 1))
                traj_annual["livestock_slaughter_yr_u"].append(round(_safe_float(yr_sum["livestock_slaughter_yr_u"]), 1))
                traj_annual["livestock_milk_yr_u"].append(round(_safe_float(yr_sum["livestock_milk_yr_u"]), 1))
                traj_annual["heirloom_food_yr_u"].append(round(_safe_float(yr_sum["heirloom_food_yr_u"]), 1))
                traj_annual["heirloom_conv_qtrs_yr"].append(float(yr_sum["heirloom_conv_qtrs_yr"]))
                traj_annual["heirloom_rem_qtrs_yr"].append(float(yr_sum["heirloom_rem_qtrs_yr"]))
                traj_annual["foraging_yr_u"].append(round(_safe_float(yr_sum["foraging_yr_u"]), 1))
                traj_annual["ffw_yr_u"].append(round(_safe_float(yr_sum["ffw_yr_u"]), 1))
                traj_annual["kin_transfers_yr_cnt"].append(float(yr_sum["kin_transfers_yr_cnt"]))
                traj_annual["private_charity_yr_k"].append(round(_safe_float(yr_sum["private_charity_yr_k"]), 2))
                traj_annual["targeted_relief_yr_k"].append(round(_safe_float(yr_sum["targeted_relief_yr_k"]), 2))
                traj_annual["wealth_gini"].append(round(_safe_float(gini_now), 4))
                traj_annual["top1_wealth_share_pct"].append(round(_safe_float(top1_now), 2))
                traj_annual["staple_food_price_usd"].append(round(_safe_float(fp_yr), 2))
                traj_annual["bank_failures_cum"].append(float(diag.get("bank_failures_cum", 0)))

                if q in CHECKPOINT_QUARTERS:
                    checkpoints[f"Y{q // 4}"] = {
                        "famine_cum": float(famine_quarters),
                        "supply_famine_cum": float(supply_famine_quarters),
                        "entitlement_famine_cum": float(entitlement_famine_quarters),
                        "real_out_pa": round(_safe_float(ro_yr), 2),
                        "real_gdp_essentials_pa": round(_safe_float(re_yr), 2),
                        "mean_tfp": round(_safe_float(mean_tfp_now), 4),
                        "med_tfp": round(_safe_float(med_tfp_now), 4),
                        "farm_tfp": round(_safe_float(farm_tfp_now), 4),
                        "le_yrs": round(_safe_float(le_now), 2),
                        "souls": float(n_souls),
                        "spoil_food_perish_pct": round(_safe_float(sp_yr), 2),
                        "warehouse_cover_qtrs": round(_safe_float(wh_yr), 3),
                        "livestock_head": round(_safe_float(hd_yr), 1),
                        "wealth_gini": round(_safe_float(gini_now), 4),
                        "top1_wealth_share_pct": round(_safe_float(top1_now), 2),
                    }

                for k_buf in yr_buf:
                    yr_buf[k_buf].clear()
                for k_s in yr_sum:
                    yr_sum[k_s] = 0.0

        final_alive = [c for c in sim.citizens.values() if c.alive]
        adults_end = len(final_alive)
        souls_end = adults_end + sum(len(c.dependents_qtrs) for c in final_alive)
        pop_growth_pct = 100.0 * (souls_end - souls_start) / max(1, souls_start)

        mean_tfp_end = float(last_state.get("economy_mean_tfp", 1.0))
        med_frontier_tfp_end = float(last_state.get("med_frontier_tfp", 1.0))
        farm_frontier_tfp_end = 1.0 + sim.intra_frontier["FOOD"] + sim.pub_cross_base["FOOD"]

        fp_yoy = [
            100.0 * ((staple_food_p_q[i] / max(1e-6, staple_food_p_q[i - 4])) - 1.0)
            for i in range(4, len(staple_food_p_q))
        ]
        food_price_yoy_std_pct = statistics.stdev(fp_yoy) if len(fp_yoy) >= 2 else 0.0

        ro_yoy = [
            100.0 * ((real_out_pa_q[i] / max(1e-6, real_out_pa_q[i - 4])) - 1.0)
            for i in range(4, len(real_out_pa_q))
        ]
        real_out_pa_yoy_std_pct = statistics.stdev(ro_yoy) if len(ro_yoy) >= 2 else 0.0

        cpi_end = max(1e-6, float(sim.price_index))
        horizon_yrs = quarters / 4.0
        cpi_inflation_cagr_pct = 100.0 * ((cpi_end / cpi_start) ** (1.0 / max(1.0, horizon_yrs)) - 1.0)
        ngdp_end_k = max(1e-6, float(last_diag.get("ngdp_ann_k", ngdp_q4_k or 1.0)))
        ngdp_cagr_pct = (
            100.0 * ((ngdp_end_k / ngdp_q4_k) ** (1.0 / max(1.0, horizon_yrs - 1.0)) - 1.0)
            if ngdp_q4_k > 0.0 and horizon_yrs > 1.0
            else 0.0
        )

        le_end_yrs = last_le_yr
        le_median_yrs = statistics.median(annual_le_samples) if annual_le_samples else le_end_yrs
        le_max_yrs = max(annual_le_samples) if annual_le_samples else le_end_yrs

        wealth_gini_end = annual_gini_samples[-1] if annual_gini_samples else 0.0
        wealth_gini_avg = statistics.mean(annual_gini_samples) if annual_gini_samples else 0.0
        top1_end = annual_top1_samples[-1] if annual_top1_samples else 0.0
        top1_avg = statistics.mean(annual_top1_samples) if annual_top1_samples else 0.0
        top10_end = annual_top10_samples[-1] if annual_top10_samples else 0.0

        metrics: Dict[str, Any] = {
            "famine_quarters": int(famine_quarters),
            "supply_famine_quarters": int(supply_famine_quarters),
            "entitlement_famine_quarters": int(entitlement_famine_quarters),
            "famine_y1_20": int(famine_y1_20),
            "famine_y21_100": int(famine_y21_100),
            "supply_famine_y1_20": int(supply_famine_y1_20),
            "supply_famine_y21_100": int(supply_famine_y21_100),
            "entitlement_famine_y1_20": int(entitlement_famine_y1_20),
            "entitlement_famine_y21_100": int(entitlement_famine_y21_100),
            "raw_supply_shortage_qtrs": int(raw_supply_shortage_qtrs),
            "food_price_yoy_std_pct": round(_safe_float(food_price_yoy_std_pct), 2),
            "real_out_pa_yoy_std_pct": round(_safe_float(real_out_pa_yoy_std_pct), 2),
            "mean_tfp_end": round(_safe_float(mean_tfp_end), 4),
            "med_frontier_tfp_end": round(_safe_float(med_frontier_tfp_end), 4),
            "farm_frontier_tfp_end": round(_safe_float(farm_frontier_tfp_end), 4),
            "cpi_real_gdp_per_adult_end": round(_safe_float(statistics.mean(tail_cpi_gdp_pa) if tail_cpi_gdp_pa else 0.0), 2),
            "cpi_real_gdp_per_adult_avg": round(_safe_float(statistics.mean(cpi_gdp_pa_q) if cpi_gdp_pa_q else 0.0), 2),
            "real_output_per_adult_end": round(_safe_float(statistics.mean(tail_real_out_pa) if tail_real_out_pa else 0.0), 2),
            "real_output_per_adult_avg": round(_safe_float(statistics.mean(real_out_pa_q) if real_out_pa_q else 0.0), 2),
            "real_gdp_essentials_pa_end": round(_safe_float(statistics.mean(tail_real_ess_pa) if tail_real_ess_pa else 0.0), 2),
            "real_gdp_essentials_pa_avg": round(_safe_float(statistics.mean(real_ess_pa_q) if real_ess_pa_q else 0.0), 2),
            "gdp_in_staple_food_pa_end": round(_safe_float(statistics.mean(tail_food_gdp_pa) if tail_food_gdp_pa else 0.0), 2),
            "gdp_in_homes_pa_end": round(_safe_float(statistics.mean(tail_homes_gdp_pa) if tail_homes_gdp_pa else 0.0), 4),
            "le_end_yrs": round(_safe_float(le_end_yrs), 2),
            "le_median_yrs": round(_safe_float(le_median_yrs), 2),
            "le_max_yrs": round(_safe_float(le_max_yrs), 2),
            "souls_start": int(souls_start),
            "souls_end": int(souls_end),
            "souls_max": int(souls_max),
            "adults_end": int(adults_end),
            "pop_growth_pct": round(_safe_float(pop_growth_pct), 2),
            "births_total": int(births_total),
            "deaths_total": int(deaths_total),
            "spoil_food_perish_end_pct": round(_safe_float(spoil_perish_q[-1] if spoil_perish_q else 25.0), 2),
            "spoil_food_perish_avg_pct": round(_safe_float(statistics.mean(spoil_perish_q) if spoil_perish_q else 25.0), 2),
            "livestock_head_avg": round(_safe_float(statistics.mean(herd_q) if herd_q else 0.0), 1),
            "livestock_head_end": round(_safe_float(herd_q[-1] if herd_q else 0.0), 1),
            "livestock_slaughter_total_u": round(_safe_float(slaughter_tot_u), 1),
            "livestock_milk_total_u": round(_safe_float(milk_tot_u), 1),
            "feed_grain_diverted_total_u": round(_safe_float(feed_div_tot_u), 1),
            "wool_rev_total_k": round(_safe_float(wool_rev_tot_k), 2),
            "heirloom_food_total_u": round(_safe_float(heir_food_tot_u), 1),
            "heirloom_price_end_usd": round(_safe_float(float(last_diag.get("heirloom_price_usd", 0.0))), 2),
            "heirloom_converted_qtrs": int(heir_conv_qtrs),
            "heirloom_remediating_qtrs": int(heir_rem_qtrs),
            "foraging_food_total_u": round(_safe_float(forage_tot_u), 1),
            "foraging_adults_avg": round(_safe_float(statistics.mean(forage_adults_q) if forage_adults_q else 0.0), 2),
            "ffw_food_total_u": round(_safe_float(ffw_tot_u), 1),
            "ffw_workers_avg": round(_safe_float(statistics.mean(ffw_workers_q) if ffw_workers_q else 0.0), 2),
            "kin_transfers_total_cnt": int(kin_tot_cnt),
            "private_charity_total_k": round(_safe_float(charity_tot_k), 2),
            "targeted_food_relief_total_k": round(_safe_float(relief_tot_k), 2),
            "warehouse_cover_avg_qtrs": round(_safe_float(statistics.mean(wh_cover_q) if wh_cover_q else 0.0), 3),
            "warehouse_cover_y1_20_qtrs": round(_safe_float(statistics.mean(wh_cover_y1_20_q) if wh_cover_y1_20_q else 0.0), 3),
            "warehouse_cover_end_qtrs": round(_safe_float(wh_cover_q[-1] if wh_cover_q else 0.0), 3),
            "futures_backlog_avg_u": round(_safe_float(statistics.mean(fut_backlog_q) if fut_backlog_q else 0.0), 1),
            "scarcity_markup_avg": round(_safe_float(statistics.mean(markups_pos_q) if markups_pos_q else 0.0), 3),
            "merchant_grain_profit_total_k": round(_safe_float(merch_profit_tot_k), 2),
            "cultivated_land_end": round(_safe_float(float(last_diag.get("cultivated_land_parcels", 1000.0))), 1),
            "wealth_gini_end": round(_safe_float(wealth_gini_end), 4),
            "wealth_gini_avg": round(_safe_float(wealth_gini_avg), 4),
            "top1_wealth_share_end_pct": round(_safe_float(top1_end), 2),
            "top1_wealth_share_avg_pct": round(_safe_float(top1_avg), 2),
            "top10_wealth_share_end_pct": round(_safe_float(top10_end), 2),
            "homeownership_end_pct": round(_safe_float(statistics.mean(tail_own) if tail_own else 0.0), 2),
            "unemp_rate_avg_pct": round(_safe_float(statistics.mean(unemp_rate_q) if unemp_rate_q else 0.0), 2),
            "active_banks_end": int(last_diag.get("active_banks_cnt", 4)),
            "bank_failures_total": int(last_diag.get("bank_failures_cum", 0)),
            "active_firms_end": int(last_diag.get("active_firms", 0)),
            "firm_liquidations_total": int(firm_liq_total),
            "pub_debt_gdp_end_pct": round(_safe_float(statistics.mean(tail_pub_debt_gdp) if tail_pub_debt_gdp else 0.0), 2),
            "cpi_inflation_cagr_pct": round(_safe_float(cpi_inflation_cagr_pct), 2),
            "ngdp_cagr_pct": round(_safe_float(ngdp_cagr_pct), 2),
            "policy_rate_avg_pct": round(_safe_float(statistics.mean(pol_rate_q) if pol_rate_q else 0.0), 2),
            "total_tx": int(sim.ledger.tx_seq),
            "max_sfc_drift_cents": int(max_sfc_drift_cents),
            "nan_inf_count": int(nan_inf_count),
            "zombie_bank_qtrs": int(zombie_bank_qtrs),
            "ghost_zombie_qtrs": int(ghost_zombie_qtrs),
        }

        return {
            "ok": True,
            "error": None,
            "elapsed_sec": round(time.perf_counter() - t0, 2),
            "cell_id": cell_id,
            "group": group,
            "world_seed": world_seed,
            "nat_seed": nat_seed,
            "rd_speed_mult": rd_speed_mult,
            "metrics": metrics,
            "decade_famines": {
                "total": decade_fam_tot,
                "supply": decade_fam_sup,
                "entitlement": decade_fam_ent,
            },
            "checkpoints": checkpoints,
            "traj_annual": traj_annual,
        }
    except Exception as exc:
        import traceback
        return {
            "ok": False,
            "error": f"{type(exc).__name__}: {exc}",
            "traceback": traceback.format_exc(),
            "elapsed_sec": round(time.perf_counter() - t0, 2),
            "cell_id": cell_id,
            "group": group,
            "world_seed": world_seed,
            "nat_seed": nat_seed,
            "rd_speed_mult": rd_speed_mult,
        }


def aggregate_cell(spec: Dict[str, Any], worlds: List[Dict[str, Any]]) -> Dict[str, Any]:
    ok_w = [w for w in worlds if w.get("ok")]
    mean_d: Dict[str, float] = {}
    med_d: Dict[str, float] = {}
    std_d: Dict[str, float] = {}
    for k in METRIC_KEYS:
        vals = [float(w["metrics"][k]) for w in ok_w]
        if vals:
            mean_d[k] = round(statistics.mean(vals), 4)
            med_d[k] = round(statistics.median(vals), 4)
            std_d[k] = round(statistics.stdev(vals), 4) if len(vals) >= 2 else 0.0
        else:
            mean_d[k] = med_d[k] = std_d[k] = 0.0

    # Decade-by-decade mean famines
    dec_mean = {
        k_d: [
            round(statistics.mean([w["decade_famines"][k_d][i] for w in ok_w]), 2) if ok_w else 0.0
            for i in range(10)
        ]
        for k_d in ("total", "supply", "entitlement")
    }

    # Annual trajectory mean & per-seed
    traj_mean: Dict[str, List[float]] = {}
    traj_seeds: Dict[str, Dict[str, List[float]]] = {}
    if ok_w:
        n_yrs = len(ok_w[0]["traj_annual"][ANNUAL_TRAJ_FIELDS[0]])
        for f_k in ANNUAL_TRAJ_FIELDS:
            traj_mean[f_k] = [
                round(statistics.mean([w["traj_annual"][f_k][i] for w in ok_w]), 4)
                for i in range(n_yrs)
            ]
        for w in sorted(ok_w, key=lambda x: x["world_seed"]):
            traj_seeds[str(w["world_seed"])] = w["traj_annual"]

    cp_mean: Dict[str, Dict[str, float]] = {}
    for q_cp in CHECKPOINT_QUARTERS:
        ck = f"Y{q_cp // 4}"
        cp_mean[ck] = {}
        for f_k in CHECKPOINT_FIELDS:
            vals = [float(w["checkpoints"][ck][f_k]) for w in ok_w if ck in w.get("checkpoints", {})]
            cp_mean[ck][f_k] = round(statistics.mean(vals), 4) if vals else 0.0

    return {
        "cell_id": spec["cell_id"],
        "group": spec["group"],
        "short_label": spec["short_label"],
        "label": spec["label"],
        "color": spec["color"],
        "rd_speed_mult": spec["rd_speed_mult"],
        "init_merchant_grain_qtrs": spec["init_merchant_grain_qtrs"],
        "enable_v60_livestock": spec["enable_v60_livestock"],
        "enable_v60_heirloom": spec["enable_v60_heirloom"],
        "enable_v60_cold_chain": spec["enable_v60_cold_chain"],
        "enable_v60_social_forage": spec["enable_v60_social_forage"],
        "enable_targeted_food_relief": spec["enable_targeted_food_relief"],
        "seeds": spec["seeds"],
        "n_worlds": len(worlds),
        "n_ok": len(ok_w),
        "mean": mean_d,
        "median": med_d,
        "std": std_d,
        "decade_famines_mean": dec_mean,
        "checkpoints_mean": cp_mean,
        "traj_annual_mean": traj_mean,
        "traj_annual_seeds": traj_seeds,
    }


def compute_paired_comparisons(worlds_by_cell: Dict[str, List[Dict[str, Any]]]) -> Dict[str, Any]:
    pairs = [
        ("V1_vs_V0", "V1_livestock_feed", "V0_v510_ctrl"),
        ("V2_vs_V0", "V2_heirloom_cold", "V0_v510_ctrl"),
        ("V3_vs_V0", "V3_kin_forage_ffw", "V0_v510_ctrl"),
        ("V4_vs_V0", "V4_v60_all", "V0_v510_ctrl"),
        ("V5_vs_V0", "V5_v60_plus_relief", "V0_v510_ctrl"),
        ("V6_vs_V0", "V6_v60_rd05", "V0_v510_ctrl"),
        ("V7_vs_V0", "V7_v60_rd20", "V0_v510_ctrl"),
        ("V5_vs_V4", "V5_v60_plus_relief", "V4_v60_all"),
        ("V6_vs_V4", "V6_v60_rd05", "V4_v60_all"),
        ("V7_vs_V4", "V7_v60_rd20", "V4_v60_all"),
    ]
    out: Dict[str, Any] = {}
    for pid, cid_a, cid_b in pairs:
        wa = {w["world_seed"]: w for w in worlds_by_cell.get(cid_a, []) if w.get("ok")}
        wb = {w["world_seed"]: w for w in worlds_by_cell.get(cid_b, []) if w.get("ok")}
        common_seeds = sorted(set(wa.keys()) & set(wb.keys()))
        comp_m: Dict[str, Any] = {}
        for mk in STAT_METRICS:
            diffs = [float(wa[s]["metrics"][mk]) - float(wb[s]["metrics"][mk]) for s in common_seeds]
            if len(diffs) >= 2:
                comp_m[mk] = paired_ttest(diffs)
            else:
                comp_m[mk] = {"mean_diff": 0.0, "t_stat": 0.0, "p_value": 1.0, "n": len(diffs)}
        out[pid] = {
            "treatment": cid_a,
            "control": cid_b,
            "seeds": common_seeds,
            "metrics": comp_m,
        }
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description="Experiment 11: v6.0 Famine Resilience & Calibrated R&D (24 Century Worlds)")
    parser.add_argument("--workers", type=int, default=min(12, os.cpu_count() or 4))
    parser.add_argument("--quarters", type=int, default=HORIZON_QUARTERS)
    parser.add_argument("--out-json", type=str, default="results/exp11_v60_famine_resilience.json")
    args = parser.parse_args()

    t_start = time.perf_counter()
    jobs: List[Dict[str, Any]] = []
    # Launch heavier high-R&D jobs first so all workers stay evenly saturated!
    ordered_specs = sorted(CELLS_SPEC, key=lambda c: (-float(c["rd_speed_mult"]), c["cell_id"]))
    for sp in ordered_specs:
        for seed in sp["seeds"]:
            job = dict(sp)
            job["world_seed"] = seed
            job["nat_seed"] = 90_000 + seed
            job["quarters"] = int(args.quarters)
            jobs.append(job)

    print(
        f"Launching Experiment 11 (v6.0 Famine Resilience & Calibrated R&D): "
        f"{len(jobs)} worlds ({len(CELLS_SPEC)} cells x {len(MATCHED_SEEDS)} matched seeds x {args.quarters}q) "
        f"on {args.workers} workers...",
        flush=True,
    )

    results: List[Dict[str, Any]] = []
    with ProcessPoolExecutor(max_workers=max(1, int(args.workers))) as ex:
        for i, res in enumerate(ex.map(run_exp11_world, jobs), 1):
            results.append(res)
            if res.get("ok"):
                m = res["metrics"]
                print(
                    f"  [{i:2d}/{len(jobs)}] {res['cell_id']:18s} s={res['world_seed']} "
                    f"({res['elapsed_sec']:5.1f}s) | fam={m['famine_quarters']:3d} "
                    f"(sup={m['supply_famine_quarters']:2d}, ent={m['entitlement_famine_quarters']:2d}, "
                    f"Y21-100={m['famine_y21_100']:2d}) | tfp={m['mean_tfp_end']:.2f} "
                    f"med={m['med_frontier_tfp_end']:.2f} LE={m['le_end_yrs']:.1f} "
                    f"souls={m['souls_end']:5d} sp={m['spoil_food_perish_end_pct']:.1f}% "
                    f"drift={m['max_sfc_drift_cents']}",
                    flush=True,
                )
            else:
                print(
                    f"  [{i:2d}/{len(jobs)}] FAIL {res['cell_id']} s={res['world_seed']}: {res.get('error')}",
                    flush=True,
                )

    worlds_by_cell: Dict[str, List[Dict[str, Any]]] = {sp["cell_id"]: [] for sp in CELLS_SPEC}
    for r in results:
        worlds_by_cell[r["cell_id"]].append(r)

    cells_out: Dict[str, Any] = {}
    for sp in CELLS_SPEC:
        cells_out[sp["cell_id"]] = aggregate_cell(sp, worlds_by_cell[sp["cell_id"]])

    stats_out = compute_paired_comparisons(worlds_by_cell)

    n_ok = sum(1 for r in results if r.get("ok"))
    n_fail = len(results) - n_ok
    max_drift = max((int(r["metrics"]["max_sfc_drift_cents"]) for r in results if r.get("ok")), default=0)
    tot_nan = sum(int(r["metrics"]["nan_inf_count"]) for r in results if r.get("ok"))
    tot_zb = sum(int(r["metrics"]["zombie_bank_qtrs"]) for r in results if r.get("ok"))
    tot_gz = sum(int(r["metrics"]["ghost_zombie_qtrs"]) for r in results if r.get("ok"))
    tot_tx = sum(int(r["metrics"]["total_tx"]) for r in results if r.get("ok"))

    payload = {
        "meta": {
            "experiment": "Experiment 11 — v6.0 Calibrated R&D + Complete Natural Food-Resilience Agro-Ecosystem",
            "version": "v6.0",
            "horizon_years": args.quarters // 4,
            "horizon_quarters": int(args.quarters),
            "n_cells": len(CELLS_SPEC),
            "n_worlds": len(results),
            "n_ok": n_ok,
            "n_fail": n_fail,
            "matched_seeds": MATCHED_SEEDS,
            "elapsed_sec": round(time.perf_counter() - t_start, 2),
            "integrity": {
                "crashes": n_fail,
                "max_sfc_drift_cents": max_drift,
                "nan_inf_count": tot_nan,
                "zombie_bank_qtrs": tot_zb,
                "ghost_zombie_qtrs": tot_gz,
                "total_tx": tot_tx,
            },
        },
        "cell_order": [sp["cell_id"] for sp in CELLS_SPEC],
        "cells": cells_out,
        "stats": stats_out,
        "worlds": [
            {k: v for k, v in r.items() if k != "traj_annual"}
            for r in results
        ],
    }

    out_path = Path(args.out_json)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2)

    print("\n=== EXPERIMENT 11 SUMMARY TABLE (MEAN ACROSS 3 MATCHED CENTURY WORLDS) ===")
    print(
        f"{'Cell':18s} | {'Fam(S/E)':11s} | {'Y1-20':5s} {'Y21+':5s} | "
        f"{'TFP':5s} {'Med':5s} {'Farm':5s} | {'LE':5s} {'Souls':6s} | "
        f"{'Spoil':5s} {'Herd':5s} {'Slaug':6s} {'Heir':6s} {'Wh':4s} | {'Gini':5s} {'Top1':5s} {'BkF':4s}"
    )
    print("-" * 130)
    for cid in payload["cell_order"]:
        m = cells_out[cid]["mean"]
        print(
            f"{cid:18s} | {m['famine_quarters']:4.1f}({m['supply_famine_quarters']:3.1f}/{m['entitlement_famine_quarters']:3.1f}) | "
            f"{m['famine_y1_20']:5.1f} {m['famine_y21_100']:5.1f} | "
            f"{m['mean_tfp_end']:5.2f} {m['med_frontier_tfp_end']:5.2f} {m['farm_frontier_tfp_end']:5.2f} | "
            f"{m['le_end_yrs']:5.1f} {m['souls_end']:6.0f} | "
            f"{m['spoil_food_perish_end_pct']:4.1f}% {m['livestock_head_avg']:5.0f} {m['livestock_slaughter_total_u']:6.0f} "
            f"{m['heirloom_food_total_u']:6.0f} {m['warehouse_cover_avg_qtrs']:4.2f} | "
            f"{m['wealth_gini_end']:5.3f} {m['top1_wealth_share_end_pct']:4.1f}% {m['bank_failures_total']:4.1f}"
        )
    print(
        f"\nIntegrity: {n_ok}/{len(results)} OK, crashes={n_fail}, max_drift=${max_drift/100:.2f}, "
        f"nan_inf={tot_nan}, zombie_banks={tot_zb}, ghost_zombies={tot_gz}, total_tx={tot_tx:,}"
    )
    print(f"Saved -> {out_path} in {payload['meta']['elapsed_sec']}s")


if __name__ == "__main__":
    main()
