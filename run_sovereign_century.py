"""
run_sovereign_century.py
100-Year (400-Quarter) Controlled Comparative Sovereign Bond Market & Fiscal-Coupling Experiment.

Tests all 4 structural modes (2 x 2) across 3 tax regimes and 3 matched paired seeds:
  - 4 Structural Modes:
      1. fed_coupled : market_clearing_treasury=False, coupled_spending=True
      2. fed_fixed   : market_clearing_treasury=False, coupled_spending=False
      3. mkt_coupled : market_clearing_treasury=True,  coupled_spending=True
      4. mkt_fixed   : market_clearing_treasury=True,  coupled_spending=False
  - 3 Tax Regimes: top_tax_pct in [15.0, 35.0, 55.0]
  - Controlled Monetary Policy: fed_rate_pct = 4.0%, reserve_req_pct = 10.0%
  - Matched Seeds: [42, 101, 202] (36 century-long worlds = 14,400 total quarters)

Saves 3-seed cell means & stds for all 12 cells PLUS Seed-42 yearly trajectories (Year 1..100)
to `results/sovereign_century_2x2.json`.

Usage:
  .venv/bin/python run_sovereign_century.py
  .venv/bin/python run_sovereign_century.py --workers 10 --out-json results/sovereign_century_2x2.json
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
from run_policy_grid import InstrumentedPolicyEconomyV53, _is_bad_float


MODES: List[Tuple[str, bool, bool, bool]] = [
    ("fed_coupled", False, True, False),
    ("fed_fixed", False, False, False),
    ("mkt_coupled", True, True, False),
    ("mkt_fixed", True, False, False),
    ("mkt_optc_cpl", True, True, True),
    ("mkt_optc_fix", True, False, True),
]
TAX_REGIMES: List[float] = [15.0, 35.0, 55.0]
MATCHED_SEEDS: List[int] = [42, 101, 202]
FED_RATE_PCT: float = 4.0
RESERVE_REQ_PCT: float = 10.0
HORIZON_YEARS: int = 100
HORIZON_QUARTERS: int = HORIZON_YEARS * 4


def run_century_world(spec: Dict[str, Any]) -> Dict[str, Any]:
    mode_name = str(spec["mode"])
    mkt_treasury = bool(spec["market_clearing_treasury"])
    coupled_spend = bool(spec["coupled_spending"])
    fed_backstop = bool(spec.get("fed_backstop", False))
    enable_vice_markets = bool(spec.get("enable_vice_markets", True))
    vice_legal = bool(spec.get("vice_legal", False))
    pay_ior = bool(spec.get("pay_ior", False))
    top_tax_pct = float(spec["top_tax_pct"])
    fed_rate_pct = float(spec.get("fed_rate_pct", FED_RATE_PCT))
    reserve_req_pct = float(spec.get("reserve_req_pct", RESERVE_REQ_PCT))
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
            market_clearing_treasury=mkt_treasury,
            coupled_spending=coupled_spend,
            fed_backstop=fed_backstop,
            enable_vice_markets=enable_vice_markets,
            vice_legal=vice_legal,
            pay_ior=pay_ior,
        )
        sim.set_manual_policy(
            fed_rate_pct=fed_rate_pct,
            top_tax_pct=top_tax_pct,
            reserve_req_pct=reserve_req_pct,
            gov_spend_mult=1.0,
            market_clearing_treasury=mkt_treasury,
            coupled_spending=coupled_spend,
            fed_backstop=fed_backstop,
            enable_vice_markets=enable_vice_markets,
            vice_legal=vice_legal,
            pay_ior=pay_ior,
        )

        cpi_start = float(sim.price_index)
        prev_yr_cpi = cpi_start

        tbill_yield_q: List[float] = []
        corp_bond_yield_q: List[float] = []
        real_out_per_adult_q: List[float] = []
        tax_rev_to_gdp_q: List[float] = []
        non_int_gov_ex_ubi_gdp_q: List[float] = []
        ubi_per_adult_q: List[float] = []
        hh_service_rev_k_q: List[float] = []
        mod_wealth_cb_share_q: List[float] = []
        annual_le_samples: List[float] = []
        famine_quarters = 0
        austerity_quarters = 0
        real_fdic_bailout_total_k = 0.0
        fdic_bailout_total_k = 0.0

        # Final 4-year smoothing window
        tail_start_q = max(1, quarters - 15)
        tail_tbill_yield: List[float] = []
        tail_real_out_per_adult: List[float] = []
        tail_real_tax_per_adult: List[float] = []
        tail_capital_per_adult: List[float] = []
        tail_work_hours: List[float] = []
        tail_nom_gdp_usd: List[float] = []
        tail_tbill_int_k: List[float] = []
        tail_tax_rev_k: List[float] = []
        tail_priv_tbill_share: List[float] = []
        tail_corp_bonds_to_gdp: List[float] = []
        tail_ubi_per_adult: List[float] = []
        tail_hh_service_k: List[float] = []
        tail_lux_goods: List[float] = []
        tail_lux_serv: List[float] = []
        tail_mod_cb_share: List[float] = []

        # Per-year rolling accumulators for Seed-42 yearly trajectories
        yr_tbill_y: List[float] = []
        yr_corp_y: List[float] = []
        yr_real_out_pa: List[float] = []
        yr_nom_gdp_usd: List[float] = []
        yr_tbill_int_k: List[float] = []
        yr_tax_rev_k: List[float] = []
        yr_real_tax_pa: List[float] = []
        yr_austerity: List[float] = []
        yr_tax_gdp: List[float] = []
        yr_ubi_pa: List[float] = []
        yr_hh_svc_k: List[float] = []
        yr_sov_def_k: List[float] = []
        yr_fed_mon_c = 0
        yr_priv_iss_c = 0
        yearly_trajectory: List[Dict[str, Any]] = []

        max_sfc_drift_cents = 0
        nan_inf_count = 0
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

            alive_c = [c for c in sim.citizens.values() if c.alive]
            n_adults = max(1, len(alive_c))
            n_kids = sum(len(c.dependents_qtrs) for c in alive_c)
            souls_now = len(alive_c) + n_kids

            mean_nutr = sum(c.nutrition for c in alive_c) / n_adults
            if mean_nutr < 0.85:
                famine_quarters += 1

            tby = float(diag["tbill_yield_pct"])
            cby = float(diag["corp_bond_yield_pct"])
            tbill_yield_q.append(tby)
            corp_bond_yield_q.append(cby)

            if float(diag.get("treasury_austerity_mult", 1.0)) < 0.99:
                austerity_quarters += 1

            cpi_now = max(1e-6, float(sim.price_index))
            cpi_fac = cpi_now / 100.0
            fdic_k_now = float(diag["fdic_bailout_k"])
            fdic_bailout_total_k += fdic_k_now
            real_fdic_bailout_total_k += fdic_k_now / cpi_fac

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
                (sim._q_nom_out_cents - sim._q_b2b_cents + sim._q_gov_wages_cents + sim.last_hh_service_cents + legal_vice_c) / 100.0,
            )
            q_tax_usd = sim._q_tax_total_cents / 100.0
            real_tax_pa = (q_tax_usd / cpi_fac) / n_adults
            wh_frac = float(diag["avg_work_hours_pct"]) / 100.0
            priv_sh = float(diag["priv_tbill_share_pct"])
            cb_k = float(diag["corp_bonds_k"])
            tb_int_k = float(diag["tbill_interest_k"])
            tax_k = float(diag["tax_rev_k"])
            tax_gdp_now = float(diag.get("tax_rev_gdp_pct", 100.0 * tax_k * 1000.0 / q_nom_gdp_usd))
            ni_g_ex_ubi_k = float(diag["gov_outlays_k"]) - tb_int_k - float(diag.get("ubi_k", 0.0))
            tax_rev_to_gdp_q.append(tax_gdp_now)
            non_int_gov_ex_ubi_gdp_q.append(100.0 * (ni_g_ex_ubi_k * 1000.0) / q_nom_gdp_usd)
            ubi_pa_now = float(diag.get("ubi_per_adult_usd", 0.0))
            ubi_per_adult_q.append(ubi_pa_now)
            hh_svc_now = float(diag.get("hh_service_rev_k", 0.0))
            hh_service_rev_k_q.append(hh_svc_now)
            if cb_k > 0.0:
                mod_wealth_cb_share_q.append(float(diag.get("corp_bonds_mod_wealth_share_pct", 0.0)))

            if record_yearly:
                yr_tbill_y.append(tby)
                yr_corp_y.append(cby)
                yr_real_out_pa.append(real_out_pa)
                yr_nom_gdp_usd.append(q_nom_gdp_usd)
                yr_tbill_int_k.append(tb_int_k)
                yr_tax_rev_k.append(tax_k)
                yr_real_tax_pa.append(real_tax_pa)
                yr_austerity.append(float(diag.get("treasury_austerity_mult", 1.0)))
                yr_tax_gdp.append(tax_gdp_now)
                yr_ubi_pa.append(ubi_pa_now)
                yr_hh_svc_k.append(hh_svc_now)
                yr_sov_def_k.append(float(diag.get("sovereign_defaults_k", 0.0)))
                yr_fed_mon_c += int(sim.last_fed_monetized_cents)
                yr_priv_iss_c += int(sim.last_tbill_auction_issued_priv_cents)

            if q % 4 == 0:
                le_yr = compute_period_life_expectancy_yrs(
                    alive_c,
                    med_frontier_tfp=float(state["med_frontier_tfp"]),
                    med_coverage=float(getattr(sim, "last_med_coverage", 1.0)),
                )
                annual_le_samples.append(le_yr)

                if record_yearly:
                    yr_num = q // 4
                    ann_gdp_yr = max(1.0, sum(yr_nom_gdp_usd))
                    tb_debt_yr_usd = (-sim.ledger.get("Treasury", "tbill_liab")) / 100.0
                    debt_gdp_yr = 100.0 * tb_debt_yr_usd / ann_gdp_yr
                    firm_l_yr_usd = sum(-sim.ledger.get(f.fid, "loan_liab") for f in sim.firms.values()) / 100.0
                    mort_yr_usd = (sim.ledger.get("BankA", "mortgages") + sim.ledger.get("BankB", "mortgages")) / 100.0
                    cb_yr_usd = cb_k * 1000.0
                    priv_debt_gdp_yr = 100.0 * (firm_l_yr_usd + mort_yr_usd + cb_yr_usd) / ann_gdp_yr
                    cb_gdp_yr = 100.0 * cb_yr_usd / ann_gdp_yr
                    cpi_infl_yr = 100.0 * ((cpi_now / max(1e-6, prev_yr_cpi)) - 1.0)
                    ds_tax_yr = 100.0 * sum(yr_tbill_int_k) / max(0.01, sum(yr_tax_rev_k))
                    if mkt_treasury:
                        tot_fin_yr = yr_fed_mon_c + yr_priv_iss_c
                        mon_sh_yr = (100.0 * yr_fed_mon_c / tot_fin_yr) if tot_fin_yr > 0 else 0.0
                    else:
                        mon_sh_yr = 100.0
                    yearly_trajectory.append({
                        "year": yr_num,
                        "tbill_yield": round(statistics.mean(yr_tbill_y), 3),
                        "corp_bond_yield": round(statistics.mean(yr_corp_y), 3),
                        "public_debt_to_gdp": round(debt_gdp_yr, 2),
                        "pub_debt_gdp_pct": round(debt_gdp_yr, 2),
                        "priv_debt_gdp_pct": round(priv_debt_gdp_yr, 2),
                        "firm_bank_loans_gdp_pct": round(100.0 * firm_l_yr_usd / ann_gdp_yr, 2),
                        "mortgages_gdp_pct": round(100.0 * mort_yr_usd / ann_gdp_yr, 2),
                        "corp_bonds_to_gdp": round(cb_gdp_yr, 2),
                        "tax_rev_gdp_pct": round(statistics.mean(yr_tax_gdp), 2),
                        "ubi_per_adult_usd": round(statistics.mean(yr_ubi_pa), 2),
                        "sovereign_defaults_k": round(sum(yr_sov_def_k), 2),
                        "hh_service_rev_k": round(statistics.mean(yr_hh_svc_k), 2),
                        "corp_bonds_mod_wealth_share_pct": round(float(diag.get("corp_bonds_mod_wealth_share_pct", 0.0)), 2),
                        "priv_tbill_share": round(priv_sh, 2),
                        "mean_tfp": round(float(state["economy_mean_tfp"]), 4),
                        "med_tfp": round(float(state["med_frontier_tfp"]), 4),
                        "real_output_per_adult": round(statistics.mean(yr_real_out_pa), 2),
                        "le_yrs": round(le_yr, 2),
                        "souls": souls_now,
                        "cpi": round(cpi_now, 2),
                        "cpi_inflation": round(cpi_infl_yr, 2),
                        "debt_service_to_tax": round(ds_tax_yr, 2),
                        "austerity_mult": round(statistics.mean(yr_austerity), 3),
                        "fed_monetized_share_yr": round(mon_sh_yr, 2),
                        "real_tax_rev_per_adult": round(statistics.mean(yr_real_tax_pa), 2),
                        "mean_lux_goods": round(float(diag.get("mean_luxury_goods_stock", 0.0)), 2),
                        "lux_services_u": round(float(diag.get("luxury_services_u", 0.0)), 2),
                        "bank_failures_cum": int(diag["bank_failures_cum"]),
                    })
                    prev_yr_cpi = cpi_now
                    yr_tbill_y.clear()
                    yr_corp_y.clear()
                    yr_real_out_pa.clear()
                    yr_nom_gdp_usd.clear()
                    yr_tbill_int_k.clear()
                    yr_tax_rev_k.clear()
                    yr_real_tax_pa.clear()
                    yr_austerity.clear()
                    yr_tax_gdp.clear()
                    yr_ubi_pa.clear()
                    yr_hh_svc_k.clear()
                    yr_sov_def_k.clear()
                    yr_fed_mon_c = 0
                    yr_priv_iss_c = 0

            if q >= tail_start_q:
                tail_tbill_yield.append(tby)
                tail_real_out_per_adult.append(real_out_pa)
                tail_real_tax_per_adult.append(real_tax_pa)
                tail_work_hours.append(wh_frac)
                tail_nom_gdp_usd.append(q_nom_gdp_usd)
                tail_tbill_int_k.append(tb_int_k)
                tail_tax_rev_k.append(tax_k)
                tail_priv_tbill_share.append(priv_sh)
                tail_ubi_per_adult.append(ubi_pa_now)
                tail_hh_service_k.append(hh_svc_now)
                tail_lux_goods.append(float(diag.get("mean_luxury_goods_stock", 0.0)))
                tail_lux_serv.append(float(diag.get("luxury_services_u", 0.0)))
                if cb_k > 0.0:
                    tail_mod_cb_share.append(float(diag.get("corp_bonds_mod_wealth_share_pct", 0.0)))
                tot_k_phys = sum(f.machinery + f.structures for f in sim.firms.values())
                tail_capital_per_adult.append(tot_k_phys / n_adults)
                tail_corp_bonds_to_gdp.append(100.0 * (cb_k * 1000.0) / max(1.0, 4.0 * q_nom_gdp_usd))

        # Terminal snapshot
        alive_end = [c for c in sim.citizens.values() if c.alive]
        souls_end = len(alive_end) + sum(len(c.dependents_qtrs) for c in alive_end)

        cpi_end = max(1e-6, float(sim.price_index))
        cpi_inflation_cagr_pct = 100.0 * ((cpi_end / max(1e-6, cpi_start)) ** (1.0 / (quarters / 4.0)) - 1.0)

        treasury_debt_usd = (-sim.ledger.get("Treasury", "tbill_liab")) / 100.0
        ann_nom_gdp_end_usd = max(1.0, 4.0 * statistics.mean(tail_nom_gdp_usd))
        public_debt_to_gdp_end_pct = 100.0 * treasury_debt_usd / ann_nom_gdp_end_usd
        firm_loans_end_usd = sum(-sim.ledger.get(f.fid, "loan_liab") for f in sim.firms.values()) / 100.0
        mortgages_end_usd = (sim.ledger.get("BankA", "mortgages") + sim.ledger.get("BankB", "mortgages")) / 100.0
        corp_bonds_end_k = float(last_diag["corp_bonds_k"])
        corp_bonds_end_usd = corp_bonds_end_k * 1000.0
        firm_loans_to_gdp_end_pct = 100.0 * firm_loans_end_usd / ann_nom_gdp_end_usd
        mortgages_to_gdp_end_pct = 100.0 * mortgages_end_usd / ann_nom_gdp_end_usd
        corp_bonds_to_gdp_end_pct = 100.0 * corp_bonds_end_usd / ann_nom_gdp_end_usd
        priv_debt_to_gdp_end_pct = firm_loans_to_gdp_end_pct + mortgages_to_gdp_end_pct + corp_bonds_to_gdp_end_pct
        debt_service_to_tax_end_pct = 100.0 * sum(tail_tbill_int_k) / max(0.01, sum(tail_tax_rev_k))

        if mkt_treasury:
            tot_fin_cum = int(sim.cum_fed_monetized_cents) + int(sim.cum_tbill_issued_priv_cents)
            fed_monetized_share_pct = (
                100.0 * float(sim.cum_fed_monetized_cents) / float(tot_fin_cum)
                if tot_fin_cum > 0
                else 0.0
            )
        else:
            # In Fed-monetized mode, 100% of primary Treasury debt issuance goes directly onto the Fed's balance sheet
            fed_monetized_share_pct = 100.0

        # Terminal wealth distribution & Gini
        net_worths_usd = sorted(
            (
                sim.ledger.get(c.hid, "deposit")
                + sim.ledger.get(c.hid, "tbills")
                + sim.ledger.get(c.hid, "corp_bonds")
                + sim.ledger.get(c.hid, "loan_liab")
                + sim.ledger.get(c.hid, "mortgage_liab")
                + int((c.housing_stock + sum(c.extra_whole_homes) + c.rental_housing_stock) * sim.house_price_cents)
                + int(c.land_parcels * sim.land_price_cents)
            ) / 100.0
            for c in alive_end
        )
        pos_nw = [max(0.0, w) for w in net_worths_usd]
        tot_pos_nw = sum(pos_nw)
        n_top1pct = max(1, int(math.ceil(0.01 * len(pos_nw)))) if pos_nw else 1
        top1_wealth_share_end_pct = (100.0 * sum(pos_nw[-n_top1pct:]) / max(1.0, tot_pos_nw)) if pos_nw else 0.0
        wealth_gini_end = compute_gini(net_worths_usd)

        metrics: Dict[str, Any] = {
            "mode": mode_name,
            "market_clearing_treasury": mkt_treasury,
            "coupled_spending": coupled_spend,
            "fed_backstop": fed_backstop,
            "top_tax_pct": top_tax_pct,
            "fed_rate_pct": fed_rate_pct,
            "reserve_req_pct": reserve_req_pct,
            "world_seed": world_seed,
            "quarters": quarters,
            "runtime_sec": round(time.perf_counter() - t0, 2),

            # Sovereign, Fiscal & Private Debt Markets
            "tbill_yield_avg_pct": round(statistics.mean(tbill_yield_q), 3),
            "tbill_yield_end_pct": round(statistics.mean(tail_tbill_yield), 3),
            "tbill_yield_max_pct": round(max(tbill_yield_q), 3),
            "corp_bond_yield_avg_pct": round(statistics.mean(corp_bond_yield_q), 3),
            "corp_bonds_to_gdp_end_pct": round(corp_bonds_to_gdp_end_pct, 2),
            "firm_loans_to_gdp_end_pct": round(firm_loans_to_gdp_end_pct, 2),
            "mortgages_to_gdp_end_pct": round(mortgages_to_gdp_end_pct, 2),
            "priv_debt_to_gdp_end_pct": round(priv_debt_to_gdp_end_pct, 2),
            "tax_rev_to_gdp_avg_pct": round(statistics.mean(tax_rev_to_gdp_q), 2),
            "non_int_gov_ex_ubi_to_gdp_avg_pct": round(statistics.mean(non_int_gov_ex_ubi_gdp_q), 2),
            "ubi_per_adult_avg_usd": round(statistics.mean(ubi_per_adult_q), 2),
            "ubi_per_adult_end_usd": round(statistics.mean(tail_ubi_per_adult), 2),
            "sovereign_defaults_cum_k": round(sim.cum_sovereign_default_cents / 100_000.0, 2),
            "sovereign_default_qtrs": int(sim.cum_sovereign_default_qtrs),
            "priv_tbill_share_end_pct": round(statistics.mean(tail_priv_tbill_share), 2),
            "fed_monetized_share_pct": round(fed_monetized_share_pct, 2),
            "fed_monetized_cum_k": round(sim.cum_fed_monetized_cents / 100_000.0, 2),
            "austerity_quarters": int(austerity_quarters),
            "public_debt_to_gdp_end_pct": round(public_debt_to_gdp_end_pct, 2),
            "debt_service_to_tax_end_pct": round(debt_service_to_tax_end_pct, 2),
            "corp_bonds_mod_wealth_share_avg_pct": round(statistics.mean(mod_wealth_cb_share_q), 2) if mod_wealth_cb_share_q else 0.0,
            "corp_bonds_mod_wealth_share_end_pct": round(statistics.mean(tail_mod_cb_share), 2) if tail_mod_cb_share else 0.0,
            "hh_service_rev_avg_k": round(statistics.mean(hh_service_rev_k_q), 2),
            "hh_service_rev_end_k": round(statistics.mean(tail_hh_service_k), 2),
            "mean_lux_goods_end": round(statistics.mean(tail_lux_goods), 2),
            "lux_services_u_end": round(statistics.mean(tail_lux_serv), 2),

            # Real Output, Productivity & Capital
            "real_output_per_adult_avg": round(statistics.mean(real_out_per_adult_q), 2),
            "real_output_per_adult_end": round(statistics.mean(tail_real_out_per_adult), 2),
            "mean_tfp_end": round(float(last_state["economy_mean_tfp"]), 4),
            "med_tfp_end": round(float(last_state["med_frontier_tfp"]), 4),
            "capital_per_adult_end": round(statistics.mean(tail_capital_per_adult), 3),

            # Demographics, Living Standards & Labor
            "souls_end": int(souls_end),
            "le_median_yrs": round(statistics.median(annual_le_samples), 2) if annual_le_samples else 0.0,
            "le_end_yrs": round(statistics.mean(annual_le_samples[-4:]), 2) if annual_le_samples else 0.0,
            "famine_quarters": int(famine_quarters),
            "avg_work_hours_frac_end": round(statistics.mean(tail_work_hours), 4),

            # Prices, Financial Stability & Inequality
            "cpi_inflation_cagr_pct": round(cpi_inflation_cagr_pct, 3),
            "bank_failures_total": int(last_diag["bank_failures_cum"]),
            "real_fdic_bailout_total_k": round(real_fdic_bailout_total_k, 2),
            "fdic_bailout_total_k": round(fdic_bailout_total_k, 2),
            "wealth_gini_end": round(wealth_gini_end, 4),
            "top1_wealth_share_end_pct": round(top1_wealth_share_end_pct, 2),
            "real_tax_rev_per_adult_end": round(statistics.mean(tail_real_tax_per_adult), 2),

            # Integrity
            "total_tx": int(sim.ledger.tx_seq),
            "max_sfc_drift_cents": int(max_sfc_drift_cents),
            "nan_inf_count": int(nan_inf_count),
            "crashed": False,
            "error": None,
        }
        for v in metrics.values():
            if _is_bad_float(v):
                metrics["nan_inf_count"] += 1

        out: Dict[str, Any] = {"metrics": metrics}
        if record_yearly:
            out["yearly"] = yearly_trajectory
        return out

    except Exception as exc:
        return {
            "metrics": {
                "mode": mode_name,
                "market_clearing_treasury": mkt_treasury,
                "coupled_spending": coupled_spend,
                "top_tax_pct": top_tax_pct,
                "world_seed": world_seed,
                "quarters": quarters,
                "runtime_sec": round(time.perf_counter() - t0, 2),
                "total_tx": 0,
                "max_sfc_drift_cents": -1,
                "nan_inf_count": 0,
                "crashed": True,
                "error": repr(exc),
            }
        }


METRIC_KEYS: List[str] = [
    "tbill_yield_avg_pct",
    "tbill_yield_end_pct",
    "tbill_yield_max_pct",
    "corp_bond_yield_avg_pct",
    "corp_bonds_to_gdp_end_pct",
    "firm_loans_to_gdp_end_pct",
    "mortgages_to_gdp_end_pct",
    "priv_debt_to_gdp_end_pct",
    "tax_rev_to_gdp_avg_pct",
    "non_int_gov_ex_ubi_to_gdp_avg_pct",
    "ubi_per_adult_avg_usd",
    "ubi_per_adult_end_usd",
    "sovereign_defaults_cum_k",
    "sovereign_default_qtrs",
    "priv_tbill_share_end_pct",
    "fed_monetized_share_pct",
    "fed_monetized_cum_k",
    "austerity_quarters",
    "public_debt_to_gdp_end_pct",
    "debt_service_to_tax_end_pct",
    "corp_bonds_mod_wealth_share_avg_pct",
    "corp_bonds_mod_wealth_share_end_pct",
    "hh_service_rev_avg_k",
    "hh_service_rev_end_k",
    "mean_lux_goods_end",
    "lux_services_u_end",
    "real_output_per_adult_avg",
    "real_output_per_adult_end",
    "mean_tfp_end",
    "med_tfp_end",
    "capital_per_adult_end",
    "souls_end",
    "le_median_yrs",
    "le_end_yrs",
    "famine_quarters",
    "avg_work_hours_frac_end",
    "cpi_inflation_cagr_pct",
    "bank_failures_total",
    "real_fdic_bailout_total_k",
    "wealth_gini_end",
    "top1_wealth_share_end_pct",
    "real_tax_rev_per_adult_end",
    "total_tx",
    "max_sfc_drift_cents",
]


def aggregate_cell(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    ref = rows[0]
    ok = [r for r in rows if not r["crashed"]]
    cell: Dict[str, Any] = {
        "mode": ref["mode"],
        "market_clearing_treasury": ref["market_clearing_treasury"],
        "coupled_spending": ref["coupled_spending"],
        "fed_backstop": ref.get("fed_backstop", False),
        "top_tax_pct": ref["top_tax_pct"],
        "n_runs": len(rows),
        "n_ok": len(ok),
        "n_crashed": len(rows) - len(ok),
        "mean": {},
        "std": {},
    }
    for k in METRIC_KEYS:
        vals = [float(r[k]) for r in ok if k in r and r[k] is not None]
        if vals:
            cell["mean"][k] = round(statistics.mean(vals), 4)
            cell["std"][k] = round(statistics.stdev(vals), 4) if len(vals) >= 2 else 0.0
    return cell


def print_summary_tables(cells: List[Dict[str, Any]]) -> None:
    print("\n=== 100-YEAR (400-QUARTER) 2x2 SOVEREIGN BOND & FISCAL COUPLING COMPARISON (3-Seed Means) ===")
    hdr = (
        f"{'Mode':<13} {'Tax%':>4} | {'Tx/Y%':>5} {'G/Y%':>5} {'UBI$':>5} | "
        f"{'PubD%':>6} {'PrvD%':>6} {'FL%':>5} {'Mrt%':>5} {'CB%':>5} | "
        f"{'TBY%':>5} {'Def$k':>6} {'Mon%':>5} | "
        f"{'Y/AdE':>5} {'TFP':>5} {'CPI%':>5} {'Fail':>4} {'ModCB':>5} {'HHSvc':>5}"
    )
    print(hdr)
    print("-" * len(hdr))
    for c in cells:
        m = c["mean"]
        print(
            f"{c['mode']:<13} {c['top_tax_pct']:>4.0f} | "
            f"{m['tax_rev_to_gdp_avg_pct']:>5.1f} {m['non_int_gov_ex_ubi_to_gdp_avg_pct']:>5.1f} {m['ubi_per_adult_end_usd']:>5.1f} | "
            f"{m['public_debt_to_gdp_end_pct']:>6.1f} {m['priv_debt_to_gdp_end_pct']:>6.1f} "
            f"{m['firm_loans_to_gdp_end_pct']:>5.1f} {m['mortgages_to_gdp_end_pct']:>5.1f} {m['corp_bonds_to_gdp_end_pct']:>5.1f} | "
            f"{m['tbill_yield_end_pct']:>5.2f} {m['sovereign_defaults_cum_k']:>6.0f} {m['fed_monetized_share_pct']:>5.1f} | "
            f"{m['real_output_per_adult_end']:>5.0f} {m['mean_tfp_end']:>5.3f} {m['cpi_inflation_cagr_pct']:>5.2f} "
            f"{m['bank_failures_total']:>4.1f} {m['corp_bonds_mod_wealth_share_end_pct']:>5.1f} {m['hh_service_rev_end_k']:>5.1f}"
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="Multi-Mode Sovereign Bond, Fiscal & Private Debt Experiment")
    parser.add_argument("--workers", type=int, default=10, help="Max worker processes (default: 10)")
    parser.add_argument("--years", type=int, default=HORIZON_YEARS, help="Horizon in years (default: 100)")
    parser.add_argument(
        "--modes",
        type=str,
        default="",
        help="Optional comma-separated subset of modes (e.g. 'mkt_coupled,mkt_fixed,mkt_optc_cpl,mkt_optc_fix,fed_coupled')",
    )
    parser.add_argument(
        "--vice-markets",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Enable adult-only Hazardous / Vice Luxury Markets (default: True)",
    )
    vice_leg_grp = parser.add_mutually_exclusive_group()
    vice_leg_grp.add_argument(
        "--vice-legal",
        dest="vice_legal",
        action="store_true",
        default=False,
        help="Legalize vice markets (2x aversion, taxed, zero seizures)",
    )
    vice_leg_grp.add_argument(
        "--vice-illegal",
        "--no-vice-legal",
        dest="vice_legal",
        action="store_false",
        help="Prohibit vice markets (5x aversion, untaxed, police seizures; default)",
    )
    parser.add_argument(
        "--pay-ior",
        action=argparse.BooleanOptionalAction,
        default=False,
        help="Pay Central Bank Interest on Reserves (IORB = 0.90 * policy_rate) to commercial banks (default: False)",
    )
    parser.add_argument("--out-json", type=str, default="results/sovereign_century_2x2.json")
    args = parser.parse_args()

    quarters = args.years * 4
    max_workers = max(1, min(args.workers, os.cpu_count() or 10))

    if args.modes.strip():
        want_m = {x.strip() for x in args.modes.split(",") if x.strip()}
        selected_modes = [m for m in MODES if m[0] in want_m]
    else:
        selected_modes = list(MODES)

    specs: List[Dict[str, Any]] = []
    for mode_name, mkt_flag, cpl_flag, bs_flag in selected_modes:
        for tax in TAX_REGIMES:
            for seed in MATCHED_SEEDS:
                specs.append({
                    "mode": mode_name,
                    "market_clearing_treasury": mkt_flag,
                    "coupled_spending": cpl_flag,
                    "fed_backstop": bs_flag,
                    "enable_vice_markets": bool(args.vice_markets),
                    "vice_legal": bool(args.vice_legal),
                    "pay_ior": bool(args.pay_ior),
                    "top_tax_pct": tax,
                    "fed_rate_pct": FED_RATE_PCT,
                    "reserve_req_pct": RESERVE_REQ_PCT,
                    "world_seed": seed,
                    "nat_seed": 90_000 + seed,
                    "quarters": quarters,
                    "record_yearly": (seed == 42),
                })

    print(
        f"Starting 2x2 Sovereign Century Experiment: {len(specs)} worlds x {quarters}q "
        f"({len(specs) * quarters:,} total quarters) | Fed={FED_RATE_PCT}% RRR={RESERVE_REQ_PCT}% | workers={max_workers}",
        flush=True,
    )
    t0 = time.perf_counter()
    world_metrics: List[Dict[str, Any]] = []
    seed42_trajectories: Dict[str, List[Dict[str, Any]]] = {}

    with ProcessPoolExecutor(max_workers=max_workers) as pool:
        for idx, res in enumerate(pool.map(run_century_world, specs, chunksize=1), start=1):
            m = res["metrics"]
            world_metrics.append(m)
            if "yearly" in res:
                key = f"{m['mode']}_tax{int(m['top_tax_pct'])}"
                seed42_trajectories[key] = res["yearly"]
            status = "CRASH" if m["crashed"] else "OK"
            if m["crashed"]:
                info = f"err={m['error']}"
            else:
                info = (
                    f"tx={m['total_tx']:,} drift={m['max_sfc_drift_cents']}c nan={m['nan_inf_count']} | "
                    f"TBY={m['tbill_yield_avg_pct']:.2f}%/{m['tbill_yield_end_pct']:.2f}% Priv={m['priv_tbill_share_end_pct']:.1f}% "
                    f"Mon={m['fed_monetized_share_pct']:.1f}% AustQ={m['austerity_quarters']} | "
                    f"D/Y={m['public_debt_to_gdp_end_pct']:.0f}% DS/Tx={m['debt_service_to_tax_end_pct']:.0f}% | "
                    f"Y/Ad={m['real_output_per_adult_end']:.0f} TFP={m['mean_tfp_end']:.3f} Fail={m['bank_failures_total']}"
                )
            print(
                f"[{idx:>2}/{len(specs)}] {status} {m['mode']:<11} Tax={m['top_tax_pct']:>2.0f}% seed={m['world_seed']:<3} "
                f"({m['runtime_sec']:>5.1f}s) | {info}",
                flush=True,
            )

    runtime_sec = round(time.perf_counter() - t0, 2)
    total_crashes = sum(1 for r in world_metrics if r["crashed"])
    total_nan_inf = sum(int(r.get("nan_inf_count", 0)) for r in world_metrics)
    max_drift = max((int(r.get("max_sfc_drift_cents", 0)) for r in world_metrics if not r["crashed"]), default=-1)
    total_tx = sum(int(r.get("total_tx", 0)) for r in world_metrics)

    grouped: Dict[Tuple[str, float], List[Dict[str, Any]]] = {}
    for r in world_metrics:
        grouped.setdefault((r["mode"], r["top_tax_pct"]), []).append(r)

    cells = [
        aggregate_cell(grouped[(mode_name, tax)])
        for mode_name, _, _, _ in selected_modes
        for tax in TAX_REGIMES
    ]

    payload: Dict[str, Any] = {
        "meta": {
            "simulator": "ControllableMacroEconomyV53",
            "fed_rate_pct": FED_RATE_PCT,
            "reserve_req_pct": RESERVE_REQ_PCT,
            "modes": [
                {"name": nm, "market_clearing_treasury": mkt, "coupled_spending": cpl, "fed_backstop": bs}
                for nm, mkt, cpl, bs in selected_modes
            ],
            "tax_regimes": TAX_REGIMES,
            "seeds": MATCHED_SEEDS,
            "horizon_years": args.years,
            "horizon_quarters": quarters,
            "total_worlds": len(world_metrics),
            "total_quarters": len(world_metrics) * quarters,
            "total_tx": total_tx,
            "total_crashes": total_crashes,
            "total_nan_inf": total_nan_inf,
            "max_sfc_drift_cents": max_drift,
            "runtime_sec": runtime_sec,
        },
        "cells": cells,
        "seed42_trajectories": seed42_trajectories,
        "worlds": world_metrics,
    }

    out_p = Path(args.out_json)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(
        f"\nCompleted {len(world_metrics)} century worlds ({total_tx:,} tx) in {runtime_sec:.1f}s | "
        f"Crashes={total_crashes} NaN/Inf={total_nan_inf} MaxDrift=${max_drift / 100.0:.2f}\n"
        f"Saved JSON -> {out_p} ({out_p.stat().st_size / 1024:.1f} KB)"
    )
    print_summary_tables(cells)
    if total_crashes > 0 or total_nan_inf > 0 or max_drift != 0:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
