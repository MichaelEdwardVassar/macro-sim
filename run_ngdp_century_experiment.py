"""
run_ngdp_century_experiment.py
Experiment 4 — 100-Year (400-Quarter) NGDP Targeting & Monetary Policy Regime Century Experiment.

Design (60 paired 100-year worlds = 24,000 quarters across 3 matched seeds [101, 202, 303]):
  Common baseline across all 60 worlds:
    market_clearing_treasury=True, coupled_spending=True, reserve_req_pct=10.0,
    enable_vice_markets=True, vice_legal=False, nat_seed = 90000 + world_seed.

  Block A (36 worlds) — NGDP Level Targeting x Tax Regime Matrix (pay_ior=False, fed_backstop=False):
    - monetary_regime = "ngdp_level"
    - monetary_target_pct in [2.0, 4.0, 6.0, 8.0]
    - top_tax_pct in [15.0, 35.0, 55.0]
    - 12 cells x 3 seeds = 36 worlds

  Block B (6 worlds) — Fiscal Dominance Collision (Tax = 15%, fed_backstop=True Option C, pay_ior=False):
    - monetary_regime = "ngdp_level"
    - monetary_target_pct in [4.0, 8.0]
    - 2 cells x 3 seeds = 6 worlds (paired directly against Block A Tax=15% NoBackstop)

  Block C (12 worlds) — 5-Way Century Regime Horse Race (Tax = 35%, fed_backstop=False, pay_ior=False):
    - fixed_rate (Fed = 4.5%, default OFF baseline) — 3 worlds
    - ngdp_growth (4.0%/yr) — 3 worlds
    - taylor_rule (2.0%/yr CPI target) — 3 worlds
    - base_money_growth (4.0%/yr Friedman k%) — 3 worlds
    - (Paired directly against Block A ngdp_level 4.0% @ Tax=35% on exact same 3 seeds!)

  Block D (6 worlds) — Century IOR Interaction under ngdp_level 4.0% (Tax = 35%, fed_backstop=False):
    - pay_ior=True, sterilize_ior=False (unsterilized IOR) — 3 worlds
    - pay_ior=True, sterilize_ior=True  (Treasury-sterilized IOR) — 3 worlds
    - (Paired directly against Block A ngdp_level 4.0% @ Tax=35%, pay_ior=False on exact same 3 seeds!)

Outputs full structured JSON (with 400-quarter mean & per-seed trajectories + exact paired t-tests)
-> results/exp4_ngdp_century.json.

Usage:
  .venv/bin/python run_ngdp_century_experiment.py
  .venv/bin/python run_ngdp_century_experiment.py --workers 12 --out-json results/exp4_ngdp_century.json
  .venv/bin/python run_ngdp_century_experiment.py --smoke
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


NGDP_TARGETS: List[float] = [2.0, 4.0, 6.0, 8.0]
TAX_LEVELS: List[float] = [15.0, 35.0, 55.0]
MATCHED_SEEDS: List[int] = [101, 202, 303]
RESERVE_REQ_PCT: float = 10.0
INIT_FED_RATE_PCT: float = 4.5
HORIZON_YEARS: int = 100
HORIZON_QUARTERS: int = HORIZON_YEARS * 4

METRIC_KEYS: List[str] = [
    # Nominal & Monetary Tracking
    "ngdp_cagr_pct",
    "ngdp_log_gap_mean_pct",
    "ngdp_log_gap_rms_pct",
    "ngdp_log_gap_end_pct",
    "ngdp_gap_mean_pct",
    "ngdp_gap_end_pct",
    "ngdp_yoy_mean_pct",
    "ngdp_yoy_std_pct",
    "cpi_inflation_cagr_pct",
    "cpi_yoy_std_pct",
    "cpi_end",
    "policy_rate_avg_pct",
    "policy_rate_std_pct",
    "policy_rate_max_pct",
    "policy_rate_end_pct",
    "zlb_quarters",
    "omo_quarters",
    "real_fed_omo_cum_k",
    "base_money_cagr_pct",
    "base_money_log_gap_rms_pct",
    "tbill_yield_avg_pct",
    "corp_bond_yield_avg_pct",
    "ior_paid_avg_k",
    "real_ior_paid_avg_k",
    "real_ior_sterilized_cum_k",
    "ior_sterilized_share_pct",
    # Fiscal & Sovereign Collision
    "pub_debt_gdp_avg_pct",
    "pub_debt_gdp_end_pct",
    "debt_service_to_tax_avg_pct",
    "debt_service_to_tax_end_pct",
    "fed_monetized_share_pct",
    "real_fed_monetized_cum_k",
    "sovereign_defaults_cum_k",
    "real_sovereign_defaults_cum_k",
    "sovereign_default_qtrs",
    "austerity_quarters",
    "tax_rev_gdp_avg_pct",
    "real_ubi_per_adult_avg",
    # Banking & Credit
    "bank_failures_total",
    "real_fdic_bailout_total_k",
    "bank_car_avg_pct",
    "actual_reserve_ratio_avg_pct",
    "priv_debt_gdp_end_pct",
    "bond_share_of_firm_debt_end_pct",
    # Real Economy, Volatility, Welfare & Inequality
    "real_output_per_adult_avg",
    "real_output_per_adult_end",
    "real_output_yoy_std_pct",
    "real_consumption_per_adult_end",
    "mean_tfp_end",
    "med_frontier_tfp_end",
    "capital_per_adult_end",
    "unemp_rate_avg_pct",
    "unemp_rate_std_pct",
    "unemp_rate_end_pct",
    "le_median_yrs",
    "le_end_yrs",
    "souls_end",
    "pop_growth_pct",
    "famine_quarters",
    "homeownership_end_pct",
    "real_house_price_end",
    "wealth_gini_end",
    "top1_wealth_share_end_pct",
    "crime_incidents_total",
    "addicted_adults_avg_pct",
    # Integrity
    "total_tx",
    "max_sfc_drift_cents",
    "nan_inf_count",
    "zombie_bank_qtrs",
    "ghost_zombie_qtrs",
]

STAT_METRICS: List[str] = [
    "ngdp_cagr_pct",
    "ngdp_log_gap_mean_pct",
    "ngdp_log_gap_rms_pct",
    "ngdp_log_gap_end_pct",
    "ngdp_yoy_std_pct",
    "cpi_inflation_cagr_pct",
    "cpi_yoy_std_pct",
    "policy_rate_avg_pct",
    "policy_rate_std_pct",
    "policy_rate_max_pct",
    "zlb_quarters",
    "omo_quarters",
    "base_money_cagr_pct",
    "base_money_log_gap_rms_pct",
    "tbill_yield_avg_pct",
    "real_ior_paid_avg_k",
    "pub_debt_gdp_end_pct",
    "debt_service_to_tax_avg_pct",
    "fed_monetized_share_pct",
    "real_sovereign_defaults_cum_k",
    "sovereign_default_qtrs",
    "austerity_quarters",
    "real_ubi_per_adult_avg",
    "bank_failures_total",
    "real_fdic_bailout_total_k",
    "bank_car_avg_pct",
    "priv_debt_gdp_end_pct",
    "real_output_per_adult_avg",
    "real_output_per_adult_end",
    "real_output_yoy_std_pct",
    "mean_tfp_end",
    "unemp_rate_avg_pct",
    "unemp_rate_std_pct",
    "le_median_yrs",
    "le_end_yrs",
    "souls_end",
    "famine_quarters",
    "homeownership_end_pct",
    "wealth_gini_end",
]

TRAJ_FIELDS: List[str] = [
    "ngdp_ann_k",
    "ngdp_target_ann_k",
    "ngdp_log_gap_pct",
    "ngdp_yoy_pct",
    "policy_rate_pct",
    "cpi",
    "cpi_yoy_pct",
    "real_out_pa",
    "unemp_pct",
    "pub_debt_gdp_pct",
    "base_money_k",
    "base_money_target_k",
    "real_omo_k",
    "real_ior_k",
    "bank_failures_cum",
    "souls",
    "mean_tfp",
]


def _safe_float(x: float, cap: float = 1e15) -> float:
    if math.isnan(x):
        return 0.0
    if math.isinf(x):
        return cap if x > 0 else -cap
    return max(-cap, min(cap, x))


def run_century_world(spec: Dict[str, Any]) -> Dict[str, Any]:
    cell_id = str(spec["cell_id"])
    block = str(spec["block"])
    monetary_regime = str(spec["monetary_regime"])
    monetary_target_pct = float(spec["monetary_target_pct"])
    init_fed_pct = float(spec.get("init_fed_pct", INIT_FED_RATE_PCT))
    top_tax_pct = float(spec["top_tax_pct"])
    fed_backstop = bool(spec["fed_backstop"])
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
            init_reserve_req_pct=RESERVE_REQ_PCT,
            init_gov_spend_mult=1.0,
            market_clearing_treasury=True,
            coupled_spending=True,
            fed_backstop=fed_backstop,
            enable_vice_markets=True,
            vice_legal=False,
            pay_ior=pay_ior,
            monetary_regime=monetary_regime,
            monetary_target_pct=monetary_target_pct,
            sterilize_ior=sterilize_ior,
        )
        sim.set_manual_policy(
            fed_rate_pct=init_fed_pct,
            top_tax_pct=top_tax_pct,
            reserve_req_pct=RESERVE_REQ_PCT,
            gov_spend_mult=1.0,
            market_clearing_treasury=True,
            coupled_spending=True,
            fed_backstop=fed_backstop,
            enable_vice_markets=True,
            vice_legal=False,
            pay_ior=pay_ior,
            monetary_regime=monetary_regime,
            monetary_target_pct=monetary_target_pct,
            sterilize_ior=sterilize_ior,
        )

        init_alive = [c for c in sim.citizens.values() if c.alive]
        souls_start = len(init_alive) + sum(len(c.dependents_qtrs) for c in init_alive)
        cpi_start = max(1e-6, float(sim.price_index))
        tail_start_q = max(1, quarters - 15)

        # Accumulators
        ngdp_log_gaps_pct: List[float] = []
        ngdp_gaps_pct: List[float] = []
        ngdp_yoy_l: List[float] = []
        bm_log_gaps_pct: List[float] = []
        cpi_hist: List[float] = [cpi_start]
        cpi_yoy_l: List[float] = []
        real_out_pa_hist: List[float] = []
        real_out_yoy_l: List[float] = []

        pol_rate_q: List[float] = []
        tbill_yield_q: List[float] = []
        corp_bond_yield_q: List[float] = []
        pub_debt_gdp_q: List[float] = []
        tbill_int_k_q: List[float] = []
        tax_rev_k_q: List[float] = []
        tax_rev_gdp_q: List[float] = []
        ior_paid_k_q: List[float] = []
        real_ior_paid_k_q: List[float] = []
        real_ior_steril_cum_k = 0.0
        ior_paid_cum_cents = 0
        ior_steril_cum_cents = 0
        real_omo_cum_k = 0.0
        real_fed_mon_cum_k = 0.0
        real_sov_def_cum_k = 0.0
        real_fdic_cum_k = 0.0
        real_ubi_pa_q: List[float] = []
        austerity_quarters = 0
        zlb_quarters = 0
        omo_quarters = 0

        bank_car_q: List[float] = []
        actual_rrr_q: List[float] = []
        real_out_pa_q: List[float] = []
        unemp_rate_q: List[float] = []
        annual_le_samples: List[float] = []
        famine_quarters = 0
        addicted_pct_q: List[float] = []
        crime_incidents_total = 0

        # Tail smoothing (final 16 quarters = Y97..Y100)
        tail_pol_rate: List[float] = []
        tail_pub_debt_gdp: List[float] = []
        tail_priv_debt_gdp: List[float] = []
        tail_bsh: List[float] = []
        tail_tb_int_k: List[float] = []
        tail_tax_k: List[float] = []
        tail_real_out_pa: List[float] = []
        tail_real_cons_pa: List[float] = []
        tail_capital_pa: List[float] = []
        tail_unemp: List[float] = []
        tail_own: List[float] = []
        tail_rhp: List[float] = []

        ngdp_q4_k = 0.0
        bm_q4_k = 0.0

        traj: Dict[str, List[float]] = {k: [] for k in TRAJ_FIELDS}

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
            cpi_hist.append(cpi_now)
            cpi_yoy_now = (
                ((cpi_hist[-1] / max(1e-6, cpi_hist[-5])) - 1.0) * 100.0
                if len(cpi_hist) >= 5
                else float(state["inflation_ann_pct"])
            )

            ngdp_k_now = float(diag["ngdp_ann_k"])
            ngdp_tgt_k_now = float(diag["ngdp_target_ann_k"])
            log_gap_now = 100.0 * float(sim._last_ngdp_gap_log)
            bm_log_gap_now = 100.0 * float(sim._last_base_money_gap_log)
            if q == 4:
                ngdp_q4_k = max(1e-6, ngdp_k_now)
                bm_q4_k = max(1e-6, float(diag["base_money_k"]))
            if q >= 8:
                ngdp_log_gaps_pct.append(log_gap_now)
                ngdp_gaps_pct.append(_safe_float(float(diag["ngdp_gap_pct"]), cap=1e6))
                ngdp_yoy_l.append(_safe_float(float(diag["ngdp_yoy_pct"]), cap=1e4))
                bm_log_gaps_pct.append(bm_log_gap_now)
                cpi_yoy_l.append(_safe_float(cpi_yoy_now, cap=1e4))

            pr_now = float(diag["policy_rate_pct"])
            pol_rate_q.append(pr_now)
            if pr_now <= 0.25:
                zlb_quarters += 1
            omo_c = int(diag.get("fed_omo_cents", 0))
            if omo_c != 0:
                omo_quarters += 1
            real_omo_q = (omo_c / 100_000.0) / cpi_fac
            real_omo_cum_k += real_omo_q

            tby_now = float(diag["tbill_yield_pct"])
            cby_now = float(diag["corp_bond_yield_pct"])
            tbill_yield_q.append(tby_now)
            corp_bond_yield_q.append(cby_now)

            ior_k_now = float(diag.get("ior_paid_k", 0.0))
            real_ior_q = ior_k_now / cpi_fac
            ior_paid_k_q.append(ior_k_now)
            real_ior_paid_k_q.append(real_ior_q)
            ior_paid_cum_cents += int(sim.last_ior_paid_cents)
            sior_c = int(diag.get("ior_sterilized_cents", 0))
            ior_steril_cum_cents += sior_c
            real_ior_steril_cum_k += (sior_c / 100_000.0) / cpi_fac

            pub_gdp_now = float(diag["pub_debt_gdp_pct"])
            priv_gdp_now = float(diag["priv_debt_gdp_pct"])
            pub_debt_gdp_q.append(pub_gdp_now)
            tb_int_k = float(diag["tbill_interest_k"])
            tax_k = float(diag["tax_rev_k"])
            tbill_int_k_q.append(tb_int_k)
            tax_rev_k_q.append(tax_k)
            tax_rev_gdp_q.append(float(diag["tax_rev_gdp_pct"]))
            real_ubi_pa_q.append(float(diag.get("ubi_per_adult_usd", 0.0)) / cpi_fac)
            real_fed_mon_cum_k += float(diag.get("fed_monetized_k", 0.0)) / cpi_fac
            real_sov_def_cum_k += float(diag.get("sovereign_defaults_k", 0.0)) / cpi_fac
            real_fdic_cum_k += float(diag.get("fdic_bailout_k", 0.0)) / cpi_fac
            if float(diag.get("treasury_austerity_mult", 1.0)) < 0.99:
                austerity_quarters += 1

            bank_car_q.append(float(state["bank_car_pct"]))
            actual_rrr_q.append(float(diag["actual_reserve_ratio_pct"]))

            real_out_pa = (sim._q_real_out_base_cents / 100.0) / n_adults
            real_out_pa_q.append(real_out_pa)
            real_out_pa_hist.append(real_out_pa)
            if len(real_out_pa_hist) >= 8:
                r_now_4 = sum(real_out_pa_hist[-4:])
                r_prev_4 = sum(real_out_pa_hist[-8:-4])
                if r_prev_4 > 1e-6:
                    real_out_yoy_l.append(((r_now_4 / r_prev_4) - 1.0) * 100.0)

            labor_force = sum(
                1
                for c in alive_c
                if (not c.retired)
                and c.apprentice_in is None
                and (c.employed_at is not None or c.health >= 0.45)
            )
            u_rate = 100.0 * int(state["unemployed"]) / max(1, labor_force)
            unemp_rate_q.append(u_rate)

            mean_nutr = sum(c.nutrition for c in alive_c) / n_adults if alive_c else 0.0
            if mean_nutr < 0.85:
                famine_quarters += 1
            addicted_pct_q.append(float(diag.get("addicted_adults_pct", 0.0)))
            crime_incidents_total += int(diag.get("crime_incidents", 0))

            if q % 4 == 0:
                if alive_c:
                    le_yr = compute_period_life_expectancy_yrs(
                        alive_c,
                        med_frontier_tfp=float(state["med_frontier_tfp"]),
                        med_coverage=float(getattr(sim, "last_med_coverage", 1.0)),
                    )
                else:
                    le_yr = 18.0
                annual_le_samples.append(le_yr)

            # Quarterly trajectory capture (all 400 quarters)
            traj["ngdp_ann_k"].append(round(_safe_float(ngdp_k_now, cap=1e12), 2))
            traj["ngdp_target_ann_k"].append(round(_safe_float(ngdp_tgt_k_now, cap=1e12), 2))
            traj["ngdp_log_gap_pct"].append(round(_safe_float(log_gap_now, cap=1e5), 2))
            traj["ngdp_yoy_pct"].append(round(_safe_float(float(diag["ngdp_yoy_pct"]), cap=1e4), 2))
            traj["policy_rate_pct"].append(round(_safe_float(pr_now, cap=1e4), 2))
            traj["cpi"].append(round(_safe_float(cpi_now, cap=1e12), 2))
            traj["cpi_yoy_pct"].append(round(_safe_float(cpi_yoy_now, cap=1e4), 2))
            traj["real_out_pa"].append(round(real_out_pa, 2))
            traj["unemp_pct"].append(round(u_rate, 2))
            traj["pub_debt_gdp_pct"].append(round(_safe_float(pub_gdp_now, cap=1e5), 2))
            traj["base_money_k"].append(round(_safe_float(float(diag["base_money_k"]), cap=1e12), 2))
            traj["base_money_target_k"].append(round(_safe_float(float(diag["base_money_target_k"]), cap=1e12), 2))
            traj["real_omo_k"].append(round(_safe_float(real_omo_q, cap=1e9), 2))
            traj["real_ior_k"].append(round(_safe_float(real_ior_q, cap=1e9), 2))
            traj["bank_failures_cum"].append(int(diag["bank_failures_cum"]))
            traj["souls"].append(int(n_souls))
            traj["mean_tfp"].append(round(float(state["economy_mean_tfp"]), 4))

            if q >= tail_start_q:
                unsk_w = max(1.0, float(sim._guild_weighted_wage("UNSKILLED")))
                firms_l = list(sim.firms.values())
                f_bk = sum(-sim.ledger.get(f.fid, "loan_liab") for f in firms_l)
                f_cb = sum(-sim.ledger.get(f.fid, "corp_bond_liab") for f in firms_l)
                bsh_now = (100.0 * f_cb / (f_bk + f_cb)) if (f_bk + f_cb) > 0 else 0.0
                tail_pol_rate.append(pr_now)
                tail_pub_debt_gdp.append(pub_gdp_now)
                tail_priv_debt_gdp.append(priv_gdp_now)
                tail_bsh.append(bsh_now)
                tail_tb_int_k.append(tb_int_k)
                tail_tax_k.append(tax_k)
                tail_real_out_pa.append(real_out_pa)
                tail_real_cons_pa.append((sim._q_hh_cons_real_base_cents / 100.0) / n_adults)
                tail_capital_pa.append(sum(f.machinery + f.structures for f in firms_l) / n_adults)
                tail_unemp.append(u_rate)
                tail_own.append(float(diag["homeownership_pct"]))
                tail_rhp.append(sim.house_price_cents / unsk_w)

        alive_end = [c for c in sim.citizens.values() if c.alive]
        souls_end = len(alive_end) + sum(len(c.dependents_qtrs) for c in alive_end)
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
        bm_end_k = max(1e-6, float(last_diag["base_money_k"]))
        bm_cagr_pct = (
            100.0 * ((bm_end_k / bm_q4_k) ** (1.0 / yrs_from_q4) - 1.0)
            if bm_q4_k > 0.0
            else 0.0
        )

        ngdp_log_gap_rms = (
            math.sqrt(sum(g * g for g in ngdp_log_gaps_pct) / len(ngdp_log_gaps_pct))
            if ngdp_log_gaps_pct
            else 0.0
        )
        bm_log_gap_rms = (
            math.sqrt(sum(g * g for g in bm_log_gaps_pct) / len(bm_log_gaps_pct))
            if bm_log_gaps_pct
            else 0.0
        )

        tot_fin_cum = int(sim.cum_fed_monetized_cents) + int(sim.cum_tbill_issued_priv_cents)
        fed_monetized_share_pct = (
            100.0 * float(sim.cum_fed_monetized_cents) / float(tot_fin_cum)
            if tot_fin_cum > 0
            else 0.0
        )
        ior_steril_share_pct = (
            100.0 * float(ior_steril_cum_cents) / float(ior_paid_cum_cents)
            if ior_paid_cum_cents > 0
            else 0.0
        )
        ds_tax_end = 100.0 * sum(tail_tb_int_k) / max(0.01, sum(tail_tax_k))
        ds_tax_avg = 100.0 * sum(tbill_int_k_q) / max(0.01, sum(tax_rev_k_q))

        if alive_end:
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
            n_top1 = max(1, int(math.ceil(0.01 * len(pos_nw))))
            top1_share = (100.0 * sum(pos_nw[-n_top1:]) / max(1.0, tot_pos_nw)) if pos_nw else 0.0
            gini_end = compute_gini(net_worths_usd)
        else:
            top1_share = 0.0
            gini_end = 0.0

        metrics: Dict[str, Any] = {
            "cell_id": cell_id,
            "block": block,
            "monetary_regime": monetary_regime,
            "monetary_target_pct": monetary_target_pct,
            "init_fed_pct": init_fed_pct,
            "top_tax_pct": top_tax_pct,
            "fed_backstop": fed_backstop,
            "pay_ior": pay_ior,
            "sterilize_ior": sterilize_ior,
            "world_seed": world_seed,
            "nat_seed": nat_seed,
            "quarters": quarters,
            "runtime_sec": round(time.perf_counter() - t0, 2),
            # Nominal & Monetary Tracking
            "ngdp_cagr_pct": round(_safe_float(ngdp_cagr_pct, cap=1e4), 3),
            "ngdp_log_gap_mean_pct": round(_safe_float(statistics.mean(ngdp_log_gaps_pct) if ngdp_log_gaps_pct else 0.0, cap=1e5), 2),
            "ngdp_log_gap_rms_pct": round(_safe_float(ngdp_log_gap_rms, cap=1e5), 2),
            "ngdp_log_gap_end_pct": round(_safe_float(100.0 * float(sim._last_ngdp_gap_log), cap=1e5), 2),
            "ngdp_gap_mean_pct": round(_safe_float(statistics.mean(ngdp_gaps_pct) if ngdp_gaps_pct else 0.0, cap=1e6), 2),
            "ngdp_gap_end_pct": round(_safe_float(float(last_diag["ngdp_gap_pct"]), cap=1e6), 2),
            "ngdp_yoy_mean_pct": round(_safe_float(statistics.mean(ngdp_yoy_l) if ngdp_yoy_l else 0.0, cap=1e4), 2),
            "ngdp_yoy_std_pct": round(_safe_float(statistics.stdev(ngdp_yoy_l) if len(ngdp_yoy_l) >= 2 else 0.0, cap=1e4), 2),
            "cpi_inflation_cagr_pct": round(_safe_float(cpi_cagr_pct, cap=1e4), 3),
            "cpi_yoy_std_pct": round(_safe_float(statistics.stdev(cpi_yoy_l) if len(cpi_yoy_l) >= 2 else 0.0, cap=1e4), 2),
            "cpi_end": round(_safe_float(cpi_end, cap=1e12), 2),
            "policy_rate_avg_pct": round(_safe_float(statistics.mean(pol_rate_q), cap=1e4), 2),
            "policy_rate_std_pct": round(_safe_float(statistics.stdev(pol_rate_q) if len(pol_rate_q) >= 2 else 0.0, cap=1e4), 2),
            "policy_rate_max_pct": round(_safe_float(max(pol_rate_q), cap=1e4), 2),
            "policy_rate_end_pct": round(_safe_float(statistics.mean(tail_pol_rate), cap=1e4), 2),
            "zlb_quarters": int(zlb_quarters),
            "omo_quarters": int(omo_quarters),
            "real_fed_omo_cum_k": round(_safe_float(real_omo_cum_k, cap=1e12), 2),
            "base_money_cagr_pct": round(_safe_float(bm_cagr_pct, cap=1e4), 3),
            "base_money_log_gap_rms_pct": round(_safe_float(bm_log_gap_rms, cap=1e5), 2),
            "tbill_yield_avg_pct": round(_safe_float(statistics.mean(tbill_yield_q), cap=1e4), 2),
            "corp_bond_yield_avg_pct": round(_safe_float(statistics.mean(corp_bond_yield_q), cap=1e4), 2),
            "ior_paid_avg_k": round(_safe_float(statistics.mean(ior_paid_k_q), cap=1e12), 2),
            "real_ior_paid_avg_k": round(_safe_float(statistics.mean(real_ior_paid_k_q), cap=1e12), 2),
            "real_ior_sterilized_cum_k": round(_safe_float(real_ior_steril_cum_k, cap=1e12), 2),
            "ior_sterilized_share_pct": round(ior_steril_share_pct, 2),
            # Fiscal & Sovereign Collision
            "pub_debt_gdp_avg_pct": round(_safe_float(statistics.mean(pub_debt_gdp_q), cap=1e5), 2),
            "pub_debt_gdp_end_pct": round(_safe_float(statistics.mean(tail_pub_debt_gdp), cap=1e5), 2),
            "debt_service_to_tax_avg_pct": round(_safe_float(ds_tax_avg, cap=1e5), 2),
            "debt_service_to_tax_end_pct": round(_safe_float(ds_tax_end, cap=1e5), 2),
            "fed_monetized_share_pct": round(fed_monetized_share_pct, 2),
            "real_fed_monetized_cum_k": round(_safe_float(real_fed_mon_cum_k, cap=1e12), 2),
            "sovereign_defaults_cum_k": round(_safe_float(float(last_diag.get("sovereign_defaults_cum_k", 0.0)), cap=1e12), 2),
            "real_sovereign_defaults_cum_k": round(_safe_float(real_sov_def_cum_k, cap=1e12), 2),
            "sovereign_default_qtrs": int(sim.cum_sovereign_default_qtrs),
            "austerity_quarters": int(austerity_quarters),
            "tax_rev_gdp_avg_pct": round(_safe_float(statistics.mean(tax_rev_gdp_q), cap=1e4), 2),
            "real_ubi_per_adult_avg": round(_safe_float(statistics.mean(real_ubi_pa_q), cap=1e9), 2),
            # Banking & Credit
            "bank_failures_total": int(last_diag["bank_failures_cum"]),
            "real_fdic_bailout_total_k": round(_safe_float(real_fdic_cum_k, cap=1e12), 2),
            "bank_car_avg_pct": round(_safe_float(statistics.mean(bank_car_q), cap=1e4), 2),
            "actual_reserve_ratio_avg_pct": round(_safe_float(statistics.mean(actual_rrr_q), cap=1e4), 2),
            "priv_debt_gdp_end_pct": round(_safe_float(statistics.mean(tail_priv_debt_gdp), cap=1e5), 2),
            "bond_share_of_firm_debt_end_pct": round(statistics.mean(tail_bsh), 2),
            # Real Economy, Volatility, Welfare & Inequality
            "real_output_per_adult_avg": round(statistics.mean(real_out_pa_q), 2),
            "real_output_per_adult_end": round(statistics.mean(tail_real_out_pa), 2),
            "real_output_yoy_std_pct": round(statistics.stdev(real_out_yoy_l) if len(real_out_yoy_l) >= 2 else 0.0, 2),
            "real_consumption_per_adult_end": round(statistics.mean(tail_real_cons_pa), 2),
            "mean_tfp_end": round(float(last_state["economy_mean_tfp"]), 4),
            "med_frontier_tfp_end": round(float(last_state["med_frontier_tfp"]), 4),
            "capital_per_adult_end": round(statistics.mean(tail_capital_pa), 3),
            "unemp_rate_avg_pct": round(statistics.mean(unemp_rate_q), 2),
            "unemp_rate_std_pct": round(statistics.stdev(unemp_rate_q) if len(unemp_rate_q) >= 2 else 0.0, 2),
            "unemp_rate_end_pct": round(statistics.mean(tail_unemp), 2),
            "le_median_yrs": round(statistics.median(annual_le_samples), 2) if annual_le_samples else 0.0,
            "le_end_yrs": round(statistics.mean(annual_le_samples[-4:]), 2) if annual_le_samples else 0.0,
            "souls_end": int(souls_end),
            "pop_growth_pct": round(pop_growth_pct, 2),
            "famine_quarters": int(famine_quarters),
            "homeownership_end_pct": round(statistics.mean(tail_own), 2),
            "real_house_price_end": round(_safe_float(statistics.mean(tail_rhp), cap=1e6), 3),
            "wealth_gini_end": round(gini_end, 4),
            "top1_wealth_share_end_pct": round(top1_share, 2),
            "crime_incidents_total": int(crime_incidents_total),
            "addicted_adults_avg_pct": round(statistics.mean(addicted_pct_q), 2),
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

        return {"metrics": metrics, "traj": traj}
    except Exception as exc:
        return {
            "metrics": {
                "cell_id": cell_id,
                "block": block,
                "monetary_regime": monetary_regime,
                "monetary_target_pct": monetary_target_pct,
                "top_tax_pct": top_tax_pct,
                "fed_backstop": fed_backstop,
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
                "crashed": True,
                "error": repr(exc),
            },
            "traj": {},
        }


def build_specs(quarters: int, smoke: bool = False) -> List[Dict[str, Any]]:
    specs: List[Dict[str, Any]] = []
    seeds = [101] if smoke else MATCHED_SEEDS

    if smoke:
        smoke_defs = [
            ("A_ngdp_lvl_4_tax35", "A", "ngdp_level", 4.0, 35.0, False, False, False),
            ("B_optc_lvl_4_tax15", "B", "ngdp_level", 4.0, 15.0, True, False, False),
            ("C_fixed_4p5_tax35", "C", "fixed_rate", 4.0, 35.0, False, False, False),
            ("C_ngdp_gr_4_tax35", "C", "ngdp_growth", 4.0, 35.0, False, False, False),
            ("C_taylor_2_tax35", "C", "taylor_rule", 2.0, 35.0, False, False, False),
            ("C_base_4_tax35", "C", "base_money_growth", 4.0, 35.0, False, False, False),
            ("D_ior_steril_tax35", "D", "ngdp_level", 4.0, 35.0, False, True, True),
        ]
        for cid, blk, reg, tgt, tax, fb, ior, sior in smoke_defs:
            specs.append({
                "cell_id": cid, "block": blk, "monetary_regime": reg, "monetary_target_pct": tgt,
                "init_fed_pct": INIT_FED_RATE_PCT, "top_tax_pct": tax, "fed_backstop": fb,
                "pay_ior": ior, "sterilize_ior": sior, "world_seed": 101, "nat_seed": 90_101, "quarters": quarters,
            })
        return specs

    # Block A (36 worlds): NGDP Level Targeting x Tax Regime (NoBackstop, IOR Off)
    for tax in TAX_LEVELS:
        for tgt in NGDP_TARGETS:
            cid = f"A_ngdp_lvl_{int(tgt)}_tax{int(tax)}"
            for s in seeds:
                specs.append({
                    "cell_id": cid, "block": "A", "monetary_regime": "ngdp_level", "monetary_target_pct": tgt,
                    "init_fed_pct": INIT_FED_RATE_PCT, "top_tax_pct": tax, "fed_backstop": False,
                    "pay_ior": False, "sterilize_ior": False, "world_seed": s, "nat_seed": 90_000 + s, "quarters": quarters,
                })

    # Block B (6 worlds): Fiscal Dominance Collision (Tax=15%, Option C fed_backstop=True)
    for tgt in (4.0, 8.0):
        cid = f"B_optc_lvl_{int(tgt)}_tax15"
        for s in seeds:
            specs.append({
                "cell_id": cid, "block": "B", "monetary_regime": "ngdp_level", "monetary_target_pct": tgt,
                "init_fed_pct": INIT_FED_RATE_PCT, "top_tax_pct": 15.0, "fed_backstop": True,
                "pay_ior": False, "sterilize_ior": False, "world_seed": s, "nat_seed": 90_000 + s, "quarters": quarters,
            })

    # Block C (12 worlds): 5-Way Century Regime Horse Race (Tax=35%, NoBackstop, IOR Off)
    block_c_defs = [
        ("C_fixed_4p5_tax35", "fixed_rate", 4.0),
        ("C_ngdp_gr_4_tax35", "ngdp_growth", 4.0),
        ("C_taylor_2_tax35", "taylor_rule", 2.0),
        ("C_base_4_tax35", "base_money_growth", 4.0),
    ]
    for cid, reg, tgt in block_c_defs:
        for s in seeds:
            specs.append({
                "cell_id": cid, "block": "C", "monetary_regime": reg, "monetary_target_pct": tgt,
                "init_fed_pct": INIT_FED_RATE_PCT, "top_tax_pct": 35.0, "fed_backstop": False,
                "pay_ior": False, "sterilize_ior": False, "world_seed": s, "nat_seed": 90_000 + s, "quarters": quarters,
            })

    # Block D (6 worlds): Century IOR Interaction under ngdp_level 4.0% (Tax=35%, NoBackstop)
    block_d_defs = [
        ("D_ior_unsteril_tax35", True, False),
        ("D_ior_steril_tax35", True, True),
    ]
    for cid, ior, sior in block_d_defs:
        for s in seeds:
            specs.append({
                "cell_id": cid, "block": "D", "monetary_regime": "ngdp_level", "monetary_target_pct": 4.0,
                "init_fed_pct": INIT_FED_RATE_PCT, "top_tax_pct": 35.0, "fed_backstop": False,
                "pay_ior": ior, "sterilize_ior": sior, "world_seed": s, "nat_seed": 90_000 + s, "quarters": quarters,
            })

    return specs


def aggregate_cell(runs: List[Dict[str, Any]], trajs_by_seed: Dict[int, Dict[str, List[float]]]) -> Dict[str, Any]:
    ok_runs = [r for r in runs if not r.get("crashed", False)]
    ref = runs[0]
    agg: Dict[str, Any] = {
        "cell_id": ref["cell_id"],
        "block": ref["block"],
        "monetary_regime": ref["monetary_regime"],
        "monetary_target_pct": float(ref["monetary_target_pct"]),
        "top_tax_pct": float(ref["top_tax_pct"]),
        "fed_backstop": bool(ref["fed_backstop"]),
        "pay_ior": bool(ref["pay_ior"]),
        "sterilize_ior": bool(ref["sterilize_ior"]),
        "n_runs": len(runs),
        "n_ok": len(ok_runs),
        "n_crashed": len(runs) - len(ok_runs),
        "mean": {},
        "median": {},
        "std": {},
        "traj_mean": {},
        "traj_seed101": trajs_by_seed.get(101, {}),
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

    ok_trajs = [trajs_by_seed[int(r["world_seed"])] for r in ok_runs if int(r["world_seed"]) in trajs_by_seed]
    if ok_trajs:
        n_q = min(len(t[TRAJ_FIELDS[0]]) for t in ok_trajs if t)
        for fk in TRAJ_FIELDS:
            agg["traj_mean"][fk] = [
                round(statistics.mean(t[fk][i] for t in ok_trajs), 3 if fk == "mean_tfp" else 2)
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

    def _pair_multi(pairs: List[Tuple[str, str]]) -> Dict[str, Any]:
        out: Dict[str, Any] = {}
        for m in STAT_METRICS:
            diffs = [
                float(wmap[(ca, s)][m]) - float(wmap[(cb, s)][m])
                for ca, cb in pairs
                for s in seeds
                if (ca, s) in wmap and (cb, s) in wmap
            ]
            out[m] = paired_ttest(diffs)
        return out

    return {
        # Block A: NGDP Target Sweeps
        "A_lvl8_minus_lvl2_tax15": _pair("A_ngdp_lvl_8_tax15", "A_ngdp_lvl_2_tax15"),
        "A_lvl8_minus_lvl2_tax35": _pair("A_ngdp_lvl_8_tax35", "A_ngdp_lvl_2_tax35"),
        "A_lvl8_minus_lvl2_tax55": _pair("A_ngdp_lvl_8_tax55", "A_ngdp_lvl_2_tax55"),
        "A_lvl8_minus_lvl2_pooled": _pair_multi([
            ("A_ngdp_lvl_8_tax15", "A_ngdp_lvl_2_tax15"),
            ("A_ngdp_lvl_8_tax35", "A_ngdp_lvl_2_tax35"),
            ("A_ngdp_lvl_8_tax55", "A_ngdp_lvl_2_tax55"),
        ]),
        "A_lvl4_minus_lvl2_tax35": _pair("A_ngdp_lvl_4_tax35", "A_ngdp_lvl_2_tax35"),
        "A_lvl8_minus_lvl4_tax35": _pair("A_ngdp_lvl_8_tax35", "A_ngdp_lvl_4_tax35"),
        "A_tax15_minus_tax35_pooled": _pair_multi([
            (f"A_ngdp_lvl_{int(t)}_tax15", f"A_ngdp_lvl_{int(t)}_tax35") for t in NGDP_TARGETS
        ]),
        "A_tax55_minus_tax35_pooled": _pair_multi([
            (f"A_ngdp_lvl_{int(t)}_tax55", f"A_ngdp_lvl_{int(t)}_tax35") for t in NGDP_TARGETS
        ]),
        # Block B: Fiscal Dominance Collision (Option C vs NoBackstop @ Tax=15%)
        "B_optc_minus_nobs_lvl4_tax15": _pair("B_optc_lvl_4_tax15", "A_ngdp_lvl_4_tax15"),
        "B_optc_minus_nobs_lvl8_tax15": _pair("B_optc_lvl_8_tax15", "A_ngdp_lvl_8_tax15"),
        "B_optc_minus_nobs_pooled": _pair_multi([
            ("B_optc_lvl_4_tax15", "A_ngdp_lvl_4_tax15"),
            ("B_optc_lvl_8_tax15", "A_ngdp_lvl_8_tax15"),
        ]),
        # Block C: 5-Way Century Regime Horse Race (@ Tax=35%)
        "C_ngdp_lvl_minus_fixed": _pair("A_ngdp_lvl_4_tax35", "C_fixed_4p5_tax35"),
        "C_ngdp_lvl_minus_ngdp_gr": _pair("A_ngdp_lvl_4_tax35", "C_ngdp_gr_4_tax35"),
        "C_ngdp_lvl_minus_taylor": _pair("A_ngdp_lvl_4_tax35", "C_taylor_2_tax35"),
        "C_ngdp_lvl_minus_base": _pair("A_ngdp_lvl_4_tax35", "C_base_4_tax35"),
        "C_ngdp_gr_minus_fixed": _pair("C_ngdp_gr_4_tax35", "C_fixed_4p5_tax35"),
        "C_taylor_minus_fixed": _pair("C_taylor_2_tax35", "C_fixed_4p5_tax35"),
        "C_base_minus_fixed": _pair("C_base_4_tax35", "C_fixed_4p5_tax35"),
        # Block D: Century IOR Interaction under ngdp_level 4% (@ Tax=35%)
        "D_unsteril_minus_ior_off": _pair("D_ior_unsteril_tax35", "A_ngdp_lvl_4_tax35"),
        "D_steril_minus_ior_off": _pair("D_ior_steril_tax35", "A_ngdp_lvl_4_tax35"),
        "D_steril_minus_unsteril": _pair("D_ior_steril_tax35", "D_ior_unsteril_tax35"),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Experiment 4: 100-Year (400q) NGDP Targeting & Monetary Regime Century Sweep")
    parser.add_argument("--workers", type=int, default=12, help="Max worker processes (default: 12)")
    parser.add_argument("--years", type=int, default=HORIZON_YEARS, help="Horizon in years (default: 100)")
    parser.add_argument("--out-json", type=str, default="results/exp4_ngdp_century.json")
    parser.add_argument("--smoke", action="store_true", help="Run quick 7-world 20q smoke check")
    args = parser.parse_args()

    quarters = 20 if (args.smoke and args.years == HORIZON_YEARS) else args.years * 4
    max_workers = max(1, min(args.workers, os.cpu_count() or 12))
    specs = build_specs(quarters=quarters, smoke=args.smoke)

    print(
        f"Starting Experiment 4 (100-Year NGDP Targeting & Monetary Policy Regime Century Sweep): "
        f"{len(specs)} worlds x {quarters}q ({len(specs) * quarters:,} total quarters) | workers={max_workers}",
        flush=True,
    )
    t0 = time.perf_counter()
    worlds: List[Dict[str, Any]] = []
    trajs_by_cell_seed: Dict[str, Dict[int, Dict[str, List[float]]]] = {}

    with ProcessPoolExecutor(max_workers=max_workers) as pool:
        for idx, res in enumerate(pool.map(run_century_world, specs, chunksize=1), start=1):
            m = res["metrics"]
            worlds.append(m)
            cid = str(m["cell_id"])
            if not m["crashed"]:
                trajs_by_cell_seed.setdefault(cid, {})[int(m["world_seed"])] = res["traj"]
                info = (
                    f"tx={m['total_tx']:,} dr={m['max_sfc_drift_cents']}c | "
                    f"NGDP={m['ngdp_cagr_pct']:>5.2f}% LogRMS={m['ngdp_log_gap_rms_pct']:>5.1f}% "
                    f"CPI={m['cpi_inflation_cagr_pct']:>5.2f}% Fed={m['policy_rate_avg_pct']:>5.1f}% "
                    f"ZLB={m['zlb_quarters']:>3} | PubD={m['pub_debt_gdp_end_pct']:>6.1f}% "
                    f"Fail={m['bank_failures_total']:>2} | Y/Ad={m['real_output_per_adult_avg']:>5.1f} "
                    f"TFP={m['mean_tfp_end']:>5.3f} U={m['unemp_rate_avg_pct']:>4.1f}% LE={m['le_end_yrs']:>4.1f}y"
                )
            else:
                info = f"CRASH: {m['error']}"
            print(
                f"[{idx:>2}/{len(specs)}] {cid:<22} seed={m['world_seed']:<3} ({m['runtime_sec']:>5.1f}s) | {info}",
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
            f"NaN/Inf={total_nan_inf} | MaxDrift=${max_drift/100:.2f} | TotalTx={total_tx:,}",
            flush=True,
        )
        if total_crashes > 0 or total_nan_inf > 0 or max_drift != 0:
            raise SystemExit(1)
        return

    cell_order: List[str] = []
    seen = set()
    for sp in specs:
        if sp["cell_id"] not in seen:
            seen.add(sp["cell_id"])
            cell_order.append(sp["cell_id"])

    cells: Dict[str, Dict[str, Any]] = {}
    for cid in cell_order:
        runs = [w for w in worlds if w["cell_id"] == cid]
        cells[cid] = aggregate_cell(runs, trajs_by_cell_seed.get(cid, {}))

    stats = compute_stats(worlds, MATCHED_SEEDS)

    print("\n" + "=" * 140)
    print("EXPERIMENT 4 SUMMARY TABLE (100-YEAR / 400Q 3-SEED MEANS)")
    print("=" * 140)
    print(
        f"{'Cell':<22} | {'NGDP%':>6} {'LogRMS':>6} {'EndG%':>7} {'CPI%':>6} {'Fed%':>6} {'ZLB':>4} | "
        f"{'PubD%':>6} {'Mon%':>5} {'SovDk':>6} {'Fail':>5} | {'Y/Ad':>6} {'TFP':>5} {'U%':>5} {'LE':>5} {'Gini':>6} {'Souls':>6}"
    )
    print("-" * 140)
    for cid in cell_order:
        m = cells[cid]["mean"]
        print(
            f"{cid:<22} | {m['ngdp_cagr_pct']:>6.2f} {m['ngdp_log_gap_rms_pct']:>6.1f} {m['ngdp_log_gap_end_pct']:>+7.1f} "
            f"{m['cpi_inflation_cagr_pct']:>6.2f} {m['policy_rate_avg_pct']:>6.1f} {m['zlb_quarters']:>4.0f} | "
            f"{m['pub_debt_gdp_end_pct']:>6.1f} {m['fed_monetized_share_pct']:>5.1f} {m['real_sovereign_defaults_cum_k']:>6.0f} "
            f"{m['bank_failures_total']:>5.1f} | {m['real_output_per_adult_avg']:>6.1f} {m['mean_tfp_end']:>5.3f} "
            f"{m['unemp_rate_avg_pct']:>5.1f} {m['le_end_yrs']:>5.1f} {m['wealth_gini_end']:>6.4f} {m['souls_end']:>6.0f}"
        )

    payload: Dict[str, Any] = {
        "meta": {
            "experiment": "exp4_ngdp_century",
            "simulator": "ControllableMacroEconomyV53",
            "horizon_years": args.years,
            "horizon_quarters": quarters,
            "reserve_req_pct": RESERVE_REQ_PCT,
            "init_fed_rate_pct": INIT_FED_RATE_PCT,
            "market_clearing_treasury": True,
            "coupled_spending": True,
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
        },
        "cell_order": cell_order,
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
