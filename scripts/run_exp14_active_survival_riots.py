#!/usr/bin/env python3
"""
scripts/run_exp14_active_survival_riots.py
Experiment 14 — 18-World 100-Year (400-Quarter) Active Survival Economy &
Endogenous Food Riots Study (v6.2).

Design (6 Policy Cells x 3 Matched Seeds {101, 202, 303} = 18 Paired Century Worlds = 7,200 quarters):
  Common v6.1 standard baseline across all 18 worlds:
    - Omniscient private charity REMOVED (private_charity_k == $0.00k; kin sharing intact)
    - Halved cold-chain R&D spoilage slope (0.225, 12%/qtr floor)
    - 100% off-the-books household P2P services & illegal vice
    - top_tax_pct=35.0, tax_progressivity=1.0, reserve_req_pct=10.0, gov_spend_mult=1.00,
      staple_pantry_mult=2.0, rd_speed_mult=1.0, monetary_target_pct=4.0, gold_cover_pct=40.0,
      gold_mining_mode="elastic", gold_hoarding_runs=True, gold_shock_mode="none",
      enable_realistic_visibility=True, enable_bank_audits=False, enable_mkt_stats_bureau=False,
      enable_targeted_food_relief=False, enable_rent_tax_evasion=False,
      market_clearing_treasury=True, spending_coupling=1.0, fed_backstop=False,
      pay_ior=False, sterilize_ior=False, enable_vice_markets=True, vice_legal=False,
      use_bea_depreciation=True, enable_grain_futures=True, enable_deep_futures=True,
      enable_going_concern_ma=True, enable_dynamic_banking=True, init_banks=4,
      enable_smooth_fiscal_school=True, enable_gig_clearing=True, enable_organic_dynamics=True,
      init_adults=1000, init_merchant_grain_qtrs=0.85,
      enable_v60_livestock=True, enable_v60_heirloom=True,
      enable_v60_cold_chain=True, enable_v60_social_forage=True,
      nat_seed = 90000 + world_seed.

  Block A — Fiat NGDP Level 4% (9 worlds):
    1. S0_ngdp_v61       : v6.1 Baseline (enable_active_survival=False, enable_food_riots=False)
    2. S1_ngdp_survival  : Active Survival Only (enable_active_survival=True, enable_food_riots=False)
    3. S2_ngdp_v62_riots : Full v6.2 Default (enable_active_survival=True, enable_food_riots=True)

  Block B — Gold Standard 40% Classical Cover + Hoarding Runs (9 worlds):
    4. G0_gold40_v61       : v6.1 Gold 40% Baseline (enable_active_survival=False, enable_food_riots=False)
    5. G1_gold40_survival  : Gold 40% + Active Survival Only (enable_active_survival=True, enable_food_riots=False)
    6. G2_gold40_v62_riots : Gold 40% + Full v6.2 Default (enable_active_survival=True, enable_food_riots=True)

Outputs full structured JSON -> results/exp14_active_survival_riots.json.

Usage:
  .venv/bin/python scripts/run_exp14_active_survival_riots.py --workers 6 --out-json results/exp14_active_survival_riots.json
"""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
import json
import math
import os
from pathlib import Path
import statistics
import sys
import time
from typing import Any, Dict, List, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from explorer_v53 import compute_gini, compute_period_life_expectancy_yrs
from run_ior_rrr_experiment import paired_ttest
from run_policy_grid import InstrumentedPolicyEconomyV53, _is_bad_float


MATCHED_SEEDS: List[int] = [101, 202, 303]
INIT_FED_RATE_PCT: float = 4.5
HORIZON_YEARS: int = 100
HORIZON_QUARTERS: int = HORIZON_YEARS * 4
CHECKPOINT_QUARTERS: List[int] = [40, 80, 100, 200, 300, 400]

CELLS_SPEC: List[Dict[str, Any]] = [
    # Block A — Fiat NGDP Level 4%
    {
        "cell_id": "S0_ngdp_v61",
        "block": "fiat_ngdp4",
        "short_label": "S0 · NGDP v6.1",
        "label": "S0 — Fiat NGDP 4% v6.1 Baseline (Active Survival OFF, Food Riots OFF)",
        "color": "#64748b",
        "seeds": MATCHED_SEEDS,
        "monetary_regime": "ngdp_level",
        "monetary_target_pct": 4.0,
        "gold_cover_pct": 40.0,
        "enable_active_survival": False,
        "enable_food_riots": False,
    },
    {
        "cell_id": "S1_ngdp_survival",
        "block": "fiat_ngdp4",
        "short_label": "S1 · NGDP + Survival",
        "label": "S1 — Fiat NGDP 4% + Active Survival Only (Survival ON, Food Riots OFF)",
        "color": "#10b981",
        "seeds": MATCHED_SEEDS,
        "monetary_regime": "ngdp_level",
        "monetary_target_pct": 4.0,
        "gold_cover_pct": 40.0,
        "enable_active_survival": True,
        "enable_food_riots": False,
    },
    {
        "cell_id": "S2_ngdp_v62_riots",
        "block": "fiat_ngdp4",
        "short_label": "S2 · NGDP v6.2 + Riots",
        "label": "S2 — Fiat NGDP 4% Full v6.2 Default (Active Survival ON, Food Riots ON)",
        "color": "#38bdf8",
        "seeds": MATCHED_SEEDS,
        "monetary_regime": "ngdp_level",
        "monetary_target_pct": 4.0,
        "gold_cover_pct": 40.0,
        "enable_active_survival": True,
        "enable_food_riots": True,
    },
    # Block B — Gold Standard 40% Classical Cover + Hoarding Runs
    {
        "cell_id": "G0_gold40_v61",
        "block": "gold40",
        "short_label": "G0 · Gold 40% v6.1",
        "label": "G0 — Gold 40% Cover v6.1 Baseline (Active Survival OFF, Food Riots OFF)",
        "color": "#f59e0b",
        "seeds": MATCHED_SEEDS,
        "monetary_regime": "gold_standard",
        "monetary_target_pct": 4.0,
        "gold_cover_pct": 40.0,
        "enable_active_survival": False,
        "enable_food_riots": False,
    },
    {
        "cell_id": "G1_gold40_survival",
        "block": "gold40",
        "short_label": "G1 · Gold 40% + Survival",
        "label": "G1 — Gold 40% Cover + Active Survival Only (Survival ON, Food Riots OFF)",
        "color": "#a855f7",
        "seeds": MATCHED_SEEDS,
        "monetary_regime": "gold_standard",
        "monetary_target_pct": 4.0,
        "gold_cover_pct": 40.0,
        "enable_active_survival": True,
        "enable_food_riots": False,
    },
    {
        "cell_id": "G2_gold40_v62_riots",
        "block": "gold40",
        "short_label": "G2 · Gold 40% v6.2 + Riots",
        "label": "G2 — Gold 40% Cover Full v6.2 Default (Active Survival ON, Food Riots ON)",
        "color": "#fb7185",
        "seeds": MATCHED_SEEDS,
        "monetary_regime": "gold_standard",
        "monetary_target_pct": 4.0,
        "gold_cover_pct": 40.0,
        "enable_active_survival": True,
        "enable_food_riots": True,
    },
]

METRIC_KEYS: List[str] = [
    # Famine & Active Survival Channels
    "famine_quarters",
    "supply_famine_quarters",
    "entitlement_famine_quarters",
    "famine_y1_20",
    "famine_y21_100",
    "gig_food_bought_cum_u",
    "wff_food_cum_u",
    "wff_helpers_cum",
    "wff_cash_cum_k",
    "crime_food_stolen_cum_u",
    "foraging_food_cum_u",
    "kin_transfers_total_cnt",
    # Endogenous Food Riots & Speculator Exposure
    "riot_quarters",
    "riot_risk_avg_pct",
    "riot_mob_cum",
    "riot_merch_seized_cum_u",
    "riot_farm_seized_cum_u",
    "riot_merch_loss_cum_k",
    "riot_damage_cum_k",
    "riot_casualties_cum",
    "riot_chill_qtrs_cum",
    "crime_incidents_cum",
    "merchant_grain_profit_cum_k",
    # Banking & Gold Hoarding
    "bank_failures_total",
    "bank_entries_cum",
    "bank_exits_cum",
    "active_banks_end",
    "bank_switches_total",
    "fdic_bailout_cum_k",
    "bail_in_cum_k",
    "shareholder_levy_cum_k",
    "gold_hoard_peak_oz",
    "gold_hoard_avg_oz",
    "gold_run_peak_q_k",
    "gold_convertibility_suspended_qtrs",
    "gold_cover_min_pct",
    "gold_wall_hits_total",
    # Macro, Innovation, Longevity, Fiscal & Inequality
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
    "tax_rev_gdp_avg_pct",
    "real_ubi_per_adult_avg",
    "pub_debt_gdp_end_pct",
    "sovereign_default_qtrs",
    "austerity_quarters",
    "wealth_gini_end",
    "wealth_gini_avg",
    "top1_wealth_share_end_pct",
    "homeownership_end_pct",
    "unemp_rate_avg_pct",
    "cpi_inflation_cagr_pct",
    "ngdp_cagr_pct",
    "policy_rate_avg_pct",
    "policy_rate_max_pct",
    "policy_rate_std_pct",
    "spoil_food_perish_end_pct",
    # Core Invariants
    "private_charity_max_k",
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
    "gig_food_bought_cum_u",
    "wff_food_cum_u",
    "wff_helpers_cum",
    "wff_cash_cum_k",
    "crime_food_stolen_cum_u",
    "foraging_food_cum_u",
    "kin_transfers_total_cnt",
    "riot_quarters",
    "riot_risk_avg_pct",
    "riot_mob_cum",
    "riot_merch_seized_cum_u",
    "riot_farm_seized_cum_u",
    "riot_merch_loss_cum_k",
    "riot_damage_cum_k",
    "riot_casualties_cum",
    "riot_chill_qtrs_cum",
    "crime_incidents_cum",
    "merchant_grain_profit_cum_k",
    "bank_failures_total",
    "active_banks_end",
    "fdic_bailout_cum_k",
    "bail_in_cum_k",
    "gold_hoard_peak_oz",
    "gold_convertibility_suspended_qtrs",
    "real_output_per_adult_end",
    "real_gdp_essentials_pa_end",
    "cpi_real_gdp_per_adult_end",
    "mean_tfp_end",
    "med_frontier_tfp_end",
    "le_end_yrs",
    "le_median_yrs",
    "souls_end",
    "wealth_gini_end",
    "top1_wealth_share_end_pct",
    "unemp_rate_avg_pct",
    "policy_rate_avg_pct",
    "pub_debt_gdp_end_pct",
]

ANNUAL_TRAJ_FIELDS: List[str] = [
    "famine_cum",
    "entitlement_famine_cum",
    "supply_famine_cum",
    "riot_cum",
    "riot_risk_pct",
    "riot_merch_loss_cum_k",
    "riot_damage_cum_k",
    "gig_food_yr_u",
    "wff_food_yr_u",
    "crime_food_yr_u",
    "foraging_food_yr_u",
    "bank_failures_cum",
    "active_banks",
    "gold_hoard_oz",
    "policy_rate_pct",
    "real_out_pa",
    "real_gdp_essentials_pa",
    "mean_tfp",
    "med_tfp",
    "le_yrs",
    "souls",
    "wealth_gini",
    "unemp_rate_pct",
]

CHECKPOINT_FIELDS: List[str] = [
    "famine_cum",
    "entitlement_famine_cum",
    "supply_famine_cum",
    "riot_cum",
    "riot_merch_loss_cum_k",
    "riot_damage_cum_k",
    "bank_failures_cum",
    "real_out_pa",
    "real_gdp_essentials_pa",
    "mean_tfp",
    "med_tfp",
    "le_yrs",
    "souls",
    "wealth_gini",
    "gold_hoard_oz",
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
    net_worths_usd = sorted(sim._citizen_net_worth_cents(c) / 100.0 for c in alive_list)
    pos_nw = [max(0.0, w) for w in net_worths_usd]
    tot_pos_nw = sum(pos_nw)
    n_top1 = max(1, int(math.ceil(0.01 * len(pos_nw))))
    top1_share = (100.0 * sum(pos_nw[-n_top1:]) / max(1.0, tot_pos_nw)) if pos_nw else 0.0
    gini_val = compute_gini(net_worths_usd)
    return gini_val, top1_share


def run_exp14_world(spec: Dict[str, Any]) -> Dict[str, Any]:
    cell_id = str(spec["cell_id"])
    block = str(spec["block"])
    monetary_regime = str(spec["monetary_regime"])
    monetary_target_pct = float(spec.get("monetary_target_pct", 4.0))
    gold_cover_pct = float(spec.get("gold_cover_pct", 40.0))
    enable_active_survival = bool(spec["enable_active_survival"])
    enable_food_riots = bool(spec["enable_food_riots"])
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
            monetary_regime=monetary_regime,
            monetary_target_pct=monetary_target_pct,
            sterilize_ior=False,
            gold_cover_pct=gold_cover_pct,
            gold_mining_mode="elastic",
            gold_hoarding_runs=True,
            gold_shock_mode="none",
            staple_pantry_mult=2.0,
            food_price_extrapolation=False,
            tax_progressivity=1.0,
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
            enable_rent_tax_evasion=False,
            enable_realistic_visibility=True,
            enable_bank_audits=False,
            enable_mkt_stats_bureau=False,
            enable_active_survival=enable_active_survival,
            enable_food_riots=enable_food_riots,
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
            monetary_regime=monetary_regime,
            monetary_target_pct=monetary_target_pct,
            sterilize_ior=False,
            gold_cover_pct=gold_cover_pct,
            gold_mining_mode="elastic",
            gold_hoarding_runs=True,
            gold_shock_mode="none",
            staple_pantry_mult=2.0,
            food_price_extrapolation=False,
            tax_progressivity=1.0,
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
            enable_rent_tax_evasion=False,
            enable_realistic_visibility=True,
            enable_bank_audits=False,
            enable_mkt_stats_bureau=False,
            enable_active_survival=enable_active_survival,
            enable_food_riots=enable_food_riots,
        )

        init_alive = [c for c in sim.citizens.values() if c.alive]
        souls_start = len(init_alive) + sum(len(c.dependents_qtrs) for c in init_alive)
        souls_max = souls_start
        cpi_start = max(1e-6, float(sim.price_index))
        tail_start_q = max(1, quarters - 15)

        annual_le_samples: List[float] = []
        annual_gini_samples: List[float] = []
        annual_top1_samples: List[float] = []
        last_le_yr = 72.0

        # Survival & Famine accumulators
        famine_quarters = 0
        supply_famine_quarters = 0
        entitlement_famine_quarters = 0
        famine_y1_20 = 0
        famine_y21_100 = 0
        gig_food_bought_cum_u = 0.0
        wff_food_cum_u = 0.0
        wff_helpers_cum = 0
        wff_cash_cum_k = 0.0
        crime_food_stolen_cum_u = 0.0
        foraging_food_cum_u = 0.0
        kin_tot_cnt = 0
        charity_max_k = 0.0

        # Riot & Speculator Exposure accumulators
        riot_quarters = 0
        riot_risk_pct_q: List[float] = []
        riot_mob_cum = 0
        riot_merch_seized_cum_u = 0.0
        riot_farm_seized_cum_u = 0.0
        riot_merch_loss_cum_k = 0.0
        riot_damage_cum_k = 0.0
        riot_casualties_cum = 0
        riot_chill_qtrs_cum = 0
        crime_incidents_cum = 0
        merchant_grain_profit_cum_k = 0.0

        # Banking & Gold accumulators
        bank_switches_tot = 0
        fdic_bailout_cum_k = 0.0
        bail_in_cum_k = 0.0
        sh_levy_cum_k = 0.0
        gold_hoard_oz_q: List[float] = []
        gold_run_peak_q_k = 0.0
        gold_cover_min_pct = 999.0
        gold_wall_hits_tot = 0

        # Macro & Fiscal accumulators
        sovereign_default_qtrs = 0
        austerity_quarters = 0
        tax_rev_gdp_q: List[float] = []
        real_ubi_pa_q: List[float] = []
        real_out_pa_q: List[float] = []
        real_ess_pa_q: List[float] = []
        cpi_gdp_pa_q: List[float] = []
        unemp_rate_q: List[float] = []
        pol_rate_q: List[float] = []

        tail_pub_debt_gdp: List[float] = []
        tail_own: List[float] = []
        tail_real_out_pa: List[float] = []
        tail_real_ess_pa: List[float] = []
        tail_cpi_gdp_pa: List[float] = []

        yr_buf: Dict[str, List[float]] = {
            "riot_risk_pct": [],
            "gold_hoard_oz": [],
            "policy_rate_pct": [],
            "real_out_pa": [],
            "real_gdp_essentials_pa": [],
            "unemp_rate_pct": [],
        }
        yr_gig_food_u = 0.0
        yr_wff_food_u = 0.0
        yr_crime_food_u = 0.0
        yr_forage_food_u = 0.0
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

            # Survival channels
            g_food_q = float(diag.get("gig_food_bought_u", 0.0))
            wff_u_q = float(diag.get("wff_food_u", 0.0))
            wff_h_q = int(diag.get("wff_helpers_cnt", 0))
            wff_c_q = float(diag.get("wff_cash_k", 0.0))
            cr_food_q = float(diag.get("crime_food_stolen_u", 0.0))
            fg_food_q = float(diag.get("foraging_food_u", 0.0))

            gig_food_bought_cum_u += g_food_q
            wff_food_cum_u += wff_u_q
            wff_helpers_cum += wff_h_q
            wff_cash_cum_k += wff_c_q
            crime_food_stolen_cum_u += cr_food_q
            foraging_food_cum_u += fg_food_q
            yr_gig_food_u += g_food_q
            yr_wff_food_u += wff_u_q
            yr_crime_food_u += cr_food_q
            yr_forage_food_u += fg_food_q

            kin_tot_cnt += int(diag.get("kin_food_transfers_cnt", 0))
            ch_q = float(diag.get("private_charity_k", 0.0))
            if ch_q > charity_max_k:
                charity_max_k = ch_q

            # Riot & speculator exposure
            if bool(diag.get("riot_triggered", False)):
                riot_quarters += 1
            r_prob_pct = 100.0 * float(diag.get("riot_risk_prob", 0.0))
            riot_risk_pct_q.append(r_prob_pct)
            riot_mob_cum += int(diag.get("riot_mob_cnt", 0))
            riot_merch_seized_cum_u += float(diag.get("riot_merch_seized_u", 0.0))
            riot_farm_seized_cum_u += float(diag.get("riot_farm_seized_u", 0.0))
            riot_merch_loss_cum_k += float(diag.get("riot_merch_loss_k", 0.0))
            riot_damage_cum_k += float(diag.get("riot_damage_k", 0.0))
            riot_casualties_cum += int(diag.get("riot_casualties", 0))
            if int(diag.get("riot_chill_qtrs", 0)) > 0:
                riot_chill_qtrs_cum += 1
            crime_incidents_cum += int(diag.get("crime_incidents", 0))
            merchant_grain_profit_cum_k += float(diag.get("merchant_grain_profit_k", 0.0))

            # Banking & Gold
            bank_switches_tot += int(diag.get("bank_switches", 0))
            fdic_bailout_cum_k += float(diag.get("fdic_bailout_k", 0.0))
            bail_in_cum_k += float(diag.get("bail_in_haircut_k", 0.0))
            sh_levy_cum_k += float(diag.get("shareholder_levy_k", 0.0))
            gh_oz_now = float(diag.get("hh_gold_coin_oz", 0.0))
            gh_net_k = float(diag.get("gold_hoard_net_cents", 0)) / 100_000.0
            gc_act_pct = float(diag.get("gold_cover_actual_pct", 0.0))
            gold_hoard_oz_q.append(gh_oz_now)
            if gh_net_k > gold_run_peak_q_k:
                gold_run_peak_q_k = gh_net_k
            if monetary_regime == "gold_standard" and gc_act_pct < gold_cover_min_pct:
                gold_cover_min_pct = gc_act_pct
            gold_wall_hits_tot += int(diag.get("gold_wall_hits", 0))

            # Macro & Fiscal
            pol_r_now = float(diag["policy_rate_pct"])
            pol_rate_q.append(pol_r_now)
            pub_gdp_now = float(diag["pub_debt_gdp_pct"])
            tgdp_now = float(diag["tax_rev_gdp_pct"])
            own_pct_now = float(diag["homeownership_pct"])
            real_ubi_now = float(diag.get("ubi_per_adult_usd", 0.0)) / cpi_fac

            if float(diag.get("sovereign_defaults_k", 0.0)) > 0.0:
                sovereign_default_qtrs += 1
            if float(diag.get("treasury_austerity_mult", 1.0)) < 0.99:
                austerity_quarters += 1

            tax_rev_gdp_q.append(tgdp_now)
            real_ubi_pa_q.append(real_ubi_now)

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

            yr_buf["riot_risk_pct"].append(r_prob_pct)
            yr_buf["gold_hoard_oz"].append(gh_oz_now)
            yr_buf["policy_rate_pct"].append(pol_r_now)
            yr_buf["real_out_pa"].append(real_out_pa)
            yr_buf["real_gdp_essentials_pa"].append(real_ess_pa)
            yr_buf["unemp_rate_pct"].append(u_rate)

            if q >= tail_start_q:
                tail_pub_debt_gdp.append(pub_gdp_now)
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
                gini_now, top1_now = _compute_wealth_stats(sim, alive_c)
                annual_gini_samples.append(gini_now)
                annual_top1_samples.append(top1_now)

                rr_yr = statistics.mean(yr_buf["riot_risk_pct"])
                gh_yr = max(yr_buf["gold_hoard_oz"]) if yr_buf["gold_hoard_oz"] else 0.0
                pr_yr = statistics.mean(yr_buf["policy_rate_pct"])
                ro_yr = statistics.mean(yr_buf["real_out_pa"])
                re_yr = statistics.mean(yr_buf["real_gdp_essentials_pa"])
                ur_yr = statistics.mean(yr_buf["unemp_rate_pct"])
                bf_cum = float(diag.get("bank_failures_cum", 0))

                traj_annual["famine_cum"].append(float(famine_quarters))
                traj_annual["entitlement_famine_cum"].append(float(entitlement_famine_quarters))
                traj_annual["supply_famine_cum"].append(float(supply_famine_quarters))
                traj_annual["riot_cum"].append(float(riot_quarters))
                traj_annual["riot_risk_pct"].append(round(_safe_float(rr_yr), 3))
                traj_annual["riot_merch_loss_cum_k"].append(round(_safe_float(riot_merch_loss_cum_k), 2))
                traj_annual["riot_damage_cum_k"].append(round(_safe_float(riot_damage_cum_k), 2))
                traj_annual["gig_food_yr_u"].append(round(_safe_float(yr_gig_food_u), 2))
                traj_annual["wff_food_yr_u"].append(round(_safe_float(yr_wff_food_u), 2))
                traj_annual["crime_food_yr_u"].append(round(_safe_float(yr_crime_food_u), 2))
                traj_annual["foraging_food_yr_u"].append(round(_safe_float(yr_forage_food_u), 2))
                traj_annual["bank_failures_cum"].append(bf_cum)
                traj_annual["active_banks"].append(float(diag.get("active_banks_cnt", 4)))
                traj_annual["gold_hoard_oz"].append(round(_safe_float(gh_yr), 1))
                traj_annual["policy_rate_pct"].append(round(_safe_float(pr_yr), 2))
                traj_annual["real_out_pa"].append(round(_safe_float(ro_yr), 2))
                traj_annual["real_gdp_essentials_pa"].append(round(_safe_float(re_yr), 2))
                traj_annual["mean_tfp"].append(round(_safe_float(mean_tfp_now), 4))
                traj_annual["med_tfp"].append(round(_safe_float(med_tfp_now), 4))
                traj_annual["le_yrs"].append(round(_safe_float(le_now), 2))
                traj_annual["souls"].append(float(n_souls))
                traj_annual["wealth_gini"].append(round(_safe_float(gini_now), 4))
                traj_annual["unemp_rate_pct"].append(round(_safe_float(ur_yr), 2))

                if q in CHECKPOINT_QUARTERS:
                    checkpoints[f"Y{q // 4}"] = {
                        "famine_cum": float(famine_quarters),
                        "entitlement_famine_cum": float(entitlement_famine_quarters),
                        "supply_famine_cum": float(supply_famine_quarters),
                        "riot_cum": float(riot_quarters),
                        "riot_merch_loss_cum_k": round(_safe_float(riot_merch_loss_cum_k), 2),
                        "riot_damage_cum_k": round(_safe_float(riot_damage_cum_k), 2),
                        "bank_failures_cum": bf_cum,
                        "real_out_pa": round(_safe_float(ro_yr), 2),
                        "real_gdp_essentials_pa": round(_safe_float(re_yr), 2),
                        "mean_tfp": round(_safe_float(mean_tfp_now), 4),
                        "med_tfp": round(_safe_float(med_tfp_now), 4),
                        "le_yrs": round(_safe_float(le_now), 2),
                        "souls": float(n_souls),
                        "wealth_gini": round(_safe_float(gini_now), 4),
                        "gold_hoard_oz": round(_safe_float(gh_yr), 1),
                    }

                for k_buf in yr_buf:
                    yr_buf[k_buf].clear()
                yr_gig_food_u = 0.0
                yr_wff_food_u = 0.0
                yr_crime_food_u = 0.0
                yr_forage_food_u = 0.0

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

        metrics: Dict[str, Any] = {
            # Famine & Survival Channels
            "famine_quarters": int(famine_quarters),
            "supply_famine_quarters": int(supply_famine_quarters),
            "entitlement_famine_quarters": int(entitlement_famine_quarters),
            "famine_y1_20": int(famine_y1_20),
            "famine_y21_100": int(famine_y21_100),
            "gig_food_bought_cum_u": round(_safe_float(gig_food_bought_cum_u), 2),
            "wff_food_cum_u": round(_safe_float(wff_food_cum_u), 2),
            "wff_helpers_cum": int(wff_helpers_cum),
            "wff_cash_cum_k": round(_safe_float(wff_cash_cum_k), 2),
            "crime_food_stolen_cum_u": round(_safe_float(crime_food_stolen_cum_u), 2),
            "foraging_food_cum_u": round(_safe_float(foraging_food_cum_u), 2),
            "kin_transfers_total_cnt": int(kin_tot_cnt),
            # Riots & Speculator Exposure
            "riot_quarters": int(riot_quarters),
            "riot_risk_avg_pct": round(_safe_float(statistics.mean(riot_risk_pct_q) if riot_risk_pct_q else 0.0), 3),
            "riot_mob_cum": int(riot_mob_cum),
            "riot_merch_seized_cum_u": round(_safe_float(riot_merch_seized_cum_u), 2),
            "riot_farm_seized_cum_u": round(_safe_float(riot_farm_seized_cum_u), 2),
            "riot_merch_loss_cum_k": round(_safe_float(riot_merch_loss_cum_k), 2),
            "riot_damage_cum_k": round(_safe_float(riot_damage_cum_k), 2),
            "riot_casualties_cum": int(riot_casualties_cum),
            "riot_chill_qtrs_cum": int(riot_chill_qtrs_cum),
            "crime_incidents_cum": int(crime_incidents_cum),
            "merchant_grain_profit_cum_k": round(_safe_float(merchant_grain_profit_cum_k), 2),
            # Banking & Gold
            "bank_failures_total": int(last_diag.get("bank_failures_cum", 0)),
            "bank_entries_cum": int(last_diag.get("bank_entries_cum", 0)),
            "bank_exits_cum": int(last_diag.get("bank_exits_cum", 0)),
            "active_banks_end": int(last_diag.get("active_banks_cnt", 4)),
            "bank_switches_total": int(bank_switches_tot),
            "fdic_bailout_cum_k": round(_safe_float(fdic_bailout_cum_k), 2),
            "bail_in_cum_k": round(_safe_float(bail_in_cum_k), 2),
            "shareholder_levy_cum_k": round(_safe_float(sh_levy_cum_k), 2),
            "gold_hoard_peak_oz": round(_safe_float(max(gold_hoard_oz_q) if gold_hoard_oz_q else 0.0), 2),
            "gold_hoard_avg_oz": round(_safe_float(statistics.mean(gold_hoard_oz_q) if gold_hoard_oz_q else 0.0), 2),
            "gold_run_peak_q_k": round(_safe_float(gold_run_peak_q_k), 2),
            "gold_convertibility_suspended_qtrs": int(last_diag.get("gold_convertibility_suspended_qtrs", 0)),
            "gold_cover_min_pct": round(_safe_float(gold_cover_min_pct if gold_cover_min_pct < 998.0 else 0.0), 2),
            "gold_wall_hits_total": int(gold_wall_hits_tot),
            # Macro, Innovation, Longevity, Fiscal & Inequality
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
            "tax_rev_gdp_avg_pct": round(_safe_float(statistics.mean(tax_rev_gdp_q) if tax_rev_gdp_q else 0.0), 2),
            "real_ubi_per_adult_avg": round(_safe_float(statistics.mean(real_ubi_pa_q) if real_ubi_pa_q else 0.0), 2),
            "pub_debt_gdp_end_pct": round(_safe_float(statistics.mean(tail_pub_debt_gdp) if tail_pub_debt_gdp else 0.0), 2),
            "sovereign_default_qtrs": int(sovereign_default_qtrs),
            "austerity_quarters": int(austerity_quarters),
            "wealth_gini_end": round(_safe_float(wealth_gini_end), 4),
            "wealth_gini_avg": round(_safe_float(wealth_gini_avg), 4),
            "top1_wealth_share_end_pct": round(_safe_float(top1_end), 2),
            "homeownership_end_pct": round(_safe_float(statistics.mean(tail_own) if tail_own else 0.0), 2),
            "unemp_rate_avg_pct": round(_safe_float(statistics.mean(unemp_rate_q) if unemp_rate_q else 0.0), 2),
            "cpi_inflation_cagr_pct": round(_safe_float(cpi_inflation_cagr_pct), 2),
            "ngdp_cagr_pct": round(_safe_float(ngdp_cagr_pct), 2),
            "policy_rate_avg_pct": round(_safe_float(statistics.mean(pol_rate_q) if pol_rate_q else 0.0), 2),
            "policy_rate_max_pct": round(_safe_float(max(pol_rate_q) if pol_rate_q else 0.0), 2),
            "policy_rate_std_pct": round(_safe_float(statistics.stdev(pol_rate_q) if len(pol_rate_q) >= 2 else 0.0), 2),
            "spoil_food_perish_end_pct": round(_safe_float(float(last_diag.get("spoil_food_perish_pct", 25.0))), 2),
            # Core Invariants
            "private_charity_max_k": round(_safe_float(charity_max_k), 2),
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
            "block": block,
            "monetary_regime": monetary_regime,
            "enable_active_survival": enable_active_survival,
            "enable_food_riots": enable_food_riots,
            "world_seed": world_seed,
            "nat_seed": nat_seed,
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
            "block": block,
            "monetary_regime": monetary_regime,
            "enable_active_survival": enable_active_survival,
            "enable_food_riots": enable_food_riots,
            "world_seed": world_seed,
            "nat_seed": nat_seed,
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
        "block": spec["block"],
        "short_label": spec["short_label"],
        "label": spec["label"],
        "color": spec["color"],
        "monetary_regime": spec["monetary_regime"],
        "enable_active_survival": spec["enable_active_survival"],
        "enable_food_riots": spec["enable_food_riots"],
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
        ("S1_vs_S0", "S1_ngdp_survival", "S0_ngdp_v61"),
        ("S2_vs_S0", "S2_ngdp_v62_riots", "S0_ngdp_v61"),
        ("S2_vs_S1", "S2_ngdp_v62_riots", "S1_ngdp_survival"),
        ("G1_vs_G0", "G1_gold40_survival", "G0_gold40_v61"),
        ("G2_vs_G0", "G2_gold40_v62_riots", "G0_gold40_v61"),
        ("G2_vs_G1", "G2_gold40_v62_riots", "G1_gold40_survival"),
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
    parser = argparse.ArgumentParser(
        description="Experiment 14: Active Survival Economy & Endogenous Food Riots (18 Century Worlds, v6.2)"
    )
    parser.add_argument("--workers", type=int, default=min(6, os.cpu_count() or 4))
    parser.add_argument("--quarters", type=int, default=HORIZON_QUARTERS)
    parser.add_argument("--out-json", type=str, default="results/exp14_active_survival_riots.json")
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
        f"Launching Experiment 14 (v6.2 Active Survival Economy & Endogenous Food Riots): "
        f"{len(jobs)} worlds ({len(CELLS_SPEC)} cells x {len(MATCHED_SEEDS)} matched seeds x {args.quarters}q) "
        f"on {args.workers} workers...",
        flush=True,
    )

    results: List[Dict[str, Any]] = []
    with ProcessPoolExecutor(max_workers=max(1, int(args.workers))) as ex:
        for i, res in enumerate(ex.map(run_exp14_world, jobs), 1):
            results.append(res)
            if res.get("ok"):
                m = res["metrics"]
                print(
                    f"  [{i:2d}/{len(jobs)}] {res['cell_id']:19s} s={res['world_seed']} "
                    f"({res['elapsed_sec']:5.1f}s) | Fam={m['famine_quarters']:2d} (Ent={m['entitlement_famine_quarters']:2d},Sup={m['supply_famine_quarters']:2d}) "
                    f"Riots={m['riot_quarters']:2d} MerchLoss=${m['riot_merch_loss_cum_k']:6.1f}k Dmg=${m['riot_damage_cum_k']:6.1f}k Cas={m['riot_casualties_cum']:3d} "
                    f"WFF={m['wff_food_cum_u']:7.0f}u Gig={m['gig_food_bought_cum_u']:7.0f}u CrF={m['crime_food_stolen_cum_u']:6.0f}u "
                    f"BkF={m['bank_failures_total']:3d} LE={m['le_end_yrs']:5.1f} Souls={m['souls_end']:5d} drift={m['max_sfc_drift_cents']}",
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
            "experiment": "Experiment 14 — Active Survival Economy & Endogenous Food Riots (v6.2)",
            "version": "v6.2",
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
    if not out_path.is_absolute():
        out_path = REPO_ROOT / out_path
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2)

    print("\n=== EXPERIMENT 14 SUMMARY TABLE (MEAN ACROSS 3 MATCHED CENTURY WORLDS) ===")
    print(
        f"{'Cell':19s} | {'Fam':4s} {'Ent':4s} {'Sup':4s} | {'Riot':4s} {'MLoss$k':8s} {'Dmg$k':8s} {'Cas':5s} | "
        f"{'GigU':8s} {'WFFU':8s} {'CrFU':7s} | {'BkF':5s} {'rOut':6s} {'TFP':5s} {'LE':5s} {'Souls':6s}"
    )
    print("-" * 145)
    for cid in payload["cell_order"]:
        m = cells_out[cid]["mean"]
        print(
            f"{cid:19s} | {m['famine_quarters']:4.1f} {m['entitlement_famine_quarters']:4.1f} {m['supply_famine_quarters']:4.1f} | "
            f"{m['riot_quarters']:4.1f} {m['riot_merch_loss_cum_k']:8.1f} {m['riot_damage_cum_k']:8.1f} {m['riot_casualties_cum']:5.1f} | "
            f"{m['gig_food_bought_cum_u']:8.0f} {m['wff_food_cum_u']:8.0f} {m['crime_food_stolen_cum_u']:7.0f} | "
            f"{m['bank_failures_total']:5.1f} {m['real_output_per_adult_end']:6.0f} {m['mean_tfp_end']:5.2f} "
            f"{m['le_end_yrs']:5.1f} {m['souls_end']:6.0f}"
        )
    print(
        f"\nIntegrity: {n_ok}/{len(results)} OK, crashes={n_fail}, max_drift=${max_drift/100:.2f}, "
        f"nan_inf={tot_nan}, zombie_banks={tot_zb}, ghost_zombies={tot_gz}, "
        f"private_charity_max=${max_charity:.2f}k, total_tx={tot_tx:,}"
    )
    print(f"Saved -> {out_path} in {payload['meta']['elapsed_sec']}s")


if __name__ == "__main__":
    main()
