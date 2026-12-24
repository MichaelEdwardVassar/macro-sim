"""
run_rent_evasion_experiment.py
Experiment 12 — 27-World 100-Year (400-Quarter) Landlord Rent Tax Cheating vs.
Flat Tax Study (Clean v6.0 without Omniscient Private Charity).

Design (9 Policy Cells x 3 Matched Seeds {101, 202, 303} = 27 Paired Century Worlds = 10,800 quarters):
  Common Clean v6.0 baseline across all 27 worlds:
    - Omniscient private charity REMOVED (extended-family parent_id kin sharing intact; private_charity_k == 0.0)
    - Halved cold-chain R&D spoilage slope (0.225, 12%/qtr floor)
    - 100% off-the-books household P2P services & illegal vice
    - rd_speed_mult=1.0, monetary_regime="ngdp_level", monetary_target_pct=4.0,
      init_fed_pct=4.5, reserve_req_pct=10.0, gov_spend_mult=1.00,
      staple_pantry_mult=2.0, food_price_extrapolation=False,
      market_clearing_treasury=True, coupled_spending=True (spending_coupling=1.0),
      fed_backstop=False, pay_ior=False, sterilize_ior=False,
      enable_vice_markets=True, vice_legal=False,
      use_bea_depreciation=True, enable_grain_futures=True, enable_deep_futures=True,
      enable_going_concern_ma=True, enable_dynamic_banking=True, init_banks=4,
      enable_smooth_fiscal_school=True, enable_gig_clearing=True, enable_organic_dynamics=True,
      init_adults=1000, init_merchant_grain_qtrs=0.85,
      enable_v60_livestock=True, enable_v60_heirloom=True,
      enable_v60_cold_chain=True, enable_v60_social_forage=True,
      enable_targeted_food_relief=False, nat_seed = 90000 + world_seed.

  9 Policy Cells:
    1. R0_t35_std_honest   : Tax 35%, Standard Progressive (p=1.0), Honest Rent (evasion=False)
    2. R1_t35_std_cheat    : Tax 35%, Standard Progressive (p=1.0), Rent Cheating ON (evasion=True)
    3. R2_t35_steep_honest : Tax 35%, Steep Progressive (p=2.0), Honest Rent (evasion=False)
    4. R3_t35_steep_cheat  : Tax 35%, Steep Progressive (p=2.0), Rent Cheating ON (evasion=True)
    5. R4_t35_flat_honest  : Tax 35%, Flat Tax (p=0.0), Honest / Source-Withheld (evasion=False)
    6. R5_t35_flat_cheat   : Tax 35%, Flat Tax (p=0.0), Rent Cheating ON (evasion=True)
    7. R6_t55_steep_honest : Tax 55%, Steep Progressive (p=2.0), Honest Rent (evasion=False)
    8. R7_t55_steep_cheat  : Tax 55%, Steep Progressive (p=2.0), Rent Cheating ON (evasion=True)
    9. R8_t55_flat_honest  : Tax 55%, Flat Tax (p=0.0), Honest / Source-Withheld (evasion=False)

Outputs full structured JSON (with 100-year annual trajectories, checkpoints,
full evasion/fiscal/inequality/housing/macro/famine telemetry, and paired t-tests)
-> results/exp12_rent_evasion_flat_tax.json.

Usage:
  .venv/bin/python run_rent_evasion_experiment.py --workers 12 --out-json results/exp12_rent_evasion_flat_tax.json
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

from clean_sfc_v5_0 import ClosedMacroEconomyV50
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
        "cell_id": "R0_t35_std_honest",
        "group": "t35_std",
        "short_label": "R0 · 35% Std Honest",
        "label": "R0 — Tax 35%, Standard Progressive (p=1.0), Honest Rent",
        "color": "#64748b",
        "seeds": MATCHED_SEEDS,
        "top_tax_pct": 35.0,
        "tax_progressivity": 1.0,
        "enable_rent_tax_evasion": False,
    },
    {
        "cell_id": "R1_t35_std_cheat",
        "group": "t35_std",
        "short_label": "R1 · 35% Std Cheat",
        "label": "R1 — Tax 35%, Standard Progressive (p=1.0), Rent Cheating ON",
        "color": "#f59e0b",
        "seeds": MATCHED_SEEDS,
        "top_tax_pct": 35.0,
        "tax_progressivity": 1.0,
        "enable_rent_tax_evasion": True,
    },
    {
        "cell_id": "R2_t35_steep_honest",
        "group": "t35_steep",
        "short_label": "R2 · 35% Steep Honest",
        "label": "R2 — Tax 35%, Steep Progressive (p=2.0), Honest Rent",
        "color": "#38bdf8",
        "seeds": MATCHED_SEEDS,
        "top_tax_pct": 35.0,
        "tax_progressivity": 2.0,
        "enable_rent_tax_evasion": False,
    },
    {
        "cell_id": "R3_t35_steep_cheat",
        "group": "t35_steep",
        "short_label": "R3 · 35% Steep Cheat",
        "label": "R3 — Tax 35%, Steep Progressive (p=2.0), Rent Cheating ON",
        "color": "#ef4444",
        "seeds": MATCHED_SEEDS,
        "top_tax_pct": 35.0,
        "tax_progressivity": 2.0,
        "enable_rent_tax_evasion": True,
    },
    {
        "cell_id": "R4_t35_flat_honest",
        "group": "t35_flat",
        "short_label": "R4 · 35% Flat Honest",
        "label": "R4 — Tax 35%, Flat Tax (p=0.0), Source-Withheld / Honest",
        "color": "#10b981",
        "seeds": MATCHED_SEEDS,
        "top_tax_pct": 35.0,
        "tax_progressivity": 0.0,
        "enable_rent_tax_evasion": False,
    },
    {
        "cell_id": "R5_t35_flat_cheat",
        "group": "t35_flat",
        "short_label": "R5 · 35% Flat Cheat",
        "label": "R5 — Tax 35%, Flat Tax (p=0.0), Rent Cheating ON",
        "color": "#14b8a6",
        "seeds": MATCHED_SEEDS,
        "top_tax_pct": 35.0,
        "tax_progressivity": 0.0,
        "enable_rent_tax_evasion": True,
    },
    {
        "cell_id": "R6_t55_steep_honest",
        "group": "t55_steep",
        "short_label": "R6 · 55% Steep Honest",
        "label": "R6 — Tax 55%, Steep Progressive (p=2.0), Honest Rent",
        "color": "#8b5cf6",
        "seeds": MATCHED_SEEDS,
        "top_tax_pct": 55.0,
        "tax_progressivity": 2.0,
        "enable_rent_tax_evasion": False,
    },
    {
        "cell_id": "R7_t55_steep_cheat",
        "group": "t55_steep",
        "short_label": "R7 · 55% Steep Cheat",
        "label": "R7 — Tax 55%, Steep Progressive (p=2.0), Rent Cheating ON",
        "color": "#ec4899",
        "seeds": MATCHED_SEEDS,
        "top_tax_pct": 55.0,
        "tax_progressivity": 2.0,
        "enable_rent_tax_evasion": True,
    },
    {
        "cell_id": "R8_t55_flat_honest",
        "group": "t55_flat",
        "short_label": "R8 · 55% Flat Honest",
        "label": "R8 — Tax 55%, Flat Tax (p=0.0), Source-Withheld / Honest",
        "color": "#22c55e",
        "seeds": MATCHED_SEEDS,
        "top_tax_pct": 55.0,
        "tax_progressivity": 0.0,
        "enable_rent_tax_evasion": False,
    },
]

METRIC_KEYS: List[str] = [
    # Evasion & Fiscal Disparity
    "rent_evaded_share_pct",
    "rent_evaded_share_cum_pct",
    "rent_total_cum_k",
    "rent_evaded_cum_k",
    "rent_tax_lost_cum_k",
    "rent_evasion_fines_cum_k",
    "rent_net_fiscal_leak_cum_k",
    "rent_evasion_catches_total",
    "rent_discount_cum_k",
    "rent_discount_share_pct",
    "landlord_marg_tax_avg_pct",
    "marg_bot_bracket_pct",
    "marg_top_bracket_pct",
    "tax_rev_gdp_avg_pct",
    "eff_tax_q1_avg_pct",
    "eff_tax_q5_avg_pct",
    "tax_q5_minus_q1_avg_pp",
    "real_ubi_per_adult_avg",
    "pub_debt_gdp_end_pct",
    "sovereign_default_qtrs",
    "austerity_quarters",
    # Inequality & Housing
    "wealth_gini_end",
    "wealth_gini_avg",
    "top1_wealth_share_end_pct",
    "top1_wealth_share_avg_pct",
    "top10_wealth_share_end_pct",
    "rent_price_ann_end_usd",
    "homeownership_end_pct",
    # Macro, TFP, Longevity & Famine Resilience (No Omniscient Private Charity)
    "real_output_per_adult_end",
    "real_output_per_adult_avg",
    "real_gdp_essentials_pa_end",
    "real_gdp_essentials_pa_avg",
    "cpi_real_gdp_per_adult_end",
    "mean_tfp_end",
    "med_frontier_tfp_end",
    "farm_frontier_tfp_end",
    "le_end_yrs",
    "le_median_yrs",
    "le_max_yrs",
    "souls_start",
    "souls_end",
    "souls_max",
    "adults_end",
    "pop_growth_pct",
    "famine_quarters",
    "supply_famine_quarters",
    "entitlement_famine_quarters",
    "famine_y1_20",
    "famine_y21_100",
    "kin_transfers_total_cnt",
    "private_charity_total_k",
    "private_charity_max_k",
    "spoil_food_perish_end_pct",
    "bank_failures_total",
    "active_banks_end",
    "unemp_rate_avg_pct",
    "specialist_work_hours_avg",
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
    "rent_evaded_share_pct",
    "rent_tax_lost_cum_k",
    "rent_evasion_fines_cum_k",
    "rent_discount_cum_k",
    "landlord_marg_tax_avg_pct",
    "tax_rev_gdp_avg_pct",
    "eff_tax_q1_avg_pct",
    "eff_tax_q5_avg_pct",
    "tax_q5_minus_q1_avg_pp",
    "real_ubi_per_adult_avg",
    "pub_debt_gdp_end_pct",
    "wealth_gini_end",
    "wealth_gini_avg",
    "top1_wealth_share_end_pct",
    "top10_wealth_share_end_pct",
    "rent_price_ann_end_usd",
    "homeownership_end_pct",
    "real_output_per_adult_end",
    "real_gdp_essentials_pa_end",
    "mean_tfp_end",
    "med_frontier_tfp_end",
    "le_end_yrs",
    "le_median_yrs",
    "souls_end",
    "famine_quarters",
    "bank_failures_total",
]

ANNUAL_TRAJ_FIELDS: List[str] = [
    "rent_evaded_share_pct",
    "landlord_marg_tax_pct",
    "rent_tax_lost_yr_k",
    "rent_fines_yr_k",
    "rent_discount_yr_k",
    "tax_rev_gdp_pct",
    "eff_tax_q1_pct",
    "eff_tax_q5_pct",
    "tax_q5_minus_q1_pp",
    "real_ubi_pa",
    "pub_debt_gdp_pct",
    "wealth_gini",
    "top1_wealth_share_pct",
    "rent_price_ann_usd",
    "homeownership_pct",
    "real_out_pa",
    "real_gdp_essentials_pa",
    "mean_tfp",
    "med_tfp",
    "le_yrs",
    "souls",
    "famine_cum",
    "bank_failures_cum",
]

CHECKPOINT_FIELDS: List[str] = [
    "rent_evaded_share_pct",
    "tax_rev_gdp_pct",
    "tax_q5_minus_q1_pp",
    "real_ubi_pa",
    "wealth_gini",
    "top1_wealth_share_pct",
    "rent_price_ann_usd",
    "homeownership_pct",
    "real_out_pa",
    "real_gdp_essentials_pa",
    "mean_tfp",
    "med_tfp",
    "le_yrs",
    "souls",
    "famine_cum",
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


def run_exp12_world(spec: Dict[str, Any]) -> Dict[str, Any]:
    cell_id = str(spec["cell_id"])
    group = str(spec["group"])
    top_tax_pct = float(spec["top_tax_pct"])
    tax_progressivity = float(spec["tax_progressivity"])
    enable_rent_tax_evasion = bool(spec["enable_rent_tax_evasion"])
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
            tax_progressivity=tax_progressivity,
            rd_divide_by_capital=False,
            rd_speed_mult=1.0,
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
            init_merchant_grain_qtrs=0.85,
            enable_v60_livestock=True,
            enable_v60_heirloom=True,
            enable_v60_cold_chain=True,
            enable_v60_social_forage=True,
            enable_targeted_food_relief=False,
            enable_rent_tax_evasion=enable_rent_tax_evasion,
        )
        sim.set_manual_policy(
            fed_rate_pct=INIT_FED_RATE_PCT,
            top_tax_pct=top_tax_pct,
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
            tax_progressivity=tax_progressivity,
            rd_divide_by_capital=False,
            rd_speed_mult=1.0,
            use_bea_depreciation=True,
            enable_grain_futures=True,
            enable_deep_futures=True,
            enable_going_concern_ma=True,
            enable_dynamic_banking=True,
            enable_smooth_fiscal_school=True,
            enable_gig_clearing=True,
            enable_organic_dynamics=True,
            enable_v60_livestock=True,
            enable_v60_heirloom=True,
            enable_v60_cold_chain=True,
            enable_v60_social_forage=True,
            enable_targeted_food_relief=False,
            enable_rent_tax_evasion=enable_rent_tax_evasion,
        )

        init_alive = [c for c in sim.citizens.values() if c.alive]
        souls_start = len(init_alive) + sum(len(c.dependents_qtrs) for c in init_alive)
        souls_max = souls_start
        cpi_start = max(1e-6, float(sim.price_index))
        tail_start_q = max(1, quarters - 15)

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
        sovereign_default_qtrs = 0
        austerity_quarters = 0

        # Rent evasion accumulators
        rent_total_cum_k = 0.0
        rent_evaded_cum_k = 0.0
        rent_tax_lost_cum_k = 0.0
        rent_evasion_fines_cum_k = 0.0
        rent_discount_cum_k = 0.0
        rent_evasion_catches_total = 0
        rent_evaded_share_q: List[float] = []
        ll_marg_tax_q: List[float] = []

        # Fiscal & macro quarterly series
        tax_rev_gdp_q: List[float] = []
        eff_tax_q1_q: List[float] = []
        eff_tax_q5_q: List[float] = []
        tax_spread_q: List[float] = []
        real_ubi_pa_q: List[float] = []
        real_out_pa_q: List[float] = []
        real_ess_pa_q: List[float] = []
        cpi_gdp_pa_q: List[float] = []
        unemp_rate_q: List[float] = []
        spec_hrs_q: List[float] = []
        pol_rate_q: List[float] = []

        kin_tot_cnt = 0
        charity_tot_k = 0.0
        charity_max_k = 0.0

        # Final 4-year tail buffers (Y97-Y100)
        tail_pub_debt_gdp: List[float] = []
        tail_rent_ann: List[float] = []
        tail_own: List[float] = []
        tail_real_out_pa: List[float] = []
        tail_real_ess_pa: List[float] = []
        tail_cpi_gdp_pa: List[float] = []

        yr_buf: Dict[str, List[float]] = {
            "rent_evaded_share_pct": [],
            "landlord_marg_tax_pct": [],
            "tax_rev_gdp_pct": [],
            "eff_tax_q1_pct": [],
            "eff_tax_q5_pct": [],
            "tax_q5_minus_q1_pp": [],
            "real_ubi_pa": [],
            "pub_debt_gdp_pct": [],
            "rent_price_ann_usd": [],
            "homeownership_pct": [],
            "real_out_pa": [],
            "real_gdp_essentials_pa": [],
        }
        yr_sum = {
            "rent_tax_lost_yr_k": 0.0,
            "rent_fines_yr_k": 0.0,
            "rent_discount_yr_k": 0.0,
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
            n_adults = max(1, len(alive_c))
            n_kids = sum(len(c.dependents_qtrs) for c in alive_c)
            n_souls = len(alive_c) + n_kids
            if n_souls > souls_max:
                souls_max = n_souls

            cpi_now = max(1e-6, float(sim.price_index))
            cpi_fac = cpi_now / 100.0
            ngdp_k_now = float(diag["ngdp_ann_k"])
            if q == 4:
                ngdp_q4_k = max(1e-6, ngdp_k_now)

            pol_rate_q.append(float(diag["policy_rate_pct"]))
            pub_gdp_now = float(diag["pub_debt_gdp_pct"])
            tgdp_now = float(diag["tax_rev_gdp_pct"])
            q1_now = float(diag["eff_tax_q1_pct"])
            q5_now = float(diag["eff_tax_q5_pct"])
            spd_now = float(diag["tax_q5_minus_q1_pp"])
            own_pct_now = float(diag["homeownership_pct"])
            rent_ann_now = float(diag.get("rent_price_ann_usd", 4.0 * float(diag.get("market_rent_usd", 50.0))))
            real_ubi_now = float(diag.get("ubi_per_adult_usd", 0.0)) / cpi_fac

            if float(diag.get("sovereign_defaults_k", 0.0)) > 0.0:
                sovereign_default_qtrs += 1
            if float(diag.get("treasury_austerity_mult", 1.0)) < 0.99:
                austerity_quarters += 1

            rtot_k = float(diag.get("rent_total_k", 0.0))
            rev_k = float(diag.get("rent_evaded_k", 0.0))
            rev_sh = float(diag.get("rent_evaded_share_pct", 0.0))
            rtlost_k = float(diag.get("rent_tax_lost_k", 0.0))
            rfines_k = float(diag.get("rent_evasion_fines_k", 0.0))
            rdisc_k = float(diag.get("rent_discount_k", 0.0))
            rcatch = int(diag.get("rent_evasion_catches", 0))
            llmarg = float(diag.get("landlord_marg_tax_avg_pct", 0.0))

            rent_total_cum_k += rtot_k
            rent_evaded_cum_k += rev_k
            rent_tax_lost_cum_k += rtlost_k
            rent_evasion_fines_cum_k += rfines_k
            rent_discount_cum_k += rdisc_k
            rent_evasion_catches_total += rcatch
            if rtot_k > 0.0:
                rent_evaded_share_q.append(rev_sh)
                ll_marg_tax_q.append(llmarg)

            tax_rev_gdp_q.append(tgdp_now)
            eff_tax_q1_q.append(q1_now)
            eff_tax_q5_q.append(q5_now)
            tax_spread_q.append(spd_now)
            real_ubi_pa_q.append(real_ubi_now)
            spec_hrs_q.append(float(diag.get("specialist_work_hours_avg", 1.0)))

            cpi_gdp_pa = float(diag.get("cpi_real_gdp_per_adult_usd", 0.0))
            real_out_pa = (sim._q_real_out_base_cents / 100.0) / n_adults
            real_ess_pa = float(diag.get("real_gdp_essentials_pa", 0.0))
            cpi_gdp_pa_q.append(cpi_gdp_pa)
            real_out_pa_q.append(real_out_pa)
            real_ess_pa_q.append(real_ess_pa)

            working_age_c = [c for c in alive_c if not c.retired]
            labor_force = sum(
                1 for c in working_age_c
                if c.apprentice_in is None and (c.employed_at is not None or c.health >= 0.45)
            )
            u_rate = 100.0 * int(state["unemployed"]) / max(1, labor_force)
            unemp_rate_q.append(u_rate)

            kin_tot_cnt += int(diag.get("kin_food_transfers_cnt", 0))
            ch_q = float(diag.get("private_charity_k", 0.0))
            charity_tot_k += ch_q
            if ch_q > charity_max_k:
                charity_max_k = ch_q

            mean_nutr = sum(c.nutrition for c in alive_c) / n_adults if alive_c else 0.0
            sup_flag = bool(diag.get("supply_famine_flag", False))
            if mean_nutr < 0.85:
                famine_quarters += 1
                if q <= 80:
                    famine_y1_20 += 1
                else:
                    famine_y21_100 += 1
                if sup_flag:
                    supply_famine_quarters += 1
                else:
                    entitlement_famine_quarters += 1

            yr_buf["rent_evaded_share_pct"].append(rev_sh)
            yr_buf["landlord_marg_tax_pct"].append(llmarg)
            yr_buf["tax_rev_gdp_pct"].append(tgdp_now)
            yr_buf["eff_tax_q1_pct"].append(q1_now)
            yr_buf["eff_tax_q5_pct"].append(q5_now)
            yr_buf["tax_q5_minus_q1_pp"].append(spd_now)
            yr_buf["real_ubi_pa"].append(real_ubi_now)
            yr_buf["pub_debt_gdp_pct"].append(pub_gdp_now)
            yr_buf["rent_price_ann_usd"].append(rent_ann_now)
            yr_buf["homeownership_pct"].append(own_pct_now)
            yr_buf["real_out_pa"].append(real_out_pa)
            yr_buf["real_gdp_essentials_pa"].append(real_ess_pa)

            yr_sum["rent_tax_lost_yr_k"] += rtlost_k
            yr_sum["rent_fines_yr_k"] += rfines_k
            yr_sum["rent_discount_yr_k"] += rdisc_k

            if q >= tail_start_q:
                tail_pub_debt_gdp.append(pub_gdp_now)
                tail_rent_ann.append(rent_ann_now)
                tail_own.append(own_pct_now)
                tail_real_out_pa.append(real_out_pa)
                tail_real_ess_pa.append(real_ess_pa)
                tail_cpi_gdp_pa.append(cpi_gdp_pa)

            if q % 4 == 0:
                med_tfp_now = float(state["med_frontier_tfp"])
                mean_tfp_now = float(state["economy_mean_tfp"])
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

                ev_yr = statistics.mean(yr_buf["rent_evaded_share_pct"])
                lm_yr = statistics.mean(yr_buf["landlord_marg_tax_pct"])
                tg_yr = statistics.mean(yr_buf["tax_rev_gdp_pct"])
                q1_yr = statistics.mean(yr_buf["eff_tax_q1_pct"])
                q5_yr = statistics.mean(yr_buf["eff_tax_q5_pct"])
                sp_yr = statistics.mean(yr_buf["tax_q5_minus_q1_pp"])
                ub_yr = statistics.mean(yr_buf["real_ubi_pa"])
                pd_yr = statistics.mean(yr_buf["pub_debt_gdp_pct"])
                rn_yr = statistics.mean(yr_buf["rent_price_ann_usd"])
                ow_yr = statistics.mean(yr_buf["homeownership_pct"])
                ro_yr = statistics.mean(yr_buf["real_out_pa"])
                re_yr = statistics.mean(yr_buf["real_gdp_essentials_pa"])

                traj_annual["rent_evaded_share_pct"].append(round(_safe_float(ev_yr), 2))
                traj_annual["landlord_marg_tax_pct"].append(round(_safe_float(lm_yr), 2))
                traj_annual["rent_tax_lost_yr_k"].append(round(_safe_float(yr_sum["rent_tax_lost_yr_k"]), 2))
                traj_annual["rent_fines_yr_k"].append(round(_safe_float(yr_sum["rent_fines_yr_k"]), 2))
                traj_annual["rent_discount_yr_k"].append(round(_safe_float(yr_sum["rent_discount_yr_k"]), 2))
                traj_annual["tax_rev_gdp_pct"].append(round(_safe_float(tg_yr), 2))
                traj_annual["eff_tax_q1_pct"].append(round(_safe_float(q1_yr), 2))
                traj_annual["eff_tax_q5_pct"].append(round(_safe_float(q5_yr), 2))
                traj_annual["tax_q5_minus_q1_pp"].append(round(_safe_float(sp_yr), 2))
                traj_annual["real_ubi_pa"].append(round(_safe_float(ub_yr), 2))
                traj_annual["pub_debt_gdp_pct"].append(round(_safe_float(pd_yr), 2))
                traj_annual["wealth_gini"].append(round(_safe_float(gini_now), 4))
                traj_annual["top1_wealth_share_pct"].append(round(_safe_float(top1_now), 2))
                traj_annual["rent_price_ann_usd"].append(round(_safe_float(rn_yr), 2))
                traj_annual["homeownership_pct"].append(round(_safe_float(ow_yr), 2))
                traj_annual["real_out_pa"].append(round(_safe_float(ro_yr), 2))
                traj_annual["real_gdp_essentials_pa"].append(round(_safe_float(re_yr), 2))
                traj_annual["mean_tfp"].append(round(_safe_float(mean_tfp_now), 4))
                traj_annual["med_tfp"].append(round(_safe_float(med_tfp_now), 4))
                traj_annual["le_yrs"].append(round(_safe_float(le_now), 2))
                traj_annual["souls"].append(float(n_souls))
                traj_annual["famine_cum"].append(float(famine_quarters))
                traj_annual["bank_failures_cum"].append(float(diag.get("bank_failures_cum", 0)))

                if q in CHECKPOINT_QUARTERS:
                    checkpoints[f"Y{q // 4}"] = {
                        "rent_evaded_share_pct": round(_safe_float(ev_yr), 2),
                        "tax_rev_gdp_pct": round(_safe_float(tg_yr), 2),
                        "tax_q5_minus_q1_pp": round(_safe_float(sp_yr), 2),
                        "real_ubi_pa": round(_safe_float(ub_yr), 2),
                        "wealth_gini": round(_safe_float(gini_now), 4),
                        "top1_wealth_share_pct": round(_safe_float(top1_now), 2),
                        "rent_price_ann_usd": round(_safe_float(rn_yr), 2),
                        "homeownership_pct": round(_safe_float(ow_yr), 2),
                        "real_out_pa": round(_safe_float(ro_yr), 2),
                        "real_gdp_essentials_pa": round(_safe_float(re_yr), 2),
                        "mean_tfp": round(_safe_float(mean_tfp_now), 4),
                        "med_tfp": round(_safe_float(med_tfp_now), 4),
                        "le_yrs": round(_safe_float(le_now), 2),
                        "souls": float(n_souls),
                        "famine_cum": float(famine_quarters),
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

        b1_r, _, _, b4_r = ClosedMacroEconomyV50.tax_bracket_rates(top_tax_pct / 38.0, tax_progressivity)
        rent_evaded_share_cum = (
            100.0 * rent_evaded_cum_k / max(1e-6, rent_total_cum_k)
            if rent_total_cum_k > 0.0
            else 0.0
        )
        rent_discount_share = (
            100.0 * rent_discount_cum_k / max(1e-6, rent_total_cum_k + rent_discount_cum_k)
            if (rent_total_cum_k + rent_discount_cum_k) > 0.0
            else 0.0
        )

        metrics: Dict[str, Any] = {
            "rent_evaded_share_pct": round(_safe_float(statistics.mean(rent_evaded_share_q) if rent_evaded_share_q else 0.0), 2),
            "rent_evaded_share_cum_pct": round(_safe_float(rent_evaded_share_cum), 2),
            "rent_total_cum_k": round(_safe_float(rent_total_cum_k), 2),
            "rent_evaded_cum_k": round(_safe_float(rent_evaded_cum_k), 2),
            "rent_tax_lost_cum_k": round(_safe_float(rent_tax_lost_cum_k), 2),
            "rent_evasion_fines_cum_k": round(_safe_float(rent_evasion_fines_cum_k), 2),
            "rent_net_fiscal_leak_cum_k": round(_safe_float(rent_tax_lost_cum_k - rent_evasion_fines_cum_k), 2),
            "rent_evasion_catches_total": int(rent_evasion_catches_total),
            "rent_discount_cum_k": round(_safe_float(rent_discount_cum_k), 2),
            "rent_discount_share_pct": round(_safe_float(rent_discount_share), 2),
            "landlord_marg_tax_avg_pct": round(_safe_float(statistics.mean(ll_marg_tax_q) if ll_marg_tax_q else 0.0), 2),
            "marg_bot_bracket_pct": round(100.0 * b1_r, 2),
            "marg_top_bracket_pct": round(100.0 * b4_r, 2),
            "tax_rev_gdp_avg_pct": round(_safe_float(statistics.mean(tax_rev_gdp_q) if tax_rev_gdp_q else 0.0), 2),
            "eff_tax_q1_avg_pct": round(_safe_float(statistics.mean(eff_tax_q1_q) if eff_tax_q1_q else 0.0), 2),
            "eff_tax_q5_avg_pct": round(_safe_float(statistics.mean(eff_tax_q5_q) if eff_tax_q5_q else 0.0), 2),
            "tax_q5_minus_q1_avg_pp": round(_safe_float(statistics.mean(tax_spread_q) if tax_spread_q else 0.0), 2),
            "real_ubi_per_adult_avg": round(_safe_float(statistics.mean(real_ubi_pa_q) if real_ubi_pa_q else 0.0), 2),
            "pub_debt_gdp_end_pct": round(_safe_float(statistics.mean(tail_pub_debt_gdp) if tail_pub_debt_gdp else 0.0), 2),
            "sovereign_default_qtrs": int(sovereign_default_qtrs),
            "austerity_quarters": int(austerity_quarters),
            "wealth_gini_end": round(_safe_float(wealth_gini_end), 4),
            "wealth_gini_avg": round(_safe_float(wealth_gini_avg), 4),
            "top1_wealth_share_end_pct": round(_safe_float(top1_end), 2),
            "top1_wealth_share_avg_pct": round(_safe_float(top1_avg), 2),
            "top10_wealth_share_end_pct": round(_safe_float(top10_end), 2),
            "rent_price_ann_end_usd": round(_safe_float(statistics.mean(tail_rent_ann) if tail_rent_ann else 0.0), 2),
            "homeownership_end_pct": round(_safe_float(statistics.mean(tail_own) if tail_own else 0.0), 2),
            "real_output_per_adult_end": round(_safe_float(statistics.mean(tail_real_out_pa) if tail_real_out_pa else 0.0), 2),
            "real_output_per_adult_avg": round(_safe_float(statistics.mean(real_out_pa_q) if real_out_pa_q else 0.0), 2),
            "real_gdp_essentials_pa_end": round(_safe_float(statistics.mean(tail_real_ess_pa) if tail_real_ess_pa else 0.0), 2),
            "real_gdp_essentials_pa_avg": round(_safe_float(statistics.mean(real_ess_pa_q) if real_ess_pa_q else 0.0), 2),
            "cpi_real_gdp_per_adult_end": round(_safe_float(statistics.mean(tail_cpi_gdp_pa) if tail_cpi_gdp_pa else 0.0), 2),
            "mean_tfp_end": round(_safe_float(mean_tfp_end), 4),
            "med_frontier_tfp_end": round(_safe_float(med_frontier_tfp_end), 4),
            "farm_frontier_tfp_end": round(_safe_float(farm_frontier_tfp_end), 4),
            "le_end_yrs": round(_safe_float(le_end_yrs), 2),
            "le_median_yrs": round(_safe_float(le_median_yrs), 2),
            "le_max_yrs": round(_safe_float(le_max_yrs), 2),
            "souls_start": int(souls_start),
            "souls_end": int(souls_end),
            "souls_max": int(souls_max),
            "adults_end": int(adults_end),
            "pop_growth_pct": round(_safe_float(pop_growth_pct), 2),
            "famine_quarters": int(famine_quarters),
            "supply_famine_quarters": int(supply_famine_quarters),
            "entitlement_famine_quarters": int(entitlement_famine_quarters),
            "famine_y1_20": int(famine_y1_20),
            "famine_y21_100": int(famine_y21_100),
            "kin_transfers_total_cnt": int(kin_tot_cnt),
            "private_charity_total_k": round(_safe_float(charity_tot_k), 2),
            "private_charity_max_k": round(_safe_float(charity_max_k), 2),
            "spoil_food_perish_end_pct": round(_safe_float(float(last_diag.get("spoil_food_perish_pct", 25.0))), 2),
            "bank_failures_total": int(last_diag.get("bank_failures_cum", 0)),
            "active_banks_end": int(last_diag.get("active_banks_cnt", 4)),
            "unemp_rate_avg_pct": round(_safe_float(statistics.mean(unemp_rate_q) if unemp_rate_q else 0.0), 2),
            "specialist_work_hours_avg": round(_safe_float(statistics.mean(spec_hrs_q) if spec_hrs_q else 1.0), 4),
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
            "top_tax_pct": top_tax_pct,
            "tax_progressivity": tax_progressivity,
            "enable_rent_tax_evasion": enable_rent_tax_evasion,
            "metrics": metrics,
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
            "top_tax_pct": top_tax_pct,
            "tax_progressivity": tax_progressivity,
            "enable_rent_tax_evasion": enable_rent_tax_evasion,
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
        "top_tax_pct": spec["top_tax_pct"],
        "tax_progressivity": spec["tax_progressivity"],
        "enable_rent_tax_evasion": spec["enable_rent_tax_evasion"],
        "seeds": spec["seeds"],
        "n_worlds": len(worlds),
        "n_ok": len(ok_w),
        "mean": mean_d,
        "median": med_d,
        "std": std_d,
        "checkpoints_mean": cp_mean,
        "traj_annual_mean": traj_mean,
        "traj_annual_seeds": traj_seeds,
    }


def compute_paired_comparisons(worlds_by_cell: Dict[str, List[Dict[str, Any]]]) -> Dict[str, Any]:
    pairs = [
        # Cheating Disparity (Cheat - Honest)
        ("R1_vs_R0", "R1_t35_std_cheat", "R0_t35_std_honest"),
        ("R3_vs_R2", "R3_t35_steep_cheat", "R2_t35_steep_honest"),
        ("R5_vs_R4", "R5_t35_flat_cheat", "R4_t35_flat_honest"),
        ("R7_vs_R6", "R7_t55_steep_cheat", "R6_t55_steep_honest"),
        # Flat Tax vs. Cheated Graduated Tax Horse Race
        ("R4_vs_R1", "R4_t35_flat_honest", "R1_t35_std_cheat"),
        ("R4_vs_R3", "R4_t35_flat_honest", "R3_t35_steep_cheat"),
        ("R5_vs_R3", "R5_t35_flat_cheat", "R3_t35_steep_cheat"),
        ("R8_vs_R7", "R8_t55_flat_honest", "R7_t55_steep_cheat"),
        # Steepness & Honest Baselines
        ("R3_vs_R1", "R3_t35_steep_cheat", "R1_t35_std_cheat"),
        ("R7_vs_R3", "R7_t55_steep_cheat", "R3_t35_steep_cheat"),
        ("R2_vs_R0", "R2_t35_steep_honest", "R0_t35_std_honest"),
        ("R4_vs_R0", "R4_t35_flat_honest", "R0_t35_std_honest"),
        ("R8_vs_R6", "R8_t55_flat_honest", "R6_t55_steep_honest"),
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
    parser = argparse.ArgumentParser(description="Experiment 12: Rent Tax Evasion vs. Flat Tax (27 Century Worlds)")
    parser.add_argument("--workers", type=int, default=min(12, os.cpu_count() or 4))
    parser.add_argument("--quarters", type=int, default=HORIZON_QUARTERS)
    parser.add_argument("--out-json", type=str, default="results/exp12_rent_evasion_flat_tax.json")
    args = parser.parse_args()

    t_start = time.perf_counter()
    jobs: List[Dict[str, Any]] = []
    for sp in CELLS_SPEC:
        for seed in sp["seeds"]:
            job = dict(sp)
            job["world_seed"] = seed
            job["nat_seed"] = 90_000 + seed
            job["quarters"] = int(args.quarters)
            jobs.append(job)

    print(
        f"Launching Experiment 12 (Rent Tax Evasion vs. Flat Tax, Clean v6.0 No Omniscient Charity): "
        f"{len(jobs)} worlds ({len(CELLS_SPEC)} cells x {len(MATCHED_SEEDS)} matched seeds x {args.quarters}q) "
        f"on {args.workers} workers...",
        flush=True,
    )

    results: List[Dict[str, Any]] = []
    with ProcessPoolExecutor(max_workers=max(1, int(args.workers))) as ex:
        for i, res in enumerate(ex.map(run_exp12_world, jobs), 1):
            results.append(res)
            if res.get("ok"):
                m = res["metrics"]
                print(
                    f"  [{i:2d}/{len(jobs)}] {res['cell_id']:19s} s={res['world_seed']} "
                    f"({res['elapsed_sec']:5.1f}s) | ev={m['rent_evaded_share_pct']:4.1f}% "
                    f"lost=${m['rent_tax_lost_cum_k']:6.1f}k fin=${m['rent_evasion_fines_cum_k']:5.1f}k "
                    f"T/GDP={m['tax_rev_gdp_avg_pct']:5.2f}% Q5-Q1={m['tax_q5_minus_q1_avg_pp']:+5.2f}pp "
                    f"Gini={m['wealth_gini_end']:.3f} LE={m['le_end_yrs']:.1f} souls={m['souls_end']:5d} "
                    f"fam={m['famine_quarters']:2d} char=${m['private_charity_max_k']:.2f}k drift={m['max_sfc_drift_cents']}",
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
    max_charity = max((float(r["metrics"]["private_charity_max_k"]) for r in results if r.get("ok")), default=0.0)

    payload = {
        "meta": {
            "experiment": "Experiment 12 — Landlord Rent Tax Evasion vs. Source-Withheld Flat Tax (Clean v6.0, No Omniscient Private Charity)",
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
                "private_charity_max_k": max_charity,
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

    print("\n=== EXPERIMENT 12 SUMMARY TABLE (MEAN ACROSS 3 MATCHED CENTURY WORLDS) ===")
    print(
        f"{'Cell':19s} | {'Evad%':5s} {'LLMg%':5s} {'Lost$k':7s} {'Fine$k':6s} | "
        f"{'T/GDP':5s} {'Q5-Q1':7s} {'rUBI':6s} | {'Gini':5s} {'Top1':5s} {'Rent$':6s} {'Own%':5s} | "
        f"{'rOut':6s} {'EssGDP':6s} {'TFP':5s} {'LE':5s} {'Souls':6s} {'Fam':4s} {'BkF':4s}"
    )
    print("-" * 154)
    for cid in payload["cell_order"]:
        m = cells_out[cid]["mean"]
        print(
            f"{cid:19s} | {m['rent_evaded_share_pct']:4.1f}% {m['landlord_marg_tax_avg_pct']:4.1f}% "
            f"{m['rent_tax_lost_cum_k']:7.1f} {m['rent_evasion_fines_cum_k']:6.1f} | "
            f"{m['tax_rev_gdp_avg_pct']:4.2f}% {m['tax_q5_minus_q1_avg_pp']:+6.2f}p {m['real_ubi_per_adult_avg']:6.1f} | "
            f"{m['wealth_gini_end']:5.3f} {m['top1_wealth_share_end_pct']:4.1f}% {m['rent_price_ann_end_usd']:6.1f} {m['homeownership_end_pct']:4.1f}% | "
            f"{m['real_output_per_adult_end']:6.0f} {m['real_gdp_essentials_pa_end']:6.0f} {m['mean_tfp_end']:5.2f} "
            f"{m['le_end_yrs']:5.1f} {m['souls_end']:6.0f} {m['famine_quarters']:4.1f} {m['bank_failures_total']:4.1f}"
        )
    print(
        f"\nIntegrity: {n_ok}/{len(results)} OK, crashes={n_fail}, max_drift=${max_drift/100:.2f}, "
        f"nan_inf={tot_nan}, zombie_banks={tot_zb}, ghost_zombies={tot_gz}, "
        f"private_charity_max=${max_charity:.2f}k, total_tx={tot_tx:,}"
    )
    print(f"Saved -> {out_path} in {payload['meta']['elapsed_sec']}s")


if __name__ == "__main__":
    main()
