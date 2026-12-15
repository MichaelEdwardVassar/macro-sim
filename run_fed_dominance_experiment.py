"""
run_fed_dominance_experiment.py
Experiment 3 — Systematic Paired Multi-Seed Fed Policy Rate (0.5% -> 16.0%) x Tax Regime (15%, 35%, 55%)
Experiment testing:
  1. Volcker Disinflation vs. Sargent-Wallace Fiscal Dominance ("Unpleasant Monetarist Arithmetic")
  2. Neo-Fisherian Central Bank Interest-on-Reserves (IOR) Reserve Expansion (`pay_ior=True` vs. `False`)
  3. Rate-Driven Bank MTM Failures & Sovereign Default Cliffs (`fed_backstop=True` vs. `False`)

Design (90 worlds x 40 years [160 quarters] = 14,400 quarters, 3 matched seeds [42, 101, 202]):
  1. Primary 6 x 3 Grid — Option C Backstop + IOR On (`fed_backstop=True, pay_ior=True`, 54 worlds):
       - `fed_rate_pct` in [0.5, 2.0, 4.0, 8.0, 12.0, 16.0]
       - `top_tax_pct`  in [15.0, 35.0, 55.0]
  2. IOR Isolation Slice at Balanced Tax = 35% (`fed_backstop=True, pay_ior=False`, 18 worlds):
       - Same 6 Fed rates x 3 matched seeds with `pay_ior=False` (pure Volcker tightening vs. IOR reserve printing).
  3. Sovereign Default Cliff Slice at Deficit Tax = 15% (`fed_backstop=False, pay_ior=True`, 18 worlds):
       - Same 6 Fed rates x 3 matched seeds with `fed_backstop=False` (hard sovereign budget constraint).

Controlled settings across all 90 worlds:
  `reserve_req_pct = 10.0`, `gov_spend_mult = 1.0`, `market_clearing_treasury = True`,
  `coupled_spending = True`, `enable_vice_markets = True`, `vice_legal = False`, `nat_seed = 90000 + world_seed`.

Outputs structured JSON -> results/exp3_fed_dominance.json containing:
  `meta`, `primary_cells` [18], `ior_off_tax35_cells` [6], `nobackstop_tax15_cells` [6],
  `stats` (matched-seed paired t-tests & interaction DiDs), `seed42_trajectories`, and `worlds` [90].

Usage:
  .venv/bin/python run_fed_dominance_experiment.py
  .venv/bin/python run_fed_dominance_experiment.py --workers 10 --out-json results/exp3_fed_dominance.json
  .venv/bin/python run_fed_dominance_experiment.py --smoke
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


FED_RATE_LEVELS: List[float] = [0.5, 2.0, 4.0, 8.0, 12.0, 16.0]
PRIMARY_TAX_LEVELS: List[float] = [15.0, 35.0, 55.0]
MATCHED_SEEDS: List[int] = [42, 101, 202]
RESERVE_REQ_PCT: float = 10.0
HORIZON_YEARS: int = 40
HORIZON_QUARTERS: int = HORIZON_YEARS * 4

METRIC_KEYS: List[str] = [
    # Inflation & Monetary Transmission
    "cpi_inflation_cagr_pct",
    "cpi_end",
    "tbill_yield_avg_pct",
    "tbill_yield_end_pct",
    "corp_bond_yield_avg_pct",
    "real_house_price_end",
    "real_house_price_cpi_usd_end",
    "homeownership_end_pct",
    "ior_paid_avg_k",
    "real_ior_paid_avg_k",
    "fed_monetized_share_pct",
    "fed_monetized_cum_k",
    # Fiscal Dominance & Sovereign Solvency
    "pub_debt_gdp_end_pct",
    "debt_service_to_tax_end_pct",
    "debt_service_to_tax_avg_pct",
    "sovereign_defaults_cum_k",
    "real_sovereign_defaults_cum_k",
    "sovereign_default_qtrs",
    "austerity_quarters",
    "tax_rev_gdp_avg_pct",
    "ubi_per_adult_avg_usd",
    "real_ubi_per_adult_avg",
    "priv_tbill_share_end_pct",
    "tbills_banks_end_k",
    "tbills_households_end_k",
    "tbills_fed_end_k",
    # Banking & Private Credit
    "bank_failures_total",
    "bank_failures_y1_y5",
    "bank_failures_y6_y40",
    "real_fdic_bailout_total_k",
    "bail_in_haircut_cum_k",
    "shareholder_levy_cum_k",
    "bank_car_avg_pct",
    "actual_reserve_ratio_avg_pct",
    "fed_discount_borrow_avg_k",
    "bank_reserves_end_k",
    "real_bank_reserves_end_k",
    "firm_loans_gdp_end_pct",
    "mortgages_gdp_end_pct",
    "corp_bonds_gdp_end_pct",
    "priv_debt_gdp_end_pct",
    "bond_share_of_firm_debt_end_pct",
    "bond_default_rate_pct",
    # Real Economy, Welfare & Inequality
    "real_output_per_adult_avg",
    "real_output_per_adult_end",
    "real_consumption_per_adult_end",
    "mean_tfp_end",
    "capital_per_adult_end",
    "unemp_rate_avg_pct",
    "avg_work_hours_frac_end",
    "le_median_yrs",
    "le_end_yrs",
    "souls_end",
    "pop_growth_pct",
    "famine_quarters",
    "wealth_gini_end",
    "top1_wealth_share_end_pct",
    "addicted_adults_avg_pct",
    "crime_incidents_total",
    # Integrity
    "total_tx",
    "max_sfc_drift_cents",
    "nan_inf_count",
    "zombie_bank_qtrs",
    "ghost_zombie_qtrs",
]

STAT_METRICS: List[str] = [
    # Inflation & Monetary Transmission
    "cpi_inflation_cagr_pct",
    "cpi_end",
    "tbill_yield_avg_pct",
    "tbill_yield_end_pct",
    "corp_bond_yield_avg_pct",
    "real_house_price_end",
    "real_house_price_cpi_usd_end",
    "homeownership_end_pct",
    "ior_paid_avg_k",
    "real_ior_paid_avg_k",
    "fed_monetized_share_pct",
    # Fiscal Dominance & Sovereign Solvency
    "pub_debt_gdp_end_pct",
    "debt_service_to_tax_end_pct",
    "sovereign_defaults_cum_k",
    "real_sovereign_defaults_cum_k",
    "sovereign_default_qtrs",
    "austerity_quarters",
    "tax_rev_gdp_avg_pct",
    "ubi_per_adult_avg_usd",
    "real_ubi_per_adult_avg",
    # Banking & Private Credit
    "bank_failures_total",
    "bank_failures_y1_y5",
    "bank_failures_y6_y40",
    "real_fdic_bailout_total_k",
    "bank_car_avg_pct",
    "actual_reserve_ratio_avg_pct",
    "fed_discount_borrow_avg_k",
    "firm_loans_gdp_end_pct",
    "mortgages_gdp_end_pct",
    "corp_bonds_gdp_end_pct",
    "priv_debt_gdp_end_pct",
    "bond_share_of_firm_debt_end_pct",
    "bond_default_rate_pct",
    # Real Economy, Welfare & Inequality
    "real_output_per_adult_avg",
    "real_output_per_adult_end",
    "mean_tfp_end",
    "capital_per_adult_end",
    "unemp_rate_avg_pct",
    "avg_work_hours_frac_end",
    "le_median_yrs",
    "souls_end",
    "famine_quarters",
    "wealth_gini_end",
    "addicted_adults_avg_pct",
    "crime_incidents_total",
]


def _fed_key(fed_rate_pct: float) -> str:
    return f"fed_{str(fed_rate_pct).replace('.', 'p')}"


def _traj_key(slice_name: str, top_tax_pct: float, fed_rate_pct: float) -> str:
    return f"{slice_name}_tax{int(round(top_tax_pct))}_{_fed_key(fed_rate_pct)}"


def run_fed_world(spec: Dict[str, Any]) -> Dict[str, Any]:
    slice_name = str(spec["slice"])
    fed_rate_pct = float(spec["fed_rate_pct"])
    top_tax_pct = float(spec["top_tax_pct"])
    reserve_req_pct = float(spec.get("reserve_req_pct", RESERVE_REQ_PCT))
    fed_backstop = bool(spec["fed_backstop"])
    pay_ior = bool(spec["pay_ior"])
    world_seed = int(spec["world_seed"])
    nat_seed = int(spec.get("nat_seed", 90_000 + world_seed))
    quarters = int(spec.get("quarters", HORIZON_QUARTERS))
    record_yearly = bool(spec.get("record_yearly", False))

    t0 = time.perf_counter()
    try:
        sim = InstrumentedPolicyEconomyV53(
            world_seed=world_seed,
            nat_seed=nat_seed,
            init_reserve_req_pct=reserve_req_pct,
            init_gov_spend_mult=1.0,
            market_clearing_treasury=True,
            coupled_spending=True,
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
            coupled_spending=True,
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
        tbill_yield_q: List[float] = []
        corp_bond_yield_q: List[float] = []
        corp_bond_stock_k_q: List[float] = []
        cum_corp_bond_defaults_k = 0.0

        ior_paid_k_q: List[float] = []
        real_ior_paid_k_q: List[float] = []
        tax_rev_gdp_q: List[float] = []
        tbill_int_k_q: List[float] = []
        tax_rev_k_q: List[float] = []
        ubi_pa_q: List[float] = []
        real_ubi_pa_q: List[float] = []
        real_sov_def_total_k = 0.0
        austerity_quarters = 0

        bank_failures_y1_y5 = 0
        bank_failures_y6_y40 = 0
        real_fdic_bailout_total_k = 0.0
        bail_in_haircut_cum_k = 0.0
        shareholder_levy_cum_k = 0.0
        bank_car_q: List[float] = []
        actual_rrr_q: List[float] = []
        fed_disc_k_q: List[float] = []

        real_out_pa_q: List[float] = []
        unemp_rate_q: List[float] = []
        annual_le_samples: List[float] = []
        famine_quarters = 0
        addicted_pct_q: List[float] = []
        crime_incidents_total = 0

        # Terminal 4-year smoothing window (Y37..Y40)
        tail_tbill_yield: List[float] = []
        tail_real_house_price: List[float] = []
        tail_real_house_price_cpi_usd: List[float] = []
        tail_homeownership_pct: List[float] = []
        tail_pub_debt_gdp: List[float] = []
        tail_tbill_int_k: List[float] = []
        tail_tax_rev_k: List[float] = []
        tail_priv_tbill_share: List[float] = []
        tail_firm_loans_gdp: List[float] = []
        tail_mortgages_gdp: List[float] = []
        tail_corp_bonds_gdp: List[float] = []
        tail_priv_debt_gdp: List[float] = []
        tail_bond_share_firm_debt: List[float] = []
        tail_real_out_pa: List[float] = []
        tail_real_cons_pa: List[float] = []
        tail_capital_pa: List[float] = []
        tail_work_hours: List[float] = []

        # Seed-42 yearly trajectory buffers
        yearly_rows: List[Dict[str, Any]] = []
        yr_tby: List[float] = []
        yr_cby: List[float] = []
        yr_pub_gdp: List[float] = []
        yr_priv_gdp: List[float] = []
        yr_bsh: List[float] = []
        yr_tb_int_k: float = 0.0
        yr_tax_k: float = 0.0
        yr_ior_k: List[float] = []
        yr_real_ior_k: List[float] = []
        yr_mon_k: float = 0.0
        yr_sov_def_k: float = 0.0
        yr_fails: int = 0
        yr_fdic_real_k: float = 0.0
        yr_car: List[float] = []
        yr_ry: List[float] = []
        yr_unemp: List[float] = []
        yr_rhp: List[float] = []
        yr_own: List[float] = []
        yr_ubi_real: List[float] = []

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
            n_souls = len(alive_c) + sum(len(c.dependents_qtrs) for c in alive_c)
            cpi_now = max(1e-6, float(sim.price_index))
            cpi_fac = cpi_now / 100.0
            unsk_wage_cents = max(1.0, float(sim._guild_weighted_wage("UNSKILLED")))

            # Inflation & Monetary Transmission
            tby_now = float(diag["tbill_yield_pct"])
            cby_now = float(diag["corp_bond_yield_pct"])
            tbill_yield_q.append(tby_now)
            corp_bond_yield_q.append(cby_now)

            rhp_wage_now = sim.house_price_cents / unsk_wage_cents
            rhp_cpi_usd_now = (sim.house_price_cents / 100.0) / cpi_fac
            own_now = float(diag["homeownership_pct"])

            ior_k_now = float(diag.get("ior_paid_k", 0.0))
            real_ior_k_now = ior_k_now / cpi_fac
            ior_paid_k_q.append(ior_k_now)
            real_ior_paid_k_q.append(real_ior_k_now)

            # Fiscal Dominance & Sovereign Solvency
            tax_gdp_now = float(diag["tax_rev_gdp_pct"])
            tax_rev_gdp_q.append(tax_gdp_now)
            tb_int_k = float(diag["tbill_interest_k"])
            tax_k = float(diag["tax_rev_k"])
            tbill_int_k_q.append(tb_int_k)
            tax_rev_k_q.append(tax_k)

            ubi_pa_now = float(diag.get("ubi_per_adult_usd", 0.0))
            real_ubi_pa_now = ubi_pa_now / cpi_fac
            ubi_pa_q.append(ubi_pa_now)
            real_ubi_pa_q.append(real_ubi_pa_now)

            sov_def_k_now = float(diag.get("sovereign_defaults_k", 0.0))
            real_sov_def_total_k += sov_def_k_now / cpi_fac
            if float(diag.get("treasury_austerity_mult", 1.0)) < 0.99:
                austerity_quarters += 1

            # Banking & Private Credit
            fails_q = int(diag.get("bank_failures", 0))
            if q <= 20:
                bank_failures_y1_y5 += fails_q
            else:
                bank_failures_y6_y40 += fails_q
            fdic_k_now = float(diag.get("fdic_bailout_k", 0.0))
            real_fdic_q = fdic_k_now / cpi_fac
            real_fdic_bailout_total_k += real_fdic_q
            bail_in_haircut_cum_k += float(diag.get("bail_in_haircut_k", 0.0))
            shareholder_levy_cum_k += float(diag.get("shareholder_levy_k", 0.0))

            car_now = float(state["bank_car_pct"])
            bank_car_q.append(car_now)
            actual_rrr_q.append(float(diag["actual_reserve_ratio_pct"]))
            fed_disc_k_q.append(float(diag.get("fed_discount_borrow_k", sim.ledger.get("Fed", "discount_loans") / 100_000.0)))

            cb_k_now = float(diag["corp_bonds_k"])
            corp_bond_stock_k_q.append(cb_k_now)
            cum_corp_bond_defaults_k += float(diag.get("corp_bond_defaults_k", 0.0))

            firms_list = list(sim.firms.values())
            firm_bk_loans_c = sum(-sim.ledger.get(f.fid, "loan_liab") for f in firms_list)
            firm_cb_c = sum(-sim.ledger.get(f.fid, "corp_bond_liab") for f in firms_list)
            tot_firm_debt_c = firm_bk_loans_c + firm_cb_c
            bsh_now = (100.0 * firm_cb_c / tot_firm_debt_c) if tot_firm_debt_c > 0 else 0.0

            pub_gdp_now = float(diag["pub_debt_gdp_pct"])
            priv_gdp_now = float(diag["priv_debt_gdp_pct"])

            # Real Economy, Welfare & Inequality
            real_out_pa = (sim._q_real_out_base_cents / 100.0) / n_adults
            real_out_pa_q.append(real_out_pa)
            wh_frac = float(diag["avg_work_hours_pct"]) / 100.0

            labor_force = sum(
                1
                for c in alive_c
                if (not c.retired)
                and c.apprentice_in is None
                and (c.employed_at is not None or c.health >= 0.45)
            )
            u_rate = 100.0 * int(state["unemployed"]) / max(1, labor_force)
            unemp_rate_q.append(u_rate)

            mean_nutr = sum(c.nutrition for c in alive_c) / n_adults
            if mean_nutr < 0.85:
                famine_quarters += 1
            addicted_pct_q.append(float(diag.get("addicted_adults_pct", 0.0)))
            crime_incidents_total += int(diag.get("crime_incidents", 0))

            if q % 4 == 0:
                le_yr = compute_period_life_expectancy_yrs(
                    alive_c,
                    med_frontier_tfp=float(state["med_frontier_tfp"]),
                    med_coverage=float(getattr(sim, "last_med_coverage", 1.0)),
                )
                annual_le_samples.append(le_yr)

            # Seed-42 yearly trajectory aggregation
            if record_yearly:
                yr_tby.append(tby_now)
                yr_cby.append(cby_now)
                yr_pub_gdp.append(pub_gdp_now)
                yr_priv_gdp.append(priv_gdp_now)
                yr_bsh.append(bsh_now)
                yr_tb_int_k += tb_int_k
                yr_tax_k += tax_k
                yr_ior_k.append(ior_k_now)
                yr_real_ior_k.append(real_ior_k_now)
                yr_mon_k += float(diag.get("fed_monetized_k", 0.0))
                yr_sov_def_k += sov_def_k_now
                yr_fails += fails_q
                yr_fdic_real_k += real_fdic_q
                yr_car.append(car_now)
                yr_ry.append(real_out_pa)
                yr_unemp.append(u_rate)
                yr_rhp.append(rhp_wage_now)
                yr_own.append(own_now)
                yr_ubi_real.append(real_ubi_pa_now)
                if q % 4 == 0:
                    tot_fin_so_far = int(sim.cum_fed_monetized_cents) + int(sim.cum_tbill_issued_priv_cents)
                    mon_sh_so_far = (
                        100.0 * float(sim.cum_fed_monetized_cents) / float(tot_fin_so_far)
                        if tot_fin_so_far > 0
                        else 0.0
                    )
                    yearly_rows.append({
                        "year": q // 4,
                        "cpi": round(cpi_now, 2),
                        "tbill_yield_pct": round(statistics.mean(yr_tby), 2),
                        "corp_bond_yield_pct": round(statistics.mean(yr_cby), 2),
                        "pub_debt_gdp_pct": round(statistics.mean(yr_pub_gdp), 2),
                        "priv_debt_gdp_pct": round(statistics.mean(yr_priv_gdp), 2),
                        "bond_share_firm_debt_pct": round(statistics.mean(yr_bsh), 2),
                        "debt_service_to_tax_pct": round(100.0 * yr_tb_int_k / max(0.01, yr_tax_k), 2),
                        "ior_paid_avg_k": round(statistics.mean(yr_ior_k), 2),
                        "real_ior_paid_avg_k": round(statistics.mean(yr_real_ior_k), 2),
                        "fed_monetized_yr_k": round(yr_mon_k, 2),
                        "fed_monetized_share_cum_pct": round(mon_sh_so_far, 2),
                        "sovereign_defaults_yr_k": round(yr_sov_def_k, 2),
                        "sovereign_defaults_cum_k": round(float(diag.get("sovereign_defaults_cum_k", 0.0)), 2),
                        "bank_failures_yr": yr_fails,
                        "bank_failures_cum": int(diag["bank_failures_cum"]),
                        "real_fdic_bailout_yr_k": round(yr_fdic_real_k, 2),
                        "bank_car_pct": round(statistics.mean(yr_car), 2),
                        "real_output_per_adult": round(statistics.mean(yr_ry), 2),
                        "mean_tfp": round(float(state["economy_mean_tfp"]), 4),
                        "unemp_rate_pct": round(statistics.mean(yr_unemp), 2),
                        "real_house_price": round(statistics.mean(yr_rhp), 3),
                        "homeownership_pct": round(statistics.mean(yr_own), 2),
                        "real_ubi_per_adult": round(statistics.mean(yr_ubi_real), 2),
                        "souls": n_souls,
                    })
                    yr_tby.clear()
                    yr_cby.clear()
                    yr_pub_gdp.clear()
                    yr_priv_gdp.clear()
                    yr_bsh.clear()
                    yr_tb_int_k = 0.0
                    yr_tax_k = 0.0
                    yr_ior_k.clear()
                    yr_real_ior_k.clear()
                    yr_mon_k = 0.0
                    yr_sov_def_k = 0.0
                    yr_fails = 0
                    yr_fdic_real_k = 0.0
                    yr_car.clear()
                    yr_ry.clear()
                    yr_unemp.clear()
                    yr_rhp.clear()
                    yr_own.clear()
                    yr_ubi_real.clear()

            # Terminal 4-year smoothing window (Y37..Y40)
            if q >= tail_start_q:
                tail_tbill_yield.append(tby_now)
                tail_real_house_price.append(rhp_wage_now)
                tail_real_house_price_cpi_usd.append(rhp_cpi_usd_now)
                tail_homeownership_pct.append(own_now)
                tail_pub_debt_gdp.append(pub_gdp_now)
                tail_tbill_int_k.append(tb_int_k)
                tail_tax_rev_k.append(tax_k)
                tail_priv_tbill_share.append(float(diag["priv_tbill_share_pct"]))
                tail_firm_loans_gdp.append(float(diag["firm_bank_loans_gdp_pct"]))
                tail_mortgages_gdp.append(float(diag["mortgages_gdp_pct"]))
                tail_corp_bonds_gdp.append(float(diag["corp_bonds_gdp_pct"]))
                tail_priv_debt_gdp.append(priv_gdp_now)
                tail_bond_share_firm_debt.append(bsh_now)
                tail_real_out_pa.append(real_out_pa)
                tail_real_cons_pa.append((sim._q_hh_cons_real_base_cents / 100.0) / n_adults)
                tot_k_phys = sum(f.machinery + f.structures for f in firms_list)
                tail_capital_pa.append(tot_k_phys / n_adults)
                tail_work_hours.append(wh_frac)

        # Terminal Q160 snapshot
        alive_end = [c for c in sim.citizens.values() if c.alive]
        adults_end = len(alive_end)
        souls_end = adults_end + sum(len(c.dependents_qtrs) for c in alive_end)
        pop_growth_pct = 100.0 * (souls_end - souls_start) / max(1, souls_start)

        cpi_end = max(1e-6, float(sim.price_index))
        cpi_end_fac = cpi_end / 100.0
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
        debt_service_to_tax_avg_pct = 100.0 * sum(tbill_int_k_q) / max(0.01, sum(tax_rev_k_q))

        bank_reserves_end_k = sum(sim.ledger.get(b, "reserves") for b in sim.banks) / 100_000.0
        real_bank_reserves_end_k = bank_reserves_end_k / cpi_end_fac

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
            "fed_rate_pct": fed_rate_pct,
            "top_tax_pct": top_tax_pct,
            "reserve_req_pct": reserve_req_pct,
            "fed_backstop": fed_backstop,
            "pay_ior": pay_ior,
            "world_seed": world_seed,
            "nat_seed": nat_seed,
            "quarters": quarters,
            "runtime_sec": round(time.perf_counter() - t0, 3),
            # Inflation & Monetary Transmission
            "cpi_inflation_cagr_pct": round(cpi_inflation_cagr_pct, 3),
            "cpi_end": round(cpi_end, 2),
            "tbill_yield_avg_pct": round(statistics.mean(tbill_yield_q), 2),
            "tbill_yield_end_pct": round(statistics.mean(tail_tbill_yield), 2),
            "corp_bond_yield_avg_pct": round(statistics.mean(corp_bond_yield_q), 2),
            "real_house_price_end": round(statistics.mean(tail_real_house_price), 3),
            "real_house_price_cpi_usd_end": round(statistics.mean(tail_real_house_price_cpi_usd), 2),
            "homeownership_end_pct": round(statistics.mean(tail_homeownership_pct), 2),
            "ior_paid_avg_k": round(statistics.mean(ior_paid_k_q), 2),
            "real_ior_paid_avg_k": round(statistics.mean(real_ior_paid_k_q), 2),
            "fed_monetized_share_pct": round(fed_monetized_share_pct, 2),
            "fed_monetized_cum_k": round(sim.cum_fed_monetized_cents / 100_000.0, 2),
            # Fiscal Dominance & Sovereign Solvency
            "pub_debt_gdp_end_pct": round(statistics.mean(tail_pub_debt_gdp), 2),
            "debt_service_to_tax_end_pct": round(debt_service_to_tax_end_pct, 2),
            "debt_service_to_tax_avg_pct": round(debt_service_to_tax_avg_pct, 2),
            "sovereign_defaults_cum_k": round(float(last_diag.get("sovereign_defaults_cum_k", 0.0)), 2),
            "real_sovereign_defaults_cum_k": round(real_sov_def_total_k, 2),
            "sovereign_default_qtrs": int(sim.cum_sovereign_default_qtrs),
            "austerity_quarters": int(austerity_quarters),
            "tax_rev_gdp_avg_pct": round(statistics.mean(tax_rev_gdp_q), 2),
            "ubi_per_adult_avg_usd": round(statistics.mean(ubi_pa_q), 2),
            "real_ubi_per_adult_avg": round(statistics.mean(real_ubi_pa_q), 2),
            "priv_tbill_share_end_pct": round(statistics.mean(tail_priv_tbill_share), 2),
            "tbills_banks_end_k": round(float(last_diag.get("tbills_banks_k", 0.0)), 2),
            "tbills_households_end_k": round(float(last_diag.get("tbills_households_k", 0.0)), 2),
            "tbills_fed_end_k": round(float(last_diag.get("tbills_fed_k", 0.0)), 2),
            # Banking & Private Credit
            "bank_failures_total": int(last_diag["bank_failures_cum"]),
            "bank_failures_y1_y5": int(bank_failures_y1_y5),
            "bank_failures_y6_y40": int(bank_failures_y6_y40),
            "real_fdic_bailout_total_k": round(real_fdic_bailout_total_k, 2),
            "bail_in_haircut_cum_k": round(bail_in_haircut_cum_k, 2),
            "shareholder_levy_cum_k": round(shareholder_levy_cum_k, 2),
            "bank_car_avg_pct": round(statistics.mean(bank_car_q), 2),
            "actual_reserve_ratio_avg_pct": round(statistics.mean(actual_rrr_q), 2),
            "fed_discount_borrow_avg_k": round(statistics.mean(fed_disc_k_q), 2),
            "bank_reserves_end_k": round(bank_reserves_end_k, 2),
            "real_bank_reserves_end_k": round(real_bank_reserves_end_k, 2),
            "firm_loans_gdp_end_pct": round(statistics.mean(tail_firm_loans_gdp), 2),
            "mortgages_gdp_end_pct": round(statistics.mean(tail_mortgages_gdp), 2),
            "corp_bonds_gdp_end_pct": round(statistics.mean(tail_corp_bonds_gdp), 2),
            "priv_debt_gdp_end_pct": round(statistics.mean(tail_priv_debt_gdp), 2),
            "bond_share_of_firm_debt_end_pct": round(statistics.mean(tail_bond_share_firm_debt), 2),
            "bond_default_rate_pct": round(bond_default_rate_pct, 2),
            # Real Economy, Welfare & Inequality
            "real_output_per_adult_avg": round(statistics.mean(real_out_pa_q), 2),
            "real_output_per_adult_end": round(statistics.mean(tail_real_out_pa), 2),
            "real_consumption_per_adult_end": round(statistics.mean(tail_real_cons_pa), 2),
            "mean_tfp_end": round(float(last_state["economy_mean_tfp"]), 4),
            "capital_per_adult_end": round(statistics.mean(tail_capital_pa), 3),
            "unemp_rate_avg_pct": round(statistics.mean(unemp_rate_q), 2),
            "avg_work_hours_frac_end": round(statistics.mean(tail_work_hours), 4),
            "le_median_yrs": round(statistics.median(annual_le_samples), 2) if annual_le_samples else 0.0,
            "le_end_yrs": round(statistics.mean(annual_le_samples[-4:]), 2) if annual_le_samples else 0.0,
            "souls_end": int(souls_end),
            "pop_growth_pct": round(pop_growth_pct, 2),
            "famine_quarters": int(famine_quarters),
            "wealth_gini_end": round(wealth_gini_end, 4),
            "top1_wealth_share_end_pct": round(top1_wealth_share_end_pct, 2),
            "addicted_adults_avg_pct": round(statistics.mean(addicted_pct_q), 2),
            "crime_incidents_total": int(crime_incidents_total),
            # Integrity
            "total_tx": int(sim.ledger.tx_seq),
            "max_sfc_drift_cents": int(max_sfc_drift_cents),
            "nan_inf_count": int(nan_inf_count),
            "zombie_bank_qtrs": int(zombie_bank_qtrs),
            "ghost_zombie_qtrs": int(ghost_zombie_qtrs),
            "crashed": False,
            "error": None,
        }
        for v in metrics.values():
            if _is_bad_float(v):
                metrics["nan_inf_count"] += 1

        out: Dict[str, Any] = {"metrics": metrics}
        if record_yearly:
            out["yearly"] = yearly_rows
        return out

    except Exception as exc:
        return {
            "metrics": {
                "slice": slice_name,
                "fed_rate_pct": fed_rate_pct,
                "top_tax_pct": top_tax_pct,
                "reserve_req_pct": reserve_req_pct,
                "fed_backstop": fed_backstop,
                "pay_ior": pay_ior,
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
        }


def aggregate_cell(runs: List[Dict[str, Any]]) -> Dict[str, Any]:
    ok_runs = [r for r in runs if not r.get("crashed", False)]
    ref = runs[0]
    agg: Dict[str, Any] = {
        "slice": ref["slice"],
        "fed_rate_pct": float(ref["fed_rate_pct"]),
        "top_tax_pct": float(ref["top_tax_pct"]),
        "reserve_req_pct": float(ref["reserve_req_pct"]),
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
    ior_off_runs: List[Dict[str, Any]],
    nobackstop_runs: List[Dict[str, Any]],
    seeds: List[int],
) -> Dict[str, Any]:
    p_map: Dict[Tuple[float, float, int], Dict[str, Any]] = {
        (float(r["top_tax_pct"]), float(r["fed_rate_pct"]), int(r["world_seed"])): r
        for r in primary_runs
        if not r.get("crashed", False)
    }
    ior_map: Dict[Tuple[float, int], Dict[str, Any]] = {
        (float(r["fed_rate_pct"]), int(r["world_seed"])): r
        for r in ior_off_runs
        if not r.get("crashed", False)
    }
    nb_map: Dict[Tuple[float, int], Dict[str, Any]] = {
        (float(r["fed_rate_pct"]), int(r["world_seed"])): r
        for r in nobackstop_runs
        if not r.get("crashed", False)
    }

    # 1. Primary grid: Fed 16% - 0.5%, 16% - 4%, 8% - 0.5% by tax & pooled
    fed_16_minus_05_by_tax: Dict[str, Dict[str, Any]] = {}
    fed_16_minus_4_by_tax: Dict[str, Dict[str, Any]] = {}
    fed_8_minus_05_by_tax: Dict[str, Dict[str, Any]] = {}
    for tax in PRIMARY_TAX_LEVELS:
        tk = f"tax_{int(tax)}"
        fed_16_minus_05_by_tax[tk] = {}
        fed_16_minus_4_by_tax[tk] = {}
        fed_8_minus_05_by_tax[tk] = {}
        for m in STAT_METRICS:
            d16_05 = [
                float(p_map[(tax, 16.0, s)][m]) - float(p_map[(tax, 0.5, s)][m])
                for s in seeds
                if (tax, 16.0, s) in p_map and (tax, 0.5, s) in p_map
            ]
            d16_4 = [
                float(p_map[(tax, 16.0, s)][m]) - float(p_map[(tax, 4.0, s)][m])
                for s in seeds
                if (tax, 16.0, s) in p_map and (tax, 4.0, s) in p_map
            ]
            d8_05 = [
                float(p_map[(tax, 8.0, s)][m]) - float(p_map[(tax, 0.5, s)][m])
                for s in seeds
                if (tax, 8.0, s) in p_map and (tax, 0.5, s) in p_map
            ]
            fed_16_minus_05_by_tax[tk][m] = paired_ttest(d16_05)
            fed_16_minus_4_by_tax[tk][m] = paired_ttest(d16_4)
            fed_8_minus_05_by_tax[tk][m] = paired_ttest(d8_05)

    fed_16_minus_05_pooled: Dict[str, Any] = {}
    did_tax15_vs_tax35_x_fed16_05: Dict[str, Any] = {}
    did_tax15_vs_tax55_x_fed16_05: Dict[str, Any] = {}
    did_tax35_vs_tax55_x_fed16_05: Dict[str, Any] = {}
    ior_off_tax35_fed_16_minus_05: Dict[str, Any] = {}
    ior_off_tax35_fed_16_minus_4: Dict[str, Any] = {}
    ior_on_minus_off_tax35_pooled: Dict[str, Any] = {}
    ior_on_minus_off_tax35_high_fed_ge8: Dict[str, Any] = {}
    did_ior_on_vs_off_tax35_x_fed16_05: Dict[str, Any] = {}
    nobackstop_tax15_fed_16_minus_05: Dict[str, Any] = {}
    nobackstop_tax15_fed_16_minus_4: Dict[str, Any] = {}
    optc_minus_nobackstop_tax15_pooled: Dict[str, Any] = {}
    did_optc_vs_nobackstop_tax15_x_fed16_05: Dict[str, Any] = {}

    for m in STAT_METRICS:
        # Pooled Fed 16 - 0.5 across all 3 taxes x 3 seeds (N=9)
        d_pool = [
            float(p_map[(tax, 16.0, s)][m]) - float(p_map[(tax, 0.5, s)][m])
            for tax in PRIMARY_TAX_LEVELS
            for s in seeds
            if (tax, 16.0, s) in p_map and (tax, 0.5, s) in p_map
        ]
        fed_16_minus_05_pooled[m] = paired_ttest(d_pool)

        # Interaction DiDs across Tax regimes
        did_15_35, did_15_55, did_35_55 = [], [], []
        for s in seeds:
            c15_16, c15_05 = p_map.get((15.0, 16.0, s)), p_map.get((15.0, 0.5, s))
            c35_16, c35_05 = p_map.get((35.0, 16.0, s)), p_map.get((35.0, 0.5, s))
            c55_16, c55_05 = p_map.get((55.0, 16.0, s)), p_map.get((55.0, 0.5, s))
            if c15_16 and c15_05 and c35_16 and c35_05:
                did_15_35.append((float(c15_16[m]) - float(c15_05[m])) - (float(c35_16[m]) - float(c35_05[m])))
            if c15_16 and c15_05 and c55_16 and c55_05:
                did_15_55.append((float(c15_16[m]) - float(c15_05[m])) - (float(c55_16[m]) - float(c55_05[m])))
            if c35_16 and c35_05 and c55_16 and c55_05:
                did_35_55.append((float(c35_16[m]) - float(c35_05[m])) - (float(c55_16[m]) - float(c55_05[m])))
        did_tax15_vs_tax35_x_fed16_05[m] = paired_ttest(did_15_35)
        did_tax15_vs_tax55_x_fed16_05[m] = paired_ttest(did_15_55)
        did_tax35_vs_tax55_x_fed16_05[m] = paired_ttest(did_35_55)

        # IOR Off slice at Tax=35%
        d_io_16_05 = [
            float(ior_map[(16.0, s)][m]) - float(ior_map[(0.5, s)][m])
            for s in seeds
            if (16.0, s) in ior_map and (0.5, s) in ior_map
        ]
        d_io_16_4 = [
            float(ior_map[(16.0, s)][m]) - float(ior_map[(4.0, s)][m])
            for s in seeds
            if (16.0, s) in ior_map and (4.0, s) in ior_map
        ]
        ior_off_tax35_fed_16_minus_05[m] = paired_ttest(d_io_16_05)
        ior_off_tax35_fed_16_minus_4[m] = paired_ttest(d_io_16_4)

        d_ior_all, d_ior_hi = [], []
        for fr in FED_RATE_LEVELS:
            for s in seeds:
                r_on = p_map.get((35.0, fr, s))
                r_off = ior_map.get((fr, s))
                if r_on and r_off:
                    diff = float(r_on[m]) - float(r_off[m])
                    d_ior_all.append(diff)
                    if fr >= 8.0:
                        d_ior_hi.append(diff)
        ior_on_minus_off_tax35_pooled[m] = paired_ttest(d_ior_all)
        ior_on_minus_off_tax35_high_fed_ge8[m] = paired_ttest(d_ior_hi)

        did_ior = []
        for s in seeds:
            on16, on05 = p_map.get((35.0, 16.0, s)), p_map.get((35.0, 0.5, s))
            of16, of05 = ior_map.get((16.0, s)), ior_map.get((0.5, s))
            if on16 and on05 and of16 and of05:
                did_ior.append((float(on16[m]) - float(on05[m])) - (float(of16[m]) - float(of05[m])))
        did_ior_on_vs_off_tax35_x_fed16_05[m] = paired_ttest(did_ior)

        # No-Backstop slice at Tax=15%
        d_nb_16_05 = [
            float(nb_map[(16.0, s)][m]) - float(nb_map[(0.5, s)][m])
            for s in seeds
            if (16.0, s) in nb_map and (0.5, s) in nb_map
        ]
        d_nb_16_4 = [
            float(nb_map[(16.0, s)][m]) - float(nb_map[(4.0, s)][m])
            for s in seeds
            if (16.0, s) in nb_map and (4.0, s) in nb_map
        ]
        nobackstop_tax15_fed_16_minus_05[m] = paired_ttest(d_nb_16_05)
        nobackstop_tax15_fed_16_minus_4[m] = paired_ttest(d_nb_16_4)

        d_onb_all = [
            float(p_map[(15.0, fr, s)][m]) - float(nb_map[(fr, s)][m])
            for fr in FED_RATE_LEVELS
            for s in seeds
            if (15.0, fr, s) in p_map and (fr, s) in nb_map
        ]
        optc_minus_nobackstop_tax15_pooled[m] = paired_ttest(d_onb_all)

        did_bs = []
        for s in seeds:
            oc16, oc05 = p_map.get((15.0, 16.0, s)), p_map.get((15.0, 0.5, s))
            nb16, nb05 = nb_map.get((16.0, s)), nb_map.get((0.5, s))
            if oc16 and oc05 and nb16 and nb05:
                did_bs.append((float(oc16[m]) - float(oc05[m])) - (float(nb16[m]) - float(nb05[m])))
        did_optc_vs_nobackstop_tax15_x_fed16_05[m] = paired_ttest(did_bs)

    # Stratified by Fed rate: IOR On - Off (Tax 35%) and Option C - No Backstop (Tax 15%)
    ior_on_minus_off_tax35_by_fed: Dict[str, Dict[str, Any]] = {}
    optc_minus_nobackstop_tax15_by_fed: Dict[str, Dict[str, Any]] = {}
    for fr in FED_RATE_LEVELS:
        fk = _fed_key(fr)
        ior_on_minus_off_tax35_by_fed[fk] = {}
        optc_minus_nobackstop_tax15_by_fed[fk] = {}
        for m in STAT_METRICS:
            d_ior = [
                float(p_map[(35.0, fr, s)][m]) - float(ior_map[(fr, s)][m])
                for s in seeds
                if (35.0, fr, s) in p_map and (fr, s) in ior_map
            ]
            d_bs = [
                float(p_map[(15.0, fr, s)][m]) - float(nb_map[(fr, s)][m])
                for s in seeds
                if (15.0, fr, s) in p_map and (fr, s) in nb_map
            ]
            ior_on_minus_off_tax35_by_fed[fk][m] = paired_ttest(d_ior)
            optc_minus_nobackstop_tax15_by_fed[fk][m] = paired_ttest(d_bs)

    return {
        "fed_16_minus_05_by_tax": fed_16_minus_05_by_tax,
        "fed_16_minus_4_by_tax": fed_16_minus_4_by_tax,
        "fed_8_minus_05_by_tax": fed_8_minus_05_by_tax,
        "fed_16_minus_05_pooled": fed_16_minus_05_pooled,
        "did_tax15_vs_tax35_x_fed16_05": did_tax15_vs_tax35_x_fed16_05,
        "did_tax15_vs_tax55_x_fed16_05": did_tax15_vs_tax55_x_fed16_05,
        "did_tax35_vs_tax55_x_fed16_05": did_tax35_vs_tax55_x_fed16_05,
        "ior_off_tax35_fed_16_minus_05": ior_off_tax35_fed_16_minus_05,
        "ior_off_tax35_fed_16_minus_4": ior_off_tax35_fed_16_minus_4,
        "ior_on_minus_off_tax35_by_fed": ior_on_minus_off_tax35_by_fed,
        "ior_on_minus_off_tax35_pooled": ior_on_minus_off_tax35_pooled,
        "ior_on_minus_off_tax35_high_fed_ge8": ior_on_minus_off_tax35_high_fed_ge8,
        "did_ior_on_vs_off_tax35_x_fed16_05": did_ior_on_vs_off_tax35_x_fed16_05,
        "nobackstop_tax15_fed_16_minus_05": nobackstop_tax15_fed_16_minus_05,
        "nobackstop_tax15_fed_16_minus_4": nobackstop_tax15_fed_16_minus_4,
        "optc_minus_nobackstop_tax15_by_fed": optc_minus_nobackstop_tax15_by_fed,
        "optc_minus_nobackstop_tax15_pooled": optc_minus_nobackstop_tax15_pooled,
        "did_optc_vs_nobackstop_tax15_x_fed16_05": did_optc_vs_nobackstop_tax15_x_fed16_05,
    }


def print_slice_table(title: str, cells: List[Dict[str, Any]]) -> None:
    print(f"\n{'=' * 136}")
    print(title)
    print("=" * 136)
    print(
        f"{'Fed%':>5} | {'CPI%':>6} {'CPIe':>6} {'TBY%':>5} {'CBY%':>5} {'IORk':>6} {'rIOR':>5} {'Mon%':>5} | "
        f"{'PubD%':>6} {'DS/Tx':>6} {'SovDk':>6} {'Aust':>4} | "
        f"{'Fail':>5} {'FDIC':>6} {'CAR%':>5} {'PrivD':>5} {'BSh%':>5} | "
        f"{'Y/Ad':>6} {'TFP':>5} {'U%':>5} {'Own%':>5} {'Gini':>6}"
    )
    print("-" * 136)
    for c in cells:
        m = c["mean"]
        print(
            f"{c['fed_rate_pct']:>4.1f}% | "
            f"{m['cpi_inflation_cagr_pct']:>6.2f} {m['cpi_end']:>6.1f} {m['tbill_yield_avg_pct']:>5.1f} "
            f"{m['corp_bond_yield_avg_pct']:>5.1f} {m['ior_paid_avg_k']:>6.1f} {m['real_ior_paid_avg_k']:>5.1f} "
            f"{m['fed_monetized_share_pct']:>5.1f} | "
            f"{m['pub_debt_gdp_end_pct']:>6.1f} {m['debt_service_to_tax_end_pct']:>6.1f} "
            f"{m['sovereign_defaults_cum_k']:>6.1f} {m['austerity_quarters']:>4.1f} | "
            f"{m['bank_failures_total']:>5.2f} {m['real_fdic_bailout_total_k']:>6.1f} "
            f"{m['bank_car_avg_pct']:>5.1f} {m['priv_debt_gdp_end_pct']:>5.1f} "
            f"{m['bond_share_of_firm_debt_end_pct']:>5.1f} | "
            f"{m['real_output_per_adult_avg']:>6.1f} {m['mean_tfp_end']:>5.3f} "
            f"{m['unemp_rate_avg_pct']:>5.1f} {m['homeownership_end_pct']:>5.1f} {m['wealth_gini_end']:>6.4f}"
        )


def build_specs(quarters: int, smoke: bool = False) -> List[Dict[str, Any]]:
    specs: List[Dict[str, Any]] = []
    if smoke:
        smoke_cases = [
            ("primary_optc_ior_on", 0.5, 15.0, True, True),
            ("primary_optc_ior_on", 16.0, 15.0, True, True),
            ("primary_optc_ior_on", 16.0, 35.0, True, True),
            ("primary_optc_ior_on", 16.0, 55.0, True, True),
            ("ior_off_tax35", 16.0, 35.0, True, False),
            ("nobackstop_tax15", 16.0, 15.0, False, True),
        ]
        for sl, fr, tax, fb, ior in smoke_cases:
            specs.append({
                "slice": sl,
                "fed_rate_pct": fr,
                "top_tax_pct": tax,
                "reserve_req_pct": RESERVE_REQ_PCT,
                "fed_backstop": fb,
                "pay_ior": ior,
                "world_seed": 42,
                "nat_seed": 90_042,
                "quarters": quarters,
                "record_yearly": True,
            })
        return specs

    # 1. Primary 6 x 3 Grid — Option C Backstop + IOR On (54 worlds)
    for tax in PRIMARY_TAX_LEVELS:
        for fr in FED_RATE_LEVELS:
            for seed in MATCHED_SEEDS:
                specs.append({
                    "slice": "primary_optc_ior_on",
                    "fed_rate_pct": fr,
                    "top_tax_pct": tax,
                    "reserve_req_pct": RESERVE_REQ_PCT,
                    "fed_backstop": True,
                    "pay_ior": True,
                    "world_seed": seed,
                    "nat_seed": 90_000 + seed,
                    "quarters": quarters,
                    "record_yearly": (seed == 42),
                })

    # 2. IOR Isolation Slice at Balanced Tax = 35% (18 worlds)
    for fr in FED_RATE_LEVELS:
        for seed in MATCHED_SEEDS:
            specs.append({
                "slice": "ior_off_tax35",
                "fed_rate_pct": fr,
                "top_tax_pct": 35.0,
                "reserve_req_pct": RESERVE_REQ_PCT,
                "fed_backstop": True,
                "pay_ior": False,
                "world_seed": seed,
                "nat_seed": 90_000 + seed,
                "quarters": quarters,
                "record_yearly": (seed == 42),
            })

    # 3. Sovereign Default Cliff Slice at Deficit Tax = 15% (18 worlds)
    for fr in FED_RATE_LEVELS:
        for seed in MATCHED_SEEDS:
            specs.append({
                "slice": "nobackstop_tax15",
                "fed_rate_pct": fr,
                "top_tax_pct": 15.0,
                "reserve_req_pct": RESERVE_REQ_PCT,
                "fed_backstop": False,
                "pay_ior": True,
                "world_seed": seed,
                "nat_seed": 90_000 + seed,
                "quarters": quarters,
                "record_yearly": (seed == 42),
            })

    return specs


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Experiment 3: Fed Policy Rate (0.5% -> 16%) x Tax Regime (15%, 35%, 55%) + IOR/Backstop Slices"
    )
    parser.add_argument("--workers", type=int, default=10, help="Max worker processes (default: 10)")
    parser.add_argument("--years", type=int, default=HORIZON_YEARS, help="Horizon in years (default: 40)")
    parser.add_argument("--out-json", type=str, default="results/exp3_fed_dominance.json")
    parser.add_argument("--smoke", action="store_true", help="Run quick 6-world smoke check")
    args = parser.parse_args()

    quarters = 16 if (args.smoke and args.years == HORIZON_YEARS) else args.years * 4
    max_workers = max(1, min(args.workers, os.cpu_count() or 10))
    specs = build_specs(quarters=quarters, smoke=args.smoke)

    print(
        f"Starting Experiment 3 (Fed Policy Rate x Tax Regime + IOR & Backstop Slices): "
        f"{len(specs)} worlds x {quarters}q ({len(specs) * quarters:,} total quarters) | "
        f"RRR={RESERVE_REQ_PCT}% Coupled=True MktTreasury=True Vice=Illegal | workers={max_workers}",
        flush=True,
    )
    t0 = time.perf_counter()
    worlds: List[Dict[str, Any]] = []
    seed42_trajectories: Dict[str, List[Dict[str, Any]]] = {}

    with ProcessPoolExecutor(max_workers=max_workers) as pool:
        for idx, res in enumerate(pool.map(run_fed_world, specs, chunksize=1), start=1):
            m = res["metrics"]
            worlds.append(m)
            if "yearly" in res and not m["crashed"]:
                tk = _traj_key(m["slice"], float(m["top_tax_pct"]), float(m["fed_rate_pct"]))
                seed42_trajectories[tk] = res["yearly"]

            status = "CRASH" if m["crashed"] else "OK"
            tag = (
                "PRIM"
                if m["slice"] == "primary_optc_ior_on"
                else ("IOR0" if m["slice"] == "ior_off_tax35" else "NOBS")
            )
            if m["crashed"]:
                info = f"err={m['error']}"
            else:
                info = (
                    f"tx={m['total_tx']:,} drift={m['max_sfc_drift_cents']}c | "
                    f"CPI={m['cpi_inflation_cagr_pct']:>5.2f}% TBY={m['tbill_yield_avg_pct']:>4.1f}% "
                    f"IOR=${m['ior_paid_avg_k']:>5.1f}k Mon={m['fed_monetized_share_pct']:>4.1f}% | "
                    f"PubD={m['pub_debt_gdp_end_pct']:>6.1f}% DS/Tx={m['debt_service_to_tax_end_pct']:>5.1f}% "
                    f"SovD=${m['sovereign_defaults_cum_k']:>5.1f}k Fail={m['bank_failures_total']:>2d} | "
                    f"Y/Ad={m['real_output_per_adult_avg']:>5.1f} TFP={m['mean_tfp_end']:>5.3f}"
                )
            print(
                f"[{idx:>2}/{len(specs)}] {status} {tag} Tax={m['top_tax_pct']:>2.0f}% Fed={m['fed_rate_pct']:>4.1f}% "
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

    primary_runs = [r for r in worlds if r["slice"] == "primary_optc_ior_on"]
    ior_off_runs = [r for r in worlds if r["slice"] == "ior_off_tax35"]
    nobackstop_runs = [r for r in worlds if r["slice"] == "nobackstop_tax15"]

    primary_cells = [
        aggregate_cell([r for r in primary_runs if float(r["top_tax_pct"]) == tax and float(r["fed_rate_pct"]) == fr])
        for tax in PRIMARY_TAX_LEVELS
        for fr in FED_RATE_LEVELS
    ]
    ior_off_tax35_cells = [
        aggregate_cell([r for r in ior_off_runs if float(r["fed_rate_pct"]) == fr])
        for fr in FED_RATE_LEVELS
    ]
    nobackstop_tax15_cells = [
        aggregate_cell([r for r in nobackstop_runs if float(r["fed_rate_pct"]) == fr])
        for fr in FED_RATE_LEVELS
    ]

    stats = compute_stats(primary_runs, ior_off_runs, nobackstop_runs, MATCHED_SEEDS)

    # Console summary tables
    for tax in PRIMARY_TAX_LEVELS:
        sub = [c for c in primary_cells if float(c["top_tax_pct"]) == tax]
        print_slice_table(
            f"PRIMARY — Tax={tax:.0f}% | Option C Backstop=True, IOR=True, RRR={RESERVE_REQ_PCT:.0f}% (3-seed means)",
            sub,
        )
    print_slice_table(
        f"ISOLATION SLICE — IOR OFF at Tax=35% | Option C Backstop=True, IOR=False, RRR={RESERVE_REQ_PCT:.0f}% (3-seed means)",
        ior_off_tax35_cells,
    )
    print_slice_table(
        f"DEFAULT CLIFF SLICE — NO BACKSTOP at Tax=15% | Backstop=False, IOR=True, RRR={RESERVE_REQ_PCT:.0f}% (3-seed means)",
        nobackstop_tax15_cells,
    )

    payload: Dict[str, Any] = {
        "meta": {
            "experiment": "exp3_fed_dominance",
            "simulator": "ControllableMacroEconomyV53",
            "engine_version": "v5.6",
            "horizon_years": args.years,
            "horizon_quarters": quarters,
            "reserve_req_pct": RESERVE_REQ_PCT,
            "gov_spend_mult": 1.0,
            "market_clearing_treasury": True,
            "coupled_spending": True,
            "enable_vice_markets": True,
            "vice_legal": False,
            "fed_rate_levels": FED_RATE_LEVELS,
            "primary_tax_levels": PRIMARY_TAX_LEVELS,
            "seeds": MATCHED_SEEDS,
            "total_worlds": len(worlds),
            "primary_worlds": len(primary_runs),
            "ior_off_tax35_worlds": len(ior_off_runs),
            "nobackstop_tax15_worlds": len(nobackstop_runs),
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
        "ior_off_tax35_cells": ior_off_tax35_cells,
        "nobackstop_tax15_cells": nobackstop_tax15_cells,
        "stats": stats,
        "seed42_trajectories": seed42_trajectories,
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
