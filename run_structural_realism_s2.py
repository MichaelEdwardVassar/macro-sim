"""
run_structural_realism_s2.py
Experiment 9 — 19-World 100-Year (400-Quarter) Stage 2 First-Principles Structural Realism & 3,000-Adult Scale Study.

Design (6 Matched 3-Seed Cells + 1 Scaled 3,000-Adult World = 19 Century Worlds = 7,600 quarters):
  Common policy baseline across all 19 worlds:
    monetary_regime="ngdp_level", monetary_target_pct=4.0, top_tax_pct=35.0,
    tax_progressivity=1.0, reserve_req_pct=10.0, gov_spend_mult=1.00,
    market_clearing_treasury=True, coupled_spending=True (spending_coupling=1.0),
    fed_backstop=False, pay_ior=False, sterilize_ior=False,
    enable_vice_markets=True, vice_legal=False, staple_pantry_mult=2.0,
    food_price_extrapolation=False, init_fed_pct=4.5, nat_seed = 90000 + world_seed,
    ALL v5.8 Stage 1 upgrades ON (rd_divide_by_capital=False, use_bea_depreciation=True,
    enable_grain_futures=True, enable_going_concern_ma=True), horizon = 400 quarters (100 years).

  7 Causal & Scale Decomposition Cells:
    1. T0_v58_base   (3 worlds, 1000 adults, 2 banks) : Exact v5.8 baseline (all 4 Stage 2 toggles OFF)
    2. T1_dyn_banks  (3 worlds, 1000 adults, 4 banks) : Dynamic Multi-Bank System + ROE Entry & P&A Exit ON
    3. T2_school_fisc(3 worlds, 1000 adults, 2 banks) : Smooth Concave school_quality (0.35 floor) + Low-School Crime + Uncapped fisc_scale ON
    4. T3_gig_market (3 worlds, 1000 adults, 2 banks) : Market-Clearing Gig + guild_proficiency Scarring + Informal Tax/Crime ON
    5. T4_organic    (3 worlds, 1000 adults, 2 banks) : Smooth CapEx + Bio Fertility (18-46) + Lux-Housing 4+ Kids + Job-Switch Diffusion ON
    6. T5_v59_all    (3 worlds, 1000 adults, 4 banks) : ALL v5.9 Stage 2 Upgrades ON (New v5.9 Default!)
    7. T6_v59_3000   (1 world,  3000 adults, 6 banks, Seed 101) : 3x Town Scale Test (all v5.9 ON)

Outputs full structured JSON (with 100-year annual mean & per-seed trajectories,
Y10/Y25/Y50/Y75/Y100 checkpoints, paired t-tests df=2 vs T0_v58_base, and Seed-101 3000 vs 1000 scale comparison)
-> results/structural_realism_s2.json.

Usage:
  .venv/bin/python run_structural_realism_s2.py --workers 12 --out-json results/structural_realism_s2.json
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
        "cell_id": "T0_v58_base",
        "short_label": "v5.8 Base (2 Banks)",
        "label": "T0 — Exact v5.8 Baseline (All 4 Stage 2 OFF, 1,000 Adults, 2 Banks)",
        "color": "#94a3b8",
        "seeds": MATCHED_SEEDS,
        "enable_dynamic_banking": False,
        "init_banks": 2,
        "enable_smooth_fiscal_school": False,
        "enable_gig_clearing": False,
        "enable_organic_dynamics": False,
        "init_adults": 1000,
    },
    {
        "cell_id": "T1_dyn_banks",
        "short_label": "+ Dynamic Banks",
        "label": "T1 — Dynamic Multi-Bank System Only (4 Init Banks + Entry & P&A Exit)",
        "color": "#38bdf8",
        "seeds": MATCHED_SEEDS,
        "enable_dynamic_banking": True,
        "init_banks": 4,
        "enable_smooth_fiscal_school": False,
        "enable_gig_clearing": False,
        "enable_organic_dynamics": False,
        "init_adults": 1000,
    },
    {
        "cell_id": "T2_school_fisc",
        "short_label": "+ School & Fiscal",
        "label": "T2 — Smooth School Quality (0.35 Floor) + Low-School Crime + Uncapped Fiscal",
        "color": "#a78bfa",
        "seeds": MATCHED_SEEDS,
        "enable_dynamic_banking": False,
        "init_banks": 2,
        "enable_smooth_fiscal_school": True,
        "enable_gig_clearing": False,
        "enable_organic_dynamics": False,
        "init_adults": 1000,
    },
    {
        "cell_id": "T3_gig_market",
        "short_label": "+ Gig & Scarring",
        "label": "T3 — Market-Clearing Gig + Skill Scarring + Informal Tax/Crime Friction",
        "color": "#fbbf24",
        "seeds": MATCHED_SEEDS,
        "enable_dynamic_banking": False,
        "init_banks": 2,
        "enable_smooth_fiscal_school": False,
        "enable_gig_clearing": True,
        "enable_organic_dynamics": False,
        "init_adults": 1000,
    },
    {
        "cell_id": "T4_organic",
        "short_label": "+ Organic Dynamics",
        "label": "T4 — Smooth CapEx + Bio Fertility (18–46) + Lux 4+ Kids + Job-Switch Know",
        "color": "#f472b6",
        "seeds": MATCHED_SEEDS,
        "enable_dynamic_banking": False,
        "init_banks": 2,
        "enable_smooth_fiscal_school": False,
        "enable_gig_clearing": False,
        "enable_organic_dynamics": True,
        "init_adults": 1000,
    },
    {
        "cell_id": "T5_v59_all",
        "short_label": "v5.9 All On (1k)",
        "label": "T5 — All v5.9 Stage 2 Upgrades ON (1,000 Adults, 4 Init Banks)",
        "color": "#34d399",
        "seeds": MATCHED_SEEDS,
        "enable_dynamic_banking": True,
        "init_banks": 4,
        "enable_smooth_fiscal_school": True,
        "enable_gig_clearing": True,
        "enable_organic_dynamics": True,
        "init_adults": 1000,
    },
    {
        "cell_id": "T6_v59_3000",
        "short_label": "v5.9 3,000-Adult",
        "label": "T6 — Scaled 3,000-Adult Town (All v5.9 ON, 6 Init Banks, Seed 101)",
        "color": "#fb923c",
        "seeds": [101],
        "enable_dynamic_banking": True,
        "init_banks": 6,
        "enable_smooth_fiscal_school": True,
        "enable_gig_clearing": True,
        "enable_organic_dynamics": True,
        "init_adults": 3000,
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
    "real_out_pa_yoy_std_pct",
    # Stage 2 Mechanisms: Dynamic Banking
    "active_banks_end",
    "active_banks_avg",
    "bank_entries_total",
    "bank_exits_total",
    "bank_failures_total",
    # Stage 2 Mechanisms: School Quality, Gig Clearing, Skill Scarring, Crime
    "school_quality_avg",
    "school_quality_end",
    "hh_serv_clear_price_avg_usd",
    "informal_gig_share_avg_pct",
    "mean_guild_proficiency_avg",
    "mean_guild_proficiency_end",
    "crime_incidents_total",
    "crime_incidents_avg_q",
    "crime_per_1k_adults_q",
    "gig_crime_total",
    # Stage 2 Mechanisms: Organic Dynamics (Job-Switch Diffusion & 4+ Kid Families)
    "job_switch_know_transfers_total",
    "job_switch_know_per_1k_adults",
    "large_families_4plus_max",
    "large_families_4plus_avg",
    "large_families_4plus_end",
    # Macro, Housing, Firms & Inequality
    "unemp_rate_avg_pct",
    "unemp_rate_std_pp",
    "wealth_gini_end",
    "top1_wealth_share_end_pct",
    "homeownership_end_pct",
    "active_firms_end",
    "firm_liquidations_total",
    "going_concern_acqs_total",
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
    "real_output_per_adult_end",
    "real_gdp_essentials_pa_end",
    "cpi_real_gdp_per_adult_end",
    "mean_tfp_end",
    "med_frontier_tfp_end",
    "farm_frontier_tfp_end",
    "le_end_yrs",
    "le_median_yrs",
    "souls_end",
    "famine_quarters",
    "food_price_yoy_std_pct",
    "real_out_pa_yoy_std_pct",
    "active_banks_avg",
    "bank_entries_total",
    "bank_exits_total",
    "bank_failures_total",
    "unemp_rate_avg_pct",
    "informal_gig_share_avg_pct",
    "mean_guild_proficiency_avg",
    "school_quality_avg",
    "crime_incidents_total",
    "gig_crime_total",
    "job_switch_know_transfers_total",
    "large_families_4plus_max",
    "wealth_gini_end",
    "homeownership_end_pct",
]

ANNUAL_TRAJ_FIELDS: List[str] = [
    "real_out_pa",
    "real_gdp_essentials_pa",
    "cpi_real_gdp_pa",
    "mean_tfp",
    "med_tfp",
    "le_yrs",
    "souls",
    "famine_cum",
    "active_banks",
    "bank_failures_cum",
    "school_quality",
    "gig_share_pct",
    "mean_guild_prof",
    "crime_yr",
    "job_switch_know_cum",
    "large_fam_4plus",
    "unemp_pct",
    "wealth_gini",
    "homeownership_pct",
]

CHECKPOINT_FIELDS: List[str] = [
    "real_out_pa",
    "real_gdp_essentials_pa",
    "mean_tfp",
    "med_tfp",
    "le_yrs",
    "souls",
    "famine_cum",
    "active_banks",
    "bank_failures_cum",
    "gig_share_pct",
    "mean_guild_prof",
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


def run_s2_world(spec: Dict[str, Any]) -> Dict[str, Any]:
    cell_id = str(spec["cell_id"])
    enable_dynamic_banking = bool(spec["enable_dynamic_banking"])
    init_banks = int(spec["init_banks"])
    enable_smooth_fiscal_school = bool(spec["enable_smooth_fiscal_school"])
    enable_gig_clearing = bool(spec["enable_gig_clearing"])
    enable_organic_dynamics = bool(spec["enable_organic_dynamics"])
    init_adults = int(spec["init_adults"])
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
            use_bea_depreciation=True,
            enable_grain_futures=True,
            enable_going_concern_ma=True,
            enable_dynamic_banking=enable_dynamic_banking,
            init_banks=init_banks,
            enable_smooth_fiscal_school=enable_smooth_fiscal_school,
            enable_gig_clearing=enable_gig_clearing,
            enable_organic_dynamics=enable_organic_dynamics,
            init_adults=init_adults,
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
            use_bea_depreciation=True,
            enable_grain_futures=True,
            enable_going_concern_ma=True,
            enable_dynamic_banking=enable_dynamic_banking,
            enable_smooth_fiscal_school=enable_smooth_fiscal_school,
            enable_gig_clearing=enable_gig_clearing,
            enable_organic_dynamics=enable_organic_dynamics,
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
        gc_acqs_total = 0
        firm_liq_total = 0
        bank_entries_total = 0
        bank_exits_total = 0
        crime_incidents_total = 0
        gig_crime_total = 0
        js_know_total = 0
        lf4_max = 0

        cpi_gdp_pa_q: List[float] = []
        real_out_pa_q: List[float] = []
        real_ess_pa_q: List[float] = []
        food_gdp_pa_q: List[float] = []
        homes_gdp_pa_q: List[float] = []
        staple_food_p_q: List[float] = []
        unemp_rate_q: List[float] = []
        pol_rate_q: List[float] = []
        active_banks_q: List[float] = []
        school_q_q: List[float] = []
        gig_price_q: List[float] = []
        gig_share_q: List[float] = []
        guild_prof_q: List[float] = []
        crime_per_1k_q: List[float] = []
        lf4_q: List[float] = []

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
            "cpi_real_gdp_pa": [],
            "active_banks": [],
            "school_quality": [],
            "gig_share_pct": [],
            "mean_guild_prof": [],
            "large_fam_4plus": [],
            "unemp_pct": [],
            "homeownership_pct": [],
        }
        crime_yr_acc = 0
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
            if mean_nutr < 0.85:
                famine_quarters += 1

            # Stage 1 & Stage 2 mechanisms
            gc_acqs_total += int(diag.get("going_concern_firm_acqs", 0)) + int(diag.get("going_concern_indiv_acqs", 0))
            firm_liq_total += int(diag.get("firm_liquidations", 0))

            act_b = int(diag.get("active_banks_cnt", len(sim.banks)))
            bank_entries_total += int(diag.get("bank_entries_q", 0))
            bank_exits_total += int(diag.get("bank_exits_q", 0))
            sq_now = float(diag.get("school_quality", 0.85))
            gp_now = float(diag.get("mean_guild_proficiency", 1.0))
            gig_p_now = float(diag.get("hh_serv_clear_price_usd", 0.0))
            gig_sh_now = float(diag.get("informal_gig_share_pct", 0.0))
            if not enable_gig_clearing:
                # Compute comparable gig provider share in legacy mode for apples-to-apples comparison
                emp_now_c = sum(1 for c in working_age_c if c.employed_at is not None)
                gig_p_cnt = int(diag.get("hh_service_providers_cnt", 0))
                gig_sh_now = 100.0 * gig_p_cnt / max(1.0, float(emp_now_c + gig_p_cnt))
            cr_q = int(diag.get("crime_incidents", 0))
            gcr_q = int(diag.get("gig_crime_incidents", 0))
            js_q = int(diag.get("job_switch_know_transfers_q", 0))
            lf4_now = int(diag.get("large_families_4plus_cnt", 0))

            crime_incidents_total += cr_q
            crime_yr_acc += cr_q
            gig_crime_total += gcr_q
            js_know_total += js_q
            if lf4_now > lf4_max:
                lf4_max = lf4_now

            active_banks_q.append(float(act_b))
            school_q_q.append(sq_now)
            gig_price_q.append(gig_p_now)
            gig_share_q.append(gig_sh_now)
            guild_prof_q.append(gp_now)
            crime_per_1k_q.append(1000.0 * cr_q / float(n_adults))
            lf4_q.append(float(lf4_now))

            med_tfp_now = float(state["med_frontier_tfp"])
            mean_tfp_now = float(state["economy_mean_tfp"])

            yr_buf["real_out_pa"].append(real_out_pa)
            yr_buf["real_gdp_essentials_pa"].append(real_ess_pa)
            yr_buf["cpi_real_gdp_pa"].append(cpi_gdp_pa)
            yr_buf["active_banks"].append(float(act_b))
            yr_buf["school_quality"].append(sq_now)
            yr_buf["gig_share_pct"].append(gig_sh_now)
            yr_buf["mean_guild_prof"].append(gp_now)
            yr_buf["large_fam_4plus"].append(float(lf4_now))
            yr_buf["unemp_pct"].append(u_rate)
            yr_buf["homeownership_pct"].append(own_pct_now)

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

                traj_annual["real_out_pa"].append(round(statistics.mean(yr_buf["real_out_pa"]), 2))
                traj_annual["real_gdp_essentials_pa"].append(round(statistics.mean(yr_buf["real_gdp_essentials_pa"]), 2))
                traj_annual["cpi_real_gdp_pa"].append(round(statistics.mean(yr_buf["cpi_real_gdp_pa"]), 2))
                traj_annual["mean_tfp"].append(round(mean_tfp_now, 4))
                traj_annual["med_tfp"].append(round(med_tfp_now, 4))
                traj_annual["le_yrs"].append(round(last_le_yr, 2))
                traj_annual["souls"].append(int(n_souls))
                traj_annual["famine_cum"].append(int(famine_quarters))
                traj_annual["active_banks"].append(round(statistics.mean(yr_buf["active_banks"]), 2))
                traj_annual["bank_failures_cum"].append(int(diag["bank_failures_cum"]))
                traj_annual["school_quality"].append(round(statistics.mean(yr_buf["school_quality"]), 4))
                traj_annual["gig_share_pct"].append(round(statistics.mean(yr_buf["gig_share_pct"]), 2))
                traj_annual["mean_guild_prof"].append(round(statistics.mean(yr_buf["mean_guild_prof"]), 4))
                traj_annual["crime_yr"].append(int(crime_yr_acc))
                traj_annual["job_switch_know_cum"].append(int(js_know_total))
                traj_annual["large_fam_4plus"].append(round(statistics.mean(yr_buf["large_fam_4plus"]), 2))
                traj_annual["unemp_pct"].append(round(statistics.mean(yr_buf["unemp_pct"]), 2))
                traj_annual["wealth_gini"].append(round(last_gini_val, 4))
                traj_annual["homeownership_pct"].append(round(statistics.mean(yr_buf["homeownership_pct"]), 2))

                if q in CHECKPOINT_QUARTERS:
                    yr_key = f"Y{q // 4}"
                    checkpoints[yr_key] = {
                        "quarter": q,
                        "real_out_pa": traj_annual["real_out_pa"][-1],
                        "real_gdp_essentials_pa": traj_annual["real_gdp_essentials_pa"][-1],
                        "mean_tfp": traj_annual["mean_tfp"][-1],
                        "med_tfp": traj_annual["med_tfp"][-1],
                        "le_yrs": traj_annual["le_yrs"][-1],
                        "souls": traj_annual["souls"][-1],
                        "famine_cum": int(famine_quarters),
                        "active_banks": traj_annual["active_banks"][-1],
                        "bank_failures_cum": int(diag["bank_failures_cum"]),
                        "gig_share_pct": traj_annual["gig_share_pct"][-1],
                        "mean_guild_prof": traj_annual["mean_guild_prof"][-1],
                        "wealth_gini": traj_annual["wealth_gini"][-1],
                    }

                for bk in yr_buf:
                    yr_buf[bk].clear()
                crime_yr_acc = 0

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
        unemp_std_pp = statistics.stdev(unemp_rate_q) if len(unemp_rate_q) >= 2 else 0.0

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
        scale_div = init_adults / 1000.0

        metrics: Dict[str, Any] = {
            "cell_id": cell_id,
            "enable_dynamic_banking": enable_dynamic_banking,
            "init_banks": init_banks,
            "enable_smooth_fiscal_school": enable_smooth_fiscal_school,
            "enable_gig_clearing": enable_gig_clearing,
            "enable_organic_dynamics": enable_organic_dynamics,
            "init_adults": init_adults,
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
            "gdp_in_homes_pa_end": round(statistics.mean(tail_homes_gdp_pa), 4),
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
            "real_out_pa_yoy_std_pct": round(_safe_float(real_out_yoy_std, cap=1e4), 2),
            # Dynamic Banking
            "active_banks_end": int(last_diag.get("active_banks_cnt", len(sim.banks))),
            "active_banks_avg": round(statistics.mean(active_banks_q), 2),
            "bank_entries_total": int(bank_entries_total),
            "bank_exits_total": int(bank_exits_total),
            "bank_failures_total": int(last_diag["bank_failures_cum"]),
            # School, Gig, Skill Scarring, Crime
            "school_quality_avg": round(statistics.mean(school_q_q), 4),
            "school_quality_end": round(float(last_diag.get("school_quality", 0.85)), 4),
            "hh_serv_clear_price_avg_usd": round(statistics.mean(gig_price_q), 2),
            "informal_gig_share_avg_pct": round(statistics.mean(gig_share_q), 2),
            "mean_guild_proficiency_avg": round(statistics.mean(guild_prof_q), 4),
            "mean_guild_proficiency_end": round(float(last_diag.get("mean_guild_proficiency", 1.0)), 4),
            "crime_incidents_total": int(crime_incidents_total),
            "crime_incidents_avg_q": round(crime_incidents_total / float(quarters), 2),
            "crime_per_1k_adults_q": round(statistics.mean(crime_per_1k_q), 2),
            "gig_crime_total": int(gig_crime_total),
            # Organic Dynamics
            "job_switch_know_transfers_total": int(js_know_total),
            "job_switch_know_per_1k_adults": round(js_know_total / max(0.1, scale_div), 1),
            "large_families_4plus_max": int(lf4_max),
            "large_families_4plus_avg": round(statistics.mean(lf4_q), 2),
            "large_families_4plus_end": int(last_diag.get("large_families_4plus_cnt", 0)),
            # Macro, Housing, Firms & Inequality
            "unemp_rate_avg_pct": round(statistics.mean(unemp_rate_q), 2),
            "unemp_rate_std_pp": round(unemp_std_pp, 2),
            "wealth_gini_end": round(gini_end, 4),
            "top1_wealth_share_end_pct": round(top1_share, 2),
            "homeownership_end_pct": round(statistics.mean(tail_own), 2),
            "active_firms_end": int(last_diag.get("active_firms", len(sim.firms))),
            "firm_liquidations_total": int(firm_liq_total),
            "going_concern_acqs_total": int(gc_acqs_total),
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
                "enable_dynamic_banking": enable_dynamic_banking,
                "init_banks": init_banks,
                "enable_smooth_fiscal_school": enable_smooth_fiscal_school,
                "enable_gig_clearing": enable_gig_clearing,
                "enable_organic_dynamics": enable_organic_dynamics,
                "init_adults": init_adults,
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
        prec = 4 if fk in ("mean_tfp", "med_tfp", "school_quality", "mean_guild_prof", "wealth_gini") else 2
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


def main() -> None:
    parser = argparse.ArgumentParser(description="Experiment 9: Stage 2 First-Principles Structural Realism & 3,000-Adult Scale 19-World Century Study")
    parser.add_argument("--workers", type=int, default=min(12, os.cpu_count() or 4))
    parser.add_argument("--quarters", type=int, default=HORIZON_QUARTERS)
    parser.add_argument("--out-json", type=str, default="results/structural_realism_s2.json")
    args = parser.parse_args()

    t_all = time.perf_counter()
    jobs: List[Dict[str, Any]] = []
    # Launch the heavy 3,000-adult job FIRST so it runs in parallel with the 18 1,000-adult jobs and minimizes wall time!
    ordered_specs = [CELLS_SPEC[-1]] + CELLS_SPEC[:-1]
    for cs in ordered_specs:
        for seed in cs["seeds"]:
            jobs.append({
                **{k: v for k, v in cs.items() if k != "seeds"},
                "world_seed": seed,
                "nat_seed": 90_000 + seed,
                "quarters": int(args.quarters),
            })

    print(
        f"Running Experiment 9 (Stage 2 Structural Realism + 3,000-Adult Scale): {len(CELLS_SPEC)} cells, "
        f"{len(jobs)} worlds x {args.quarters}q ({len(jobs) * args.quarters:,} quarters) on {args.workers} workers...",
        flush=True,
    )

    results_raw: List[Dict[str, Any]] = []
    with ProcessPoolExecutor(max_workers=max(1, args.workers)) as ex:
        for idx, res in enumerate(ex.map(run_s2_world, jobs), 1):
            m = res["metrics"]
            results_raw.append(res)
            print(
                f"  [{idx:02d}/{len(jobs)}] {m['cell_id']:<15} seed={m['world_seed']} "
                f"({m['runtime_sec']:5.1f}s) | Out/Ad=${m.get('real_output_per_adult_end', 0):6.1f} "
                f"Ess/Ad=${m.get('real_gdp_essentials_pa_end', 0):7.0f} "
                f"TFP={m.get('mean_tfp_end', 0):.2f}x Med={m.get('med_frontier_tfp_end', 0):.2f}x | "
                f"LE={m.get('le_end_yrs', 0):.1f}y Souls={m.get('souls_end', 0)} Fam={m.get('famine_quarters', 0)} | "
                f"Bks={m.get('active_banks_end', 0)}(+{m.get('bank_entries_total', 0)}/-{m.get('bank_exits_total', 0)},F={m.get('bank_failures_total', 0)}) "
                f"Gig={m.get('informal_gig_share_avg_pct', 0):.1f}% GP={m.get('mean_guild_proficiency_avg', 1):.3f} "
                f"Cr={m.get('crime_incidents_total', 0)} JS={m.get('job_switch_know_transfers_total', 0)} "
                f"LF4={m.get('large_families_4plus_max', 0)} Drift=${m.get('max_sfc_drift_cents', -1)/100:.2f}",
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

    # Paired t-tests (each 3-seed Stage 2 cell vs T0_v58_base across matched seeds 101, 202, 303)
    stats_out: Dict[str, Dict[str, Any]] = {}
    base_by_seed = {it["metrics"]["world_seed"]: it["metrics"] for it in by_cell["T0_v58_base"]}
    for cs in CELLS_SPEC[1:6]:
        cid = cs["cell_id"]
        treat_by_seed = {it["metrics"]["world_seed"]: it["metrics"] for it in by_cell[cid]}
        comp_key = f"{cid}_vs_T0_v58_base"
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

    # Matched Seed-101 Scale Comparison: T6_v59_3000 vs T5_v59_all (Seed 101)
    s101_3k = next((it["metrics"] for it in by_cell["T6_v59_3000"] if it["metrics"]["world_seed"] == 101), None)
    s101_1k = next((it["metrics"] for it in by_cell["T5_v59_all"] if it["metrics"]["world_seed"] == 101), None)
    scale_compare_s101: Dict[str, Any] = {}
    if s101_3k and s101_1k and (not s101_3k.get("crashed")) and (not s101_1k.get("crashed")):
        for mk in METRIC_KEYS:
            if mk in s101_3k and mk in s101_1k:
                v3 = float(s101_3k[mk])
                v1 = float(s101_1k[mk])
                scale_compare_s101[mk] = {
                    "v59_1000_s101": round(v1, 4),
                    "v59_3000_s101": round(v3, 4),
                    "diff": round(v3 - v1, 4),
                    "pct_diff": round(100.0 * (v3 - v1) / abs(v1), 2) if abs(v1) > 1e-9 else None,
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
            "experiment": "Experiment 9 — First-Principles Structural Realism (Stage 2 & 3,000-Adult Scale)",
            "version": "v5.9",
            "policy_baseline": "NGDP Level 4.0%, Tax 35% (Std p=1.0), RRR 10%, Market-Clearing Treasury, Coupling 1.0x, No Fed Backstop, IOR Off, 2x Staple Pantry, All v5.8 Stage 1 ON",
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
        "scale_compare_s101": scale_compare_s101,
        "worlds": all_metrics,
    }

    out_p = Path(args.out_json)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(json.dumps(out_doc, indent=2), encoding="utf-8")
    print(f"\nSaved Experiment 9 results -> {out_p} ({out_p.stat().st_size:,} bytes)")
    print(f"Integrity: {integrity}", flush=True)

    print("\n=== 7-CELL CENTURY SUMMARY (Y100 Means) ===")
    hdr = (
        f"{'Cell':<15} | {'Out/Ad':>7} | {'Ess/Ad':>7} | {'TFP':>5} | {'Med':>5} | {'LE_e':>5} | {'LE_m':>5} | "
        f"{'Souls':>5} | {'Fam':>4} | {'Bks(+/-)':>11} | {'BFail':>5} | {'U%':>4} | {'Gig%':>5} | {'GP':>5} | "
        f"{'Crime':>6} | {'JSKnw':>6} | {'LF4m':>4} | {'Gini':>5}"
    )
    print(hdr)
    print("-" * len(hdr))
    for cs in CELLS_SPEC:
        cid = cs["cell_id"]
        m = cells_agg[cid]["mean"]
        bk_str = f"{m['active_banks_end']:.1f}(+{m['bank_entries_total']:.0f}/-{m['bank_exits_total']:.0f})"
        print(
            f"{cid:<15} | ${m['real_output_per_adult_end']:6.1f} | ${m['real_gdp_essentials_pa_end']:6.0f} | "
            f"{m['mean_tfp_end']:5.2f} | {m['med_frontier_tfp_end']:5.2f} | {m['le_end_yrs']:5.1f} | {m['le_median_yrs']:5.1f} | "
            f"{m['souls_end']:5.0f} | {m['famine_quarters']:4.1f} | {bk_str:>11} | {m['bank_failures_total']:5.1f} | "
            f"{m['unemp_rate_avg_pct']:4.1f} | {m['informal_gig_share_avg_pct']:5.1f} | {m['mean_guild_proficiency_avg']:5.3f} | "
            f"{m['crime_incidents_total']:6.0f} | {m['job_switch_know_transfers_total']:6.0f} | {m['large_families_4plus_max']:4.0f} | "
            f"{m['wealth_gini_end']:5.3f}"
        )


if __name__ == "__main__":
    main()
