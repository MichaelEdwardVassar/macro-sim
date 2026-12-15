"""
run_v56_tax_rrr_grid.py
Experiment 2 — Comprehensive Paired Multi-Seed 5 x 5 Tax Rate x Reserve Requirement Policy Grid
on the upgraded AB-SFC v5.6 engine (`$0` initial debt, Bug 1 fixed, broadened ~10% -> ~35% Tax/GDP,
Estonia/Switzerland baseline G + Zero-Debt UBI, market-clearing sovereign debt, net-worth default
aversion, direct household services, illegal vice markets, and Central Bank Interest on Reserves
`pay_ior=True` as validated in Experiment 1).

Design (105 worlds x 40 years [160 quarters] = 16,800 quarters, 3 matched seeds [42, 101, 202]):
  1. Primary 5 x 5 Factorial Grid (75 worlds — Coupled Spending, Option C `fed_backstop=True`, `pay_ior=True`):
       - `top_tax_pct`     in [15.0, 25.0, 35.0, 45.0, 55.0]
       - `reserve_req_pct` in [0.0, 10.0, 25.0, 50.0, 80.0]
  2. Fixed Real Spending Decomposition Slice at RRR = 10% (15 worlds):
       - `coupled_spending=False`, `fed_backstop=True` (Option C), `pay_ior=True`,
         `top_tax_pct` in [15.0, 25.0, 35.0, 45.0, 55.0]
  3. No-Backstop Sovereign Default Slice at RRR = 10% (15 worlds):
       - `coupled_spending=True`, `fed_backstop=False` (Zero Fed monetization), `pay_ior=True`,
         `top_tax_pct` in [15.0, 25.0, 35.0, 45.0, 55.0]

Controlled settings across all 105 worlds:
  `fed_rate_pct = 4.0`, `gov_spend_mult = 1.0`, `market_clearing_treasury = True`,
  `pay_ior = True`, `enable_vice_markets = True`, `vice_legal = False`, `nat_seed = 90000 + world_seed`.

Outputs structured JSON -> results/exp2_v56_tax_rrr_grid.json containing:
  `meta`, `primary_cells` [25], `fixed_spend_cells` [5], `no_backstop_cells` [5],
  `stats` (matched-seed paired t-tests), and `worlds` [105].

Usage:
  .venv/bin/python run_v56_tax_rrr_grid.py
  .venv/bin/python run_v56_tax_rrr_grid.py --workers 10 --out-json results/exp2_v56_tax_rrr_grid.json
  .venv/bin/python run_v56_tax_rrr_grid.py --smoke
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


TAX_LEVELS: List[float] = [15.0, 25.0, 35.0, 45.0, 55.0]
RRR_LEVELS: List[float] = [0.0, 10.0, 25.0, 50.0, 80.0]
MATCHED_SEEDS: List[int] = [42, 101, 202]
FED_RATE_PCT: float = 4.0
HORIZON_YEARS: int = 40
HORIZON_QUARTERS: int = HORIZON_YEARS * 4

METRIC_KEYS: List[str] = [
    # Fiscal, Laffer & UBI
    "tax_rev_gdp_avg_pct",
    "real_tax_rev_per_adult_avg",
    "real_tax_rev_per_adult_end",
    "non_int_gov_ex_ubi_gdp_avg_pct",
    "ubi_per_adult_avg_usd",
    "ubi_per_adult_end_usd",
    "real_ubi_per_adult_avg_usd",
    "real_ubi_per_adult_end_usd",
    "pub_debt_gdp_end_pct",
    "tbill_yield_avg_pct",
    "tbill_yield_end_pct",
    "sovereign_defaults_cum_k",
    "real_sovereign_defaults_cum_k",
    "sovereign_default_qtrs",
    "fed_monetized_share_pct",
    "fed_monetized_cum_k",
    "priv_tbill_share_end_pct",
    "debt_service_to_tax_end_pct",
    "austerity_quarters",
    "effective_fisc_scale",
    # Private Debt, Banking & Bond Disintermediation
    "priv_debt_gdp_end_pct",
    "firm_loans_gdp_end_pct",
    "mortgages_gdp_end_pct",
    "corp_bonds_gdp_end_pct",
    "bond_share_of_firm_debt_end_pct",
    "corp_bond_yield_avg_pct",
    "bond_default_rate_pct",
    "corp_bonds_mod_wealth_share_avg_pct",
    "bank_failures_total",
    "real_fdic_bailout_total_k",
    "bank_car_avg_pct",
    "actual_reserve_ratio_avg_pct",
    "ior_paid_avg_k",
    "real_ior_paid_avg_k",
    "fed_discount_borrow_avg_k",
    # Real Economy, Labor & Prices
    "real_output_per_adult_avg",
    "real_output_per_adult_end",
    "real_consumption_per_adult_end",
    "mean_tfp_end",
    "med_tfp_end",
    "capital_per_adult_end",
    "avg_work_hours_frac_avg",
    "avg_work_hours_frac_end",
    "unemp_rate_avg_pct",
    "cpi_inflation_cagr_pct",
    "homeownership_end_pct",
    "cultivated_land_end",
    "hh_service_rev_avg_k",
    "real_hh_service_rev_avg_k",
    "hh_service_rev_gdp_avg_pct",
    "rd_active_firms_avg",
    "public_infra_end",
    "active_firms_end",
    # Welfare, Demographics, Inequality & Vice
    "souls_end",
    "adults_end",
    "pop_growth_pct",
    "le_median_yrs",
    "le_end_yrs",
    "famine_quarters",
    "wealth_gini_end",
    "top1_wealth_share_end_pct",
    "addicted_adults_avg_pct",
    "addicted_adults_end_pct",
    "mean_vice_habit_avg",
    "vice_serv_providers_avg",
    "vice_goods_providers_avg",
    "vice_consumers_avg",
    "crime_incidents_total",
    "vice_enforcement_incidents_total",
    "gov_police_avg",
    "gov_teachers_avg",
    "med_coverage_avg_pct",
    # Integrity
    "total_tx",
    "max_sfc_drift_cents",
    "nan_inf_count",
    "zombie_bank_qtrs",
    "ghost_zombie_qtrs",
]

STAT_METRICS: List[str] = [
    "tax_rev_gdp_avg_pct",
    "real_tax_rev_per_adult_avg",
    "real_tax_rev_per_adult_end",
    "non_int_gov_ex_ubi_gdp_avg_pct",
    "ubi_per_adult_avg_usd",
    "ubi_per_adult_end_usd",
    "real_ubi_per_adult_avg_usd",
    "real_ubi_per_adult_end_usd",
    "pub_debt_gdp_end_pct",
    "tbill_yield_avg_pct",
    "sovereign_defaults_cum_k",
    "real_sovereign_defaults_cum_k",
    "fed_monetized_share_pct",
    "priv_debt_gdp_end_pct",
    "firm_loans_gdp_end_pct",
    "mortgages_gdp_end_pct",
    "corp_bonds_gdp_end_pct",
    "bond_share_of_firm_debt_end_pct",
    "corp_bond_yield_avg_pct",
    "corp_bonds_mod_wealth_share_avg_pct",
    "bank_failures_total",
    "real_fdic_bailout_total_k",
    "bank_car_avg_pct",
    "actual_reserve_ratio_avg_pct",
    "real_output_per_adult_avg",
    "real_output_per_adult_end",
    "mean_tfp_end",
    "med_tfp_end",
    "capital_per_adult_end",
    "avg_work_hours_frac_end",
    "unemp_rate_avg_pct",
    "cpi_inflation_cagr_pct",
    "homeownership_end_pct",
    "cultivated_land_end",
    "hh_service_rev_avg_k",
    "real_hh_service_rev_avg_k",
    "hh_service_rev_gdp_avg_pct",
    "souls_end",
    "le_median_yrs",
    "le_end_yrs",
    "famine_quarters",
    "wealth_gini_end",
    "top1_wealth_share_end_pct",
    "addicted_adults_avg_pct",
    "vice_serv_providers_avg",
    "crime_incidents_total",
]


def run_v56_world(spec: Dict[str, Any]) -> Dict[str, Any]:
    slice_name = str(spec["slice"])
    top_tax_pct = float(spec["top_tax_pct"])
    reserve_req_pct = float(spec["reserve_req_pct"])
    coupled_spending = bool(spec["coupled_spending"])
    fed_backstop = bool(spec["fed_backstop"])
    fed_rate_pct = float(spec.get("fed_rate_pct", FED_RATE_PCT))
    pay_ior = bool(spec.get("pay_ior", True))
    world_seed = int(spec["world_seed"])
    nat_seed = int(spec.get("nat_seed", 90_000 + world_seed))
    quarters = int(spec.get("quarters", HORIZON_QUARTERS))

    t0 = time.perf_counter()
    try:
        sim = InstrumentedPolicyEconomyV53(
            world_seed=world_seed,
            nat_seed=nat_seed,
            init_reserve_req_pct=reserve_req_pct,
            init_gov_spend_mult=1.0,
            market_clearing_treasury=True,
            coupled_spending=coupled_spending,
            fed_backstop=fed_backstop,
            enable_vice_markets=True,
            vice_legal=False,
            pay_ior=pay_ior,
        )
        sim.set_manual_policy(
            fed_rate_pct=fed_rate_pct,
            top_tax_pct=top_tax_pct,
            reserve_req_pct=reserve_req_pct,
            gov_spend_mult=1.0,
            market_clearing_treasury=True,
            coupled_spending=coupled_spending,
            fed_backstop=fed_backstop,
            enable_vice_markets=True,
            vice_legal=False,
            pay_ior=pay_ior,
        )

        init_alive = [c for c in sim.citizens.values() if c.alive]
        souls_start = len(init_alive) + sum(len(c.dependents_qtrs) for c in init_alive)
        cpi_start = max(1e-6, float(sim.price_index))
        tail_start_q = max(1, quarters - 15)  # Y37..Y40 (final 16 quarters)

        # Full-horizon accumulators
        tax_rev_gdp_q: List[float] = []
        real_tax_rev_pa_q: List[float] = []
        non_int_gov_ex_ubi_gdp_q: List[float] = []
        ubi_pa_q: List[float] = []
        real_ubi_pa_q: List[float] = []
        tbill_yield_q: List[float] = []
        real_sov_def_total_k = 0.0
        austerity_quarters = 0

        corp_bond_yield_q: List[float] = []
        corp_bond_stock_k_q: List[float] = []
        corp_bonds_mod_share_q: List[float] = []
        cum_corp_bond_defaults_k = 0.0
        bank_car_q: List[float] = []
        actual_rrr_q: List[float] = []
        ior_paid_k_q: List[float] = []
        real_ior_paid_k_q: List[float] = []
        fed_disc_k_q: List[float] = []
        real_fdic_bailout_total_k = 0.0

        real_out_pa_q: List[float] = []
        work_hours_q: List[float] = []
        unemp_rate_q: List[float] = []
        hh_svc_rev_k_q: List[float] = []
        real_hh_svc_rev_k_q: List[float] = []
        hh_svc_rev_gdp_q: List[float] = []
        rd_active_firms_q: List[float] = []
        gov_police_q: List[float] = []
        gov_teachers_q: List[float] = []
        med_coverage_q: List[float] = []

        annual_le_samples: List[float] = []
        famine_quarters = 0
        addicted_pct_q: List[float] = []
        mean_vice_habit_q: List[float] = []
        vice_serv_prov_q: List[float] = []
        vice_goods_prov_q: List[float] = []
        vice_consumers_q: List[float] = []
        crime_incidents_total = 0
        vice_enforcement_incidents_total = 0

        # Final 4-year (Y37..Y40) smoothing accumulators
        tail_real_tax_rev_pa: List[float] = []
        tail_ubi_pa: List[float] = []
        tail_real_ubi_pa: List[float] = []
        tail_pub_debt_gdp: List[float] = []
        tail_priv_debt_gdp: List[float] = []
        tail_firm_loans_gdp: List[float] = []
        tail_mortgages_gdp: List[float] = []
        tail_corp_bonds_gdp: List[float] = []
        tail_bond_share_firm_debt: List[float] = []
        tail_tbill_yield: List[float] = []
        tail_priv_tbill_share: List[float] = []
        tail_tbill_int_k: List[float] = []
        tail_tax_rev_k: List[float] = []
        tail_real_out_pa: List[float] = []
        tail_real_cons_pa: List[float] = []
        tail_capital_pa: List[float] = []
        tail_work_hours: List[float] = []
        tail_homeownership_pct: List[float] = []
        tail_addicted_pct: List[float] = []

        max_sfc_drift_cents = 0
        nan_inf_count = 0
        zombie_bank_qtrs = 0
        ghost_zombie_qtrs = 0
        last_state: Dict[str, Any] = {}
        last_diag: Dict[str, Any] = {}

        for q in range(1, quarters + 1):
            state, diag = sim.step_town()
            last_state, last_diag = state, diag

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
            cpi_now = max(1e-6, float(sim.price_index))
            cpi_fac = cpi_now / 100.0

            # Fiscal, Laffer & UBI
            va_gdp_q_k = max(0.001, float(diag["va_gdp_ann_k"]) / 4.0)
            tax_gdp_now = float(diag["tax_rev_gdp_pct"])
            tax_rev_gdp_q.append(tax_gdp_now)

            q_tax_usd = sim._q_tax_total_cents / 100.0
            real_tax_pa = (q_tax_usd / cpi_fac) / n_adults
            real_tax_rev_pa_q.append(real_tax_pa)

            gov_out_k = float(diag["gov_outlays_k"])
            tb_int_k = float(diag["tbill_interest_k"])
            ubi_k = float(diag.get("ubi_k", 0.0))
            ni_g_ex_ubi_k = max(0.0, gov_out_k - tb_int_k - ubi_k)
            non_int_gov_ex_ubi_gdp_q.append(100.0 * ni_g_ex_ubi_k / va_gdp_q_k)

            ubi_pa_now = float(diag.get("ubi_per_adult_usd", 0.0))
            ubi_pa_q.append(ubi_pa_now)
            real_ubi_pa_q.append(ubi_pa_now / cpi_fac)

            tby_now = float(diag["tbill_yield_pct"])
            tbill_yield_q.append(tby_now)
            real_sov_def_total_k += float(diag.get("sovereign_defaults_k", 0.0)) / cpi_fac
            if float(diag.get("treasury_austerity_mult", 1.0)) < 0.99:
                austerity_quarters += 1

            # Private Debt, Banking & Bonds
            cb_k_now = float(diag["corp_bonds_k"])
            corp_bond_stock_k_q.append(cb_k_now)
            corp_bond_yield_q.append(float(diag["corp_bond_yield_pct"]))
            cum_corp_bond_defaults_k += float(diag.get("corp_bond_defaults_k", 0.0))
            if cb_k_now > 0.01:
                corp_bonds_mod_share_q.append(float(diag.get("corp_bonds_mod_wealth_share_pct", 0.0)))

            bank_car_q.append(float(state["bank_car_pct"]))
            actual_rrr_q.append(float(diag["actual_reserve_ratio_pct"]))
            ior_k_now = float(diag.get("ior_paid_k", 0.0))
            ior_paid_k_q.append(ior_k_now)
            real_ior_paid_k_q.append(ior_k_now / cpi_fac)
            fed_disc_k_q.append(float(diag.get("fed_discount_borrow_k", sim.ledger.get("Fed", "discount_loans") / 100_000.0)))
            real_fdic_bailout_total_k += float(diag.get("fdic_bailout_k", 0.0)) / cpi_fac

            # Real Economy, Labor & Prices
            q_real_out_usd = sim._q_real_out_base_cents / 100.0
            real_out_pa = q_real_out_usd / n_adults
            real_out_pa_q.append(real_out_pa)

            wh_frac = float(diag["avg_work_hours_pct"]) / 100.0
            work_hours_q.append(wh_frac)

            labor_force = sum(
                1
                for c in alive_c
                if (not c.retired)
                and c.apprentice_in is None
                and (c.employed_at is not None or c.health >= 0.45)
            )
            unemp_rate_q.append(100.0 * int(state["unemployed"]) / max(1, labor_force))

            hh_svc_k = float(diag.get("hh_service_rev_k", 0.0))
            hh_svc_rev_k_q.append(hh_svc_k)
            real_hh_svc_rev_k_q.append(hh_svc_k / cpi_fac)
            hh_svc_rev_gdp_q.append(100.0 * hh_svc_k / va_gdp_q_k)

            rd_active_firms_q.append(float(diag.get("rd_active_firms", 0)))
            gov_police_q.append(float(diag.get("gov_police", 0)))
            gov_teachers_q.append(float(diag.get("gov_teachers", 0)))
            med_coverage_q.append(float(diag.get("med_coverage_pct", 100.0)))

            # Welfare, Demographics & Vice
            mean_nutr = sum(c.nutrition for c in alive_c) / n_adults
            if mean_nutr < 0.85:
                famine_quarters += 1

            add_pct = float(diag.get("addicted_adults_pct", 0.0))
            addicted_pct_q.append(add_pct)
            mean_vice_habit_q.append(float(diag.get("mean_vice_habit", 0.0)))
            vice_serv_prov_q.append(float(diag.get("vice_serv_providers", 0)))
            vice_goods_prov_q.append(float(diag.get("vice_goods_providers", 0)))
            vice_consumers_q.append(float(diag.get("vice_consumers_cnt", 0)))
            crime_incidents_total += int(diag.get("crime_incidents", 0))
            vice_enforcement_incidents_total += int(diag.get("vice_enforcement_incidents", 0))

            if q % 4 == 0:
                le_yr = compute_period_life_expectancy_yrs(
                    alive_c,
                    med_frontier_tfp=float(state["med_frontier_tfp"]),
                    med_coverage=float(getattr(sim, "last_med_coverage", 1.0)),
                )
                annual_le_samples.append(le_yr)

            # Terminal 4-year smoothing window (Y37..Y40)
            if q >= tail_start_q:
                firms_list = list(sim.firms.values())
                firm_bk_loans_c = sum(-sim.ledger.get(f.fid, "loan_liab") for f in firms_list)
                firm_cb_c = sum(-sim.ledger.get(f.fid, "corp_bond_liab") for f in firms_list)
                tot_firm_debt_c = firm_bk_loans_c + firm_cb_c
                bsh_now = (100.0 * firm_cb_c / tot_firm_debt_c) if tot_firm_debt_c > 0 else 0.0

                tail_real_tax_rev_pa.append(real_tax_pa)
                tail_ubi_pa.append(ubi_pa_now)
                tail_real_ubi_pa.append(ubi_pa_now / cpi_fac)
                tail_pub_debt_gdp.append(float(diag["pub_debt_gdp_pct"]))
                tail_priv_debt_gdp.append(float(diag["priv_debt_gdp_pct"]))
                tail_firm_loans_gdp.append(float(diag["firm_bank_loans_gdp_pct"]))
                tail_mortgages_gdp.append(float(diag["mortgages_gdp_pct"]))
                tail_corp_bonds_gdp.append(float(diag["corp_bonds_gdp_pct"]))
                tail_bond_share_firm_debt.append(bsh_now)
                tail_tbill_yield.append(tby_now)
                tail_priv_tbill_share.append(float(diag["priv_tbill_share_pct"]))
                tail_tbill_int_k.append(tb_int_k)
                tail_tax_rev_k.append(float(diag["tax_rev_k"]))
                tail_real_out_pa.append(real_out_pa)
                tail_real_cons_pa.append((sim._q_hh_cons_real_base_cents / 100.0) / n_adults)
                tot_k_phys = sum(f.machinery + f.structures for f in firms_list)
                tail_capital_pa.append(tot_k_phys / n_adults)
                tail_work_hours.append(wh_frac)
                tail_homeownership_pct.append(float(diag["homeownership_pct"]))
                tail_addicted_pct.append(add_pct)

        # Terminal Q160 snapshot
        alive_end = [c for c in sim.citizens.values() if c.alive]
        adults_end = len(alive_end)
        souls_end = adults_end + sum(len(c.dependents_qtrs) for c in alive_end)
        pop_growth_pct = 100.0 * (souls_end - souls_start) / max(1, souls_start)

        cpi_end = max(1e-6, float(sim.price_index))
        cpi_inflation_cagr_pct = 100.0 * ((cpi_end / cpi_start) ** (1.0 / (quarters / 4.0)) - 1.0)

        sum_cb_stock_k = sum(corp_bond_stock_k_q)
        bond_default_rate_pct = (
            100.0 * 4.0 * cum_corp_bond_defaults_k / sum_cb_stock_k
            if sum_cb_stock_k > 1e-6
            else 0.0
        )

        tot_fin_cum = int(sim.cum_fed_monetized_cents) + int(sim.cum_tbill_issued_priv_cents)
        fed_monetized_share_pct = (
            100.0 * float(sim.cum_fed_monetized_cents) / float(tot_fin_cum)
            if tot_fin_cum > 0
            else 0.0
        )
        debt_service_to_tax_end_pct = 100.0 * sum(tail_tbill_int_k) / max(0.01, sum(tail_tax_rev_k))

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
            for c in alive_end
        )
        pos_nw = [max(0.0, w) for w in net_worths_usd]
        tot_pos_nw = sum(pos_nw)
        n_top1pct = max(1, int(math.ceil(0.01 * len(pos_nw)))) if pos_nw else 1
        top1_wealth_share_end_pct = (100.0 * sum(pos_nw[-n_top1pct:]) / max(1.0, tot_pos_nw)) if pos_nw else 0.0
        wealth_gini_end = compute_gini(net_worths_usd)

        metrics: Dict[str, Any] = {
            # Identifiers
            "slice": slice_name,
            "top_tax_pct": top_tax_pct,
            "reserve_req_pct": reserve_req_pct,
            "coupled_spending": coupled_spending,
            "fed_backstop": fed_backstop,
            "pay_ior": pay_ior,
            "fed_rate_pct": fed_rate_pct,
            "world_seed": world_seed,
            "nat_seed": nat_seed,
            "quarters": quarters,
            "runtime_sec": round(time.perf_counter() - t0, 3),
            # Fiscal, Laffer & UBI
            "tax_rev_gdp_avg_pct": round(statistics.mean(tax_rev_gdp_q), 2),
            "real_tax_rev_per_adult_avg": round(statistics.mean(real_tax_rev_pa_q), 2),
            "real_tax_rev_per_adult_end": round(statistics.mean(tail_real_tax_rev_pa), 2),
            "non_int_gov_ex_ubi_gdp_avg_pct": round(statistics.mean(non_int_gov_ex_ubi_gdp_q), 2),
            "ubi_per_adult_avg_usd": round(statistics.mean(ubi_pa_q), 2),
            "ubi_per_adult_end_usd": round(statistics.mean(tail_ubi_pa), 2),
            "real_ubi_per_adult_avg_usd": round(statistics.mean(real_ubi_pa_q), 2),
            "real_ubi_per_adult_end_usd": round(statistics.mean(tail_real_ubi_pa), 2),
            "pub_debt_gdp_end_pct": round(statistics.mean(tail_pub_debt_gdp), 2),
            "tbill_yield_avg_pct": round(statistics.mean(tbill_yield_q), 2),
            "tbill_yield_end_pct": round(statistics.mean(tail_tbill_yield), 2),
            "sovereign_defaults_cum_k": round(float(last_diag.get("sovereign_defaults_cum_k", 0.0)), 2),
            "real_sovereign_defaults_cum_k": round(real_sov_def_total_k, 2),
            "sovereign_default_qtrs": int(sim.cum_sovereign_default_qtrs),
            "fed_monetized_share_pct": round(fed_monetized_share_pct, 2),
            "fed_monetized_cum_k": round(sim.cum_fed_monetized_cents / 100_000.0, 2),
            "priv_tbill_share_end_pct": round(statistics.mean(tail_priv_tbill_share), 2),
            "debt_service_to_tax_end_pct": round(debt_service_to_tax_end_pct, 2),
            "austerity_quarters": int(austerity_quarters),
            "effective_fisc_scale": round(float(last_diag.get("effective_fisc_scale", 1.0)), 3),
            # Private Debt, Banking & Bond Disintermediation
            "priv_debt_gdp_end_pct": round(statistics.mean(tail_priv_debt_gdp), 2),
            "firm_loans_gdp_end_pct": round(statistics.mean(tail_firm_loans_gdp), 2),
            "mortgages_gdp_end_pct": round(statistics.mean(tail_mortgages_gdp), 2),
            "corp_bonds_gdp_end_pct": round(statistics.mean(tail_corp_bonds_gdp), 2),
            "bond_share_of_firm_debt_end_pct": round(statistics.mean(tail_bond_share_firm_debt), 2),
            "corp_bond_yield_avg_pct": round(statistics.mean(corp_bond_yield_q), 2),
            "bond_default_rate_pct": round(bond_default_rate_pct, 2),
            "corp_bonds_mod_wealth_share_avg_pct": (
                round(statistics.mean(corp_bonds_mod_share_q), 2) if corp_bonds_mod_share_q else 0.0
            ),
            "bank_failures_total": int(last_diag["bank_failures_cum"]),
            "real_fdic_bailout_total_k": round(real_fdic_bailout_total_k, 2),
            "bank_car_avg_pct": round(statistics.mean(bank_car_q), 2),
            "actual_reserve_ratio_avg_pct": round(statistics.mean(actual_rrr_q), 2),
            "ior_paid_avg_k": round(statistics.mean(ior_paid_k_q), 2),
            "real_ior_paid_avg_k": round(statistics.mean(real_ior_paid_k_q), 2),
            "fed_discount_borrow_avg_k": round(statistics.mean(fed_disc_k_q), 2),
            # Real Economy, Labor & Prices
            "real_output_per_adult_avg": round(statistics.mean(real_out_pa_q), 2),
            "real_output_per_adult_end": round(statistics.mean(tail_real_out_pa), 2),
            "real_consumption_per_adult_end": round(statistics.mean(tail_real_cons_pa), 2),
            "mean_tfp_end": round(float(last_state["economy_mean_tfp"]), 4),
            "med_tfp_end": round(float(last_state["med_frontier_tfp"]), 4),
            "capital_per_adult_end": round(statistics.mean(tail_capital_pa), 3),
            "avg_work_hours_frac_avg": round(statistics.mean(work_hours_q), 4),
            "avg_work_hours_frac_end": round(statistics.mean(tail_work_hours), 4),
            "unemp_rate_avg_pct": round(statistics.mean(unemp_rate_q), 2),
            "cpi_inflation_cagr_pct": round(cpi_inflation_cagr_pct, 3),
            "homeownership_end_pct": round(statistics.mean(tail_homeownership_pct), 2),
            "cultivated_land_end": round(float(sim.cultivated_land), 2),
            "hh_service_rev_avg_k": round(statistics.mean(hh_svc_rev_k_q), 2),
            "real_hh_service_rev_avg_k": round(statistics.mean(real_hh_svc_rev_k_q), 2),
            "hh_service_rev_gdp_avg_pct": round(statistics.mean(hh_svc_rev_gdp_q), 2),
            "rd_active_firms_avg": round(statistics.mean(rd_active_firms_q), 2),
            "public_infra_end": round(float(sim.public_infra), 2),
            "active_firms_end": len(sim.firms),
            # Welfare, Demographics, Inequality & Vice
            "souls_end": int(souls_end),
            "adults_end": int(adults_end),
            "pop_growth_pct": round(pop_growth_pct, 2),
            "le_median_yrs": round(statistics.median(annual_le_samples), 2) if annual_le_samples else 0.0,
            "le_end_yrs": round(statistics.mean(annual_le_samples[-4:]), 2) if annual_le_samples else 0.0,
            "famine_quarters": int(famine_quarters),
            "wealth_gini_end": round(wealth_gini_end, 4),
            "top1_wealth_share_end_pct": round(top1_wealth_share_end_pct, 2),
            "addicted_adults_avg_pct": round(statistics.mean(addicted_pct_q), 2),
            "addicted_adults_end_pct": round(statistics.mean(tail_addicted_pct), 2),
            "mean_vice_habit_avg": round(statistics.mean(mean_vice_habit_q), 4),
            "vice_serv_providers_avg": round(statistics.mean(vice_serv_prov_q), 2),
            "vice_goods_providers_avg": round(statistics.mean(vice_goods_prov_q), 2),
            "vice_consumers_avg": round(statistics.mean(vice_consumers_q), 2),
            "crime_incidents_total": int(crime_incidents_total),
            "vice_enforcement_incidents_total": int(vice_enforcement_incidents_total),
            "gov_police_avg": round(statistics.mean(gov_police_q), 2),
            "gov_teachers_avg": round(statistics.mean(gov_teachers_q), 2),
            "med_coverage_avg_pct": round(statistics.mean(med_coverage_q), 2),
            # Integrity
            "total_tx": int(sim.ledger.tx_seq),
            "max_sfc_drift_cents": int(max_sfc_drift_cents),
            "nan_inf_count": int(nan_inf_count),
            "zombie_bank_qtrs": int(zombie_bank_qtrs),
            "ghost_zombie_qtrs": int(ghost_zombie_qtrs),
            "crashed": False,
            "error": None,
        }
        for k, v in metrics.items():
            if _is_bad_float(v):
                metrics["nan_inf_count"] += 1
        return metrics

    except Exception as exc:
        return {
            "slice": slice_name,
            "top_tax_pct": top_tax_pct,
            "reserve_req_pct": reserve_req_pct,
            "coupled_spending": coupled_spending,
            "fed_backstop": fed_backstop,
            "pay_ior": pay_ior,
            "fed_rate_pct": fed_rate_pct,
            "world_seed": world_seed,
            "nat_seed": nat_seed,
            "quarters": quarters,
            "runtime_sec": round(time.perf_counter() - t0, 3),
            "total_tx": 0,
            "max_sfc_drift_cents": -1,
            "nan_inf_count": 0,
            "zombie_bank_qtrs": 0,
            "ghost_zombie_qtrs": 0,
            "crashed": True,
            "error": repr(exc),
        }


def aggregate_cell(runs: List[Dict[str, Any]]) -> Dict[str, Any]:
    ok_runs = [r for r in runs if not r.get("crashed", False)]
    ref = runs[0]
    agg: Dict[str, Any] = {
        "slice": ref["slice"],
        "top_tax_pct": float(ref["top_tax_pct"]),
        "reserve_req_pct": float(ref["reserve_req_pct"]),
        "coupled_spending": bool(ref["coupled_spending"]),
        "fed_backstop": bool(ref["fed_backstop"]),
        "pay_ior": bool(ref["pay_ior"]),
        "n_runs": len(runs),
        "n_ok": len(ok_runs),
        "n_crashed": len(runs) - len(ok_runs),
        "mean": {},
        "median": {},
        "std": {},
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
    return agg


def compute_stats(
    primary_runs: List[Dict[str, Any]],
    fixed_runs: List[Dict[str, Any]],
    nobackstop_runs: List[Dict[str, Any]],
    seeds: List[int],
) -> Dict[str, Any]:
    p_map: Dict[Tuple[float, float, int], Dict[str, Any]] = {
        (float(r["top_tax_pct"]), float(r["reserve_req_pct"]), int(r["world_seed"])): r
        for r in primary_runs
        if not r.get("crashed", False)
    }
    f_map: Dict[Tuple[float, int], Dict[str, Any]] = {
        (float(r["top_tax_pct"]), int(r["world_seed"])): r
        for r in fixed_runs
        if not r.get("crashed", False)
    }
    nb_map: Dict[Tuple[float, int], Dict[str, Any]] = {
        (float(r["top_tax_pct"]), int(r["world_seed"])): r
        for r in nobackstop_runs
        if not r.get("crashed", False)
    }

    tax_55_minus_15_pooled: Dict[str, Any] = {}
    tax_35_minus_15_pooled: Dict[str, Any] = {}
    tax_55_minus_35_pooled: Dict[str, Any] = {}
    rrr_80_minus_0_pooled: Dict[str, Any] = {}
    rrr_50_minus_0_pooled: Dict[str, Any] = {}
    did_corners_55_15_x_80_0: Dict[str, Any] = {}
    did_corners_55_15_x_50_0: Dict[str, Any] = {}
    coupled_minus_fixed_pooled: Dict[str, Any] = {}
    optc_minus_nobackstop_pooled: Dict[str, Any] = {}
    fixed_tax_55_minus_15: Dict[str, Any] = {}
    nobackstop_tax_55_minus_15: Dict[str, Any] = {}

    for m in STAT_METRICS:
        # Tax 55 - 15 (and 35 - 15, 55 - 35) pooled across all 5 RRR levels x seeds (N=15)
        d_55_15, d_35_15, d_55_35 = [], [], []
        for rrr in RRR_LEVELS:
            for s in seeds:
                r15 = p_map.get((15.0, rrr, s))
                r35 = p_map.get((35.0, rrr, s))
                r55 = p_map.get((55.0, rrr, s))
                if r55 and r15:
                    d_55_15.append(float(r55[m]) - float(r15[m]))
                if r35 and r15:
                    d_35_15.append(float(r35[m]) - float(r15[m]))
                if r55 and r35:
                    d_55_35.append(float(r55[m]) - float(r35[m]))
        tax_55_minus_15_pooled[m] = paired_ttest(d_55_15)
        tax_35_minus_15_pooled[m] = paired_ttest(d_35_15)
        tax_55_minus_35_pooled[m] = paired_ttest(d_55_35)

        # RRR 80 - 0 (and 50 - 0) pooled across all 5 Tax levels x seeds (N=15)
        d_80_0, d_50_0 = [], []
        for tax in TAX_LEVELS:
            for s in seeds:
                r0 = p_map.get((tax, 0.0, s))
                r50 = p_map.get((tax, 50.0, s))
                r80 = p_map.get((tax, 80.0, s))
                if r80 and r0:
                    d_80_0.append(float(r80[m]) - float(r0[m]))
                if r50 and r0:
                    d_50_0.append(float(r50[m]) - float(r0[m]))
        rrr_80_minus_0_pooled[m] = paired_ttest(d_80_0)
        rrr_50_minus_0_pooled[m] = paired_ttest(d_50_0)

        # Difference-in-Differences corners: [(55, 80) - (55, 0)] - [(15, 80) - (15, 0)]
        did_80, did_50 = [], []
        for s in seeds:
            c55_80 = p_map.get((55.0, 80.0, s))
            c55_50 = p_map.get((55.0, 50.0, s))
            c55_0 = p_map.get((55.0, 0.0, s))
            c15_80 = p_map.get((15.0, 80.0, s))
            c15_50 = p_map.get((15.0, 50.0, s))
            c15_0 = p_map.get((15.0, 0.0, s))
            if c55_80 and c55_0 and c15_80 and c15_0:
                did_80.append((float(c55_80[m]) - float(c55_0[m])) - (float(c15_80[m]) - float(c15_0[m])))
            if c55_50 and c55_0 and c15_50 and c15_0:
                did_50.append((float(c55_50[m]) - float(c55_0[m])) - (float(c15_50[m]) - float(c15_0[m])))
        did_corners_55_15_x_80_0[m] = paired_ttest(did_80)
        did_corners_55_15_x_50_0[m] = paired_ttest(did_50)

        # Coupled vs Fixed Real Spending at RRR=10% (pooled N=15) & Option C vs No-Backstop at RRR=10% (pooled N=15)
        d_cf, d_onb = [], []
        for tax in TAX_LEVELS:
            for s in seeds:
                rp = p_map.get((tax, 10.0, s))
                rf = f_map.get((tax, s))
                rnb = nb_map.get((tax, s))
                if rp and rf:
                    d_cf.append(float(rp[m]) - float(rf[m]))
                if rp and rnb:
                    d_onb.append(float(rp[m]) - float(rnb[m]))
        coupled_minus_fixed_pooled[m] = paired_ttest(d_cf)
        optc_minus_nobackstop_pooled[m] = paired_ttest(d_onb)

        # Tax 55 - 15 within Fixed Spending slice and No-Backstop slice (N=3)
        df_55_15, dnb_55_15 = [], []
        for s in seeds:
            rf55, rf15 = f_map.get((55.0, s)), f_map.get((15.0, s))
            rnb55, rnb15 = nb_map.get((55.0, s)), nb_map.get((15.0, s))
            if rf55 and rf15:
                df_55_15.append(float(rf55[m]) - float(rf15[m]))
            if rnb55 and rnb15:
                dnb_55_15.append(float(rnb55[m]) - float(rnb15[m]))
        fixed_tax_55_minus_15[m] = paired_ttest(df_55_15)
        nobackstop_tax_55_minus_15[m] = paired_ttest(dnb_55_15)

    # Stratified slices (by RRR / by Tax)
    tax_55_minus_15_by_rrr: Dict[str, Dict[str, Any]] = {}
    for rrr in RRR_LEVELS:
        rk = f"rrr_{int(rrr)}"
        tax_55_minus_15_by_rrr[rk] = {}
        for m in STAT_METRICS:
            diffs = [
                float(p_map[(55.0, rrr, s)][m]) - float(p_map[(15.0, rrr, s)][m])
                for s in seeds
                if (55.0, rrr, s) in p_map and (15.0, rrr, s) in p_map
            ]
            tax_55_minus_15_by_rrr[rk][m] = paired_ttest(diffs)

    rrr_80_minus_0_by_tax: Dict[str, Dict[str, Any]] = {}
    for tax in TAX_LEVELS:
        tk = f"tax_{int(tax)}"
        rrr_80_minus_0_by_tax[tk] = {}
        for m in STAT_METRICS:
            diffs = [
                float(p_map[(tax, 80.0, s)][m]) - float(p_map[(tax, 0.0, s)][m])
                for s in seeds
                if (tax, 80.0, s) in p_map and (tax, 0.0, s) in p_map
            ]
            rrr_80_minus_0_by_tax[tk][m] = paired_ttest(diffs)

    coupled_minus_fixed_by_tax: Dict[str, Dict[str, Any]] = {}
    optc_minus_nobackstop_by_tax: Dict[str, Dict[str, Any]] = {}
    for tax in TAX_LEVELS:
        tk = f"tax_{int(tax)}"
        coupled_minus_fixed_by_tax[tk] = {}
        optc_minus_nobackstop_by_tax[tk] = {}
        for m in STAT_METRICS:
            dcf = [
                float(p_map[(tax, 10.0, s)][m]) - float(f_map[(tax, s)][m])
                for s in seeds
                if (tax, 10.0, s) in p_map and (tax, s) in f_map
            ]
            donb = [
                float(p_map[(tax, 10.0, s)][m]) - float(nb_map[(tax, s)][m])
                for s in seeds
                if (tax, 10.0, s) in p_map and (tax, s) in nb_map
            ]
            coupled_minus_fixed_by_tax[tk][m] = paired_ttest(dcf)
            optc_minus_nobackstop_by_tax[tk][m] = paired_ttest(donb)

    return {
        "tax_55_minus_15_pooled": tax_55_minus_15_pooled,
        "tax_35_minus_15_pooled": tax_35_minus_15_pooled,
        "tax_55_minus_35_pooled": tax_55_minus_35_pooled,
        "tax_55_minus_15_by_rrr": tax_55_minus_15_by_rrr,
        "rrr_80_minus_0_pooled": rrr_80_minus_0_pooled,
        "rrr_50_minus_0_pooled": rrr_50_minus_0_pooled,
        "rrr_80_minus_0_by_tax": rrr_80_minus_0_by_tax,
        "did_corners_tax55_15_x_rrr80_0": did_corners_55_15_x_80_0,
        "did_corners_tax55_15_x_rrr50_0": did_corners_55_15_x_50_0,
        "coupled_minus_fixed_at_rrr10_pooled": coupled_minus_fixed_pooled,
        "coupled_minus_fixed_at_rrr10_by_tax": coupled_minus_fixed_by_tax,
        "fixed_spend_tax_55_minus_15": fixed_tax_55_minus_15,
        "optc_minus_nobackstop_at_rrr10_pooled": optc_minus_nobackstop_pooled,
        "optc_minus_nobackstop_at_rrr10_by_tax": optc_minus_nobackstop_by_tax,
        "nobackstop_tax_55_minus_15": nobackstop_tax_55_minus_15,
    }


def print_matrix(title: str, cells: List[Dict[str, Any]], key: str, fmt: str = "{:>7.2f}") -> None:
    by_tr = {(c["top_tax_pct"], c["reserve_req_pct"]): c["mean"].get(key, 0.0) for c in cells}
    print(f"\n--- {title} ({key}) ---")
    hdr = f"{'Tax \\ RRR':>10} | " + " ".join(f"{int(r):>7d}%" for r in RRR_LEVELS) + " | RowMean"
    print(hdr)
    print("-" * len(hdr))
    col_vals: Dict[float, List[float]] = {r: [] for r in RRR_LEVELS}
    for t in TAX_LEVELS:
        vals = [by_tr[(t, r)] for r in RRR_LEVELS if (t, r) in by_tr]
        for r in RRR_LEVELS:
            if (t, r) in by_tr:
                col_vals[r].append(by_tr[(t, r)])
        row_str = " ".join(fmt.format(by_tr[(t, r)]) if (t, r) in by_tr else f"{'---':>8}" for r in RRR_LEVELS)
        rm = statistics.mean(vals) if vals else 0.0
        print(f"{t:>9.0f}% | {row_str} | {fmt.format(rm)}")
    col_str = " ".join(fmt.format(statistics.mean(col_vals[r])) if col_vals[r] else f"{'---':>8}" for r in RRR_LEVELS)
    print("-" * len(hdr))
    print(f"{'ColMean':>10} | {col_str} |")


def build_specs(quarters: int, smoke: bool = False) -> List[Dict[str, Any]]:
    specs: List[Dict[str, Any]] = []
    if smoke:
        # Quick 6-world sanity check across all 3 slices
        smoke_cases = [
            ("primary_coupled_optc", 15.0, 0.0, True, True),
            ("primary_coupled_optc", 15.0, 80.0, True, True),
            ("primary_coupled_optc", 55.0, 0.0, True, True),
            ("primary_coupled_optc", 55.0, 80.0, True, True),
            ("fixed_spend_optc", 15.0, 10.0, False, True),
            ("no_backstop_coupled", 15.0, 10.0, True, False),
        ]
        for sl, tax, rrr, cpl, fb in smoke_cases:
            specs.append({
                "slice": sl,
                "top_tax_pct": tax,
                "reserve_req_pct": rrr,
                "coupled_spending": cpl,
                "fed_backstop": fb,
                "pay_ior": True,
                "fed_rate_pct": FED_RATE_PCT,
                "world_seed": 42,
                "nat_seed": 90_042,
                "quarters": quarters,
            })
        return specs

    # 1. Primary 5 x 5 Factorial Grid (75 worlds)
    for tax in TAX_LEVELS:
        for rrr in RRR_LEVELS:
            for seed in MATCHED_SEEDS:
                specs.append({
                    "slice": "primary_coupled_optc",
                    "top_tax_pct": tax,
                    "reserve_req_pct": rrr,
                    "coupled_spending": True,
                    "fed_backstop": True,
                    "pay_ior": True,
                    "fed_rate_pct": FED_RATE_PCT,
                    "world_seed": seed,
                    "nat_seed": 90_000 + seed,
                    "quarters": quarters,
                })

    # 2. Fixed Real Spending Slice at RRR=10% (15 worlds)
    for tax in TAX_LEVELS:
        for seed in MATCHED_SEEDS:
            specs.append({
                "slice": "fixed_spend_optc",
                "top_tax_pct": tax,
                "reserve_req_pct": 10.0,
                "coupled_spending": False,
                "fed_backstop": True,
                "pay_ior": True,
                "fed_rate_pct": FED_RATE_PCT,
                "world_seed": seed,
                "nat_seed": 90_000 + seed,
                "quarters": quarters,
            })

    # 3. No-Backstop Sovereign Default Slice at RRR=10% (15 worlds)
    for tax in TAX_LEVELS:
        for seed in MATCHED_SEEDS:
            specs.append({
                "slice": "no_backstop_coupled",
                "top_tax_pct": tax,
                "reserve_req_pct": 10.0,
                "coupled_spending": True,
                "fed_backstop": False,
                "pay_ior": True,
                "fed_rate_pct": FED_RATE_PCT,
                "world_seed": seed,
                "nat_seed": 90_000 + seed,
                "quarters": quarters,
            })

    return specs


def main() -> None:
    parser = argparse.ArgumentParser(description="Experiment 2: v5.6 5x5 Tax x RRR Grid + Decomposition Slices")
    parser.add_argument("--workers", type=int, default=10, help="Max worker processes (default: 10)")
    parser.add_argument("--years", type=int, default=HORIZON_YEARS, help="Horizon in years (default: 40)")
    parser.add_argument("--out-json", type=str, default="results/exp2_v56_tax_rrr_grid.json")
    parser.add_argument("--smoke", action="store_true", help="Run quick 6-world smoke check")
    args = parser.parse_args()

    quarters = (16 if args.smoke and args.years == HORIZON_YEARS else args.years * 4)
    max_workers = max(1, min(args.workers, os.cpu_count() or 10))
    specs = build_specs(quarters=quarters, smoke=args.smoke)

    print(
        f"Starting Experiment 2 (v5.6 Tax x RRR Grid + Slices): {len(specs)} worlds x {quarters}q "
        f"({len(specs) * quarters:,} total quarters) | Fed={FED_RATE_PCT}% IOR=True Vice=Illegal | workers={max_workers}",
        flush=True,
    )
    t0 = time.perf_counter()
    worlds: List[Dict[str, Any]] = []

    with ProcessPoolExecutor(max_workers=max_workers) as pool:
        for idx, m in enumerate(pool.map(run_v56_world, specs, chunksize=1), start=1):
            worlds.append(m)
            status = "CRASH" if m["crashed"] else "OK"
            tag = (
                "PRIM"
                if m["slice"] == "primary_coupled_optc"
                else ("FIXD" if m["slice"] == "fixed_spend_optc" else "NOBS")
            )
            if m["crashed"]:
                info = f"err={m['error']}"
            else:
                info = (
                    f"tx={m['total_tx']:,} drift={m['max_sfc_drift_cents']}c | "
                    f"Tx/Y={m['tax_rev_gdp_avg_pct']:>4.1f}% LaffEnd=${m['real_tax_rev_per_adult_end']:>5.1f} "
                    f"UBI=${m['ubi_per_adult_avg_usd']:>4.1f} PubD={m['pub_debt_gdp_end_pct']:>6.1f}% "
                    f"PrivD={m['priv_debt_gdp_end_pct']:>5.1f}% BSh={m['bond_share_of_firm_debt_end_pct']:>4.1f}% "
                    f"Fail={m['bank_failures_total']:>2d} | Y/Ad={m['real_output_per_adult_avg']:>5.1f} "
                    f"TFP={m['mean_tfp_end']:>5.3f} CPI={m['cpi_inflation_cagr_pct']:>4.2f}% "
                    f"Gini={m['wealth_gini_end']:>5.3f}"
                )
            print(
                f"[{idx:>3}/{len(specs)}] {status} {tag} Tax={m['top_tax_pct']:>2.0f}% RRR={m['reserve_req_pct']:>2.0f}% "
                f"seed={m['world_seed']:<3} ({m['runtime_sec']:>4.1f}s) | {info}",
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
            f"NaN/Inf={total_nan_inf} | MaxDrift=${max_drift / 100.0:.2f} | TotalTx={total_tx:,}",
            flush=True,
        )
        if total_crashes > 0 or total_nan_inf > 0 or max_drift != 0:
            raise SystemExit(1)
        return

    primary_runs = [r for r in worlds if r["slice"] == "primary_coupled_optc"]
    fixed_runs = [r for r in worlds if r["slice"] == "fixed_spend_optc"]
    nobackstop_runs = [r for r in worlds if r["slice"] == "no_backstop_coupled"]

    primary_cells = [
        aggregate_cell([r for r in primary_runs if float(r["top_tax_pct"]) == tax and float(r["reserve_req_pct"]) == rrr])
        for tax in TAX_LEVELS
        for rrr in RRR_LEVELS
    ]
    fixed_spend_cells = [
        aggregate_cell([r for r in fixed_runs if float(r["top_tax_pct"]) == tax])
        for tax in TAX_LEVELS
    ]
    no_backstop_cells = [
        aggregate_cell([r for r in nobackstop_runs if float(r["top_tax_pct"]) == tax])
        for tax in TAX_LEVELS
    ]

    stats = compute_stats(primary_runs, fixed_runs, nobackstop_runs, MATCHED_SEEDS)

    # Print console matrices
    print_matrix("Real Output / Adult (Avg)", primary_cells, "real_output_per_adult_avg", "{:>7.1f}")
    print_matrix("Terminal Real Tax Rev / Adult (Y37-40 Laffer)", primary_cells, "real_tax_rev_per_adult_end", "{:>7.2f}")
    print_matrix("Tax Revenue / GDP Avg (%)", primary_cells, "tax_rev_gdp_avg_pct", "{:>7.2f}")
    print_matrix("UBI / Adult Avg ($/qtr)", primary_cells, "ubi_per_adult_avg_usd", "{:>7.2f}")
    print_matrix("Public Debt / GDP End (%)", primary_cells, "pub_debt_gdp_end_pct", "{:>7.1f}")
    print_matrix("Private Debt / GDP End (%)", primary_cells, "priv_debt_gdp_end_pct", "{:>7.1f}")
    print_matrix("Bond Share of Firm Debt End (%)", primary_cells, "bond_share_of_firm_debt_end_pct", "{:>7.1f}")
    print_matrix("Bank Failures Total", primary_cells, "bank_failures_total", "{:>7.2f}")
    print_matrix("Mean TFP End", primary_cells, "mean_tfp_end", "{:>7.3f}")
    print_matrix("CPI Inflation CAGR (%)", primary_cells, "cpi_inflation_cagr_pct", "{:>7.2f}")
    print_matrix("Work Hours Frac End", primary_cells, "avg_work_hours_frac_end", "{:>7.3f}")
    print_matrix("Life Expectancy Median (yrs)", primary_cells, "le_median_yrs", "{:>7.2f}")
    print_matrix("Wealth Gini End", primary_cells, "wealth_gini_end", "{:>7.4f}")
    print_matrix("Addicted Adults Avg (%)", primary_cells, "addicted_adults_avg_pct", "{:>7.2f}")
    print_matrix("Vice Service Providers Avg", primary_cells, "vice_serv_providers_avg", "{:>7.2f}")

    payload: Dict[str, Any] = {
        "meta": {
            "experiment": "exp2_v56_tax_rrr_grid",
            "simulator": "ControllableMacroEconomyV53",
            "engine_version": "v5.6",
            "horizon_years": args.years,
            "horizon_quarters": quarters,
            "fed_rate_pct": FED_RATE_PCT,
            "gov_spend_mult": 1.0,
            "market_clearing_treasury": True,
            "pay_ior": True,
            "enable_vice_markets": True,
            "vice_legal": False,
            "tax_levels": TAX_LEVELS,
            "rrr_levels": RRR_LEVELS,
            "seeds": MATCHED_SEEDS,
            "total_worlds": len(worlds),
            "primary_worlds": len(primary_runs),
            "fixed_spend_worlds": len(fixed_runs),
            "no_backstop_worlds": len(nobackstop_runs),
            "total_quarters": len(worlds) * quarters,
            "total_crashes": total_crashes,
            "total_nan_inf": total_nan_inf,
            "total_zombie_bank_qtrs": total_zombies,
            "total_ghost_zombie_qtrs": total_ghost,
            "max_sfc_drift_cents": max_drift,
            "total_tx": total_tx,
            "runtime_sec": runtime_sec,
        },
        "primary_cells": primary_cells,
        "fixed_spend_cells": fixed_spend_cells,
        "no_backstop_cells": no_backstop_cells,
        "stats": stats,
        "worlds": worlds,
    }

    out_p = Path(args.out_json)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(
        f"\nCOMPLETE in {runtime_sec:.1f}s | Worlds={len(worlds)} ({len(worlds) * quarters:,}q) | "
        f"Crashes={total_crashes} | NaN/Inf={total_nan_inf} | Zombies={total_zombies} | GhostZ={total_ghost} | "
        f"MaxDrift=${max_drift / 100.0:.2f} | TotalTx={total_tx:,} -> {out_p}",
        flush=True,
    )
    if total_crashes > 0 or total_nan_inf > 0 or max_drift != 0:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
