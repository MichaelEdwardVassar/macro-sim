"""
run_visibility_audits_experiment.py
Experiment 13 — 21-World 100-Year (400-Quarter) Epistemic Visibility &
Modern State Bureaucracy Cost-Benefit Study (v6.1).

Design (7 Policy Cells x 3 Matched Seeds {101, 202, 303} = 21 Paired Century Worlds = 8,400 quarters):
  Common Clean v6.0/v6.1 baseline across all 21 worlds:
    - Omniscient private charity REMOVED (private_charity_k == $0.00k; kin sharing intact)
    - Halved cold-chain R&D spoilage slope (0.225, 12%/qtr floor)
    - 100% off-the-books household P2P services & illegal vice
    - rd_speed_mult=1.0, top_tax_pct=35.0, tax_progressivity=1.0, reserve_req_pct=10.0,
      gov_spend_mult=1.00, staple_pantry_mult=2.0, food_price_extrapolation=False,
      market_clearing_treasury=True, spending_coupling=1.0, fed_backstop=False,
      pay_ior=False, sterilize_ior=False, enable_vice_markets=True, vice_legal=False,
      use_bea_depreciation=True, enable_grain_futures=True, enable_deep_futures=True,
      enable_going_concern_ma=True, enable_dynamic_banking=True, init_banks=4,
      enable_smooth_fiscal_school=True, enable_gig_clearing=True, enable_organic_dynamics=True,
      init_adults=1000, init_merchant_grain_qtrs=0.85,
      enable_v60_livestock=True, enable_v60_heirloom=True,
      enable_v60_cold_chain=True, enable_v60_social_forage=True,
      enable_targeted_food_relief=False, enable_rent_tax_evasion=False,
      nat_seed = 90000 + world_seed.

  Block A — Fiat NGDP Level 4% Visibility & Modern State Bureaucracy Cost-Benefit (15 worlds):
    1. E0_omniscient     : Legacy Omniscient (enable_realistic_visibility=False)
    2. E1_v61_base       : New v6.1 Default (4q Lagged/Noisy Bank CAR + Live Stress + Zero-Lag Local K=4 Sampling; Modern State ALL OFF)
    3. E2_bank_audits    : v6.1 + Modern State: Bank Audits (GOV_AUDIT payroll + quarterly audits + Early PCA)
    4. E3_stats_bureau   : v6.1 + Modern State: Stats Bureau (GOV_STATS payroll + low-noise town surveys)
    5. E4_both_bureaus   : v6.1 + BOTH Bank Audits & Stats Bureau

  Block B — Gold Standard (40% Classical Cover + Hoarding Runs) Bank-Disclosure Stress Test (6 worlds):
    6. E5_gold40_v61     : Gold 40% under v6.1 Lagged/Noisy Bank CAR (Modern State OFF)
    7. E6_gold40_audited : Gold 40% + Modern State: Bank Audits (tests whether paid audits curb hoarding cliff runs)

Outputs full structured JSON -> results/exp13_visibility_modern_state.json.

Usage:
  .venv/bin/python run_visibility_audits_experiment.py --workers 12 --out-json results/exp13_visibility_modern_state.json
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
    # Block A — Fiat NGDP Level 4%
    {
        "cell_id": "E0_omniscient",
        "block": "fiat_ngdp4",
        "short_label": "E0 · Omniscient (v6.0)",
        "label": "E0 — Legacy Omniscient (v6.0, Visibility Off, Bureaus Off)",
        "color": "#64748b",
        "seeds": MATCHED_SEEDS,
        "monetary_regime": "ngdp_level",
        "monetary_target_pct": 4.0,
        "enable_realistic_visibility": False,
        "enable_bank_audits": False,
        "enable_mkt_stats_bureau": False,
    },
    {
        "cell_id": "E1_v61_base",
        "block": "fiat_ngdp4",
        "short_label": "E1 · v6.1 Default",
        "label": "E1 — New v6.1 Default (Lagged CAR + Local K=4 Sampling, Bureaus Off)",
        "color": "#38bdf8",
        "seeds": MATCHED_SEEDS,
        "monetary_regime": "ngdp_level",
        "monetary_target_pct": 4.0,
        "enable_realistic_visibility": True,
        "enable_bank_audits": False,
        "enable_mkt_stats_bureau": False,
    },
    {
        "cell_id": "E2_bank_audits",
        "block": "fiat_ngdp4",
        "short_label": "E2 · + Bank Audits",
        "label": "E2 — v6.1 + Modern State: Bank Audits (GOV_AUDIT + Quarterly Audits + PCA)",
        "color": "#10b981",
        "seeds": MATCHED_SEEDS,
        "monetary_regime": "ngdp_level",
        "monetary_target_pct": 4.0,
        "enable_realistic_visibility": True,
        "enable_bank_audits": True,
        "enable_mkt_stats_bureau": False,
    },
    {
        "cell_id": "E3_stats_bureau",
        "block": "fiat_ngdp4",
        "short_label": "E3 · + Stats Bureau",
        "label": "E3 — v6.1 + Modern State: Stats Bureau (GOV_STATS + Low-Noise Surveys)",
        "color": "#a855f7",
        "seeds": MATCHED_SEEDS,
        "monetary_regime": "ngdp_level",
        "monetary_target_pct": 4.0,
        "enable_realistic_visibility": True,
        "enable_bank_audits": False,
        "enable_mkt_stats_bureau": True,
    },
    {
        "cell_id": "E4_both_bureaus",
        "block": "fiat_ngdp4",
        "short_label": "E4 · + Both Bureaus",
        "label": "E4 — v6.1 + BOTH Bank Audits & Stats Bureau (Full Modern State)",
        "color": "#22c55e",
        "seeds": MATCHED_SEEDS,
        "monetary_regime": "ngdp_level",
        "monetary_target_pct": 4.0,
        "enable_realistic_visibility": True,
        "enable_bank_audits": True,
        "enable_mkt_stats_bureau": True,
    },
    # Block B — Gold Standard 40% Classical Cover + Hoarding Runs
    {
        "cell_id": "E5_gold40_v61",
        "block": "gold40",
        "short_label": "E5 · Gold 40% v6.1",
        "label": "E5 — Gold 40% Cover + Hoarding Runs (v6.1 Lagged CAR, Un-Audited)",
        "color": "#f59e0b",
        "seeds": MATCHED_SEEDS,
        "monetary_regime": "gold_standard",
        "monetary_target_pct": 1.5,
        "gold_cover_pct": 40.0,
        "gold_mining_mode": "elastic",
        "gold_hoarding_runs": True,
        "gold_shock_mode": "none",
        "enable_realistic_visibility": True,
        "enable_bank_audits": False,
        "enable_mkt_stats_bureau": False,
    },
    {
        "cell_id": "E6_gold40_audited",
        "block": "gold40",
        "short_label": "E6 · Gold 40% + Audits",
        "label": "E6 — Gold 40% Cover + Hoarding Runs + Modern State: Bank Audits",
        "color": "#eab308",
        "seeds": MATCHED_SEEDS,
        "monetary_regime": "gold_standard",
        "monetary_target_pct": 1.5,
        "gold_cover_pct": 40.0,
        "gold_mining_mode": "elastic",
        "gold_hoarding_runs": True,
        "gold_shock_mode": "none",
        "enable_realistic_visibility": True,
        "enable_bank_audits": True,
        "enable_mkt_stats_bureau": False,
    },
]

METRIC_KEYS: List[str] = [
    # Epistemic Error & Bureaucracy Cost
    "bank_car_report_rmse_avg_pp",
    "wage_signal_err_avg_pct",
    "roi_signal_err_avg_pp",
    "gov_auditors_avg_cnt",
    "gov_audit_payroll_cum_k",
    "gov_audit_payroll_gdp_pct",
    "gov_stats_avg_cnt",
    "gov_stats_payroll_cum_k",
    "gov_stats_payroll_gdp_pct",
    "total_bureau_payroll_cum_k",
    "total_bureau_payroll_gdp_pct",
    "bank_pca_interventions_total",
    "bank_pca_qtrs",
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
    # Famine & Agro-Resilience
    "famine_quarters",
    "supply_famine_quarters",
    "entitlement_famine_quarters",
    "famine_y1_20",
    "famine_y21_100",
    "kin_transfers_total_cnt",
    "private_charity_max_k",
    "spoil_food_perish_end_pct",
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
    # Integrity
    "total_tx",
    "max_sfc_drift_cents",
    "nan_inf_count",
    "zombie_bank_qtrs",
    "ghost_zombie_qtrs",
]

STAT_METRICS: List[str] = [
    "bank_car_report_rmse_avg_pp",
    "wage_signal_err_avg_pct",
    "roi_signal_err_avg_pp",
    "gov_audit_payroll_cum_k",
    "gov_audit_payroll_gdp_pct",
    "gov_stats_payroll_cum_k",
    "gov_stats_payroll_gdp_pct",
    "total_bureau_payroll_gdp_pct",
    "bank_pca_interventions_total",
    "bank_failures_total",
    "fdic_bailout_cum_k",
    "bail_in_cum_k",
    "active_banks_end",
    "gold_hoard_peak_oz",
    "gold_run_peak_q_k",
    "gold_convertibility_suspended_qtrs",
    "gold_cover_min_pct",
    "famine_quarters",
    "supply_famine_quarters",
    "entitlement_famine_quarters",
    "real_output_per_adult_end",
    "real_gdp_essentials_pa_end",
    "cpi_real_gdp_per_adult_end",
    "mean_tfp_end",
    "med_frontier_tfp_end",
    "le_end_yrs",
    "le_median_yrs",
    "souls_end",
    "real_ubi_per_adult_avg",
    "pub_debt_gdp_end_pct",
    "wealth_gini_end",
    "unemp_rate_avg_pct",
    "policy_rate_avg_pct",
    "policy_rate_std_pct",
]

ANNUAL_TRAJ_FIELDS: List[str] = [
    "bank_car_rmse_pp",
    "wage_err_pct",
    "roi_err_pp",
    "bureau_payroll_gdp_pct",
    "pca_interventions_yr",
    "bank_failures_cum",
    "active_banks",
    "gold_hoard_oz",
    "gold_cover_pct",
    "policy_rate_pct",
    "famine_cum",
    "real_out_pa",
    "real_gdp_essentials_pa",
    "mean_tfp",
    "med_tfp",
    "le_yrs",
    "souls",
    "real_ubi_pa",
    "wealth_gini",
]

CHECKPOINT_FIELDS: List[str] = [
    "bank_car_rmse_pp",
    "wage_err_pct",
    "roi_err_pp",
    "bank_failures_cum",
    "famine_cum",
    "real_out_pa",
    "real_gdp_essentials_pa",
    "mean_tfp",
    "le_yrs",
    "souls",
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


def run_exp13_world(spec: Dict[str, Any]) -> Dict[str, Any]:
    cell_id = str(spec["cell_id"])
    block = str(spec["block"])
    monetary_regime = str(spec["monetary_regime"])
    monetary_target_pct = float(spec["monetary_target_pct"])
    gold_cover_pct = float(spec.get("gold_cover_pct", 40.0))
    gold_mining_mode = str(spec.get("gold_mining_mode", "elastic"))
    gold_hoarding_runs = bool(spec.get("gold_hoarding_runs", True))
    gold_shock_mode = str(spec.get("gold_shock_mode", "none"))
    enable_realistic_visibility = bool(spec["enable_realistic_visibility"])
    enable_bank_audits = bool(spec["enable_bank_audits"])
    enable_mkt_stats_bureau = bool(spec["enable_mkt_stats_bureau"])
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
            gold_mining_mode=gold_mining_mode,
            gold_hoarding_runs=gold_hoarding_runs,
            gold_shock_mode=gold_shock_mode,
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
            enable_realistic_visibility=enable_realistic_visibility,
            enable_bank_audits=enable_bank_audits,
            enable_mkt_stats_bureau=enable_mkt_stats_bureau,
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
            gold_mining_mode=gold_mining_mode,
            gold_hoarding_runs=gold_hoarding_runs,
            gold_shock_mode=gold_shock_mode,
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
            enable_realistic_visibility=enable_realistic_visibility,
            enable_bank_audits=enable_bank_audits,
            enable_mkt_stats_bureau=enable_mkt_stats_bureau,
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

        # Epistemic & Bureaucracy accumulators
        car_rmse_q: List[float] = []
        wage_err_q: List[float] = []
        roi_err_q: List[float] = []
        auditors_cnt_q: List[float] = []
        stats_cnt_q: List[float] = []
        audit_pay_cum_k = 0.0
        stats_pay_cum_k = 0.0
        va_gdp_q_cum_k = 0.0
        pca_tot = 0
        pca_qtrs = 0

        # Banking & Gold accumulators
        bank_switches_tot = 0
        fdic_bailout_cum_k = 0.0
        bail_in_cum_k = 0.0
        sh_levy_cum_k = 0.0
        gold_hoard_oz_q: List[float] = []
        gold_run_peak_q_k = 0.0
        gold_cover_min_pct = 999.0
        gold_wall_hits_tot = 0

        # Famine, Fiscal & Macro accumulators
        famine_quarters = 0
        supply_famine_quarters = 0
        entitlement_famine_quarters = 0
        famine_y1_20 = 0
        famine_y21_100 = 0
        kin_tot_cnt = 0
        charity_max_k = 0.0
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
            "bank_car_rmse_pp": [],
            "wage_err_pct": [],
            "roi_err_pp": [],
            "gold_hoard_oz": [],
            "gold_cover_pct": [],
            "policy_rate_pct": [],
            "real_out_pa": [],
            "real_gdp_essentials_pa": [],
            "real_ubi_pa": [],
        }
        yr_bureau_pay_k = 0.0
        yr_va_gdp_k = 0.0
        yr_pca = 0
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
            va_gdp_q_k = max(1e-6, float(diag.get("va_gdp_ann_k", ngdp_k_now)) / 4.0)
            va_gdp_q_cum_k += va_gdp_q_k
            yr_va_gdp_k += va_gdp_q_k

            # Epistemic & Bureaucracy
            car_rmse_now = float(diag.get("bank_car_report_rmse_pp", 0.0))
            w_err_now = float(diag.get("wage_signal_err_pct", 0.0))
            r_err_now = float(diag.get("roi_signal_err_pp", 0.0))
            aud_cnt_now = int(diag.get("gov_auditors_cnt", 0))
            sts_cnt_now = int(diag.get("gov_stats_cnt", 0))
            aud_pay_now = float(diag.get("gov_audit_payroll_k", 0.0))
            sts_pay_now = float(diag.get("gov_stats_payroll_k", 0.0))
            pca_now = int(diag.get("bank_pca_interventions_q", 0))

            car_rmse_q.append(car_rmse_now)
            wage_err_q.append(w_err_now)
            roi_err_q.append(r_err_now)
            auditors_cnt_q.append(float(aud_cnt_now))
            stats_cnt_q.append(float(sts_cnt_now))
            audit_pay_cum_k += aud_pay_now
            stats_pay_cum_k += sts_pay_now
            yr_bureau_pay_k += aud_pay_now + sts_pay_now
            pca_tot += pca_now
            yr_pca += pca_now
            if pca_now > 0:
                pca_qtrs += 1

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

            kin_tot_cnt += int(diag.get("kin_food_transfers_cnt", 0))
            ch_q = float(diag.get("private_charity_k", 0.0))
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

            yr_buf["bank_car_rmse_pp"].append(car_rmse_now)
            yr_buf["wage_err_pct"].append(w_err_now)
            yr_buf["roi_err_pp"].append(r_err_now)
            yr_buf["gold_hoard_oz"].append(gh_oz_now)
            yr_buf["gold_cover_pct"].append(gc_act_pct)
            yr_buf["policy_rate_pct"].append(pol_r_now)
            yr_buf["real_out_pa"].append(real_out_pa)
            yr_buf["real_gdp_essentials_pa"].append(real_ess_pa)
            yr_buf["real_ubi_pa"].append(real_ubi_now)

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

                crmse_yr = statistics.mean(yr_buf["bank_car_rmse_pp"])
                werr_yr = statistics.mean(yr_buf["wage_err_pct"])
                rerr_yr = statistics.mean(yr_buf["roi_err_pp"])
                bpay_gdp_yr = 100.0 * yr_bureau_pay_k / max(1e-6, yr_va_gdp_k)
                gh_yr = max(yr_buf["gold_hoard_oz"]) if yr_buf["gold_hoard_oz"] else 0.0
                gc_yr = statistics.mean(yr_buf["gold_cover_pct"])
                pr_yr = statistics.mean(yr_buf["policy_rate_pct"])
                ro_yr = statistics.mean(yr_buf["real_out_pa"])
                re_yr = statistics.mean(yr_buf["real_gdp_essentials_pa"])
                ub_yr = statistics.mean(yr_buf["real_ubi_pa"])
                bf_cum = float(diag.get("bank_failures_cum", 0))

                traj_annual["bank_car_rmse_pp"].append(round(_safe_float(crmse_yr), 3))
                traj_annual["wage_err_pct"].append(round(_safe_float(werr_yr), 3))
                traj_annual["roi_err_pp"].append(round(_safe_float(rerr_yr), 3))
                traj_annual["bureau_payroll_gdp_pct"].append(round(_safe_float(bpay_gdp_yr), 3))
                traj_annual["pca_interventions_yr"].append(float(yr_pca))
                traj_annual["bank_failures_cum"].append(bf_cum)
                traj_annual["active_banks"].append(float(diag.get("active_banks_cnt", 4)))
                traj_annual["gold_hoard_oz"].append(round(_safe_float(gh_yr), 1))
                traj_annual["gold_cover_pct"].append(round(_safe_float(gc_yr), 2))
                traj_annual["policy_rate_pct"].append(round(_safe_float(pr_yr), 2))
                traj_annual["famine_cum"].append(float(famine_quarters))
                traj_annual["real_out_pa"].append(round(_safe_float(ro_yr), 2))
                traj_annual["real_gdp_essentials_pa"].append(round(_safe_float(re_yr), 2))
                traj_annual["mean_tfp"].append(round(_safe_float(mean_tfp_now), 4))
                traj_annual["med_tfp"].append(round(_safe_float(med_tfp_now), 4))
                traj_annual["le_yrs"].append(round(_safe_float(le_now), 2))
                traj_annual["souls"].append(float(n_souls))
                traj_annual["real_ubi_pa"].append(round(_safe_float(ub_yr), 2))
                traj_annual["wealth_gini"].append(round(_safe_float(gini_now), 4))

                if q in CHECKPOINT_QUARTERS:
                    checkpoints[f"Y{q // 4}"] = {
                        "bank_car_rmse_pp": round(_safe_float(crmse_yr), 3),
                        "wage_err_pct": round(_safe_float(werr_yr), 3),
                        "roi_err_pp": round(_safe_float(rerr_yr), 3),
                        "bank_failures_cum": bf_cum,
                        "famine_cum": float(famine_quarters),
                        "real_out_pa": round(_safe_float(ro_yr), 2),
                        "real_gdp_essentials_pa": round(_safe_float(re_yr), 2),
                        "mean_tfp": round(_safe_float(mean_tfp_now), 4),
                        "le_yrs": round(_safe_float(le_now), 2),
                        "souls": float(n_souls),
                        "gold_hoard_oz": round(_safe_float(gh_yr), 1),
                    }

                for k_buf in yr_buf:
                    yr_buf[k_buf].clear()
                yr_bureau_pay_k = 0.0
                yr_va_gdp_k = 0.0
                yr_pca = 0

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

        audit_gdp_pct = 100.0 * audit_pay_cum_k / max(1e-6, va_gdp_q_cum_k)
        stats_gdp_pct = 100.0 * stats_pay_cum_k / max(1e-6, va_gdp_q_cum_k)
        tot_bur_k = audit_pay_cum_k + stats_pay_cum_k
        tot_bur_gdp_pct = 100.0 * tot_bur_k / max(1e-6, va_gdp_q_cum_k)

        metrics: Dict[str, Any] = {
            "bank_car_report_rmse_avg_pp": round(_safe_float(statistics.mean(car_rmse_q) if car_rmse_q else 0.0), 3),
            "wage_signal_err_avg_pct": round(_safe_float(statistics.mean(wage_err_q) if wage_err_q else 0.0), 3),
            "roi_signal_err_avg_pp": round(_safe_float(statistics.mean(roi_err_q) if roi_err_q else 0.0), 3),
            "gov_auditors_avg_cnt": round(_safe_float(statistics.mean(auditors_cnt_q) if auditors_cnt_q else 0.0), 2),
            "gov_audit_payroll_cum_k": round(_safe_float(audit_pay_cum_k), 2),
            "gov_audit_payroll_gdp_pct": round(_safe_float(audit_gdp_pct), 4),
            "gov_stats_avg_cnt": round(_safe_float(statistics.mean(stats_cnt_q) if stats_cnt_q else 0.0), 2),
            "gov_stats_payroll_cum_k": round(_safe_float(stats_pay_cum_k), 2),
            "gov_stats_payroll_gdp_pct": round(_safe_float(stats_gdp_pct), 4),
            "total_bureau_payroll_cum_k": round(_safe_float(tot_bur_k), 2),
            "total_bureau_payroll_gdp_pct": round(_safe_float(tot_bur_gdp_pct), 4),
            "bank_pca_interventions_total": int(pca_tot),
            "bank_pca_qtrs": int(pca_qtrs),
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
            "famine_quarters": int(famine_quarters),
            "supply_famine_quarters": int(supply_famine_quarters),
            "entitlement_famine_quarters": int(entitlement_famine_quarters),
            "famine_y1_20": int(famine_y1_20),
            "famine_y21_100": int(famine_y21_100),
            "kin_transfers_total_cnt": int(kin_tot_cnt),
            "private_charity_max_k": round(_safe_float(charity_max_k), 2),
            "spoil_food_perish_end_pct": round(_safe_float(float(last_diag.get("spoil_food_perish_pct", 25.0))), 2),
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
            "enable_realistic_visibility": enable_realistic_visibility,
            "enable_bank_audits": enable_bank_audits,
            "enable_mkt_stats_bureau": enable_mkt_stats_bureau,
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
            "enable_realistic_visibility": enable_realistic_visibility,
            "enable_bank_audits": enable_bank_audits,
            "enable_mkt_stats_bureau": enable_mkt_stats_bureau,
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
        "enable_realistic_visibility": spec["enable_realistic_visibility"],
        "enable_bank_audits": spec["enable_bank_audits"],
        "enable_mkt_stats_bureau": spec["enable_mkt_stats_bureau"],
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
        ("E1_vs_E0", "E1_v61_base", "E0_omniscient"),
        ("E2_vs_E1", "E2_bank_audits", "E1_v61_base"),
        ("E3_vs_E1", "E3_stats_bureau", "E1_v61_base"),
        ("E4_vs_E1", "E4_both_bureaus", "E1_v61_base"),
        ("E4_vs_E0", "E4_both_bureaus", "E0_omniscient"),
        ("E2_vs_E0", "E2_bank_audits", "E0_omniscient"),
        ("E3_vs_E0", "E3_stats_bureau", "E0_omniscient"),
        ("E6_vs_E5", "E6_gold40_audited", "E5_gold40_v61"),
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
    parser = argparse.ArgumentParser(description="Experiment 13: Epistemic Visibility & Modern State Bureaucracies (21 Century Worlds)")
    parser.add_argument("--workers", type=int, default=min(12, os.cpu_count() or 4))
    parser.add_argument("--quarters", type=int, default=HORIZON_QUARTERS)
    parser.add_argument("--out-json", type=str, default="results/exp13_visibility_modern_state.json")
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
        f"Launching Experiment 13 (v6.1 Epistemic Visibility & Modern State Bureaucracies): "
        f"{len(jobs)} worlds ({len(CELLS_SPEC)} cells x {len(MATCHED_SEEDS)} matched seeds x {args.quarters}q) "
        f"on {args.workers} workers...",
        flush=True,
    )

    results: List[Dict[str, Any]] = []
    with ProcessPoolExecutor(max_workers=max(1, int(args.workers))) as ex:
        for i, res in enumerate(ex.map(run_exp13_world, jobs), 1):
            results.append(res)
            if res.get("ok"):
                m = res["metrics"]
                print(
                    f"  [{i:2d}/{len(jobs)}] {res['cell_id']:17s} s={res['world_seed']} "
                    f"({res['elapsed_sec']:5.1f}s) | rmse={m['bank_car_report_rmse_avg_pp']:4.2f}pp "
                    f"wErr={m['wage_signal_err_avg_pct']:4.2f}% roiErr={m['roi_signal_err_avg_pp']:4.2f}pp "
                    f"bur={m['total_bureau_payroll_gdp_pct']:5.3f}%GDP pca={m['bank_pca_interventions_total']:4d} "
                    f"BkF={m['bank_failures_total']:3d} Fam={m['famine_quarters']:2d} "
                    f"TFP={m['mean_tfp_end']:4.2f} LE={m['le_end_yrs']:5.1f} souls={m['souls_end']:5d} "
                    f"hoardPk={m['gold_hoard_peak_oz']:6.0f}oz drift={m['max_sfc_drift_cents']}",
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
            "experiment": "Experiment 13 — Epistemic Visibility & Modern State Bureaucracies (v6.1)",
            "version": "v6.1",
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

    print("\n=== EXPERIMENT 13 SUMMARY TABLE (MEAN ACROSS 3 MATCHED CENTURY WORLDS) ===")
    print(
        f"{'Cell':17s} | {'CARe':5s} {'WagE':5s} {'ROIe':5s} | {'Bur$k':7s} {'Bur%Y':6s} {'PCA':5s} | "
        f"{'BkF':5s} {'Bail$k':7s} {'HrdOz':7s} {'Susp':4s} | {'Fam':4s} {'rOut':6s} {'EssY':6s} {'TFP':5s} {'LE':5s} {'Souls':6s}"
    )
    print("-" * 145)
    for cid in payload["cell_order"]:
        m = cells_out[cid]["mean"]
        print(
            f"{cid:17s} | {m['bank_car_report_rmse_avg_pp']:4.2f}p {m['wage_signal_err_avg_pct']:4.2f}% {m['roi_signal_err_avg_pp']:4.2f}p | "
            f"{m['total_bureau_payroll_cum_k']:7.1f} {m['total_bureau_payroll_gdp_pct']:5.3f}% {m['bank_pca_interventions_total']:5.0f} | "
            f"{m['bank_failures_total']:5.1f} {m['fdic_bailout_cum_k']:7.1f} {m['gold_hoard_peak_oz']:7.0f} {m['gold_convertibility_suspended_qtrs']:4.1f} | "
            f"{m['famine_quarters']:4.1f} {m['real_output_per_adult_end']:6.0f} {m['real_gdp_essentials_pa_end']:6.0f} "
            f"{m['mean_tfp_end']:5.2f} {m['le_end_yrs']:5.1f} {m['souls_end']:6.0f}"
        )
    print(
        f"\nIntegrity: {n_ok}/{len(results)} OK, crashes={n_fail}, max_drift=${max_drift/100:.2f}, "
        f"nan_inf={tot_nan}, zombie_banks={tot_zb}, ghost_zombies={tot_gz}, "
        f"private_charity_max=${max_charity:.2f}k, total_tx={tot_tx:,}"
    )
    print(f"Saved -> {out_path} in {payload['meta']['elapsed_sec']}s")


if __name__ == "__main__":
    main()
