"""
run_ior_rrr_experiment.py
Experiment 1 — Paired Central Bank Interest on Reserves (IOR Off vs. On) x Statutory Reserve Requirement
(0%, 10%, 25%, 50%, 80% near-narrow banking) across 40-year (160-quarter) horizons.

Design:
  1. Primary Paired Grid (50 worlds — 5 matched seeds [42, 101, 202, 303, 404]):
       - pay_ior in [False, True]
       - reserve_req_pct in [0.0, 10.0, 25.0, 50.0, 80.0]
       - Controlled v5.6 settings: top_tax_pct=35.0, fed_rate_pct=4.0, coupled_spending=True,
         market_clearing_treasury=True, fed_backstop=True (Option C),
         enable_vice_markets=True, vice_legal=False.
  2. Secondary Verification Slice (30 worlds — 3 matched seeds [42, 101, 202]):
       - Same 2 IOR x 5 RRR grid under fed_backstop=False (default zero-Fed-monetization / sovereign-default mode).

Computes per-cell means, medians, stds, exact paired-seed t-tests (`IOR On - Off` at every RRR,
`RRR 80% - 0%` and `RRR 50% - 0%` for each IOR regime), plus Seed-42 yearly trajectories (Year 1..40).
Saves structured JSON -> results/exp1_ior_rrr.json.

Usage:
  .venv/bin/python run_ior_rrr_experiment.py
  .venv/bin/python run_ior_rrr_experiment.py --workers 10 --out-json results/exp1_ior_rrr.json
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
from typing import Any, Dict, List, Optional, Tuple

from explorer_v53 import compute_gini, compute_period_life_expectancy_yrs
from run_policy_grid import InstrumentedPolicyEconomyV53, _is_bad_float


IOR_LEVELS: List[bool] = [False, True]
RRR_LEVELS: List[float] = [0.0, 10.0, 25.0, 50.0, 80.0]
PRIMARY_SEEDS: List[int] = [42, 101, 202, 303, 404]
SECONDARY_SEEDS: List[int] = [42, 101, 202]
TOP_TAX_PCT: float = 35.0
FED_RATE_PCT: float = 4.0
HORIZON_YEARS: int = 40
HORIZON_QUARTERS: int = HORIZON_YEARS * 4

METRIC_KEYS: List[str] = [
    # Banking stability
    "bank_failures_total",
    "real_fdic_bailout_total_k",
    "bank_car_avg_pct",
    "actual_reserve_ratio_avg_pct",
    "fed_discount_borrow_avg_k",
    "ior_paid_avg_k",
    "real_ior_paid_avg_k",
    # Credit & Bond Disintermediation
    "firm_loans_to_gdp_end_pct",
    "mortgages_to_gdp_end_pct",
    "corp_bonds_to_gdp_end_pct",
    "priv_debt_to_gdp_end_pct",
    "bond_share_of_firm_debt_end_pct",
    "corp_bond_yield_avg_pct",
    "bond_default_rate_pct",
    "corp_bonds_mod_wealth_share_avg_pct",
    # Real Economy & Welfare
    "real_output_per_adult_avg",
    "real_output_per_adult_end",
    "mean_tfp_end",
    "capital_per_adult_end",
    "cpi_inflation_cagr_pct",
    "homeownership_end_pct",
    "le_median_yrs",
    "souls_end",
    "pub_debt_to_gdp_end_pct",
    "tbill_yield_avg_pct",
    "wealth_gini_end",
    # Extra fiscal / sovereign / credit context
    "tax_rev_to_gdp_avg_pct",
    "unemployment_rate_avg_pct",
    "sovereign_defaults_cum_k",
    "fed_monetized_cum_k",
    "tbills_banks_end_k",
    "tbills_households_end_k",
    "total_tx",
    "max_sfc_drift_cents",
]


def _student_t_two_sided_p(t_val: float, df: int) -> float:
    """Exact two-sided p-value for Student's t distribution (integer df >= 1, pure stdlib)."""
    if df <= 0 or math.isnan(t_val):
        return 1.0
    if math.isinf(t_val):
        return 0.0
    at = abs(t_val)
    if at == 0.0:
        return 1.0
    x = at / math.sqrt(at * at + df)
    c2 = df / (at * at + df)
    if df % 2 == 0:
        # Exact finite series for even df: CDF(t) = 0.5 + 0.5 * x * sum_{k=0}^{df/2 - 1} a_k * c2^k
        term = 1.0
        s = 1.0
        for k in range(1, df // 2):
            term *= (2 * k - 1) / (2.0 * k) * c2
            s += term
        p = 1.0 - x * s
    else:
        # Exact finite series for odd df using theta = atan(at / sqrt(df))
        theta = math.atan(at / math.sqrt(df))
        if df == 1:
            p = 1.0 - (2.0 / math.pi) * theta
        else:
            term = 1.0
            s = 1.0
            for k in range(1, (df - 1) // 2):
                term *= (2.0 * k) / (2.0 * k + 1.0) * c2
                s += term
            p = 1.0 - (2.0 / math.pi) * (theta + math.sin(theta) * math.cos(theta) * s)
    return max(0.0, min(1.0, p))


def paired_ttest(diffs: List[float]) -> Dict[str, Any]:
    """Computes paired t-test statistics on matched-seed differences (A - B)."""
    n = len(diffs)
    if n == 0:
        return {"n": 0, "mean_diff": 0.0, "std_diff": 0.0, "t_stat": 0.0, "df": 0, "p_value": 1.0}
    mean_d = statistics.mean(diffs)
    if n == 1:
        return {"n": 1, "mean_diff": round(mean_d, 4), "std_diff": 0.0, "t_stat": 0.0, "df": 0, "p_value": 1.0}
    std_d = statistics.stdev(diffs)
    se_d = std_d / math.sqrt(n)
    if se_d <= 1e-12:
        t_stat = 0.0 if abs(mean_d) <= 1e-12 else (math.copysign(999.0, mean_d))
        p_val = 1.0 if abs(mean_d) <= 1e-12 else 0.0
    else:
        t_stat = mean_d / se_d
        p_val = _student_t_two_sided_p(t_stat, n - 1)
    return {
        "n": n,
        "mean_diff": round(mean_d, 4),
        "std_diff": round(std_d, 4),
        "t_stat": round(t_stat, 3),
        "df": n - 1,
        "p_value": round(p_val, 5),
    }


def run_ior_rrr_world(spec: Dict[str, Any]) -> Dict[str, Any]:
    grid_name = str(spec["grid"])
    pay_ior = bool(spec["pay_ior"])
    reserve_req_pct = float(spec["reserve_req_pct"])
    fed_backstop = bool(spec["fed_backstop"])
    top_tax_pct = float(spec.get("top_tax_pct", TOP_TAX_PCT))
    fed_rate_pct = float(spec.get("fed_rate_pct", FED_RATE_PCT))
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

        cpi_start = float(sim.price_index)
        tail_start_q = max(1, quarters - 15)

        # Full-horizon accumulators
        annual_le_samples: List[float] = []
        bank_car_q: List[float] = []
        actual_rrr_q: List[float] = []
        fed_disc_k_q: List[float] = []
        ior_paid_k_q: List[float] = []
        real_ior_paid_k_q: List[float] = []
        corp_bond_stock_k_q: List[float] = []
        corp_bond_yield_q: List[float] = []
        corp_bonds_mod_share_q: List[float] = []
        tbill_yield_q: List[float] = []
        real_out_per_adult_q: List[float] = []
        tax_rev_to_gdp_q: List[float] = []
        unemp_rate_q: List[float] = []
        real_fdic_bailout_total_k = 0.0
        cum_corp_bond_defaults_k = 0.0

        # Final 4-year smoothing window (Y37..Y40)
        tail_real_out_per_adult: List[float] = []
        tail_capital_per_adult: List[float] = []
        tail_homeownership_pct: List[float] = []
        tail_nom_gdp_usd: List[float] = []
        tail_firm_loans_gdp: List[float] = []
        tail_mortgages_gdp: List[float] = []
        tail_corp_bonds_gdp: List[float] = []
        tail_priv_debt_gdp: List[float] = []
        tail_pub_debt_gdp: List[float] = []
        tail_bond_share_firm_debt: List[float] = []

        # Yearly trajectory accumulators (Seed 42)
        yearly_rows: List[Dict[str, Any]] = []
        yr_car: List[float] = []
        yr_rrr: List[float] = []
        yr_dw: List[float] = []
        yr_ior: List[float] = []
        yr_cb_gdp: List[float] = []
        yr_fl_gdp: List[float] = []
        yr_m_gdp: List[float] = []
        yr_pd_gdp: List[float] = []
        yr_pub_gdp: List[float] = []
        yr_bsh: List[float] = []
        yr_cby: List[float] = []
        yr_tby: List[float] = []
        yr_ry: List[float] = []
        yr_own: List[float] = []
        yr_fdic_real: float = 0.0
        yr_fails: int = 0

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
            n_kids = sum(len(c.dependents_qtrs) for c in alive_c)
            n_souls = len(alive_c) + n_kids

            cpi_now = max(1e-6, float(sim.price_index))
            cpi_fac = cpi_now / 100.0

            # Banking metrics
            car_now = float(state["bank_car_pct"])
            act_rrr_now = float(diag["actual_reserve_ratio_pct"])
            dw_k_now = float(diag.get("fed_discount_borrow_k", sim.ledger.get("Fed", "discount_loans") / 100_000.0))
            ior_k_now = float(diag.get("ior_paid_k", 0.0))
            fdic_k_now = float(diag.get("fdic_bailout_k", 0.0))
            real_fdic_q = fdic_k_now / cpi_fac
            real_fdic_bailout_total_k += real_fdic_q

            bank_car_q.append(car_now)
            actual_rrr_q.append(act_rrr_now)
            fed_disc_k_q.append(dw_k_now)
            ior_paid_k_q.append(ior_k_now)
            real_ior_paid_k_q.append(ior_k_now / cpi_fac)

            # Credit & bond metrics
            cb_k_now = float(diag["corp_bonds_k"])
            cby_now = float(diag["corp_bond_yield_pct"])
            tby_now = float(diag["tbill_yield_pct"])
            cb_mod_sh = float(diag.get("corp_bonds_mod_wealth_share_pct", 0.0))
            corp_bond_stock_k_q.append(cb_k_now)
            corp_bond_yield_q.append(cby_now)
            tbill_yield_q.append(tby_now)
            if cb_k_now > 0.01:
                corp_bonds_mod_share_q.append(cb_mod_sh)
            cum_corp_bond_defaults_k += float(diag.get("corp_bond_defaults_k", 0.0))

            # Output, GDP & labor
            q_real_out_usd = sim._q_real_out_base_cents / 100.0
            real_out_pa = q_real_out_usd / n_adults
            real_out_per_adult_q.append(real_out_pa)

            legal_vice_c = (
                (sim.last_vice_goods_rev_cents + sim.last_vice_serv_rev_cents)
                if (sim.enable_vice_markets and sim.vice_legal)
                else 0
            )
            q_nom_gdp_usd = max(
                1.0,
                (sim._q_nom_out_cents - sim._q_b2b_cents + sim._q_gov_wages_cents + sim.last_hh_service_cents + legal_vice_c)
                / 100.0,
            )
            q_tax_usd = sim._q_tax_total_cents / 100.0
            tax_rev_to_gdp_q.append(100.0 * q_tax_usd / q_nom_gdp_usd)

            labor_force = sum(
                1
                for c in alive_c
                if (not c.retired)
                and c.apprentice_in is None
                and (c.employed_at is not None or c.health >= 0.45)
            )
            unemp_rate_q.append(100.0 * int(state["unemployed"]) / max(1, labor_force))

            # Firm debt composition
            firms_list = list(sim.firms.values())
            firm_bk_loans_c = sum(-sim.ledger.get(f.fid, "loan_liab") for f in firms_list)
            firm_cb_c = sum(-sim.ledger.get(f.fid, "corp_bond_liab") for f in firms_list)
            tot_firm_debt_c = firm_bk_loans_c + firm_cb_c
            bsh_now = (100.0 * firm_cb_c / tot_firm_debt_c) if tot_firm_debt_c > 0 else 0.0

            fl_gdp_q = float(diag.get("firm_bank_loans_gdp_pct", 0.0))
            m_gdp_q = float(diag.get("mortgages_gdp_pct", 0.0))
            cb_gdp_q = float(diag.get("corp_bonds_gdp_pct", 0.0))
            priv_gdp_q = float(diag.get("priv_debt_gdp_pct", 0.0))
            pub_gdp_q = float(diag.get("pub_debt_gdp_pct", 0.0))
            own_q = float(diag["homeownership_pct"])

            if q % 4 == 0:
                le_yr = compute_period_life_expectancy_yrs(
                    alive_c,
                    med_frontier_tfp=float(state["med_frontier_tfp"]),
                    med_coverage=float(getattr(sim, "last_med_coverage", 1.0)),
                )
                annual_le_samples.append(le_yr)

            if record_yearly:
                yr_car.append(car_now)
                yr_rrr.append(act_rrr_now)
                yr_dw.append(dw_k_now)
                yr_ior.append(ior_k_now)
                yr_cb_gdp.append(cb_gdp_q)
                yr_fl_gdp.append(fl_gdp_q)
                yr_m_gdp.append(m_gdp_q)
                yr_pd_gdp.append(priv_gdp_q)
                yr_pub_gdp.append(pub_gdp_q)
                yr_bsh.append(bsh_now)
                yr_cby.append(cby_now)
                yr_tby.append(tby_now)
                yr_ry.append(real_out_pa)
                yr_own.append(own_q)
                yr_fdic_real += real_fdic_q
                yr_fails += int(diag.get("bank_failures", 0))
                if q % 4 == 0:
                    yearly_rows.append({
                        "year": q // 4,
                        "bank_failures_yr": yr_fails,
                        "bank_failures_cum": int(diag.get("bank_failures_cum", 0)),
                        "real_fdic_bailout_yr_k": round(yr_fdic_real, 2),
                        "bank_car_pct": round(statistics.mean(yr_car), 2),
                        "actual_rrr_pct": round(statistics.mean(yr_rrr), 2),
                        "fed_dw_k": round(statistics.mean(yr_dw), 2),
                        "ior_paid_k": round(statistics.mean(yr_ior), 2),
                        "firm_loans_gdp_pct": round(statistics.mean(yr_fl_gdp), 2),
                        "mortgages_gdp_pct": round(statistics.mean(yr_m_gdp), 2),
                        "corp_bonds_gdp_pct": round(statistics.mean(yr_cb_gdp), 2),
                        "priv_debt_gdp_pct": round(statistics.mean(yr_pd_gdp), 2),
                        "pub_debt_gdp_pct": round(statistics.mean(yr_pub_gdp), 2),
                        "bond_share_firm_debt_pct": round(statistics.mean(yr_bsh), 2),
                        "corp_bond_yield_pct": round(statistics.mean(yr_cby), 2),
                        "tbill_yield_pct": round(statistics.mean(yr_tby), 2),
                        "real_output_per_adult": round(statistics.mean(yr_ry), 2),
                        "mean_tfp": round(float(state["economy_mean_tfp"]), 4),
                        "cpi": round(cpi_now, 2),
                        "homeownership_pct": round(statistics.mean(yr_own), 2),
                        "souls": n_souls,
                    })
                    yr_car.clear()
                    yr_rrr.clear()
                    yr_dw.clear()
                    yr_ior.clear()
                    yr_cb_gdp.clear()
                    yr_fl_gdp.clear()
                    yr_m_gdp.clear()
                    yr_pd_gdp.clear()
                    yr_pub_gdp.clear()
                    yr_bsh.clear()
                    yr_cby.clear()
                    yr_tby.clear()
                    yr_ry.clear()
                    yr_own.clear()
                    yr_fdic_real = 0.0
                    yr_fails = 0

            if q >= tail_start_q:
                tail_real_out_per_adult.append(real_out_pa)
                tot_k_phys = sum(f.machinery + f.structures for f in firms_list)
                tail_capital_per_adult.append(tot_k_phys / n_adults)
                tail_homeownership_pct.append(own_q)
                tail_nom_gdp_usd.append(q_nom_gdp_usd)
                tail_firm_loans_gdp.append(fl_gdp_q)
                tail_mortgages_gdp.append(m_gdp_q)
                tail_corp_bonds_gdp.append(cb_gdp_q)
                tail_priv_debt_gdp.append(priv_gdp_q)
                tail_pub_debt_gdp.append(pub_gdp_q)
                tail_bond_share_firm_debt.append(bsh_now)

        # Terminal snapshot
        alive_end = [c for c in sim.citizens.values() if c.alive]
        souls_end = len(alive_end) + sum(len(c.dependents_qtrs) for c in alive_end)

        sum_cb_stock_k = sum(corp_bond_stock_k_q)
        bond_default_rate_pct = (
            100.0 * 4.0 * cum_corp_bond_defaults_k / sum_cb_stock_k
            if sum_cb_stock_k > 1e-6
            else 0.0
        )

        cpi_end = max(1e-6, float(sim.price_index))
        cpi_inflation_cagr_pct = 100.0 * ((cpi_end / max(1e-6, cpi_start)) ** (1.0 / (quarters / 4.0)) - 1.0)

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
        wealth_gini_end = compute_gini(net_worths_usd)

        metrics: Dict[str, Any] = {
            "grid": grid_name,
            "pay_ior": pay_ior,
            "reserve_req_pct": reserve_req_pct,
            "fed_backstop": fed_backstop,
            "top_tax_pct": top_tax_pct,
            "fed_rate_pct": fed_rate_pct,
            "world_seed": world_seed,
            "nat_seed": nat_seed,
            "quarters": quarters,
            "runtime_sec": round(time.perf_counter() - t0, 3),
            # Banking stability
            "bank_failures_total": int(last_diag["bank_failures_cum"]),
            "real_fdic_bailout_total_k": round(real_fdic_bailout_total_k, 2),
            "bank_car_avg_pct": round(statistics.mean(bank_car_q), 2),
            "actual_reserve_ratio_avg_pct": round(statistics.mean(actual_rrr_q), 2),
            "fed_discount_borrow_avg_k": round(statistics.mean(fed_disc_k_q), 2),
            "ior_paid_avg_k": round(statistics.mean(ior_paid_k_q), 2),
            "real_ior_paid_avg_k": round(statistics.mean(real_ior_paid_k_q), 2),
            # Credit & Bond Disintermediation (Y37..Y40 smoothed end ratios for exact GDP alignment)
            "firm_loans_to_gdp_end_pct": round(statistics.mean(tail_firm_loans_gdp), 2),
            "mortgages_to_gdp_end_pct": round(statistics.mean(tail_mortgages_gdp), 2),
            "corp_bonds_to_gdp_end_pct": round(statistics.mean(tail_corp_bonds_gdp), 2),
            "priv_debt_to_gdp_end_pct": round(statistics.mean(tail_priv_debt_gdp), 2),
            "bond_share_of_firm_debt_end_pct": round(statistics.mean(tail_bond_share_firm_debt), 2),
            "corp_bond_yield_avg_pct": round(statistics.mean(corp_bond_yield_q), 2),
            "bond_default_rate_pct": round(bond_default_rate_pct, 2),
            "corp_bonds_mod_wealth_share_avg_pct": (
                round(statistics.mean(corp_bonds_mod_share_q), 2) if corp_bonds_mod_share_q else 0.0
            ),
            # Real Economy & Welfare
            "real_output_per_adult_avg": round(statistics.mean(real_out_per_adult_q), 2),
            "real_output_per_adult_end": round(statistics.mean(tail_real_out_per_adult), 2),
            "mean_tfp_end": round(float(last_state["economy_mean_tfp"]), 4),
            "capital_per_adult_end": round(statistics.mean(tail_capital_per_adult), 3),
            "cpi_inflation_cagr_pct": round(cpi_inflation_cagr_pct, 3),
            "homeownership_end_pct": round(statistics.mean(tail_homeownership_pct), 2),
            "le_median_yrs": round(statistics.median(annual_le_samples), 2) if annual_le_samples else 0.0,
            "souls_end": int(souls_end),
            "pub_debt_to_gdp_end_pct": round(statistics.mean(tail_pub_debt_gdp), 2),
            "tbill_yield_avg_pct": round(statistics.mean(tbill_yield_q), 2),
            "wealth_gini_end": round(wealth_gini_end, 4),
            # Extra context
            "tax_rev_to_gdp_avg_pct": round(statistics.mean(tax_rev_to_gdp_q), 2),
            "unemployment_rate_avg_pct": round(statistics.mean(unemp_rate_q), 2),
            "sovereign_defaults_cum_k": round(float(last_diag.get("sovereign_defaults_cum_k", 0.0)), 2),
            "fed_monetized_cum_k": round(sim.cum_fed_monetized_cents / 100_000.0, 2),
            "tbills_banks_end_k": round(float(last_diag.get("tbills_banks_k", 0.0)), 2),
            "tbills_households_end_k": round(float(last_diag.get("tbills_households_k", 0.0)), 2),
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

        out: Dict[str, Any] = {"metrics": metrics}
        if record_yearly:
            out["yearly"] = yearly_rows
        return out

    except Exception as exc:
        return {
            "metrics": {
                "grid": grid_name,
                "pay_ior": pay_ior,
                "reserve_req_pct": reserve_req_pct,
                "fed_backstop": fed_backstop,
                "world_seed": world_seed,
                "quarters": quarters,
                "runtime_sec": round(time.perf_counter() - t0, 3),
                "crashed": True,
                "error": repr(exc),
                "max_sfc_drift_cents": -1,
                "nan_inf_count": 0,
                "zombie_bank_qtrs": 0,
                "ghost_zombie_qtrs": 0,
                "total_tx": 0,
            }
        }


def aggregate_cell(runs: List[Dict[str, Any]]) -> Dict[str, Any]:
    ok_runs = [r for r in runs if not r.get("crashed", False)]
    ref = runs[0]
    agg: Dict[str, Any] = {
        "grid": ref["grid"],
        "pay_ior": bool(ref["pay_ior"]),
        "reserve_req_pct": float(ref["reserve_req_pct"]),
        "fed_backstop": bool(ref["fed_backstop"]),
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
        vals = [float(r[k]) for r in ok_runs if k in r]
        if not vals:
            continue
        agg["mean"][k] = round(statistics.mean(vals), 4)
        agg["median"][k] = round(statistics.median(vals), 4)
        agg["std"][k] = round(statistics.stdev(vals), 4) if len(vals) >= 2 else 0.0
    return agg


def compute_grid_contrasts(runs: List[Dict[str, Any]], seeds: List[int]) -> Dict[str, Any]:
    """Computes matched-seed paired t-tests for IOR On - Off (by RRR & pooled) and RRR 80% - 0% / 50% - 0%."""
    by_key: Dict[Tuple[bool, float, int], Dict[str, Any]] = {
        (bool(r["pay_ior"]), float(r["reserve_req_pct"]), int(r["world_seed"])): r
        for r in runs
        if not r.get("crashed", False)
    }

    contrast_metrics = [
        "bank_failures_total",
        "real_fdic_bailout_total_k",
        "bank_car_avg_pct",
        "actual_reserve_ratio_avg_pct",
        "fed_discount_borrow_avg_k",
        "ior_paid_avg_k",
        "firm_loans_to_gdp_end_pct",
        "mortgages_to_gdp_end_pct",
        "corp_bonds_to_gdp_end_pct",
        "priv_debt_to_gdp_end_pct",
        "bond_share_of_firm_debt_end_pct",
        "corp_bond_yield_avg_pct",
        "bond_default_rate_pct",
        "corp_bonds_mod_wealth_share_avg_pct",
        "real_output_per_adult_avg",
        "real_output_per_adult_end",
        "mean_tfp_end",
        "capital_per_adult_end",
        "cpi_inflation_cagr_pct",
        "homeownership_end_pct",
        "le_median_yrs",
        "souls_end",
        "pub_debt_to_gdp_end_pct",
        "tbill_yield_avg_pct",
        "wealth_gini_end",
        "sovereign_defaults_cum_k",
    ]

    ior_on_minus_off_by_rrr: Dict[str, Dict[str, Any]] = {}
    for rrr in RRR_LEVELS:
        rk = f"rrr_{int(rrr)}"
        ior_on_minus_off_by_rrr[rk] = {}
        for m in contrast_metrics:
            diffs = []
            for s in seeds:
                r_on = by_key.get((True, rrr, s))
                r_off = by_key.get((False, rrr, s))
                if r_on and r_off:
                    diffs.append(float(r_on[m]) - float(r_off[m]))
            ior_on_minus_off_by_rrr[rk][m] = paired_ttest(diffs)

    # Pooled IOR On - Off across all RRR levels (and high-RRR >= 25% slice)
    ior_on_minus_off_pooled: Dict[str, Any] = {}
    ior_on_minus_off_high_rrr: Dict[str, Any] = {}
    for m in contrast_metrics:
        all_diffs = []
        hi_diffs = []
        for rrr in RRR_LEVELS:
            for s in seeds:
                r_on = by_key.get((True, rrr, s))
                r_off = by_key.get((False, rrr, s))
                if r_on and r_off:
                    d = float(r_on[m]) - float(r_off[m])
                    all_diffs.append(d)
                    if rrr >= 25.0:
                        hi_diffs.append(d)
        ior_on_minus_off_pooled[m] = paired_ttest(all_diffs)
        ior_on_minus_off_high_rrr[m] = paired_ttest(hi_diffs)

    rrr80_minus_rrr0_by_ior: Dict[str, Dict[str, Any]] = {}
    rrr50_minus_rrr0_by_ior: Dict[str, Dict[str, Any]] = {}
    for ior in IOR_LEVELS:
        ik = "ior_on" if ior else "ior_off"
        rrr80_minus_rrr0_by_ior[ik] = {}
        rrr50_minus_rrr0_by_ior[ik] = {}
        for m in contrast_metrics:
            d80, d50 = [], []
            for s in seeds:
                r0 = by_key.get((ior, 0.0, s))
                r50 = by_key.get((ior, 50.0, s))
                r80 = by_key.get((ior, 80.0, s))
                if r80 and r0:
                    d80.append(float(r80[m]) - float(r0[m]))
                if r50 and r0:
                    d50.append(float(r50[m]) - float(r0[m]))
            rrr80_minus_rrr0_by_ior[ik][m] = paired_ttest(d80)
            rrr50_minus_rrr0_by_ior[ik][m] = paired_ttest(d50)

    return {
        "ior_on_minus_off_by_rrr": ior_on_minus_off_by_rrr,
        "ior_on_minus_off_pooled": ior_on_minus_off_pooled,
        "ior_on_minus_off_high_rrr_ge25": ior_on_minus_off_high_rrr,
        "rrr80_minus_rrr0_by_ior": rrr80_minus_rrr0_by_ior,
        "rrr50_minus_rrr0_by_ior": rrr50_minus_rrr0_by_ior,
    }


def print_grid_summary(title: str, cells: List[Dict[str, Any]], contrasts: Dict[str, Any]) -> None:
    print(f"\n{'=' * 116}")
    print(title)
    print("=" * 116)
    print(
        f"{'IOR':>4} | {'RRR':>4} | {'Fail':>5} {'FDIC$k':>7} {'CAR%':>5} {'ActRR':>5} {'DW$k':>6} {'IOR$k':>6} | "
        f"{'FL%Y':>5} {'M%Y':>5} {'CB%Y':>5} {'BSh%':>5} {'CBY%':>5} {'BDf%':>5} | "
        f"{'Y/Ad':>6} {'TFP':>5} {'CPI%':>5} {'Own%':>5} {'PubD':>5} {'TBY%':>5}"
    )
    print("-" * 116)
    for c in cells:
        m = c["mean"]
        ior_lbl = "ON" if c["pay_ior"] else "OFF"
        print(
            f"{ior_lbl:>4} | {c['reserve_req_pct']:>3.0f}% | "
            f"{m['bank_failures_total']:>5.2f} {m['real_fdic_bailout_total_k']:>7.1f} "
            f"{m['bank_car_avg_pct']:>5.1f} {m['actual_reserve_ratio_avg_pct']:>5.1f} "
            f"{m['fed_discount_borrow_avg_k']:>6.1f} {m['ior_paid_avg_k']:>6.1f} | "
            f"{m['firm_loans_to_gdp_end_pct']:>5.1f} {m['mortgages_to_gdp_end_pct']:>5.1f} "
            f"{m['corp_bonds_to_gdp_end_pct']:>5.1f} {m['bond_share_of_firm_debt_end_pct']:>5.1f} "
            f"{m['corp_bond_yield_avg_pct']:>5.2f} {m['bond_default_rate_pct']:>5.2f} | "
            f"{m['real_output_per_adult_avg']:>6.1f} {m['mean_tfp_end']:>5.3f} "
            f"{m['cpi_inflation_cagr_pct']:>5.2f} {m['homeownership_end_pct']:>5.1f} "
            f"{m['pub_debt_to_gdp_end_pct']:>5.1f} {m['tbill_yield_avg_pct']:>5.2f}"
        )

    print("\n--- Paired t-tests: IOR On - Off (Pooled across RRR) ---")
    for mk in ("bank_failures_total", "real_fdic_bailout_total_k", "bank_car_avg_pct", "corp_bonds_to_gdp_end_pct", "bond_share_of_firm_debt_end_pct", "real_output_per_adult_avg", "cpi_inflation_cagr_pct", "pub_debt_to_gdp_end_pct"):
        st = contrasts["ior_on_minus_off_pooled"][mk]
        print(f"  {mk:<34}: diff={st['mean_diff']:+8.3f} (sd={st['std_diff']:7.3f}) t={st['t_stat']:+6.2f} (df={st['df']:2d}, p={st['p_value']:.4f})")

    print("\n--- Paired t-tests: RRR 80% - 0% (IOR Off vs IOR On) ---")
    for ik in ("ior_off", "ior_on"):
        print(f"  [{ik.upper()}]")
        for mk in ("bank_failures_total", "real_fdic_bailout_total_k", "firm_loans_to_gdp_end_pct", "corp_bonds_to_gdp_end_pct", "bond_share_of_firm_debt_end_pct", "real_output_per_adult_avg", "cpi_inflation_cagr_pct"):
            st = contrasts["rrr80_minus_rrr0_by_ior"][ik][mk]
            print(f"    {mk:<32}: diff={st['mean_diff']:+8.3f} (sd={st['std_diff']:7.3f}) t={st['t_stat']:+6.2f} (df={st['df']:2d}, p={st['p_value']:.4f})")


def main() -> None:
    parser = argparse.ArgumentParser(description="Experiment 1: Paired IOR (Off/On) x Reserve Requirement (0..80%)")
    parser.add_argument("--workers", type=int, default=10, help="Max worker processes (default: 10)")
    parser.add_argument("--years", type=int, default=HORIZON_YEARS, help="Horizon in years (default: 40)")
    parser.add_argument("--out-json", type=str, default="results/exp1_ior_rrr.json")
    args = parser.parse_args()

    quarters = args.years * 4
    max_workers = max(1, min(args.workers, os.cpu_count() or 10))

    specs: List[Dict[str, Any]] = []
    # Primary Paired Grid: 50 worlds (fed_backstop=True Option C, 5 seeds)
    for ior in IOR_LEVELS:
        for rrr in RRR_LEVELS:
            for seed in PRIMARY_SEEDS:
                specs.append({
                    "grid": "primary_optc",
                    "pay_ior": ior,
                    "reserve_req_pct": rrr,
                    "fed_backstop": True,
                    "top_tax_pct": TOP_TAX_PCT,
                    "fed_rate_pct": FED_RATE_PCT,
                    "world_seed": seed,
                    "nat_seed": 90_000 + seed,
                    "quarters": quarters,
                    "record_yearly": (seed == 42),
                })

    # Secondary Verification Slice: 30 worlds (fed_backstop=False No Backstop, 3 seeds)
    for ior in IOR_LEVELS:
        for rrr in RRR_LEVELS:
            for seed in SECONDARY_SEEDS:
                specs.append({
                    "grid": "secondary_nobackstop",
                    "pay_ior": ior,
                    "reserve_req_pct": rrr,
                    "fed_backstop": False,
                    "top_tax_pct": TOP_TAX_PCT,
                    "fed_rate_pct": FED_RATE_PCT,
                    "world_seed": seed,
                    "nat_seed": 90_000 + seed,
                    "quarters": quarters,
                    "record_yearly": (seed == 42),
                })

    print(
        f"Starting Experiment 1 (IOR Off/On x RRR 0/10/25/50/80%): {len(specs)} worlds x {quarters}q "
        f"({len(specs) * quarters:,} total quarters) | Tax={TOP_TAX_PCT}% Fed={FED_RATE_PCT}% | workers={max_workers}",
        flush=True,
    )
    t0 = time.perf_counter()
    world_metrics: List[Dict[str, Any]] = []
    seed42_primary: Dict[str, List[Dict[str, Any]]] = {}
    seed42_secondary: Dict[str, List[Dict[str, Any]]] = {}

    with ProcessPoolExecutor(max_workers=max_workers) as pool:
        for idx, res in enumerate(pool.map(run_ior_rrr_world, specs, chunksize=1), start=1):
            m = res["metrics"]
            world_metrics.append(m)
            if "yearly" in res:
                key = f"{'ior_on' if m['pay_ior'] else 'ior_off'}_rrr{int(m['reserve_req_pct'])}"
                if m["grid"] == "primary_optc":
                    seed42_primary[key] = res["yearly"]
                else:
                    seed42_secondary[key] = res["yearly"]
            status = "CRASH" if m["crashed"] else "OK"
            if m["crashed"]:
                info = f"err={m['error']}"
            else:
                info = (
                    f"tx={m['total_tx']:,} drift={m['max_sfc_drift_cents']}c nan={m['nan_inf_count']} | "
                    f"Fail={m['bank_failures_total']:>2d} FDIC=${m['real_fdic_bailout_total_k']:>5.1f}k "
                    f"CAR={m['bank_car_avg_pct']:>4.1f}% ActRR={m['actual_reserve_ratio_avg_pct']:>4.1f}% "
                    f"IOR=${m['ior_paid_avg_k']:>4.1f}k | "
                    f"FL={m['firm_loans_to_gdp_end_pct']:>4.1f}% CB={m['corp_bonds_to_gdp_end_pct']:>4.1f}% "
                    f"BSh={m['bond_share_of_firm_debt_end_pct']:>4.1f}% Y/Ad={m['real_output_per_adult_avg']:>5.1f} "
                    f"CPI={m['cpi_inflation_cagr_pct']:>4.2f}%"
                )
            grid_tag = "OPT_C" if m["grid"] == "primary_optc" else "NO_BS"
            ior_tag = "IOR=1" if m["pay_ior"] else "IOR=0"
            print(
                f"[{idx:>2}/{len(specs)}] {status} {grid_tag} {ior_tag} RRR={m['reserve_req_pct']:>2.0f}% "
                f"seed={m['world_seed']:<3} ({m['runtime_sec']:>4.1f}s) | {info}",
                flush=True,
            )

    runtime_sec = round(time.perf_counter() - t0, 2)
    total_crashes = sum(1 for r in world_metrics if r["crashed"])
    total_nan_inf = sum(int(r.get("nan_inf_count", 0)) for r in world_metrics)
    total_zombies = sum(int(r.get("zombie_bank_qtrs", 0)) for r in world_metrics)
    total_ghost = sum(int(r.get("ghost_zombie_qtrs", 0)) for r in world_metrics)
    max_drift = max((int(r.get("max_sfc_drift_cents", 0)) for r in world_metrics if not r["crashed"]), default=-1)
    total_tx = sum(int(r.get("total_tx", 0)) for r in world_metrics)

    prim_runs = [r for r in world_metrics if r["grid"] == "primary_optc"]
    sec_runs = [r for r in world_metrics if r["grid"] == "secondary_nobackstop"]

    prim_cells = [
        aggregate_cell([r for r in prim_runs if bool(r["pay_ior"]) == ior and float(r["reserve_req_pct"]) == rrr])
        for ior in IOR_LEVELS
        for rrr in RRR_LEVELS
    ]
    sec_cells = [
        aggregate_cell([r for r in sec_runs if bool(r["pay_ior"]) == ior and float(r["reserve_req_pct"]) == rrr])
        for ior in IOR_LEVELS
        for rrr in RRR_LEVELS
    ]

    prim_contrasts = compute_grid_contrasts(prim_runs, PRIMARY_SEEDS)
    sec_contrasts = compute_grid_contrasts(sec_runs, SECONDARY_SEEDS)

    print_grid_summary(
        f"PRIMARY PAIRED GRID — Option C (fed_backstop=True, 5 seeds, {args.years}y)",
        prim_cells,
        prim_contrasts,
    )
    print_grid_summary(
        f"SECONDARY VERIFICATION SLICE — No Backstop (fed_backstop=False, 3 seeds, {args.years}y)",
        sec_cells,
        sec_contrasts,
    )

    payload: Dict[str, Any] = {
        "meta": {
            "experiment": "exp1_ior_rrr",
            "simulator": "ControllableMacroEconomyV53",
            "horizon_years": args.years,
            "horizon_quarters": quarters,
            "top_tax_pct": TOP_TAX_PCT,
            "fed_rate_pct": FED_RATE_PCT,
            "coupled_spending": True,
            "market_clearing_treasury": True,
            "enable_vice_markets": True,
            "vice_legal": False,
            "ior_levels": IOR_LEVELS,
            "rrr_levels": RRR_LEVELS,
            "primary_seeds": PRIMARY_SEEDS,
            "secondary_seeds": SECONDARY_SEEDS,
            "total_worlds": len(world_metrics),
            "total_crashes": total_crashes,
            "total_nan_inf": total_nan_inf,
            "total_zombie_bank_qtrs": total_zombies,
            "total_ghost_zombie_qtrs": total_ghost,
            "max_sfc_drift_cents": max_drift,
            "total_tx": total_tx,
            "runtime_sec": runtime_sec,
        },
        "primary_optc": {
            "cells": prim_cells,
            "contrasts": prim_contrasts,
            "seed42_yearly": seed42_primary,
        },
        "secondary_nobackstop": {
            "cells": sec_cells,
            "contrasts": sec_contrasts,
            "seed42_yearly": seed42_secondary,
        },
        "worlds": world_metrics,
    }

    out_p = Path(args.out_json)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(
        f"\nCOMPLETE in {runtime_sec:.1f}s | Worlds={len(world_metrics)} | Crashes={total_crashes} | "
        f"NaN/Inf={total_nan_inf} | Zombies={total_zombies} | GhostZ={total_ghost} | "
        f"MaxDrift=${max_drift / 100.0:.2f} | TotalTx={total_tx:,} -> {out_p}",
        flush=True,
    )
    if total_crashes > 0 or total_nan_inf > 0 or max_drift != 0:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
