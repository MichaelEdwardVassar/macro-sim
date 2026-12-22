"""
run_tax_progressivity_experiment.py
Experiment 7 — 36-World 100-Year (400-Quarter) Tax Progressivity & Century Pareto Frontier Study.

Design (12 Cells x 3 Matched Seeds [101, 202, 303] = 36 Century Worlds = 14,400 quarters):
  Common v5.7 baseline across all 36 worlds:
    market_clearing_treasury=True, coupled_spending=True (spending_coupling=1.0),
    fed_backstop=False, enable_vice_markets=True, vice_legal=False,
    staple_pantry_mult=2.0, food_price_extrapolation=False, gov_spend_mult=1.00,
    init_fed_pct=4.5, monetary_regime="ngdp_level", nat_seed = 90000 + world_seed,
    horizon = 400 quarters (100 years).

  Block A — Tax Shape x Tax Level (NGDP Level 4.0%, RRR = 10%, IOR Off, 24 worlds):
    1. A_t35_p-0.5 : Tax=35%, p=-0.5 (Regressive)
    2. A_t35_p0.0  : Tax=35%, p=0.0  (Flat)
    3. A_t35_p1.0  : Tax=35%, p=1.0  (Standard)
    4. A_t35_p2.0  : Tax=35%, p=2.0  (Postwar Steep)
    5. A_t35_p2.5  : Tax=35%, p=2.5  (Exemption + Ultra Steep)
    6. A_t55_p0.0  : Tax=55%, p=0.0  (High-Tax Flat)
    7. A_t55_p1.0  : Tax=55%, p=1.0  (High-Tax Standard)
    8. A_t55_p2.0  : Tax=55%, p=2.0  (High-Tax Steep)

  Block B — Pareto Longevity + Population Frontier (NGDP Level 6.0%, Tax=55%, Gov=1.00x,
            pay_ior=True, sterilize_ior=True, RRR=0%, 2x Pantry, 12 worlds):
    9.  B_pareto_p0.0 : Tax=55%, p=0.0 (Pareto Flat)
    10. B_pareto_p1.0 : Tax=55%, p=1.0 (Pareto Standard)
    11. B_pareto_p2.0 : Tax=55%, p=2.0 (Pareto Steep)
    12. B_pareto_p2.5 : Tax=55%, p=2.5 (Pareto Ultra Steep)

Outputs full structured JSON (with 100-year annual mean & per-seed trajectories,
Y10/Y25/Y50/Y75/Y100 checkpoints, and paired t-tests df=2)
-> results/exp7_tax_progressivity.json.

Usage:
  .venv/bin/python run_tax_progressivity_experiment.py --smoke
  .venv/bin/python run_tax_progressivity_experiment.py --workers 12 --out-json results/exp7_tax_progressivity.json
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
CHECKPOINT_QUARTERS: List[int] = [40, 100, 200, 300, 400]

CELLS_SPEC: List[Dict[str, Any]] = [
    # Block A — Tax Shape x Tax Level (NGDP Level 4.0%, RRR = 10%, IOR Off)
    {
        "cell_id": "A_t35_p-0.5",
        "block": "A_t35",
        "short_label": "35% Regressive (-0.5)",
        "label": "Block A (35%): Regressive (p = -0.5)",
        "monetary_target_pct": 4.0,
        "top_tax_pct": 35.0,
        "tax_progressivity": -0.5,
        "reserve_req_pct": 10.0,
        "gov_spend_mult": 1.00,
        "pay_ior": False,
        "sterilize_ior": False,
    },
    {
        "cell_id": "A_t35_p0.0",
        "block": "A_t35",
        "short_label": "35% Flat (0.0)",
        "label": "Block A (35%): Flat (p = 0.0)",
        "monetary_target_pct": 4.0,
        "top_tax_pct": 35.0,
        "tax_progressivity": 0.0,
        "reserve_req_pct": 10.0,
        "gov_spend_mult": 1.00,
        "pay_ior": False,
        "sterilize_ior": False,
    },
    {
        "cell_id": "A_t35_p1.0",
        "block": "A_t35",
        "short_label": "35% Standard (1.0)",
        "label": "Block A (35%): Standard (p = 1.0)",
        "monetary_target_pct": 4.0,
        "top_tax_pct": 35.0,
        "tax_progressivity": 1.0,
        "reserve_req_pct": 10.0,
        "gov_spend_mult": 1.00,
        "pay_ior": False,
        "sterilize_ior": False,
    },
    {
        "cell_id": "A_t35_p2.0",
        "block": "A_t35",
        "short_label": "35% Postwar Steep (2.0)",
        "label": "Block A (35%): Postwar Steep (p = 2.0)",
        "monetary_target_pct": 4.0,
        "top_tax_pct": 35.0,
        "tax_progressivity": 2.0,
        "reserve_req_pct": 10.0,
        "gov_spend_mult": 1.00,
        "pay_ior": False,
        "sterilize_ior": False,
    },
    {
        "cell_id": "A_t35_p2.5",
        "block": "A_t35",
        "short_label": "35% Ultra Steep (2.5)",
        "label": "Block A (35%): Exemption + Ultra Steep (p = 2.5)",
        "monetary_target_pct": 4.0,
        "top_tax_pct": 35.0,
        "tax_progressivity": 2.5,
        "reserve_req_pct": 10.0,
        "gov_spend_mult": 1.00,
        "pay_ior": False,
        "sterilize_ior": False,
    },
    {
        "cell_id": "A_t55_p0.0",
        "block": "A_t55",
        "short_label": "55% Flat (0.0)",
        "label": "Block A (55%): High-Tax Flat (p = 0.0)",
        "monetary_target_pct": 4.0,
        "top_tax_pct": 55.0,
        "tax_progressivity": 0.0,
        "reserve_req_pct": 10.0,
        "gov_spend_mult": 1.00,
        "pay_ior": False,
        "sterilize_ior": False,
    },
    {
        "cell_id": "A_t55_p1.0",
        "block": "A_t55",
        "short_label": "55% Standard (1.0)",
        "label": "Block A (55%): High-Tax Standard (p = 1.0)",
        "monetary_target_pct": 4.0,
        "top_tax_pct": 55.0,
        "tax_progressivity": 1.0,
        "reserve_req_pct": 10.0,
        "gov_spend_mult": 1.00,
        "pay_ior": False,
        "sterilize_ior": False,
    },
    {
        "cell_id": "A_t55_p2.0",
        "block": "A_t55",
        "short_label": "55% Steep (2.0)",
        "label": "Block A (55%): High-Tax Steep (p = 2.0)",
        "monetary_target_pct": 4.0,
        "top_tax_pct": 55.0,
        "tax_progressivity": 2.0,
        "reserve_req_pct": 10.0,
        "gov_spend_mult": 1.00,
        "pay_ior": False,
        "sterilize_ior": False,
    },
    # Block B — Pareto Longevity + Population Frontier (NGDP 6%, Tax 55%, Sterilized IOR, 0% RRR, 2x Pantry)
    {
        "cell_id": "B_pareto_p0.0",
        "block": "B_pareto",
        "short_label": "Pareto Flat (0.0)",
        "label": "Block B (Pareto 6%+SIOR+0%RRR): Flat (p = 0.0)",
        "monetary_target_pct": 6.0,
        "top_tax_pct": 55.0,
        "tax_progressivity": 0.0,
        "reserve_req_pct": 0.0,
        "gov_spend_mult": 1.00,
        "pay_ior": True,
        "sterilize_ior": True,
    },
    {
        "cell_id": "B_pareto_p1.0",
        "block": "B_pareto",
        "short_label": "Pareto Standard (1.0)",
        "label": "Block B (Pareto 6%+SIOR+0%RRR): Standard (p = 1.0)",
        "monetary_target_pct": 6.0,
        "top_tax_pct": 55.0,
        "tax_progressivity": 1.0,
        "reserve_req_pct": 0.0,
        "gov_spend_mult": 1.00,
        "pay_ior": True,
        "sterilize_ior": True,
    },
    {
        "cell_id": "B_pareto_p2.0",
        "block": "B_pareto",
        "short_label": "Pareto Steep (2.0)",
        "label": "Block B (Pareto 6%+SIOR+0%RRR): Steep (p = 2.0)",
        "monetary_target_pct": 6.0,
        "top_tax_pct": 55.0,
        "tax_progressivity": 2.0,
        "reserve_req_pct": 0.0,
        "gov_spend_mult": 1.00,
        "pay_ior": True,
        "sterilize_ior": True,
    },
    {
        "cell_id": "B_pareto_p2.5",
        "block": "B_pareto",
        "short_label": "Pareto Ultra (2.5)",
        "label": "Block B (Pareto 6%+SIOR+0%RRR): Ultra Steep (p = 2.5)",
        "monetary_target_pct": 6.0,
        "top_tax_pct": 55.0,
        "tax_progressivity": 2.5,
        "reserve_req_pct": 0.0,
        "gov_spend_mult": 1.00,
        "pay_ior": True,
        "sterilize_ior": True,
    },
]

METRIC_KEYS: List[str] = [
    # Tax & Distribution
    "tax_rev_gdp_avg_pct",
    "marg_bot_bracket_pct",
    "marg_top_bracket_pct",
    "eff_tax_q1_avg_pct",
    "eff_tax_q5_avg_pct",
    "tax_q5_minus_q1_avg_pp",
    "wealth_gini_end",
    "top1_wealth_share_end_pct",
    "real_ubi_per_adult_avg",
    "pub_debt_gdp_end_pct",
    "sovereign_default_qtrs",
    "austerity_quarters",
    # Labor, Credit & Innovation Channels
    "specialist_work_hours_avg",
    "avg_work_hours_avg_pct",
    "unemp_rate_avg_pct",
    "corp_bond_yield_avg_pct",
    "bond_share_of_firm_debt_end_pct",
    "corp_bonds_mod_wealth_share_end_pct",
    "bank_failures_total",
    "homeownership_end_pct",
    "cores_end_pct",
    "mean_tfp_end",
    "med_frontier_tfp_end",
    "farm_frontier_tfp_end",
    "doctors_end",
    "engineers_end",
    "public_infra_end",
    "school_quality_avg",
    # Demographics & Multi-Numeraire Welfare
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
    "famine_quarters",
    "addicted_adults_avg_pct",
    "real_output_per_adult_avg",
    "real_output_per_adult_end",
    "real_gdp_essentials_pa_avg",
    "real_gdp_essentials_pa_end",
    "gdp_in_staple_food_pa_avg",
    "gdp_in_homes_pa_avg",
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
    "tax_rev_gdp_avg_pct",
    "eff_tax_q1_avg_pct",
    "eff_tax_q5_avg_pct",
    "tax_q5_minus_q1_avg_pp",
    "wealth_gini_end",
    "top1_wealth_share_end_pct",
    "real_ubi_per_adult_avg",
    "pub_debt_gdp_end_pct",
    "sovereign_default_qtrs",
    "specialist_work_hours_avg",
    "unemp_rate_avg_pct",
    "corp_bond_yield_avg_pct",
    "bond_share_of_firm_debt_end_pct",
    "bank_failures_total",
    "homeownership_end_pct",
    "cores_end_pct",
    "mean_tfp_end",
    "med_frontier_tfp_end",
    "farm_frontier_tfp_end",
    "souls_end",
    "souls_max",
    "births_total",
    "le_end_yrs",
    "le_last5y_avg_yrs",
    "le_median_yrs",
    "le_max_yrs",
    "famine_quarters",
    "real_output_per_adult_avg",
    "real_gdp_essentials_pa_avg",
    "gdp_in_staple_food_pa_avg",
    "gdp_in_homes_pa_avg",
    "cpi_inflation_cagr_pct",
    "ngdp_cagr_pct",
]

# Annual (100-year, Y1..Y100) trajectory fields
ANNUAL_TRAJ_FIELDS: List[str] = [
    "souls",
    "le_yrs",
    "wealth_gini",
    "med_tfp",
    "farm_tfp",
    "mean_tfp",
    "real_ubi_pa",
    "real_out_pa",
    "real_gdp_essentials_pa",
    "gdp_in_staple_food_pa",
    "gdp_in_homes_pa",
    "tax_rev_gdp_pct",
    "eff_tax_q1_pct",
    "eff_tax_q5_pct",
    "tax_q5_minus_q1_pp",
    "specialist_work_hours",
    "bond_share_pct",
    "corp_bond_yield_pct",
    "famine_cum",
    "pub_debt_gdp_pct",
    "bank_failures_cum",
    "homeownership_pct",
    "cores_pct",
    "unemp_pct",
    "doctors",
    "engineers",
]

CHECKPOINT_FIELDS: List[str] = [
    "souls",
    "le_yrs",
    "wealth_gini",
    "med_tfp",
    "farm_tfp",
    "mean_tfp",
    "real_ubi_pa",
    "real_out_pa",
    "real_gdp_essentials_pa",
    "gdp_in_staple_food_pa",
    "gdp_in_homes_pa",
    "tax_rev_gdp_pct",
    "tax_q5_minus_q1_pp",
    "specialist_work_hours",
    "bond_share_pct",
    "famine_cum",
    "pub_debt_gdp_pct",
    "bank_failures_cum",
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


def run_tax_prog_world(spec: Dict[str, Any]) -> Dict[str, Any]:
    cell_id = str(spec["cell_id"])
    monetary_target_pct = float(spec["monetary_target_pct"])
    init_fed_pct = float(spec.get("init_fed_pct", INIT_FED_RATE_PCT))
    top_tax_pct = float(spec["top_tax_pct"])
    tax_progressivity = float(spec["tax_progressivity"])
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
            spending_coupling=1.0,
            fed_backstop=False,
            enable_vice_markets=True,
            vice_legal=False,
            pay_ior=pay_ior,
            monetary_regime="ngdp_level",
            monetary_target_pct=monetary_target_pct,
            sterilize_ior=sterilize_ior,
            staple_pantry_mult=2.0,
            food_price_extrapolation=False,
            tax_progressivity=tax_progressivity,
        )
        sim.set_manual_policy(
            fed_rate_pct=init_fed_pct,
            top_tax_pct=top_tax_pct,
            reserve_req_pct=reserve_req_pct,
            gov_spend_mult=gov_spend_mult,
            market_clearing_treasury=True,
            coupled_spending=True,
            spending_coupling=1.0,
            fed_backstop=False,
            enable_vice_markets=True,
            vice_legal=False,
            pay_ior=pay_ior,
            monetary_regime="ngdp_level",
            monetary_target_pct=monetary_target_pct,
            sterilize_ior=sterilize_ior,
            staple_pantry_mult=2.0,
            food_price_extrapolation=False,
            tax_progressivity=tax_progressivity,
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
        austerity_quarters = 0
        addicted_pct_q: List[float] = []
        school_quality_q: List[float] = []
        tax_rev_gdp_q: List[float] = []
        eff_tax_q1_q: List[float] = []
        eff_tax_q5_q: List[float] = []
        tax_spread_q: List[float] = []
        spec_hrs_q: List[float] = []
        avg_hrs_q: List[float] = []
        unemp_rate_q: List[float] = []
        corp_bond_yield_q: List[float] = []
        real_ubi_pa_q: List[float] = []
        real_out_pa_q: List[float] = []
        real_ess_pa_q: List[float] = []
        food_gdp_pa_q: List[float] = []
        homes_gdp_pa_q: List[float] = []
        pol_rate_q: List[float] = []

        # Tail smoothing (final 16 quarters = Y97..Y100)
        tail_pub_debt_gdp: List[float] = []
        tail_bond_share: List[float] = []
        tail_cb_mod_share: List[float] = []
        tail_own: List[float] = []
        tail_cores_pct: List[float] = []
        tail_real_out_pa: List[float] = []
        tail_real_ess_pa: List[float] = []

        # Per-year (4-quarter) rolling buffers for annual trajectory
        yr_buf: Dict[str, List[float]] = {
            "real_ubi_pa": [],
            "real_out_pa": [],
            "real_gdp_essentials_pa": [],
            "gdp_in_staple_food_pa": [],
            "gdp_in_homes_pa": [],
            "tax_rev_gdp_pct": [],
            "eff_tax_q1_pct": [],
            "eff_tax_q5_pct": [],
            "tax_q5_minus_q1_pp": [],
            "specialist_work_hours": [],
            "bond_share_pct": [],
            "corp_bond_yield_pct": [],
            "unemp_pct": [],
            "cores_pct": [],
            "homeownership_pct": [],
            "pub_debt_gdp_pct": [],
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
            ngdp_k_now = float(diag["ngdp_ann_k"])
            if q == 4:
                ngdp_q4_k = max(1e-6, ngdp_k_now)

            pr_now = float(diag["policy_rate_pct"])
            pol_rate_q.append(pr_now)

            pub_gdp_now = float(diag["pub_debt_gdp_pct"])
            tgdp_now = float(diag["tax_rev_gdp_pct"])
            q1_now = float(diag["eff_tax_q1_pct"])
            q5_now = float(diag["eff_tax_q5_pct"])
            spd_now = float(diag["tax_q5_minus_q1_pp"])
            spec_h_now = float(diag["specialist_work_hours_avg"])
            avg_h_now = float(diag["avg_work_hours_pct"])
            cb_yld_now = float(diag["corp_bond_yield_pct"])
            cb_k = float(diag["corp_bonds_k"])
            fbl_k = float(diag["firm_bank_loans_k"])
            bond_share_now = (100.0 * cb_k / (cb_k + fbl_k)) if (cb_k + fbl_k) > 1e-6 else 0.0
            cb_mod_share_now = float(diag.get("corp_bonds_mod_wealth_share_pct", 0.0))

            tax_rev_gdp_q.append(tgdp_now)
            eff_tax_q1_q.append(q1_now)
            eff_tax_q5_q.append(q5_now)
            tax_spread_q.append(spd_now)
            spec_hrs_q.append(spec_h_now)
            avg_hrs_q.append(avg_h_now)
            corp_bond_yield_q.append(cb_yld_now)

            real_ubi_now = float(diag.get("ubi_per_adult_usd", 0.0)) / cpi_fac
            real_ubi_pa_q.append(real_ubi_now)
            if float(diag.get("treasury_austerity_mult", 1.0)) < 0.99:
                austerity_quarters += 1

            real_out_pa = (sim._q_real_out_base_cents / 100.0) / n_adults
            real_out_pa_q.append(real_out_pa)
            real_ess_pa = float(diag.get("real_gdp_essentials_pa", 0.0))
            food_gdp_pa = float(diag.get("gdp_in_staple_food_pa", 0.0))
            homes_gdp_pa = float(diag.get("gdp_in_homes_pa", 0.0))
            real_ess_pa_q.append(real_ess_pa)
            food_gdp_pa_q.append(food_gdp_pa)
            homes_gdp_pa_q.append(homes_gdp_pa)

            working_age_c = [c for c in alive_c if not c.retired]
            labor_force = sum(
                1
                for c in working_age_c
                if c.apprentice_in is None
                and (c.employed_at is not None or c.health >= 0.45)
            )
            u_rate = 100.0 * int(state["unemployed"]) / max(1, labor_force)
            unemp_rate_q.append(u_rate)

            pop_scale = max(0.75, len(working_age_c) / 830.0)
            school_q_now = min(1.0, 0.85 * (int(diag.get("gov_teachers", 0)) / max(10.0, 44.0 * pop_scale)))
            school_quality_q.append(school_q_now)

            mean_nutr = sum(c.nutrition for c in alive_c) / n_adults if alive_c else 0.0
            if mean_nutr < 0.85:
                famine_quarters += 1
            addicted_pct_q.append(float(diag.get("addicted_adults_pct", 0.0)))

            cores_cnt = int(diag.get("co_residing_young_adults", 0))
            cores_pct_now = 100.0 * cores_cnt / n_adults
            own_pct_now = float(diag["homeownership_pct"])

            docs_now = sum(1 for c in working_age_c if c.guild == "MEDICAL")
            engs_now = sum(1 for c in working_age_c if c.guild == "ENG")
            med_tfp_now = float(state["med_frontier_tfp"])
            farm_tfp_now = round(1.0 + sim.intra_frontier["FOOD"] + sim.pub_cross_base["FOOD"], 4)
            mean_tfp_now = float(state["economy_mean_tfp"])

            yr_buf["real_ubi_pa"].append(real_ubi_now)
            yr_buf["real_out_pa"].append(real_out_pa)
            yr_buf["real_gdp_essentials_pa"].append(real_ess_pa)
            yr_buf["gdp_in_staple_food_pa"].append(food_gdp_pa)
            yr_buf["gdp_in_homes_pa"].append(homes_gdp_pa)
            yr_buf["tax_rev_gdp_pct"].append(tgdp_now)
            yr_buf["eff_tax_q1_pct"].append(q1_now)
            yr_buf["eff_tax_q5_pct"].append(q5_now)
            yr_buf["tax_q5_minus_q1_pp"].append(spd_now)
            yr_buf["specialist_work_hours"].append(spec_h_now)
            yr_buf["bond_share_pct"].append(bond_share_now)
            yr_buf["corp_bond_yield_pct"].append(cb_yld_now)
            yr_buf["unemp_pct"].append(u_rate)
            yr_buf["cores_pct"].append(cores_pct_now)
            yr_buf["homeownership_pct"].append(own_pct_now)
            yr_buf["pub_debt_gdp_pct"].append(pub_gdp_now)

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

                traj_annual["souls"].append(int(n_souls))
                traj_annual["le_yrs"].append(round(last_le_yr, 2))
                traj_annual["wealth_gini"].append(round(last_gini_val, 4))
                traj_annual["med_tfp"].append(round(med_tfp_now, 4))
                traj_annual["farm_tfp"].append(round(farm_tfp_now, 4))
                traj_annual["mean_tfp"].append(round(mean_tfp_now, 4))
                traj_annual["real_ubi_pa"].append(round(_safe_float(statistics.mean(yr_buf["real_ubi_pa"]), cap=1e9), 2))
                traj_annual["real_out_pa"].append(round(statistics.mean(yr_buf["real_out_pa"]), 2))
                traj_annual["real_gdp_essentials_pa"].append(round(statistics.mean(yr_buf["real_gdp_essentials_pa"]), 2))
                traj_annual["gdp_in_staple_food_pa"].append(round(statistics.mean(yr_buf["gdp_in_staple_food_pa"]), 2))
                traj_annual["gdp_in_homes_pa"].append(round(statistics.mean(yr_buf["gdp_in_homes_pa"]), 4))
                traj_annual["tax_rev_gdp_pct"].append(round(statistics.mean(yr_buf["tax_rev_gdp_pct"]), 2))
                traj_annual["eff_tax_q1_pct"].append(round(statistics.mean(yr_buf["eff_tax_q1_pct"]), 2))
                traj_annual["eff_tax_q5_pct"].append(round(statistics.mean(yr_buf["eff_tax_q5_pct"]), 2))
                traj_annual["tax_q5_minus_q1_pp"].append(round(statistics.mean(yr_buf["tax_q5_minus_q1_pp"]), 2))
                traj_annual["specialist_work_hours"].append(round(statistics.mean(yr_buf["specialist_work_hours"]), 4))
                traj_annual["bond_share_pct"].append(round(statistics.mean(yr_buf["bond_share_pct"]), 2))
                traj_annual["corp_bond_yield_pct"].append(round(statistics.mean(yr_buf["corp_bond_yield_pct"]), 2))
                traj_annual["famine_cum"].append(int(famine_quarters))
                traj_annual["pub_debt_gdp_pct"].append(round(_safe_float(statistics.mean(yr_buf["pub_debt_gdp_pct"]), cap=1e5), 2))
                traj_annual["bank_failures_cum"].append(int(diag["bank_failures_cum"]))
                traj_annual["homeownership_pct"].append(round(statistics.mean(yr_buf["homeownership_pct"]), 2))
                traj_annual["cores_pct"].append(round(statistics.mean(yr_buf["cores_pct"]), 2))
                traj_annual["unemp_pct"].append(round(statistics.mean(yr_buf["unemp_pct"]), 2))
                traj_annual["doctors"].append(int(docs_now))
                traj_annual["engineers"].append(int(engs_now))

                if q in CHECKPOINT_QUARTERS:
                    yr_key = f"Y{q // 4}"
                    checkpoints[yr_key] = {
                        "quarter": q,
                        "souls": int(n_souls),
                        "le_yrs": round(last_le_yr, 2),
                        "wealth_gini": round(last_gini_val, 4),
                        "med_tfp": round(med_tfp_now, 4),
                        "farm_tfp": round(farm_tfp_now, 4),
                        "mean_tfp": round(mean_tfp_now, 4),
                        "real_ubi_pa": traj_annual["real_ubi_pa"][-1],
                        "real_out_pa": traj_annual["real_out_pa"][-1],
                        "real_gdp_essentials_pa": traj_annual["real_gdp_essentials_pa"][-1],
                        "gdp_in_staple_food_pa": traj_annual["gdp_in_staple_food_pa"][-1],
                        "gdp_in_homes_pa": traj_annual["gdp_in_homes_pa"][-1],
                        "tax_rev_gdp_pct": traj_annual["tax_rev_gdp_pct"][-1],
                        "tax_q5_minus_q1_pp": traj_annual["tax_q5_minus_q1_pp"][-1],
                        "specialist_work_hours": traj_annual["specialist_work_hours"][-1],
                        "bond_share_pct": traj_annual["bond_share_pct"][-1],
                        "famine_cum": int(famine_quarters),
                        "pub_debt_gdp_pct": traj_annual["pub_debt_gdp_pct"][-1],
                        "bank_failures_cum": int(diag["bank_failures_cum"]),
                    }

                for bk in yr_buf:
                    yr_buf[bk].clear()

            if q >= tail_start_q:
                tail_pub_debt_gdp.append(pub_gdp_now)
                tail_bond_share.append(bond_share_now)
                tail_cb_mod_share.append(cb_mod_share_now)
                tail_own.append(own_pct_now)
                tail_cores_pct.append(cores_pct_now)
                tail_real_out_pa.append(real_out_pa)
                tail_real_ess_pa.append(real_ess_pa)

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
            "tax_progressivity": tax_progressivity,
            "reserve_req_pct": reserve_req_pct,
            "gov_spend_mult": gov_spend_mult,
            "pay_ior": pay_ior,
            "sterilize_ior": sterilize_ior,
            "staple_pantry_mult": 2.0,
            "world_seed": world_seed,
            "nat_seed": nat_seed,
            "quarters": quarters,
            "runtime_sec": round(time.perf_counter() - t0, 2),
            # Tax & Distribution
            "tax_rev_gdp_avg_pct": round(_safe_float(statistics.mean(tax_rev_gdp_q), cap=1e4), 2),
            "marg_bot_bracket_pct": round(float(last_diag["marg_bot_bracket_pct"]), 2),
            "marg_top_bracket_pct": round(float(last_diag["marg_top_bracket_pct"]), 2),
            "eff_tax_q1_avg_pct": round(statistics.mean(eff_tax_q1_q), 2),
            "eff_tax_q5_avg_pct": round(statistics.mean(eff_tax_q5_q), 2),
            "tax_q5_minus_q1_avg_pp": round(statistics.mean(tax_spread_q), 2),
            "wealth_gini_end": round(gini_end, 4),
            "top1_wealth_share_end_pct": round(top1_share, 2),
            "real_ubi_per_adult_avg": round(_safe_float(statistics.mean(real_ubi_pa_q), cap=1e9), 2),
            "pub_debt_gdp_end_pct": round(_safe_float(statistics.mean(tail_pub_debt_gdp), cap=1e5), 2),
            "sovereign_default_qtrs": int(sim.cum_sovereign_default_qtrs),
            "austerity_quarters": int(austerity_quarters),
            # Labor, Credit & Innovation
            "specialist_work_hours_avg": round(statistics.mean(spec_hrs_q), 4),
            "avg_work_hours_avg_pct": round(statistics.mean(avg_hrs_q), 2),
            "unemp_rate_avg_pct": round(statistics.mean(unemp_rate_q), 2),
            "corp_bond_yield_avg_pct": round(statistics.mean(corp_bond_yield_q), 2),
            "bond_share_of_firm_debt_end_pct": round(statistics.mean(tail_bond_share), 2),
            "corp_bonds_mod_wealth_share_end_pct": round(statistics.mean(tail_cb_mod_share), 2),
            "bank_failures_total": int(last_diag["bank_failures_cum"]),
            "homeownership_end_pct": round(statistics.mean(tail_own), 2),
            "cores_end_pct": round(statistics.mean(tail_cores_pct), 2),
            "mean_tfp_end": round(float(last_state["economy_mean_tfp"]), 4),
            "med_frontier_tfp_end": round(float(last_state["med_frontier_tfp"]), 4),
            "farm_frontier_tfp_end": farm_tfp_end,
            "doctors_end": int(doctors_end),
            "engineers_end": int(engineers_end),
            "public_infra_end": round(float(sim.public_infra), 2),
            "school_quality_avg": round(statistics.mean(school_quality_q), 4),
            # Demographics & Multi-Numeraire Welfare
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
            "famine_quarters": int(famine_quarters),
            "addicted_adults_avg_pct": round(statistics.mean(addicted_pct_q), 2),
            "real_output_per_adult_avg": round(statistics.mean(real_out_pa_q), 2),
            "real_output_per_adult_end": round(statistics.mean(tail_real_out_pa), 2),
            "real_gdp_essentials_pa_avg": round(statistics.mean(real_ess_pa_q), 2),
            "real_gdp_essentials_pa_end": round(statistics.mean(tail_real_ess_pa), 2),
            "gdp_in_staple_food_pa_avg": round(statistics.mean(food_gdp_pa_q), 2),
            "gdp_in_homes_pa_avg": round(statistics.mean(homes_gdp_pa_q), 4),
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

        return {"metrics": metrics, "traj_annual": traj_annual, "annual_le": [round(x, 2) for x in annual_le_samples]}
    except Exception as exc:
        return {
            "metrics": {
                "cell_id": cell_id,
                "monetary_regime": "ngdp_level",
                "monetary_target_pct": monetary_target_pct,
                "top_tax_pct": top_tax_pct,
                "tax_progressivity": tax_progressivity,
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
            "traj_annual": {},
            "annual_le": [],
        }


def build_specs(quarters: int, smoke: bool = False) -> List[Dict[str, Any]]:
    seeds = [101] if smoke else MATCHED_SEEDS
    specs: List[Dict[str, Any]] = []
    for cell in CELLS_SPEC:
        for s in seeds:
            specs.append({
                "cell_id": cell["cell_id"],
                "monetary_target_pct": cell["monetary_target_pct"],
                "init_fed_pct": INIT_FED_RATE_PCT,
                "top_tax_pct": cell["top_tax_pct"],
                "tax_progressivity": cell["tax_progressivity"],
                "reserve_req_pct": cell["reserve_req_pct"],
                "gov_spend_mult": cell["gov_spend_mult"],
                "pay_ior": cell["pay_ior"],
                "sterilize_ior": cell["sterilize_ior"],
                "world_seed": s,
                "nat_seed": 90_000 + s,
                "quarters": quarters,
            })
    return specs


def aggregate_cell(
    cell_cfg: Dict[str, Any],
    runs: List[Dict[str, Any]],
    trajs_by_seed: Dict[int, Dict[str, List[float]]],
    annual_le_by_seed: Dict[int, List[float]],
) -> Dict[str, Any]:
    ok_runs = [r for r in runs if not r.get("crashed", False)]
    mult = float(cell_cfg["top_tax_pct"]) / 38.0
    b_rates = ClosedMacroEconomyV50.tax_bracket_rates(mult, float(cell_cfg["tax_progressivity"]))
    agg: Dict[str, Any] = {
        "cell_id": cell_cfg["cell_id"],
        "block": cell_cfg["block"],
        "label": cell_cfg["label"],
        "short_label": cell_cfg["short_label"],
        "monetary_regime": "ngdp_level",
        "monetary_target_pct": float(cell_cfg["monetary_target_pct"]),
        "top_tax_pct": float(cell_cfg["top_tax_pct"]),
        "tax_progressivity": float(cell_cfg["tax_progressivity"]),
        "bracket_rates_pct": [round(r * 100.0, 2) for r in b_rates],
        "reserve_req_pct": float(cell_cfg["reserve_req_pct"]),
        "gov_spend_mult": float(cell_cfg["gov_spend_mult"]),
        "pay_ior": bool(cell_cfg["pay_ior"]),
        "sterilize_ior": bool(cell_cfg["sterilize_ior"]),
        "n_runs": len(runs),
        "n_ok": len(ok_runs),
        "n_crashed": len(runs) - len(ok_runs),
        "mean": {},
        "median": {},
        "std": {},
        "checkpoints_mean": {},
        "traj_annual_mean": {},
        "traj_annual_seeds": {str(s): trajs_by_seed[s] for s in sorted(trajs_by_seed.keys())},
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

    for q_cp in CHECKPOINT_QUARTERS:
        yk = f"Y{q_cp // 4}"
        cp_rows = [r["checkpoints"][yk] for r in ok_runs if yk in r.get("checkpoints", {})]
        if cp_rows:
            agg["checkpoints_mean"][yk] = {"quarter": q_cp}
            for fk in CHECKPOINT_FIELDS:
                vals = [float(row[fk]) for row in cp_rows if fk in row]
                if vals:
                    prec = 4 if fk in ("med_tfp", "farm_tfp", "mean_tfp", "wealth_gini", "specialist_work_hours", "gdp_in_homes_pa") else 2
                    agg["checkpoints_mean"][yk][fk] = round(statistics.mean(vals), prec)

    ok_trajs = [trajs_by_seed[int(r["world_seed"])] for r in ok_runs if int(r["world_seed"]) in trajs_by_seed]
    if ok_trajs:
        n_y = min(len(t[ANNUAL_TRAJ_FIELDS[0]]) for t in ok_trajs if t)
        for fk in ANNUAL_TRAJ_FIELDS:
            prec = 4 if fk in ("med_tfp", "farm_tfp", "mean_tfp", "wealth_gini", "specialist_work_hours", "gdp_in_homes_pa") else 2
            agg["traj_annual_mean"][fk] = [
                round(statistics.mean(t[fk][i] for t in ok_trajs), prec)
                for i in range(n_y)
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
        # Block A (Tax=35%) shape contrasts
        "t35_flat_vs_std": _pair("A_t35_p0.0", "A_t35_p1.0"),
        "t35_steep_vs_flat": _pair("A_t35_p2.0", "A_t35_p0.0"),
        "t35_ultra_vs_flat": _pair("A_t35_p2.5", "A_t35_p0.0"),
        "t35_steep_vs_std": _pair("A_t35_p2.0", "A_t35_p1.0"),
        "t35_ultra_vs_std": _pair("A_t35_p2.5", "A_t35_p1.0"),
        "t35_regr_vs_steep": _pair("A_t35_p-0.5", "A_t35_p2.0"),
        "t35_regr_vs_flat": _pair("A_t35_p-0.5", "A_t35_p0.0"),
        "t35_regr_vs_std": _pair("A_t35_p-0.5", "A_t35_p1.0"),
        # Block A (Tax=55%) shape & level contrasts
        "t55_flat_vs_std": _pair("A_t55_p0.0", "A_t55_p1.0"),
        "t55_steep_vs_flat": _pair("A_t55_p2.0", "A_t55_p0.0"),
        "t55_steep_vs_std": _pair("A_t55_p2.0", "A_t55_p1.0"),
        "t55_vs_t35_flat": _pair("A_t55_p0.0", "A_t35_p0.0"),
        "t55_vs_t35_std": _pair("A_t55_p1.0", "A_t35_p1.0"),
        "t55_vs_t35_steep": _pair("A_t55_p2.0", "A_t35_p2.0"),
        # Block B (Pareto Frontier) shape contrasts
        "pareto_flat_vs_std": _pair("B_pareto_p0.0", "B_pareto_p1.0"),
        "pareto_steep_vs_flat": _pair("B_pareto_p2.0", "B_pareto_p0.0"),
        "pareto_ultra_vs_flat": _pair("B_pareto_p2.5", "B_pareto_p0.0"),
        "pareto_steep_vs_std": _pair("B_pareto_p2.0", "B_pareto_p1.0"),
        "pareto_ultra_vs_std": _pair("B_pareto_p2.5", "B_pareto_p1.0"),
        # Cross-Block Pareto vs Block A
        "pareto_p0_vs_A_t55_p0": _pair("B_pareto_p0.0", "A_t55_p0.0"),
        "pareto_p1_vs_A_t55_p1": _pair("B_pareto_p1.0", "A_t55_p1.0"),
        "pareto_p2_vs_A_t55_p2": _pair("B_pareto_p2.0", "A_t55_p2.0"),
        "pareto_p1_vs_A_t35_p1": _pair("B_pareto_p1.0", "A_t35_p1.0"),
        "pareto_p2_vs_A_t35_p1": _pair("B_pareto_p2.0", "A_t35_p1.0"),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Experiment 7: 36-World 100-Year Tax Progressivity & Pareto Frontier Study")
    parser.add_argument("--workers", type=int, default=12, help="Max worker processes (default: 12)")
    parser.add_argument("--years", type=int, default=HORIZON_YEARS, help="Horizon in years (default: 100)")
    parser.add_argument("--out-json", type=str, default="results/exp7_tax_progressivity.json")
    parser.add_argument("--smoke", action="store_true", help="Run quick 12-world 16q smoke check")
    args = parser.parse_args()

    quarters = 16 if (args.smoke and args.years == HORIZON_YEARS) else args.years * 4
    max_workers = max(1, min(args.workers, os.cpu_count() or 12))
    specs = build_specs(quarters=quarters, smoke=args.smoke)

    print(
        f"Starting Experiment 7 (Tax Progressivity & Century Pareto Frontier): "
        f"{len(specs)} worlds x {quarters}q ({len(specs) * quarters:,} total quarters) | "
        f"r_pivot={ClosedMacroEconomyV50.TAX_PROGRESSIVITY_PIVOT:.3f} | workers={max_workers}",
        flush=True,
    )
    t0 = time.perf_counter()
    worlds: List[Dict[str, Any]] = []
    trajs_by_cell_seed: Dict[str, Dict[int, Dict[str, List[float]]]] = {}
    annual_le_by_cell_seed: Dict[str, Dict[int, List[float]]] = {}

    with ProcessPoolExecutor(max_workers=max_workers) as pool:
        for idx, res in enumerate(pool.map(run_tax_prog_world, specs, chunksize=1), start=1):
            m = res["metrics"]
            worlds.append(m)
            cid = str(m["cell_id"])
            if not m["crashed"]:
                s = int(m["world_seed"])
                trajs_by_cell_seed.setdefault(cid, {})[s] = res["traj_annual"]
                annual_le_by_cell_seed.setdefault(cid, {})[s] = res["annual_le"]
                info = (
                    f"tx={m['total_tx']:,} dr={m['max_sfc_drift_cents']}c | "
                    f"Tax/GDP={m['tax_rev_gdp_avg_pct']:>5.1f}% Q5-Q1={m['tax_q5_minus_q1_avg_pp']:>+5.1f}pp "
                    f"SpecH={m['specialist_work_hours_avg']:.3f} | "
                    f"Souls={m['souls_end']:>4} LE={m['le_end_yrs']:>5.1f}y MedTFP={m['med_frontier_tfp_end']:>5.2f} "
                    f"TFP={m['mean_tfp_end']:>5.2f} Gini={m['wealth_gini_end']:.3f} "
                    f"BndSh={m['bond_share_of_firm_debt_end_pct']:>4.1f}% Fam={m['famine_quarters']:>3} "
                    f"EssY={m['real_gdp_essentials_pa_avg']:>6.0f}"
                )
            else:
                info = f"CRASH: {m['error']}"
            print(
                f"[{idx:>2}/{len(specs)}] {cid:<14} seed={m['world_seed']:<3} ({m['runtime_sec']:>5.1f}s) | {info}",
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

    cfg_by_id = {c["cell_id"]: c for c in CELLS_SPEC}
    cell_order = [c["cell_id"] for c in CELLS_SPEC]
    cells: Dict[str, Dict[str, Any]] = {}
    for cid in cell_order:
        runs = [w for w in worlds if w["cell_id"] == cid]
        cells[cid] = aggregate_cell(
            cfg_by_id[cid],
            runs,
            trajs_by_cell_seed.get(cid, {}),
            annual_le_by_cell_seed.get(cid, {}),
        )

    stats = compute_stats(worlds, MATCHED_SEEDS)

    print("\n" + "=" * 168)
    print("EXPERIMENT 7 SUMMARY TABLE (100-YEAR / 400Q 3-SEED MEANS)")
    print("=" * 168)
    print(
        f"{'Cell':<14} | {'Tax/G':>5} {'Q1%':>5} {'Q5%':>5} {'Q5-1':>6} {'Gini':>6} {'SpecH':>6} | "
        f"{'Souls':>6} {'MaxS':>5} {'LE_end':>6} {'LE_5y':>6} {'MedTFP':>6} {'TFP':>5} | "
        f"{'Bnd%':>5} {'Fam':>4} {'Fail':>4} {'Debt%':>6} {'UBI':>5} {'EssGDP':>7} {'Food/a':>6}"
    )
    print("-" * 168)
    for cid in cell_order:
        m = cells[cid]["mean"]
        print(
            f"{cid:<14} | {m['tax_rev_gdp_avg_pct']:>5.1f} {m['eff_tax_q1_avg_pct']:>5.1f} {m['eff_tax_q5_avg_pct']:>5.1f} "
            f"{m['tax_q5_minus_q1_avg_pp']:>+6.1f} {m['wealth_gini_end']:>6.4f} {m['specialist_work_hours_avg']:>6.4f} | "
            f"{m['souls_end']:>6.1f} {m['souls_max']:>5.0f} {m['le_end_yrs']:>6.2f} {m['le_last5y_avg_yrs']:>6.2f} "
            f"{m['med_frontier_tfp_end']:>6.3f} {m['mean_tfp_end']:>5.3f} | "
            f"{m['bond_share_of_firm_debt_end_pct']:>5.1f} {m['famine_quarters']:>4.1f} {m['bank_failures_total']:>4.1f} "
            f"{m['pub_debt_gdp_end_pct']:>6.1f} {m['real_ubi_per_adult_avg']:>5.1f} "
            f"{m['real_gdp_essentials_pa_avg']:>7.1f} {m['gdp_in_staple_food_pa_avg']:>6.1f}"
        )

    payload: Dict[str, Any] = {
        "meta": {
            "experiment": "exp7_tax_progressivity",
            "title": "Experiment 7 — 36-World 100-Year Tax Progressivity & Century Pareto Frontier Study",
            "simulator": "ControllableMacroEconomyV53",
            "horizon_years": args.years,
            "horizon_quarters": quarters,
            "init_fed_rate_pct": INIT_FED_RATE_PCT,
            "monetary_regime": "ngdp_level",
            "market_clearing_treasury": True,
            "coupled_spending": True,
            "spending_coupling": 1.0,
            "fed_backstop": False,
            "enable_vice_markets": True,
            "vice_legal": False,
            "staple_pantry_mult": 2.0,
            "food_price_extrapolation": False,
            "tax_progressivity_pivot": ClosedMacroEconomyV50.TAX_PROGRESSIVITY_PIVOT,
            "tax_base_bracket_rates": list(ClosedMacroEconomyV50.TAX_BASE_BRACKET_RATES),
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
        },
        "cell_order": cell_order,
        "cells_spec": CELLS_SPEC,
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
