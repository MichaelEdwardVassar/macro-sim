"""
run_vice_experiment.py
Controlled 60-Year (240-Quarter) Comparative Experiment for Toggleable Hazardous / Vice Luxury Markets:
  3 Vice Regimes:
    1. vice_off     : enable_vice_markets=False (clean baseline)
    2. vice_illegal : enable_vice_markets=True, vice_legal=False (5x aversion, policing/seizures, untaxed)
    3. vice_legal   : enable_vice_markets=True, vice_legal=True  (2x aversion, taxable + 10% excise, zero seizures)
  x 3 Tax / Safety-Net Regimes (15% Low Tax / no UBI, 35% Mid Tax, 55% High Tax / Zero-Debt UBI)
  x 3 Matched Seeds ([42, 101, 202]) = 27 sixty-year worlds (6,480 quarters), plus Seed-42 yearly trajectories.

Default macro environment: Fed=4.0%, RRR=10.0%, market_clearing_treasury=True, coupled_spending=True, fed_backstop=True (Option C).
Saves structured JSON -> results/vice_legal_vs_illegal_60y.json.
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

from explorer_v53 import compute_period_life_expectancy_yrs
from run_policy_grid import InstrumentedPolicyEconomyV53

VICE_REGIMES: List[Tuple[str, bool, bool]] = [
    ("vice_off", False, False),
    ("vice_illegal", True, False),
    ("vice_legal", True, True),
]
TAX_REGIMES: List[float] = [15.0, 35.0, 55.0]
MATCHED_SEEDS: List[int] = [42, 101, 202]
FED_RATE_PCT: float = 4.0
RESERVE_REQ_PCT: float = 10.0
HORIZON_YEARS: int = 60
HORIZON_QUARTERS: int = HORIZON_YEARS * 4


def run_vice_world(spec: Dict[str, Any]) -> Dict[str, Any]:
    vice_mode = str(spec["vice_mode"])
    enable_vice = bool(spec["enable_vice_markets"])
    vice_legal = bool(spec["vice_legal"])
    top_tax_pct = float(spec["top_tax_pct"])
    fed_rate_pct = float(spec.get("fed_rate_pct", FED_RATE_PCT))
    reserve_req_pct = float(spec.get("reserve_req_pct", RESERVE_REQ_PCT))
    mkt_treasury = bool(spec.get("market_clearing_treasury", True))
    coupled_spend = bool(spec.get("coupled_spending", True))
    fed_backstop = bool(spec.get("fed_backstop", True))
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
            enable_vice_markets=enable_vice,
            vice_legal=vice_legal,
        )
        sim.set_manual_policy(
            fed_rate_pct=fed_rate_pct,
            top_tax_pct=top_tax_pct,
            reserve_req_pct=reserve_req_pct,
            gov_spend_mult=1.0,
            market_clearing_treasury=mkt_treasury,
            coupled_spending=coupled_spend,
            fed_backstop=fed_backstop,
            enable_vice_markets=enable_vice,
            vice_legal=vice_legal,
        )

        init_alive = [c for c in sim.citizens.values() if c.alive]
        souls_start = len(init_alive) + sum(len(c.dependents_qtrs) for c in init_alive)
        known_alive = {c.hid for c in init_alive}
        cpi_start = float(sim.price_index)

        # Accumulators
        all_death_ages: List[float] = []
        annual_le_samples: List[float] = []
        births_total = 0
        deaths_total = 0
        crime_total = 0
        seizures_total = 0
        enforce_total = 0
        remissions_total = 0
        excise_total_k = 0.0
        fines_total_k = 0.0
        vice_total_rev_cum_k = 0.0

        vg_price_q: List[float] = []
        vs_price_q: List[float] = []
        vg_pw_q: List[float] = []
        vs_pw_q: List[float] = []
        vg_prov_q: List[float] = []
        vs_prov_q: List[float] = []
        v_cons_q: List[float] = []
        vg_rev_k_q: List[float] = []
        vs_rev_k_q: List[float] = []
        vg_u_q: List[float] = []
        vs_u_q: List[float] = []
        v_rev_gdp_q: List[float] = []
        addict_pct_q: List[float] = []
        habit_q: List[float] = []
        med_cov_q: List[float] = []
        health_q: List[float] = []
        tax_gdp_q: List[float] = []
        ubi_usd_q: List[float] = []
        ubi_w_ratio_q: List[float] = []
        unemp_rate_q: List[float] = []
        real_out_pa_q: List[float] = []
        med_tfp_early_samples: List[float] = []

        # Early (Y5..Y15 -> Q17..Q60) vs Late (Y46..Y60 -> Q181..Q240)
        early_addict: List[float] = []
        late_addict: List[float] = []
        early_habit: List[float] = []
        late_habit: List[float] = []
        tail_start_q = max(1, quarters - 19)

        # Yearly buffers (for Seed-42 trajectory)
        yr_births = 0
        yr_deaths = 0
        yr_rem = 0
        yr_seiz = 0
        yr_crime = 0
        yr_excise_k = 0.0
        yr_vg_p: List[float] = []
        yr_vs_p: List[float] = []
        yr_vg_pw: List[float] = []
        yr_vs_pw: List[float] = []
        yr_vg_prov: List[float] = []
        yr_vs_prov: List[float] = []
        yr_v_cons: List[float] = []
        yr_vg_rev_k: List[float] = []
        yr_vs_rev_k: List[float] = []
        yr_addict: List[float] = []
        yr_habit: List[float] = []
        yr_ubi: List[float] = []
        yr_real_y: List[float] = []
        yearly_rows: List[Dict[str, Any]] = []

        max_drift_cents = 0
        nan_inf_count = 0
        last_state: Dict[str, Any] = {}
        last_diag: Dict[str, Any] = {}

        for q in range(1, quarters + 1):
            prev_kids = sum(len(sim.citizens[h].dependents_qtrs) for h in known_alive)
            state, diag = sim.step_town()
            last_state, last_diag = state, diag

            drift = abs(sum(sim.ledger.balances.values()))
            if drift > max_drift_cents:
                max_drift_cents = drift
            for v in state.values():
                if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
                    nan_inf_count += 1
            for v in diag.values():
                if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
                    nan_inf_count += 1

            cur_alive_ids = {k for k, c in sim.citizens.items() if c.alive}
            just_died = known_alive - cur_alive_ids
            just_grad = cur_alive_ids - known_alive
            for hid in just_died:
                all_death_ages.append(sim.citizens[hid].age_qtrs / 4.0)
            known_alive = cur_alive_ids

            alive_c = [sim.citizens[h] for h in cur_alive_ids]
            n_adults = max(1, len(alive_c))
            n_kids = sum(len(c.dependents_qtrs) for c in alive_c)
            n_souls = len(alive_c) + n_kids
            births_q = max(0, n_kids - (prev_kids - len(just_grad)))
            deaths_q = len(just_died)
            births_total += births_q
            deaths_total += deaths_q

            w_unsk_usd = max(1.0, sim._guild_weighted_wage("UNSKILLED") / 100.0)
            vg_p = float(diag.get("vice_goods_price_usd", 0.0))
            vs_p = float(diag.get("vice_serv_price_usd", 0.0))
            vg_pw = vg_p / w_unsk_usd
            vs_pw = vs_p / w_unsk_usd
            vg_pr = float(diag.get("vice_goods_providers", 0))
            vs_pr = float(diag.get("vice_serv_providers", 0))
            v_cons = float(diag.get("vice_consumers_cnt", 0))
            vg_rk = float(diag.get("vice_goods_rev_k", 0.0))
            vs_rk = float(diag.get("vice_serv_rev_k", 0.0))
            vg_u = float(diag.get("vice_goods_u", 0.0))
            vs_u = float(diag.get("vice_serv_u", 0.0))
            add_p = float(diag.get("addicted_adults_pct", 0.0))
            hab_m = float(diag.get("mean_vice_habit", 0.0))
            rem_q = int(diag.get("vice_med_remissions_cnt", 0))
            seiz_q = int(diag.get("vice_seizures_cnt", 0))
            enf_q = int(diag.get("vice_enforcement_incidents", 0))
            exc_k = float(diag.get("vice_excise_tax_k", 0.0))
            fin_k = float(diag.get("vice_fines_k", 0.0))
            crm_q = int(diag.get("crime_incidents", 0))
            ubi_u = float(diag.get("ubi_per_adult_usd", 0.0))
            med_c = float(diag.get("med_coverage_pct", 100.0))
            med_tfp = float(state.get("med_frontier_tfp", 1.0))

            crime_total += crm_q
            seizures_total += seiz_q
            enforce_total += enf_q
            remissions_total += rem_q
            excise_total_k += exc_k
            fines_total_k += fin_k
            vice_total_rev_cum_k += vg_rk + vs_rk

            vg_price_q.append(vg_p)
            vs_price_q.append(vs_p)
            vg_pw_q.append(vg_pw)
            vs_pw_q.append(vs_pw)
            vg_prov_q.append(vg_pr)
            vs_prov_q.append(vs_pr)
            v_cons_q.append(v_cons)
            vg_rev_k_q.append(vg_rk)
            vs_rev_k_q.append(vs_rk)
            vg_u_q.append(vg_u)
            vs_u_q.append(vs_u)
            addict_pct_q.append(add_p)
            habit_q.append(hab_m)
            med_cov_q.append(med_c)
            health_q.append(sum(c.health for c in alive_c) / n_adults)
            tax_gdp_q.append(float(diag.get("tax_rev_gdp_pct", 0.0)))
            ubi_usd_q.append(ubi_u)
            ubi_w_ratio_q.append(ubi_u / w_unsk_usd)

            va_gdp_q_k = max(0.01, float(diag.get("va_gdp_ann_k", 100.0)) / 4.0)
            v_rev_gdp_q.append(100.0 * (vg_rk + vs_rk) / va_gdp_q_k)

            lf = max(1, sum(1 for c in alive_c if not c.retired and c.apprentice_in is None and c.health >= 0.45))
            unemp_rate_q.append(100.0 * float(state["unemployed"]) / lf)
            real_y_pa = (sim._q_real_out_base_cents / 100.0) / n_adults
            real_out_pa_q.append(real_y_pa)

            if 17 <= q <= 60:
                early_addict.append(add_p)
                early_habit.append(hab_m)
                if 37 <= q <= 44:
                    med_tfp_early_samples.append(med_tfp)
            if q >= max(1, quarters - 59):
                late_addict.append(add_p)
                late_habit.append(hab_m)

            if record_yearly:
                yr_births += births_q
                yr_deaths += deaths_q
                yr_rem += rem_q
                yr_seiz += seiz_q
                yr_crime += crm_q
                yr_excise_k += exc_k
                yr_vg_p.append(vg_p)
                yr_vs_p.append(vs_p)
                yr_vg_pw.append(vg_pw)
                yr_vs_pw.append(vs_pw)
                yr_vg_prov.append(vg_pr)
                yr_vs_prov.append(vs_pr)
                yr_v_cons.append(v_cons)
                yr_vg_rev_k.append(vg_rk)
                yr_vs_rev_k.append(vs_rk)
                yr_addict.append(add_p)
                yr_habit.append(hab_m)
                yr_ubi.append(ubi_u)
                yr_real_y.append(real_y_pa)

            if q % 4 == 0:
                le_now = compute_period_life_expectancy_yrs(
                    alive_c,
                    med_frontier_tfp=med_tfp,
                    med_coverage=float(getattr(sim, "last_med_coverage", 1.0)),
                    mean_vice_ill_q=float(diag.get("mean_vice_ill_q", 0.0)),
                )
                annual_le_samples.append(le_now)
                if record_yearly:
                    yearly_rows.append({
                        "year": q // 4,
                        "quarter": q,
                        "souls": n_souls,
                        "births_yr": yr_births,
                        "deaths_yr": yr_deaths,
                        "period_le_yrs": le_now,
                        "med_frontier_tfp": round(med_tfp, 4),
                        "vice_goods_price_usd": round(statistics.mean(yr_vg_p), 2),
                        "vice_serv_price_usd": round(statistics.mean(yr_vs_p), 2),
                        "vice_goods_price_wage_ratio": round(statistics.mean(yr_vg_pw), 3),
                        "vice_serv_price_wage_ratio": round(statistics.mean(yr_vs_pw), 3),
                        "vice_goods_providers": round(statistics.mean(yr_vg_prov), 1),
                        "vice_serv_providers": round(statistics.mean(yr_vs_prov), 1),
                        "vice_consumers_cnt": round(statistics.mean(yr_v_cons), 1),
                        "vice_goods_rev_k": round(statistics.mean(yr_vg_rev_k), 2),
                        "vice_serv_rev_k": round(statistics.mean(yr_vs_rev_k), 2),
                        "addicted_adults_pct": round(statistics.mean(yr_addict), 2),
                        "mean_vice_habit": round(statistics.mean(yr_habit), 4),
                        "vice_med_remissions_yr": yr_rem,
                        "vice_seizures_yr": yr_seiz,
                        "crime_incidents_yr": yr_crime,
                        "vice_excise_tax_yr_k": round(yr_excise_k, 2),
                        "ubi_per_adult_usd": round(statistics.mean(yr_ubi), 2),
                        "real_output_per_adult": round(statistics.mean(yr_real_y), 1),
                        "mean_tfp": round(float(state["economy_mean_tfp"]), 4),
                    })
                    yr_births = 0
                    yr_deaths = 0
                    yr_rem = 0
                    yr_seiz = 0
                    yr_crime = 0
                    yr_excise_k = 0.0
                    yr_vg_p.clear()
                    yr_vs_p.clear()
                    yr_vg_pw.clear()
                    yr_vs_pw.clear()
                    yr_vg_prov.clear()
                    yr_vs_prov.clear()
                    yr_v_cons.clear()
                    yr_vg_rev_k.clear()
                    yr_vs_rev_k.clear()
                    yr_addict.clear()
                    yr_habit.clear()
                    yr_ubi.clear()
                    yr_real_y.clear()

        dead_vice_habits = sum(
            1 for c in sim.citizens.values()
            if (not c.alive) and getattr(c, "vice_habit", 0.0) != 0.0
        )
        final_alive = [c for c in sim.citizens.values() if c.alive]
        adults_end = len(final_alive)
        kids_end = sum(len(c.dependents_qtrs) for c in final_alive)
        souls_end = adults_end + kids_end
        years_eff = max(1.0, quarters / 4.0)
        cpi_end = max(1e-6, float(sim.price_index))
        cpi_cagr = 100.0 * ((cpi_end / max(1e-6, cpi_start)) ** (1.0 / years_eff) - 1.0)

        tail_slice = slice(tail_start_q - 1, None)
        metrics: Dict[str, Any] = {
            "vice_mode": vice_mode,
            "enable_vice_markets": enable_vice,
            "vice_legal": vice_legal,
            "top_tax_pct": top_tax_pct,
            "world_seed": world_seed,
            "crashed": False,
            "error": None,
            "runtime_sec": round(time.perf_counter() - t0, 2),
            "total_tx": sim.ledger.tx_seq,
            "max_sfc_drift_cents": max_drift_cents,
            "nan_inf_count": nan_inf_count,
            "dead_vice_habits": dead_vice_habits,
            "bank_failures_total": sum(sim.bank_failures_total.values()),
            # Prices (Nominal & Real Wage-Normalized)
            "vice_goods_price_avg_usd": round(statistics.mean(vg_price_q), 2),
            "vice_goods_price_end_usd": round(statistics.mean(vg_price_q[tail_slice]), 2),
            "vice_goods_price_wage_ratio_avg": round(statistics.mean(vg_pw_q), 3),
            "vice_goods_price_wage_ratio_end": round(statistics.mean(vg_pw_q[tail_slice]), 3),
            "vice_serv_price_avg_usd": round(statistics.mean(vs_price_q), 2),
            "vice_serv_price_end_usd": round(statistics.mean(vs_price_q[tail_slice]), 2),
            "vice_serv_price_wage_ratio_avg": round(statistics.mean(vs_pw_q), 3),
            "vice_serv_price_wage_ratio_end": round(statistics.mean(vs_pw_q[tail_slice]), 3),
            # Providers, Consumers & Volume
            "vice_goods_providers_avg": round(statistics.mean(vg_prov_q), 2),
            "vice_goods_providers_end": round(statistics.mean(vg_prov_q[tail_slice]), 2),
            "vice_serv_providers_avg": round(statistics.mean(vs_prov_q), 2),
            "vice_serv_providers_end": round(statistics.mean(vs_prov_q[tail_slice]), 2),
            "vice_consumers_avg": round(statistics.mean(v_cons_q), 1),
            "vice_consumers_end": round(statistics.mean(v_cons_q[tail_slice]), 1),
            "vice_goods_rev_avg_k": round(statistics.mean(vg_rev_k_q), 2),
            "vice_serv_rev_avg_k": round(statistics.mean(vs_rev_k_q), 2),
            "vice_total_rev_cum_k": round(vice_total_rev_cum_k, 1),
            "vice_rev_to_gdp_avg_pct": round(statistics.mean(v_rev_gdp_q), 2),
            "vice_goods_u_avg": round(statistics.mean(vg_u_q), 2),
            "vice_serv_u_avg": round(statistics.mean(vs_u_q), 2),
            # Addiction & Medical Treatment over 60 Years
            "addicted_adults_avg_pct": round(statistics.mean(addict_pct_q), 2),
            "addicted_adults_early_pct": round(statistics.mean(early_addict), 2) if early_addict else 0.0,
            "addicted_adults_late_pct": round(statistics.mean(late_addict), 2) if late_addict else 0.0,
            "addicted_adults_end_pct": round(statistics.mean(addict_pct_q[tail_slice]), 2),
            "mean_vice_habit_avg": round(statistics.mean(habit_q), 4),
            "mean_vice_habit_early": round(statistics.mean(early_habit), 4) if early_habit else 0.0,
            "mean_vice_habit_late": round(statistics.mean(late_habit), 4) if late_habit else 0.0,
            "mean_vice_habit_end": round(statistics.mean(habit_q[tail_slice]), 4),
            "vice_med_remissions_total": remissions_total,
            "vice_med_remissions_avg_q": round(remissions_total / max(1, quarters), 2),
            "med_frontier_tfp_early": round(statistics.mean(med_tfp_early_samples), 4) if med_tfp_early_samples else 1.0,
            "med_frontier_tfp_end": round(float(last_state.get("med_frontier_tfp", 1.0)), 4),
            "med_coverage_avg_pct": round(statistics.mean(med_cov_q), 2),
            # Population, Fertility & Life Expectancy
            "souls_start": souls_start,
            "souls_end": souls_end,
            "adults_end": adults_end,
            "kids_end": kids_end,
            "births_total": births_total,
            "deaths_total": deaths_total,
            "births_per_yr_avg": round(births_total / years_eff, 2),
            "le_median_yrs": round(statistics.median(annual_le_samples), 2) if annual_le_samples else 0.0,
            "le_end_yrs": round(statistics.mean(annual_le_samples[-5:]), 2) if annual_le_samples else 0.0,
            "death_age_median_yrs": round(statistics.median(all_death_ages), 2) if all_death_ages else 0.0,
            "mean_health_avg": round(statistics.mean(health_q), 4),
            # Crime, Policing, Fiscal & UBI
            "crime_incidents_total": crime_total,
            "crime_incidents_avg_q": round(crime_total / max(1, quarters), 2),
            "vice_seizures_total": seizures_total,
            "vice_seizures_avg_q": round(seizures_total / max(1, quarters), 2),
            "vice_enforcement_incidents_total": enforce_total,
            "vice_excise_tax_total_k": round(excise_total_k, 1),
            "vice_excise_tax_avg_k": round(excise_total_k / max(1, quarters), 2),
            "vice_fines_total_k": round(fines_total_k, 1),
            "tax_rev_to_gdp_avg_pct": round(statistics.mean(tax_gdp_q), 2),
            "ubi_per_adult_avg_usd": round(statistics.mean(ubi_usd_q), 2),
            "ubi_per_adult_end_usd": round(statistics.mean(ubi_usd_q[tail_slice]), 2),
            "ubi_real_wage_ratio_avg": round(statistics.mean(ubi_w_ratio_q), 3),
            "unemp_rate_avg_pct": round(statistics.mean(unemp_rate_q), 2),
            "real_output_per_adult_end": round(statistics.mean(real_out_pa_q[tail_slice]), 1),
            "mean_tfp_end": round(float(last_state.get("economy_mean_tfp", 1.0)), 4),
            "cpi_inflation_cagr_pct": round(cpi_cagr, 2),
        }
        out: Dict[str, Any] = {"metrics": metrics}
        if record_yearly:
            out["yearly"] = yearly_rows
        return out
    except Exception as exc:
        return {
            "metrics": {
                "vice_mode": vice_mode,
                "enable_vice_markets": enable_vice,
                "vice_legal": vice_legal,
                "top_tax_pct": top_tax_pct,
                "world_seed": world_seed,
                "crashed": True,
                "error": repr(exc),
                "runtime_sec": round(time.perf_counter() - t0, 2),
            }
        }


AGG_KEYS: List[str] = [
    "vice_goods_price_avg_usd",
    "vice_goods_price_end_usd",
    "vice_goods_price_wage_ratio_avg",
    "vice_goods_price_wage_ratio_end",
    "vice_serv_price_avg_usd",
    "vice_serv_price_end_usd",
    "vice_serv_price_wage_ratio_avg",
    "vice_serv_price_wage_ratio_end",
    "vice_goods_providers_avg",
    "vice_goods_providers_end",
    "vice_serv_providers_avg",
    "vice_serv_providers_end",
    "vice_consumers_avg",
    "vice_consumers_end",
    "vice_goods_rev_avg_k",
    "vice_serv_rev_avg_k",
    "vice_total_rev_cum_k",
    "vice_rev_to_gdp_avg_pct",
    "vice_goods_u_avg",
    "vice_serv_u_avg",
    "addicted_adults_avg_pct",
    "addicted_adults_early_pct",
    "addicted_adults_late_pct",
    "addicted_adults_end_pct",
    "mean_vice_habit_avg",
    "mean_vice_habit_early",
    "mean_vice_habit_late",
    "mean_vice_habit_end",
    "vice_med_remissions_total",
    "vice_med_remissions_avg_q",
    "med_frontier_tfp_early",
    "med_frontier_tfp_end",
    "med_coverage_avg_pct",
    "souls_end",
    "adults_end",
    "kids_end",
    "births_total",
    "deaths_total",
    "births_per_yr_avg",
    "le_median_yrs",
    "le_end_yrs",
    "death_age_median_yrs",
    "mean_health_avg",
    "crime_incidents_total",
    "crime_incidents_avg_q",
    "vice_seizures_total",
    "vice_seizures_avg_q",
    "vice_enforcement_incidents_total",
    "vice_excise_tax_total_k",
    "vice_excise_tax_avg_k",
    "vice_fines_total_k",
    "tax_rev_to_gdp_avg_pct",
    "ubi_per_adult_avg_usd",
    "ubi_per_adult_end_usd",
    "ubi_real_wage_ratio_avg",
    "unemp_rate_avg_pct",
    "real_output_per_adult_end",
    "mean_tfp_end",
    "cpi_inflation_cagr_pct",
    "bank_failures_total",
]


def aggregate_cell(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    ok_rows = [r for r in rows if not r.get("crashed", False)]
    ref = rows[0]
    cell: Dict[str, Any] = {
        "vice_mode": ref["vice_mode"],
        "enable_vice_markets": ref["enable_vice_markets"],
        "vice_legal": ref["vice_legal"],
        "top_tax_pct": ref["top_tax_pct"],
        "n_seeds": len(ok_rows),
        "crashes": len(rows) - len(ok_rows),
        "mean": {},
        "std": {},
    }
    if not ok_rows:
        return cell
    for k in AGG_KEYS:
        vals = [float(r[k]) for r in ok_rows if k in r]
        if vals:
            cell["mean"][k] = round(statistics.mean(vals), 4)
            cell["std"][k] = round(statistics.stdev(vals), 4) if len(vals) >= 2 else 0.0
    return cell


def print_summary_tables(cells: List[Dict[str, Any]]) -> None:
    print("\n=== TABLE 1: 60-YEAR VICE MARKETS, STREET PRICES (x WAGE), PROVIDERS & VOLUME (3-Seed Means) ===")
    h1 = (
        f"{'ViceMode':<13} {'Tax%':>4} | {'Pg/w':>5} {'Ps/w':>5} | {'ProvG':>5} {'ProvS':>5} {'Cons':>5} | "
        f"{'Vol$k':>7} {'V/GDP':>5} | {'Seiz':>5} {'Exc$k':>6} {'Crim':>5} | {'UBI$':>5} {'Tx/Y%':>5}"
    )
    print(h1)
    print("-" * len(h1))
    for c in cells:
        m = c["mean"]
        print(
            f"{c['vice_mode']:<13} {c['top_tax_pct']:>4.0f} | "
            f"{m['vice_goods_price_wage_ratio_avg']:>5.2f} {m['vice_serv_price_wage_ratio_avg']:>5.2f} | "
            f"{m['vice_goods_providers_avg']:>5.1f} {m['vice_serv_providers_avg']:>5.1f} {m['vice_consumers_avg']:>5.1f} | "
            f"{m['vice_total_rev_cum_k']:>7.0f} {m['vice_rev_to_gdp_avg_pct']:>5.2f} | "
            f"{m['vice_seizures_total']:>5.0f} {m['vice_excise_tax_total_k']:>6.0f} {m['crime_incidents_total']:>5.0f} | "
            f"{m['ubi_per_adult_end_usd']:>5.1f} {m['tax_rev_to_gdp_avg_pct']:>5.1f}"
        )

    print("\n=== TABLE 2: ADDICTION, MEDICAL TFP TREATMENT, POPULATION & LIFE EXPECTANCY (3-Seed Means) ===")
    h2 = (
        f"{'ViceMode':<13} {'Tax%':>4} | {'AddE%':>5} {'AddL%':>5} {'HabE':>5} {'HabL':>5} {'Rem':>5} | "
        f"{'Med10':>5} {'Med60':>5} | {'Souls':>6} {'Births':>6} {'LEMed':>5} {'LEEnd':>5} {'DthMd':>5} | {'Y/AdE':>5}"
    )
    print(h2)
    print("-" * len(h2))
    for c in cells:
        m = c["mean"]
        print(
            f"{c['vice_mode']:<13} {c['top_tax_pct']:>4.0f} | "
            f"{m['addicted_adults_early_pct']:>5.2f} {m['addicted_adults_late_pct']:>5.2f} "
            f"{m['mean_vice_habit_early']:>5.3f} {m['mean_vice_habit_late']:>5.3f} {m['vice_med_remissions_total']:>5.0f} | "
            f"{m['med_frontier_tfp_early']:>5.2f} {m['med_frontier_tfp_end']:>5.2f} | "
            f"{m['souls_end']:>6.0f} {m['births_total']:>6.0f} "
            f"{m['le_median_yrs']:>5.1f} {m['le_end_yrs']:>5.1f} {m['death_age_median_yrs']:>5.1f} | "
            f"{m['real_output_per_adult_end']:>5.0f}"
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="Controlled 60-Year Vice Markets Comparative Experiment")
    parser.add_argument("--years", type=int, default=HORIZON_YEARS)
    parser.add_argument("--workers", type=int, default=10)
    parser.add_argument("--market-clearing-treasury", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--coupled-spending", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--fed-backstop", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--out-json", type=str, default="results/vice_legal_vs_illegal_60y.json")
    args = parser.parse_args()

    quarters = args.years * 4
    max_workers = max(1, min(args.workers, os.cpu_count() or 10))

    specs: List[Dict[str, Any]] = []
    for vice_mode, en_v, leg_v in VICE_REGIMES:
        for tax in TAX_REGIMES:
            for seed in MATCHED_SEEDS:
                specs.append({
                    "vice_mode": vice_mode,
                    "enable_vice_markets": en_v,
                    "vice_legal": leg_v,
                    "top_tax_pct": tax,
                    "fed_rate_pct": FED_RATE_PCT,
                    "reserve_req_pct": RESERVE_REQ_PCT,
                    "market_clearing_treasury": bool(args.market_clearing_treasury),
                    "coupled_spending": bool(args.coupled_spending),
                    "fed_backstop": bool(args.fed_backstop),
                    "world_seed": seed,
                    "nat_seed": 90_000 + seed,
                    "quarters": quarters,
                    "record_yearly": (seed == 42),
                })

    print(
        f"Starting 60-Year Vice Markets Comparative Experiment: {len(specs)} worlds x {quarters}q "
        f"({len(specs) * quarters:,} total quarters) | Fed={FED_RATE_PCT}% RRR={RESERVE_REQ_PCT}% "
        f"mkt={args.market_clearing_treasury} backstop={args.fed_backstop} | workers={max_workers}",
        flush=True,
    )
    t0 = time.perf_counter()
    world_metrics: List[Dict[str, Any]] = []
    seed42_trajectories: Dict[str, List[Dict[str, Any]]] = {}

    with ProcessPoolExecutor(max_workers=max_workers) as pool:
        for idx, res in enumerate(pool.map(run_vice_world, specs, chunksize=1), start=1):
            m = res["metrics"]
            world_metrics.append(m)
            if "yearly" in res:
                key = f"{m['vice_mode']}_tax{int(m['top_tax_pct'])}"
                seed42_trajectories[key] = res["yearly"]
            status = "CRASH" if m["crashed"] else "OK"
            if m["crashed"]:
                info = f"err={m['error']}"
            else:
                info = (
                    f"tx={m['total_tx']:,} drift={m['max_sfc_drift_cents']}c nan={m['nan_inf_count']} deadH={m['dead_vice_habits']} | "
                    f"Pg/w={m['vice_goods_price_wage_ratio_avg']:.2f} Ps/w={m['vice_serv_price_wage_ratio_avg']:.2f} "
                    f"Prov={m['vice_goods_providers_avg']:.1f}/{m['vice_serv_providers_avg']:.1f} | "
                    f"Add={m['addicted_adults_early_pct']:.1f}%->{m['addicted_adults_late_pct']:.1f}% Med={m['med_frontier_tfp_end']:.2f} | "
                    f"Souls={m['souls_end']} B={m['births_total']} LE={m['le_median_yrs']:.1f}y/{m['le_end_yrs']:.1f}y Crim={m['crime_incidents_total']}"
                )
            print(
                f"[{idx:>2}/{len(specs)}] {status} {m['vice_mode']:<12} Tax={m['top_tax_pct']:>2.0f}% seed={m['world_seed']:<3} "
                f"({m['runtime_sec']:>5.1f}s) | {info}",
                flush=True,
            )

    runtime_sec = round(time.perf_counter() - t0, 2)
    total_crashes = sum(1 for r in world_metrics if r["crashed"])
    total_nan_inf = sum(int(r.get("nan_inf_count", 0)) for r in world_metrics)
    total_dead_hab = sum(int(r.get("dead_vice_habits", 0)) for r in world_metrics)
    max_drift = max((int(r.get("max_sfc_drift_cents", 0)) for r in world_metrics if not r["crashed"]), default=-1)
    total_tx = sum(int(r.get("total_tx", 0)) for r in world_metrics)

    grouped: Dict[Tuple[str, float], List[Dict[str, Any]]] = {}
    for r in world_metrics:
        grouped.setdefault((r["vice_mode"], r["top_tax_pct"]), []).append(r)

    cells = [
        aggregate_cell(grouped[(vm, tax)])
        for vm, _, _ in VICE_REGIMES
        for tax in TAX_REGIMES
    ]

    payload: Dict[str, Any] = {
        "meta": {
            "simulator": "ControllableMacroEconomyV53",
            "fed_rate_pct": FED_RATE_PCT,
            "reserve_req_pct": RESERVE_REQ_PCT,
            "market_clearing_treasury": bool(args.market_clearing_treasury),
            "coupled_spending": bool(args.coupled_spending),
            "fed_backstop": bool(args.fed_backstop),
            "vice_regimes": [
                {"name": nm, "enable_vice_markets": en, "vice_legal": leg}
                for nm, en, leg in VICE_REGIMES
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
            "total_dead_vice_habits": total_dead_hab,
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
        f"\nCompleted {len(world_metrics)} sixty-year worlds ({total_tx:,} tx) in {runtime_sec:.1f}s | "
        f"Crashes={total_crashes} NaN/Inf={total_nan_inf} DeadViceHabits={total_dead_hab} MaxDrift=${max_drift / 100.0:.2f}\n"
        f"Saved JSON -> {out_p} ({out_p.stat().st_size / 1024:.1f} KB)"
    )
    print_summary_tables(cells)
    if total_crashes > 0 or total_nan_inf > 0 or total_dead_hab > 0 or max_drift != 0:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
