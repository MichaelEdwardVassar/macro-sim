"""
run_longevity_century_experiment.py
Experiment 6 — 100-Year (400-Quarter) Longevity & Population Century Experiment.

Design (7 Arrangements x 3 Matched Seeds [101, 202, 303] = 21 Century Worlds = 8,400 quarters):
  Common baseline across all 21 worlds:
    market_clearing_treasury=True, coupled_spending=True, fed_backstop=False,
    enable_vice_markets=True, vice_legal=False, monetary_regime="ngdp_level",
    init_fed_pct=4.5, nat_seed = 90000 + world_seed, horizon = 400 quarters (100 years).

  7 Arrangements:
    1. 1_nordic_pubinv         — 1. Nordic Public-Investment:     NGDP 6.0%, IOR+Steril, RRR=5.0%,  Tax=50.0%, gov_spend=1.45
    2. 2_max_science_infra     — 2. Max Science & Infra Push:     NGDP 6.5%, IOR+Steril, RRR=0.0%,  Tax=55.0%, gov_spend=1.65
    3. 3_high_growth_housing   — 3. High-Growth Credit & Housing: NGDP 7.0%, IOR+Steril, RRR=0.0%,  Tax=40.0%, gov_spend=1.25
    4. 4_swiss_balanced        — 4. Swiss Balanced Stability:     NGDP 5.5%, IOR+Steril, RRR=10.0%, Tax=45.0%, gov_spend=1.35
    5. 5_low_tax_freebank      — 5. Low-Tax Free-Banking:         NGDP 6.5%, IOR+Steril, RRR=0.0%,  Tax=25.0%, gov_spend=1.00
    6. 6_exp4_ubi_ctrl         — 6. Exp 4 UBI Control:            NGDP 6.0%, IOR Off,    RRR=10.0%, Tax=55.0%, gov_spend=1.00
    7. 7_nordic_science_fusion — 7. Nordic-Science Fusion:        NGDP 6.5%, IOR+Steril, RRR=0.0%,  Tax=55.0%, gov_spend=1.50

Outputs full structured JSON (with 400-quarter mean & per-seed trajectories, Year 10/25/50/75/100 checkpoints,
paired t-tests df=2, and automatic bit-for-bit verification of 6_exp4_ubi_ctrl vs Exp 4's A_ngdp_lvl_6_tax55)
-> results/exp6_longevity_century.json.

Usage:
  .venv/bin/python run_longevity_century_experiment.py --smoke
  .venv/bin/python run_longevity_century_experiment.py --workers 12 --out-json results/exp6_longevity_century.json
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

ARRANGEMENTS: List[Dict[str, Any]] = [
    {
        "cell_id": "1_nordic_pubinv",
        "short_label": "1. Nordic Public-Inv",
        "label": "1. Nordic Public-Investment",
        "monetary_target_pct": 6.0,
        "pay_ior": True,
        "sterilize_ior": True,
        "reserve_req_pct": 5.0,
        "top_tax_pct": 50.0,
        "gov_spend_mult": 1.45,
    },
    {
        "cell_id": "2_max_science_infra",
        "short_label": "2. Max Science & Infra",
        "label": "2. Max Science & Infra Push",
        "monetary_target_pct": 6.5,
        "pay_ior": True,
        "sterilize_ior": True,
        "reserve_req_pct": 0.0,
        "top_tax_pct": 55.0,
        "gov_spend_mult": 1.65,
    },
    {
        "cell_id": "3_high_growth_housing",
        "short_label": "3. High-Growth Housing",
        "label": "3. High-Growth Credit & Housing",
        "monetary_target_pct": 7.0,
        "pay_ior": True,
        "sterilize_ior": True,
        "reserve_req_pct": 0.0,
        "top_tax_pct": 40.0,
        "gov_spend_mult": 1.25,
    },
    {
        "cell_id": "4_swiss_balanced",
        "short_label": "4. Swiss Balanced",
        "label": "4. Swiss Balanced Stability",
        "monetary_target_pct": 5.5,
        "pay_ior": True,
        "sterilize_ior": True,
        "reserve_req_pct": 10.0,
        "top_tax_pct": 45.0,
        "gov_spend_mult": 1.35,
    },
    {
        "cell_id": "5_low_tax_freebank",
        "short_label": "5. Low-Tax Free-Bank",
        "label": "5. Low-Tax Free-Banking",
        "monetary_target_pct": 6.5,
        "pay_ior": True,
        "sterilize_ior": True,
        "reserve_req_pct": 0.0,
        "top_tax_pct": 25.0,
        "gov_spend_mult": 1.00,
    },
    {
        "cell_id": "6_exp4_ubi_ctrl",
        "short_label": "6. Exp 4 UBI Control",
        "label": "6. Exp 4 UBI Control",
        "monetary_target_pct": 6.0,
        "pay_ior": False,
        "sterilize_ior": False,
        "reserve_req_pct": 10.0,
        "top_tax_pct": 55.0,
        "gov_spend_mult": 1.00,
    },
    {
        "cell_id": "7_nordic_science_fusion",
        "short_label": "7. Nordic-Sci Fusion",
        "label": "7. Nordic-Science Fusion",
        "monetary_target_pct": 6.5,
        "pay_ior": True,
        "sterilize_ior": True,
        "reserve_req_pct": 0.0,
        "top_tax_pct": 55.0,
        "gov_spend_mult": 1.50,
    },
]

METRIC_KEYS: List[str] = [
    # Demographics & Health
    "souls_start",
    "souls_end",
    "souls_max",
    "adults_end",
    "pop_growth_pct",
    "births_total",
    "deaths_total",
    "le_end_yrs",
    "le_last5y_avg_yrs",
    "le_q400_yrs",
    "le_median_yrs",
    "le_max_yrs",
    "med_frontier_tfp_end",
    "farm_frontier_tfp_end",
    "mean_tfp_end",
    "med_coverage_avg_pct",
    "famine_quarters",
    "cores_end_pct",
    "cores_young_end_pct",
    "doctors_end",
    "doctors_avg",
    "engineers_end",
    "engineers_avg",
    "cultivated_land_end",
    "addicted_adults_avg_pct",
    # Macro & Fiscal
    "real_output_per_adult_avg",
    "real_output_per_adult_end",
    "real_consumption_per_adult_end",
    "real_output_yoy_std_pct",
    "unemp_rate_avg_pct",
    "unemp_rate_std_pct",
    "unemp_rate_end_pct",
    "ngdp_cagr_pct",
    "ngdp_log_gap_rms_pct",
    "cpi_inflation_cagr_pct",
    "cpi_yoy_std_pct",
    "cpi_end",
    "policy_rate_avg_pct",
    "policy_rate_max_pct",
    "zlb_quarters",
    "pub_debt_gdp_avg_pct",
    "pub_debt_gdp_end_pct",
    "priv_debt_gdp_end_pct",
    "debt_service_to_tax_avg_pct",
    "tax_rev_gdp_avg_pct",
    "effective_fisc_scale_avg",
    "real_ubi_per_adult_avg",
    "bank_failures_total",
    "real_fdic_bailout_total_k",
    "bank_car_avg_pct",
    "sovereign_default_qtrs",
    "real_sovereign_defaults_cum_k",
    "austerity_quarters",
    "homeownership_end_pct",
    "real_house_price_end",
    "wealth_gini_end",
    "top1_wealth_share_end_pct",
    "school_quality_avg",
    "public_infra_end",
    "crime_incidents_total",
    # Integrity
    "total_tx",
    "max_sfc_drift_cents",
    "nan_inf_count",
    "zombie_bank_qtrs",
    "ghost_zombie_qtrs",
]

STAT_METRICS: List[str] = [
    # Demographics & Health
    "souls_end",
    "souls_max",
    "pop_growth_pct",
    "births_total",
    "deaths_total",
    "le_end_yrs",
    "le_last5y_avg_yrs",
    "le_q400_yrs",
    "le_median_yrs",
    "le_max_yrs",
    "med_frontier_tfp_end",
    "farm_frontier_tfp_end",
    "mean_tfp_end",
    "med_coverage_avg_pct",
    "famine_quarters",
    "cores_end_pct",
    "doctors_end",
    "engineers_end",
    "cultivated_land_end",
    "addicted_adults_avg_pct",
    # Macro & Fiscal
    "real_output_per_adult_avg",
    "real_output_per_adult_end",
    "unemp_rate_avg_pct",
    "ngdp_cagr_pct",
    "cpi_inflation_cagr_pct",
    "policy_rate_avg_pct",
    "pub_debt_gdp_end_pct",
    "priv_debt_gdp_end_pct",
    "real_ubi_per_adult_avg",
    "bank_failures_total",
    "sovereign_default_qtrs",
    "real_sovereign_defaults_cum_k",
    "austerity_quarters",
    "homeownership_end_pct",
    "wealth_gini_end",
    "school_quality_avg",
    "public_infra_end",
]

TRAJ_FIELDS: List[str] = [
    "souls",
    "le_yrs",
    "med_tfp",
    "farm_tfp",
    "mean_tfp",
    "famine_cum",
    "cores_pct",
    "pub_debt_gdp_pct",
    "priv_debt_gdp_pct",
    "real_ubi_pa",
    "real_out_pa",
    "unemp_pct",
    "doctors",
    "engineers",
    "wealth_gini",
    "bank_failures_cum",
    "policy_rate_pct",
    "cpi",
    "public_infra",
    "school_quality",
    "cultivated_land",
    "homeownership_pct",
]

CHECKPOINT_FIELDS: List[str] = [
    "souls",
    "le_yrs",
    "med_tfp",
    "farm_tfp",
    "tfp",
    "pub_debt_gdp_pct",
    "famine_cum",
    "real_out_pa",
    "unemp_pct",
    "real_ubi_pa",
    "cores_pct",
    "doctors",
    "engineers",
    "bank_failures_cum",
    "sovereign_default_qtrs_cum",
    "wealth_gini",
]

EXP4_EXACT_CHECK_METRICS: List[str] = [
    "total_tx",
    "max_sfc_drift_cents",
    "souls_end",
    "pop_growth_pct",
    "le_end_yrs",
    "le_median_yrs",
    "med_frontier_tfp_end",
    "mean_tfp_end",
    "famine_quarters",
    "addicted_adults_avg_pct",
    "real_output_per_adult_avg",
    "real_output_per_adult_end",
    "unemp_rate_avg_pct",
    "ngdp_cagr_pct",
    "cpi_inflation_cagr_pct",
    "policy_rate_avg_pct",
    "pub_debt_gdp_end_pct",
    "priv_debt_gdp_end_pct",
    "real_ubi_per_adult_avg",
    "bank_failures_total",
    "sovereign_default_qtrs",
    "real_sovereign_defaults_cum_k",
    "wealth_gini_end",
    "homeownership_end_pct",
    "crime_incidents_total",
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


def run_longevity_world(spec: Dict[str, Any]) -> Dict[str, Any]:
    cell_id = str(spec["cell_id"])
    monetary_target_pct = float(spec["monetary_target_pct"])
    init_fed_pct = float(spec.get("init_fed_pct", INIT_FED_RATE_PCT))
    top_tax_pct = float(spec["top_tax_pct"])
    reserve_req_pct = float(spec["reserve_req_pct"])
    gov_spend_mult = float(spec["gov_spend_mult"])
    pay_ior = bool(spec["pay_ior"])
    sterilize_ior = bool(spec["sterilize_ior"])
    world_seed = int(spec["world_seed"])
    nat_seed = int(spec.get("nat_seed", 90_000 + world_seed))
    quarters = int(spec.get("quarters", HORIZON_QUARTERS))

    t0 = time.perf_counter()
    try:
        sim = InstrumentedPolicyEconomyV53(
            world_seed=world_seed,
            nat_seed=nat_seed,
            init_reserve_req_pct=reserve_req_pct,
            init_gov_spend_mult=gov_spend_mult,
            market_clearing_treasury=True,
            coupled_spending=True,
            fed_backstop=False,
            enable_vice_markets=True,
            vice_legal=False,
            pay_ior=pay_ior,
            monetary_regime="ngdp_level",
            monetary_target_pct=monetary_target_pct,
            sterilize_ior=sterilize_ior,
        )
        sim.set_manual_policy(
            fed_rate_pct=init_fed_pct,
            top_tax_pct=top_tax_pct,
            reserve_req_pct=reserve_req_pct,
            gov_spend_mult=gov_spend_mult,
            market_clearing_treasury=True,
            coupled_spending=True,
            fed_backstop=False,
            enable_vice_markets=True,
            vice_legal=False,
            pay_ior=pay_ior,
            monetary_regime="ngdp_level",
            monetary_target_pct=monetary_target_pct,
            sterilize_ior=sterilize_ior,
        )

        init_alive = [c for c in sim.citizens.values() if c.alive]
        known_alive_ids = {c.hid for c in init_alive}
        souls_start = len(init_alive) + sum(len(c.dependents_qtrs) for c in init_alive)
        souls_max = souls_start
        cpi_start = max(1e-6, float(sim.price_index))
        tail_start_q = max(1, quarters - 15)

        # Accumulators
        births_total = 0
        deaths_total = 0
        annual_le_samples: List[float] = []
        last_le_yr = 72.0
        last_gini_val, _ = _compute_wealth_stats(sim, init_alive)

        med_cov_q: List[float] = []
        famine_quarters = 0
        cores_pct_q: List[float] = []
        cores_young_pct_q: List[float] = []
        doctors_q: List[int] = []
        engineers_q: List[int] = []
        addicted_pct_q: List[float] = []
        school_quality_q: List[float] = []

        ngdp_log_gaps_pct: List[float] = []
        cpi_hist: List[float] = [cpi_start]
        cpi_yoy_l: List[float] = []
        real_out_pa_q: List[float] = []
        real_out_yoy_l: List[float] = []
        unemp_rate_q: List[float] = []
        pol_rate_q: List[float] = []
        zlb_quarters = 0
        pub_debt_gdp_q: List[float] = []
        tbill_int_k_q: List[float] = []
        tax_rev_k_q: List[float] = []
        tax_rev_gdp_q: List[float] = []
        eff_fisc_q: List[float] = []
        real_ubi_pa_q: List[float] = []
        real_sov_def_cum_k = 0.0
        real_fdic_cum_k = 0.0
        austerity_quarters = 0
        bank_car_q: List[float] = []
        crime_incidents_total = 0

        # Tail smoothing (final 16 quarters = Y97..Y100, matching Exp 4)
        tail_pub_debt_gdp: List[float] = []
        tail_priv_debt_gdp: List[float] = []
        tail_real_out_pa: List[float] = []
        tail_real_cons_pa: List[float] = []
        tail_unemp: List[float] = []
        tail_own: List[float] = []
        tail_rhp: List[float] = []
        tail_cores_pct: List[float] = []
        tail_cores_young_pct: List[float] = []

        ngdp_q4_k = 0.0

        traj: Dict[str, List[float]] = {k: [] for k in TRAJ_FIELDS}
        checkpoints: Dict[str, Dict[str, float]] = {}

        max_sfc_drift_cents = 0
        nan_inf_count = 0
        zombie_bank_qtrs = 0
        ghost_zombie_qtrs = 0
        last_state: Dict[str, Any] = {}
        last_diag: Dict[str, Any] = {}

        for q in range(1, quarters + 1):
            state, diag = sim.step_town()
            last_state, last_diag = state, diag

            # Strict every-quarter SFC & invariant verification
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
            just_died = known_alive_ids - cur_alive_ids
            deaths_total += len(just_died)
            births_total += sum(1 for c in alive_c for ka in c.dependents_qtrs if ka == 0)
            known_alive_ids = cur_alive_ids

            n_adults = max(1, len(alive_c))
            n_kids = sum(len(c.dependents_qtrs) for c in alive_c)
            n_souls = len(alive_c) + n_kids
            if n_souls > souls_max:
                souls_max = n_souls

            cpi_now = max(1e-6, float(sim.price_index))
            cpi_fac = cpi_now / 100.0
            cpi_hist.append(cpi_now)
            cpi_yoy_now = (
                ((cpi_hist[-1] / max(1e-6, cpi_hist[-5])) - 1.0) * 100.0
                if len(cpi_hist) >= 5
                else float(state["inflation_ann_pct"])
            )

            ngdp_k_now = float(diag["ngdp_ann_k"])
            log_gap_now = 100.0 * float(sim._last_ngdp_gap_log)
            if q == 4:
                ngdp_q4_k = max(1e-6, ngdp_k_now)
            if q >= 8:
                ngdp_log_gaps_pct.append(log_gap_now)
                cpi_yoy_l.append(_safe_float(cpi_yoy_now, cap=1e4))

            pr_now = float(diag["policy_rate_pct"])
            pol_rate_q.append(pr_now)
            if pr_now <= 0.25:
                zlb_quarters += 1

            pub_gdp_now = float(diag["pub_debt_gdp_pct"])
            priv_gdp_now = float(diag["priv_debt_gdp_pct"])
            pub_debt_gdp_q.append(pub_gdp_now)
            tbill_int_k_q.append(float(diag["tbill_interest_k"]))
            tax_rev_k_q.append(float(diag["tax_rev_k"]))
            tax_rev_gdp_q.append(float(diag["tax_rev_gdp_pct"]))
            eff_fisc_q.append(float(diag.get("effective_fisc_scale", 1.0)))
            real_ubi_pa_now = float(diag.get("ubi_per_adult_usd", 0.0)) / cpi_fac
            real_ubi_pa_q.append(real_ubi_pa_now)
            real_sov_def_cum_k += float(diag.get("sovereign_defaults_k", 0.0)) / cpi_fac
            real_fdic_cum_k += float(diag.get("fdic_bailout_k", 0.0)) / cpi_fac
            if float(diag.get("treasury_austerity_mult", 1.0)) < 0.99:
                austerity_quarters += 1

            bank_car_q.append(float(state["bank_car_pct"]))
            crime_incidents_total += int(diag.get("crime_incidents", 0))

            real_out_pa = (sim._q_real_out_base_cents / 100.0) / n_adults
            real_out_pa_q.append(real_out_pa)
            if len(real_out_pa_q) >= 8:
                r_now_4 = sum(real_out_pa_q[-4:])
                r_prev_4 = sum(real_out_pa_q[-8:-4])
                if r_prev_4 > 1e-6:
                    real_out_yoy_l.append(((r_now_4 / r_prev_4) - 1.0) * 100.0)

            working_age_c = [c for c in alive_c if not c.retired]
            labor_force = sum(
                1
                for c in working_age_c
                if c.apprentice_in is None
                and (c.employed_at is not None or c.health >= 0.45)
            )
            u_rate = 100.0 * int(state["unemployed"]) / max(1, labor_force)
            unemp_rate_q.append(u_rate)

            # School quality (exact simulator formula: min(1.0, 0.85 * gov_teachers / max(10.0, 44.0 * pop_scale)))
            pop_scale = max(0.75, len(working_age_c) / 830.0)
            school_q_now = min(1.0, 0.85 * (int(diag.get("gov_teachers", 0)) / max(10.0, 44.0 * pop_scale)))
            school_quality_q.append(school_q_now)

            # Demographics & health telemetry
            mean_nutr = sum(c.nutrition for c in alive_c) / n_adults if alive_c else 0.0
            if mean_nutr < 0.85:
                famine_quarters += 1
            med_cov_q.append(float(diag.get("med_coverage_pct", 100.0)))
            addicted_pct_q.append(float(diag.get("addicted_adults_pct", 0.0)))

            cores_cnt = int(diag.get("co_residing_young_adults", 0))
            cores_pct_now = 100.0 * cores_cnt / n_adults
            n_young_adults = sum(1 for c in alive_c if c.age_qtrs < 104)
            cores_young_pct_now = 100.0 * cores_cnt / max(1, n_young_adults)
            cores_pct_q.append(cores_pct_now)
            cores_young_pct_q.append(cores_young_pct_now)

            docs_now = sum(1 for c in working_age_c if c.guild == "MEDICAL")
            engs_now = sum(1 for c in working_age_c if c.guild == "ENG")
            doctors_q.append(docs_now)
            engineers_q.append(engs_now)

            med_tfp_now = float(state["med_frontier_tfp"])
            farm_tfp_now = round(1.0 + sim.intra_frontier["FOOD"] + sim.pub_cross_base["FOOD"], 4)
            mean_tfp_now = float(state["economy_mean_tfp"])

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

            # Quarterly trajectory capture (all 400 quarters)
            traj["souls"].append(int(n_souls))
            traj["le_yrs"].append(round(last_le_yr, 2))
            traj["med_tfp"].append(round(med_tfp_now, 4))
            traj["farm_tfp"].append(round(farm_tfp_now, 4))
            traj["mean_tfp"].append(round(mean_tfp_now, 4))
            traj["famine_cum"].append(int(famine_quarters))
            traj["cores_pct"].append(round(cores_pct_now, 2))
            traj["pub_debt_gdp_pct"].append(round(_safe_float(pub_gdp_now, cap=1e5), 2))
            traj["priv_debt_gdp_pct"].append(round(_safe_float(priv_gdp_now, cap=1e5), 2))
            traj["real_ubi_pa"].append(round(_safe_float(real_ubi_pa_now, cap=1e9), 2))
            traj["real_out_pa"].append(round(real_out_pa, 2))
            traj["unemp_pct"].append(round(u_rate, 2))
            traj["doctors"].append(int(docs_now))
            traj["engineers"].append(int(engs_now))
            traj["wealth_gini"].append(round(last_gini_val, 4))
            traj["bank_failures_cum"].append(int(diag["bank_failures_cum"]))
            traj["policy_rate_pct"].append(round(_safe_float(pr_now, cap=1e4), 2))
            traj["cpi"].append(round(_safe_float(cpi_now, cap=1e12), 2))
            traj["public_infra"].append(round(float(sim.public_infra), 2))
            traj["school_quality"].append(round(school_q_now, 4))
            traj["cultivated_land"].append(round(float(sim.cultivated_land), 2))
            traj["homeownership_pct"].append(round(float(diag["homeownership_pct"]), 2))

            if q in CHECKPOINT_QUARTERS:
                yr_key = f"Y{q // 4}"
                checkpoints[yr_key] = {
                    "quarter": q,
                    "souls": int(n_souls),
                    "le_yrs": round(last_le_yr, 2),
                    "med_tfp": round(med_tfp_now, 4),
                    "farm_tfp": round(farm_tfp_now, 4),
                    "tfp": round(mean_tfp_now, 4),
                    "pub_debt_gdp_pct": round(_safe_float(pub_gdp_now, cap=1e5), 2),
                    "famine_cum": int(famine_quarters),
                    "real_out_pa": round(real_out_pa, 2),
                    "unemp_pct": round(u_rate, 2),
                    "real_ubi_pa": round(_safe_float(real_ubi_pa_now, cap=1e9), 2),
                    "cores_pct": round(cores_pct_now, 2),
                    "doctors": int(docs_now),
                    "engineers": int(engs_now),
                    "bank_failures_cum": int(diag["bank_failures_cum"]),
                    "sovereign_default_qtrs_cum": int(sim.cum_sovereign_default_qtrs),
                    "wealth_gini": round(last_gini_val, 4),
                }

            if q >= tail_start_q:
                unsk_w = max(1.0, float(sim._guild_weighted_wage("UNSKILLED")))
                tail_pub_debt_gdp.append(pub_gdp_now)
                tail_priv_debt_gdp.append(priv_gdp_now)
                tail_real_out_pa.append(real_out_pa)
                tail_real_cons_pa.append((sim._q_hh_cons_real_base_cents / 100.0) / n_adults)
                tail_unemp.append(u_rate)
                tail_own.append(float(diag["homeownership_pct"]))
                tail_rhp.append(sim.house_price_cents / unsk_w)
                tail_cores_pct.append(cores_pct_now)
                tail_cores_young_pct.append(cores_young_pct_now)

        # Backfill initial Q1..Q3 LE trajectory points from Q4 snapshot for smooth Y1 plotting
        if annual_le_samples and len(traj["le_yrs"]) >= 4:
            first_le = round(annual_le_samples[0], 2)
            for idx_q in range(min(3, len(traj["le_yrs"]))):
                traj["le_yrs"][idx_q] = first_le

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
        ngdp_log_gap_rms = (
            math.sqrt(sum(g * g for g in ngdp_log_gaps_pct) / len(ngdp_log_gaps_pct))
            if ngdp_log_gaps_pct
            else 0.0
        )
        ds_tax_avg = 100.0 * sum(tbill_int_k_q) / max(0.01, sum(tax_rev_k_q))

        gini_end, top1_share = _compute_wealth_stats(sim, alive_end)
        working_end = [c for c in alive_end if not c.retired]
        doctors_end = sum(1 for c in working_end if c.guild == "MEDICAL")
        engineers_end = sum(1 for c in working_end if c.guild == "ENG")
        farm_tfp_end = round(1.0 + sim.intra_frontier["FOOD"] + sim.pub_cross_base["FOOD"], 4)

        metrics: Dict[str, Any] = {
            "cell_id": cell_id,
            "monetary_regime": "ngdp_level",
            "monetary_target_pct": monetary_target_pct,
            "init_fed_pct": init_fed_pct,
            "top_tax_pct": top_tax_pct,
            "reserve_req_pct": reserve_req_pct,
            "gov_spend_mult": gov_spend_mult,
            "pay_ior": pay_ior,
            "sterilize_ior": sterilize_ior,
            "world_seed": world_seed,
            "nat_seed": nat_seed,
            "quarters": quarters,
            "runtime_sec": round(time.perf_counter() - t0, 2),
            # Demographics & Health
            "souls_start": int(souls_start),
            "souls_end": int(souls_end),
            "souls_max": int(souls_max),
            "adults_end": int(adults_end),
            "pop_growth_pct": round(pop_growth_pct, 2),
            "births_total": int(births_total),
            "deaths_total": int(deaths_total),
            "le_end_yrs": round(statistics.mean(annual_le_samples[-4:]), 2) if annual_le_samples else 0.0,
            "le_last5y_avg_yrs": round(statistics.mean(annual_le_samples[-5:]), 2) if annual_le_samples else 0.0,
            "le_q400_yrs": round(annual_le_samples[-1], 2) if annual_le_samples else 0.0,
            "le_median_yrs": round(statistics.median(annual_le_samples), 2) if annual_le_samples else 0.0,
            "le_max_yrs": round(max(annual_le_samples), 2) if annual_le_samples else 0.0,
            "med_frontier_tfp_end": round(float(last_state["med_frontier_tfp"]), 4),
            "farm_frontier_tfp_end": farm_tfp_end,
            "mean_tfp_end": round(float(last_state["economy_mean_tfp"]), 4),
            "med_coverage_avg_pct": round(statistics.mean(med_cov_q), 2),
            "famine_quarters": int(famine_quarters),
            "cores_end_pct": round(statistics.mean(tail_cores_pct), 2),
            "cores_young_end_pct": round(statistics.mean(tail_cores_young_pct), 2),
            "doctors_end": int(doctors_end),
            "doctors_avg": round(statistics.mean(doctors_q), 2),
            "engineers_end": int(engineers_end),
            "engineers_avg": round(statistics.mean(engineers_q), 2),
            "cultivated_land_end": round(float(sim.cultivated_land), 2),
            "addicted_adults_avg_pct": round(statistics.mean(addicted_pct_q), 2),
            # Macro & Fiscal
            "real_output_per_adult_avg": round(statistics.mean(real_out_pa_q), 2),
            "real_output_per_adult_end": round(statistics.mean(tail_real_out_pa), 2),
            "real_consumption_per_adult_end": round(statistics.mean(tail_real_cons_pa), 2),
            "real_output_yoy_std_pct": round(statistics.stdev(real_out_yoy_l) if len(real_out_yoy_l) >= 2 else 0.0, 2),
            "unemp_rate_avg_pct": round(statistics.mean(unemp_rate_q), 2),
            "unemp_rate_std_pct": round(statistics.stdev(unemp_rate_q) if len(unemp_rate_q) >= 2 else 0.0, 2),
            "unemp_rate_end_pct": round(statistics.mean(tail_unemp), 2),
            "ngdp_cagr_pct": round(_safe_float(ngdp_cagr_pct, cap=1e4), 3),
            "ngdp_log_gap_rms_pct": round(_safe_float(ngdp_log_gap_rms, cap=1e5), 2),
            "cpi_inflation_cagr_pct": round(_safe_float(cpi_cagr_pct, cap=1e4), 3),
            "cpi_yoy_std_pct": round(_safe_float(statistics.stdev(cpi_yoy_l) if len(cpi_yoy_l) >= 2 else 0.0, cap=1e4), 2),
            "cpi_end": round(_safe_float(cpi_end, cap=1e12), 2),
            "policy_rate_avg_pct": round(_safe_float(statistics.mean(pol_rate_q), cap=1e4), 2),
            "policy_rate_max_pct": round(_safe_float(max(pol_rate_q), cap=1e4), 2),
            "zlb_quarters": int(zlb_quarters),
            "pub_debt_gdp_avg_pct": round(_safe_float(statistics.mean(pub_debt_gdp_q), cap=1e5), 2),
            "pub_debt_gdp_end_pct": round(_safe_float(statistics.mean(tail_pub_debt_gdp), cap=1e5), 2),
            "priv_debt_gdp_end_pct": round(_safe_float(statistics.mean(tail_priv_debt_gdp), cap=1e5), 2),
            "debt_service_to_tax_avg_pct": round(_safe_float(ds_tax_avg, cap=1e5), 2),
            "tax_rev_gdp_avg_pct": round(_safe_float(statistics.mean(tax_rev_gdp_q), cap=1e4), 2),
            "effective_fisc_scale_avg": round(statistics.mean(eff_fisc_q), 4),
            "real_ubi_per_adult_avg": round(_safe_float(statistics.mean(real_ubi_pa_q), cap=1e9), 2),
            "bank_failures_total": int(last_diag["bank_failures_cum"]),
            "real_fdic_bailout_total_k": round(_safe_float(real_fdic_cum_k, cap=1e12), 2),
            "bank_car_avg_pct": round(_safe_float(statistics.mean(bank_car_q), cap=1e4), 2),
            "sovereign_default_qtrs": int(sim.cum_sovereign_default_qtrs),
            "real_sovereign_defaults_cum_k": round(_safe_float(real_sov_def_cum_k, cap=1e12), 2),
            "austerity_quarters": int(austerity_quarters),
            "homeownership_end_pct": round(statistics.mean(tail_own), 2),
            "real_house_price_end": round(_safe_float(statistics.mean(tail_rhp), cap=1e6), 3),
            "wealth_gini_end": round(gini_end, 4),
            "top1_wealth_share_end_pct": round(top1_share, 2),
            "school_quality_avg": round(statistics.mean(school_quality_q), 4),
            "public_infra_end": round(float(sim.public_infra), 2),
            "crime_incidents_total": int(crime_incidents_total),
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

        return {"metrics": metrics, "traj": traj, "annual_le": [round(x, 2) for x in annual_le_samples]}
    except Exception as exc:
        return {
            "metrics": {
                "cell_id": cell_id,
                "monetary_regime": "ngdp_level",
                "monetary_target_pct": monetary_target_pct,
                "top_tax_pct": top_tax_pct,
                "reserve_req_pct": reserve_req_pct,
                "gov_spend_mult": gov_spend_mult,
                "pay_ior": pay_ior,
                "sterilize_ior": sterilize_ior,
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
            "traj": {},
            "annual_le": [],
        }


def build_specs(quarters: int, smoke: bool = False) -> List[Dict[str, Any]]:
    seeds = [101] if smoke else MATCHED_SEEDS
    specs: List[Dict[str, Any]] = []
    for arr in ARRANGEMENTS:
        for s in seeds:
            specs.append({
                "cell_id": arr["cell_id"],
                "monetary_target_pct": arr["monetary_target_pct"],
                "init_fed_pct": INIT_FED_RATE_PCT,
                "top_tax_pct": arr["top_tax_pct"],
                "reserve_req_pct": arr["reserve_req_pct"],
                "gov_spend_mult": arr["gov_spend_mult"],
                "pay_ior": arr["pay_ior"],
                "sterilize_ior": arr["sterilize_ior"],
                "world_seed": s,
                "nat_seed": 90_000 + s,
                "quarters": quarters,
            })
    return specs


def aggregate_cell(
    arr: Dict[str, Any],
    runs: List[Dict[str, Any]],
    trajs_by_seed: Dict[int, Dict[str, List[float]]],
    annual_le_by_seed: Dict[int, List[float]],
) -> Dict[str, Any]:
    ok_runs = [r for r in runs if not r.get("crashed", False)]
    agg: Dict[str, Any] = {
        "cell_id": arr["cell_id"],
        "label": arr["label"],
        "short_label": arr["short_label"],
        "monetary_regime": "ngdp_level",
        "monetary_target_pct": float(arr["monetary_target_pct"]),
        "top_tax_pct": float(arr["top_tax_pct"]),
        "reserve_req_pct": float(arr["reserve_req_pct"]),
        "gov_spend_mult": float(arr["gov_spend_mult"]),
        "pay_ior": bool(arr["pay_ior"]),
        "sterilize_ior": bool(arr["sterilize_ior"]),
        "n_runs": len(runs),
        "n_ok": len(ok_runs),
        "n_crashed": len(runs) - len(ok_runs),
        "mean": {},
        "median": {},
        "std": {},
        "checkpoints_mean": {},
        "traj_mean": {},
        "traj_seeds": {str(s): trajs_by_seed[s] for s in sorted(trajs_by_seed.keys())},
        "annual_le_seeds": {str(s): annual_le_by_seed[s] for s in sorted(annual_le_by_seed.keys())},
    }
    if not ok_runs:
        return agg

    for k in METRIC_KEYS:
        vals = [float(r[k]) for r in ok_runs if k in r and r[k] is not None]
        if not vals:
            continue
        agg["mean"][k] = round(statistics.mean(vals), 4)
        agg["median"][k] = round(statistics.median(vals), 4)
        agg["std"][k] = round(statistics.stdev(vals), 4) if len(vals) >= 2 else 0.0

    # Aggregate checkpoints (Y10, Y25, Y50, Y75, Y100)
    for q_cp in CHECKPOINT_QUARTERS:
        yk = f"Y{q_cp // 4}"
        cp_rows = [r["checkpoints"][yk] for r in ok_runs if yk in r.get("checkpoints", {})]
        if cp_rows:
            agg["checkpoints_mean"][yk] = {"quarter": q_cp}
            for fk in CHECKPOINT_FIELDS:
                vals = [float(row[fk]) for row in cp_rows if fk in row]
                if vals:
                    prec = 4 if fk in ("med_tfp", "farm_tfp", "tfp", "wealth_gini") else 2
                    agg["checkpoints_mean"][yk][fk] = round(statistics.mean(vals), prec)

    # Aggregate 400-quarter mean trajectories
    ok_trajs = [trajs_by_seed[int(r["world_seed"])] for r in ok_runs if int(r["world_seed"]) in trajs_by_seed]
    if ok_trajs:
        n_q = min(len(t[TRAJ_FIELDS[0]]) for t in ok_trajs if t)
        for fk in TRAJ_FIELDS:
            prec = 4 if fk in ("med_tfp", "farm_tfp", "mean_tfp", "wealth_gini", "school_quality") else 2
            agg["traj_mean"][fk] = [
                round(statistics.mean(t[fk][i] for t in ok_trajs), prec)
                for i in range(n_q)
            ]

    return agg


def compute_stats(worlds: List[Dict[str, Any]], seeds: List[int]) -> Dict[str, Any]:
    wmap: Dict[Tuple[str, int], Dict[str, Any]] = {
        (str(w["cell_id"]), int(w["world_seed"])): w
        for w in worlds
        if not w.get("crashed", False)
    }

    def _pair(cid_a: str, cid_b: str) -> Dict[str, Any]:
        out: Dict[str, Any] = {}
        for m in STAT_METRICS:
            diffs = [
                float(wmap[(cid_a, s)][m]) - float(wmap[(cid_b, s)][m])
                for s in seeds
                if (cid_a, s) in wmap and (cid_b, s) in wmap
            ]
            out[m] = paired_ttest(diffs)
        return out

    return {
        # Every arrangement vs Exp 4 UBI Control (6_exp4_ubi_ctrl)
        "1_nordic_vs_ctrl": _pair("1_nordic_pubinv", "6_exp4_ubi_ctrl"),
        "2_maxsci_vs_ctrl": _pair("2_max_science_infra", "6_exp4_ubi_ctrl"),
        "3_highgrow_vs_ctrl": _pair("3_high_growth_housing", "6_exp4_ubi_ctrl"),
        "4_swiss_vs_ctrl": _pair("4_swiss_balanced", "6_exp4_ubi_ctrl"),
        "5_lowtax_vs_ctrl": _pair("5_low_tax_freebank", "6_exp4_ubi_ctrl"),
        "7_fusion_vs_ctrl": _pair("7_nordic_science_fusion", "6_exp4_ubi_ctrl"),
        # Top arrangements vs each other
        "7_fusion_vs_1_nordic": _pair("7_nordic_science_fusion", "1_nordic_pubinv"),
        "7_fusion_vs_2_maxsci": _pair("7_nordic_science_fusion", "2_max_science_infra"),
        "2_maxsci_vs_1_nordic": _pair("2_max_science_infra", "1_nordic_pubinv"),
        "1_nordic_vs_3_highgrow": _pair("1_nordic_pubinv", "3_high_growth_housing"),
        "1_nordic_vs_5_lowtax": _pair("1_nordic_pubinv", "5_low_tax_freebank"),
        "2_maxsci_vs_3_highgrow": _pair("2_max_science_infra", "3_high_growth_housing"),
        "2_maxsci_vs_5_lowtax": _pair("2_max_science_infra", "5_low_tax_freebank"),
        "7_fusion_vs_3_highgrow": _pair("7_nordic_science_fusion", "3_high_growth_housing"),
        "7_fusion_vs_5_lowtax": _pair("7_nordic_science_fusion", "5_low_tax_freebank"),
        "3_highgrow_vs_5_lowtax": _pair("3_high_growth_housing", "5_low_tax_freebank"),
        "4_swiss_vs_1_nordic": _pair("4_swiss_balanced", "1_nordic_pubinv"),
        "4_swiss_vs_7_fusion": _pair("4_swiss_balanced", "7_nordic_science_fusion"),
    }


def verify_exp4_control(worlds: List[Dict[str, Any]], exp4_json_path: Path) -> Dict[str, Any]:
    if not exp4_json_path.exists():
        return {"verified": False, "reason": f"Exp 4 JSON not found at {exp4_json_path}", "mismatches": []}

    exp4_data = json.loads(exp4_json_path.read_text(encoding="utf-8"))
    exp4_ctrl = {
        int(w["world_seed"]): w
        for w in exp4_data.get("worlds", [])
        if w.get("cell_id") == "A_ngdp_lvl_6_tax55"
    }
    exp6_ctrl = {
        int(w["world_seed"]): w
        for w in worlds
        if w.get("cell_id") == "6_exp4_ubi_ctrl" and not w.get("crashed", False)
    }
    mismatches: List[Dict[str, Any]] = []
    checked_pairs = 0
    for s in MATCHED_SEEDS:
        if s not in exp4_ctrl or s not in exp6_ctrl:
            mismatches.append({"seed": s, "metric": "MISSING_SEED", "exp4": s in exp4_ctrl, "exp6": s in exp6_ctrl})
            continue
        for m in EXP4_EXACT_CHECK_METRICS:
            v4 = exp4_ctrl[s].get(m)
            v6 = exp6_ctrl[s].get(m)
            checked_pairs += 1
            if v4 != v6:
                mismatches.append({"seed": s, "metric": m, "exp4": v4, "exp6": v6})

    return {
        "verified": len(mismatches) == 0 and checked_pairs > 0,
        "checked_seed_metric_pairs": checked_pairs,
        "mismatches": mismatches,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Experiment 6: 100-Year (400q) Longevity & Population Century Experiment")
    parser.add_argument("--workers", type=int, default=12, help="Max worker processes (default: 12)")
    parser.add_argument("--years", type=int, default=HORIZON_YEARS, help="Horizon in years (default: 100)")
    parser.add_argument("--out-json", type=str, default="results/exp6_longevity_century.json")
    parser.add_argument("--smoke", action="store_true", help="Run quick 7-world 20q smoke check")
    args = parser.parse_args()

    quarters = 20 if (args.smoke and args.years == HORIZON_YEARS) else args.years * 4
    max_workers = max(1, min(args.workers, os.cpu_count() or 12))
    specs = build_specs(quarters=quarters, smoke=args.smoke)

    print(
        f"Starting Experiment 6 (100-Year Longevity & Population Century Experiment): "
        f"{len(specs)} worlds x {quarters}q ({len(specs) * quarters:,} total quarters) | workers={max_workers}",
        flush=True,
    )
    t0 = time.perf_counter()
    worlds: List[Dict[str, Any]] = []
    trajs_by_cell_seed: Dict[str, Dict[int, Dict[str, List[float]]]] = {}
    annual_le_by_cell_seed: Dict[str, Dict[int, List[float]]] = {}

    with ProcessPoolExecutor(max_workers=max_workers) as pool:
        for idx, res in enumerate(pool.map(run_longevity_world, specs, chunksize=1), start=1):
            m = res["metrics"]
            worlds.append(m)
            cid = str(m["cell_id"])
            if not m["crashed"]:
                s = int(m["world_seed"])
                trajs_by_cell_seed.setdefault(cid, {})[s] = res["traj"]
                annual_le_by_cell_seed.setdefault(cid, {})[s] = res["annual_le"]
                info = (
                    f"tx={m['total_tx']:,} dr={m['max_sfc_drift_cents']}c | "
                    f"Souls={m['souls_end']:>4} (Max={m['souls_max']:>4}) "
                    f"LE={m['le_end_yrs']:>5.1f}y (5y={m['le_last5y_avg_yrs']:>5.1f}y Med={m['le_median_yrs']:>4.1f}y) "
                    f"MedTFP={m['med_frontier_tfp_end']:>5.2f} Farm={m['farm_frontier_tfp_end']:>5.2f} "
                    f"TFP={m['mean_tfp_end']:>5.2f} | Fam={m['famine_quarters']:>3} "
                    f"PubD={m['pub_debt_gdp_end_pct']:>6.1f}% UBI={m['real_ubi_per_adult_avg']:>5.1f} "
                    f"Fail={m['bank_failures_total']:>2} Gini={m['wealth_gini_end']:.3f}"
                )
            else:
                info = f"CRASH: {m['error']}"
            print(
                f"[{idx:>2}/{len(specs)}] {cid:<24} seed={m['world_seed']:<3} ({m['runtime_sec']:>5.1f}s) | {info}",
                flush=True,
            )

    runtime_sec = round(time.perf_counter() - t0, 2)
    total_crashes = sum(1 for r in worlds if r["crashed"])
    total_nan_inf = sum(int(r.get("nan_inf_count", 0)) for r in worlds)
    total_zombies = sum(int(r.get("zombie_bank_qtrs", 0)) for r in worlds)
    total_ghost = sum(int(r.get("ghost_zombie_qtrs", 0)) for r in worlds)
    max_drift = max((int(r.get("max_sfc_drift_cents", 0)) for r in worlds if not r["crashed"]), default=-1)
    total_tx = sum(int(r.get("total_tx", 0)) for r in worlds)

    if args.smoke:
        print(
            f"\nSMOKE COMPLETE in {runtime_sec:.1f}s | Worlds={len(worlds)} | Crashes={total_crashes} | "
            f"NaN/Inf={total_nan_inf} | Zombies={total_zombies} | GhostZ={total_ghost} | "
            f"MaxDrift=${max_drift/100:.2f} | TotalTx={total_tx:,}",
            flush=True,
        )
        if total_crashes > 0 or total_nan_inf > 0 or max_drift != 0:
            raise SystemExit(1)
        return

    arr_by_id = {a["cell_id"]: a for a in ARRANGEMENTS}
    cell_order = [a["cell_id"] for a in ARRANGEMENTS]
    cells: Dict[str, Dict[str, Any]] = {}
    for cid in cell_order:
        runs = [w for w in worlds if w["cell_id"] == cid]
        cells[cid] = aggregate_cell(
            arr_by_id[cid],
            runs,
            trajs_by_cell_seed.get(cid, {}),
            annual_le_by_cell_seed.get(cid, {}),
        )

    stats = compute_stats(worlds, MATCHED_SEEDS)
    exp4_check = verify_exp4_control(worlds, Path("results/exp4_ngdp_century.json"))

    print("\n" + "=" * 155)
    print("EXPERIMENT 6 SUMMARY TABLE (100-YEAR / 400Q 3-SEED MEANS)")
    print("=" * 155)
    print(
        f"{'Arrangement':<24} | {'Souls':>6} {'MaxS':>5} {'LE_end':>6} {'LE_5y':>6} {'LE_med':>6} | "
        f"{'MedTFP':>6} {'FrmTFP':>6} {'TFP':>5} | {'Y/Ad':>6} {'U%':>5} {'Fam':>4} {'UBI':>5} | "
        f"{'Debt%':>6} {'SovQ':>4} {'Fail':>4} {'Gini':>6}"
    )
    print("-" * 155)
    for cid in cell_order:
        m = cells[cid]["mean"]
        print(
            f"{cid:<24} | {m['souls_end']:>6.1f} {m['souls_max']:>5.0f} {m['le_end_yrs']:>6.2f} {m['le_last5y_avg_yrs']:>6.2f} "
            f"{m['le_median_yrs']:>6.2f} | {m['med_frontier_tfp_end']:>6.3f} {m['farm_frontier_tfp_end']:>6.3f} "
            f"{m['mean_tfp_end']:>5.3f} | {m['real_output_per_adult_avg']:>6.1f} {m['unemp_rate_avg_pct']:>5.1f} "
            f"{m['famine_quarters']:>4.1f} {m['real_ubi_per_adult_avg']:>5.1f} | "
            f"{m['pub_debt_gdp_end_pct']:>6.1f} {m['sovereign_default_qtrs']:>4.1f} {m['bank_failures_total']:>4.1f} "
            f"{m['wealth_gini_end']:>6.4f}"
        )

    print(
        f"\nEXP 4 BIT-EXACT CONTROL CHECK (6_exp4_ubi_ctrl vs A_ngdp_lvl_6_tax55): "
        f"verified={exp4_check['verified']} ({exp4_check.get('checked_seed_metric_pairs', 0)} seed-metric pairs checked, "
        f"{len(exp4_check.get('mismatches', []))} mismatches)",
        flush=True,
    )
    if exp4_check.get("mismatches"):
        for mm in exp4_check["mismatches"][:10]:
            print("  MISMATCH:", mm, flush=True)

    payload: Dict[str, Any] = {
        "meta": {
            "experiment": "exp6_longevity_century",
            "title": "Experiment 6 — 100-Year (400-Quarter) Longevity & Population Century Experiment",
            "simulator": "ControllableMacroEconomyV53",
            "horizon_years": args.years,
            "horizon_quarters": quarters,
            "init_fed_rate_pct": INIT_FED_RATE_PCT,
            "monetary_regime": "ngdp_level",
            "market_clearing_treasury": True,
            "coupled_spending": True,
            "fed_backstop": False,
            "enable_vice_markets": True,
            "vice_legal": False,
            "seeds": MATCHED_SEEDS,
            "total_worlds": len(worlds),
            "total_quarters": len(worlds) * quarters,
            "total_crashes": total_crashes,
            "total_nan_inf": total_nan_inf,
            "total_zombie_bank_qtrs": total_zombies,
            "total_ghost_zombie_qtrs": total_ghost,
            "max_sfc_drift_cents": max_drift,
            "total_tx": total_tx,
            "runtime_sec": runtime_sec,
            "exp4_control_bit_exact": exp4_check,
        },
        "cell_order": cell_order,
        "arrangements": ARRANGEMENTS,
        "cells": cells,
        "stats": stats,
        "worlds": worlds,
    }

    out_p = Path(args.out_json)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(
        f"\nCOMPLETE in {runtime_sec:.1f}s | Worlds={len(worlds)} ({len(worlds)*quarters:,}q) | "
        f"Crashes={total_crashes} | NaN/Inf={total_nan_inf} | Zombies={total_zombies} | GhostZ={total_ghost} | "
        f"MaxDrift=${max_drift/100:.2f} | TotalTx={total_tx:,} -> {out_p}",
        flush=True,
    )
    if total_crashes > 0 or total_nan_inf > 0 or max_drift != 0:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
