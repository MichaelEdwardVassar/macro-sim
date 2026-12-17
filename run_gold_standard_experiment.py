"""
run_gold_standard_experiment.py
Experiment 5 — 100-Year (400-Quarter) Gold Standard Century Experiment.

Design (14 Policy Cells x 3 Paired Seeds [101, 202, 303] = 42 Century Worlds = 16,800 quarters):
  Common baseline across all 42 worlds:
    market_clearing_treasury=True, coupled_spending=True, reserve_req_pct=10.0,
    enable_vice_markets=True, vice_legal=False, nat_seed = 90000 + world_seed, 400 quarters (100y).

  Block A — Gold Standard Anatomy, Mechanisms & External Shocks (Tax=35%, pay_ior=False, fed_backstop=False):
    1. gold40_base:       gold_standard, cover=40%, elastic mining, hoarding=True,  shock=none
    2. gold100_base:      gold_standard, cover=100%, elastic mining, hoarding=True, shock=none
    3. gold40_no_hoard:   gold_standard, cover=40%, elastic mining, hoarding=False, shock=none
    4. gold40_fixed_mine: gold_standard, cover=40%, fixed 1.5%/yr,  hoarding=True,  shock=none
    5. gold40_drain1929:  gold_standard, cover=40%, elastic mining, hoarding=True,  shock=drain_1929 (-30% Q160..167)
    6. gold40_klondike:   gold_standard, cover=40%, elastic mining, hoarding=True,  shock=discovery_boom (3x Q160..175)

  Block B — Fiscal-Gold Collision (elastic mining, hoarding=True, shock=none, pay_ior=False, fed_backstop=False):
    7. gold40_tax15:      gold_standard, cover=40%,  top_tax=15%
    8. gold40_tax55:      gold_standard, cover=40%,  top_tax=55%
    9. gold100_tax15:     gold_standard, cover=100%, top_tax=15%

  Block C — Century Fiat & Rule Benchmarks (Tax=35%, fed_backstop=False, exact same 3 paired seeds):
   10. ngdp_lvl4:         ngdp_level 4.0%, pay_ior=False
   11. ngdp_lvl4_sterior: ngdp_level 4.0%, pay_ior=True, sterilize_ior=True
   12. friedman_k4:       base_money_growth 4.0%, pay_ior=False
   13. taylor_2pct:       taylor_rule 2.0%, pay_ior=False
   14. fixed_45:          fixed_rate 4.5%, pay_ior=False

Outputs full structured JSON (with 400q trajectories, Q160..200/Q160..220 impulse windows,
debt-deflation stress decomposition, and exact paired t-tests df=2)
-> results/exp5_gold_standard.json.

Usage:
  .venv/bin/python run_gold_standard_experiment.py --smoke
  .venv/bin/python run_gold_standard_experiment.py --workers 12 --out-json results/exp5_gold_standard.json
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
from manual_policy_sim_v53 import ControllableMacroEconomyV53
from run_ior_rrr_experiment import paired_ttest
from run_policy_grid import InstrumentedPolicyEconomyV53, _is_bad_float


MATCHED_SEEDS: List[int] = [101, 202, 303]
RESERVE_REQ_PCT: float = 10.0
INIT_FED_RATE_PCT: float = 4.5
HORIZON_YEARS: int = 100
HORIZON_QUARTERS: int = HORIZON_YEARS * 4


class GoldInstrumentedEconomyV53(InstrumentedPolicyEconomyV53):
    """Zero-physics-change observer subclass forwarding Gold Standard configuration parameters."""

    def __init__(
        self,
        world_seed: int = 42,
        nat_seed: int = 90042,
        init_reserve_req_pct: float = 10.0,
        init_gov_spend_mult: float = 1.0,
        market_clearing_treasury: bool = True,
        coupled_spending: bool = True,
        fed_backstop: bool = False,
        enable_vice_markets: bool = True,
        vice_legal: bool = False,
        pay_ior: bool = False,
        monetary_regime: str = "fixed_rate",
        monetary_target_pct: float = 4.0,
        sterilize_ior: bool = False,
        gold_cover_pct: float = 40.0,
        gold_mining_mode: str = "elastic",
        gold_hoarding_runs: bool = True,
        gold_shock_mode: str = "none",
    ) -> None:
        self._q_phase = 0
        self._q_resolved_early = False
        self._q_in_prod = False
        self._q_pending_firm = None
        self._reset_q_metrics()
        ControllableMacroEconomyV53.__init__(
            self,
            world_seed=world_seed,
            nat_seed=nat_seed,
            init_reserve_req_pct=init_reserve_req_pct,
            init_gov_spend_mult=init_gov_spend_mult,
            market_clearing_treasury=market_clearing_treasury,
            coupled_spending=coupled_spending,
            fed_backstop=fed_backstop,
            enable_vice_markets=enable_vice_markets,
            vice_legal=vice_legal,
            pay_ior=pay_ior,
            monetary_regime=monetary_regime,
            monetary_target_pct=monetary_target_pct,
            sterilize_ior=sterilize_ior,
            gold_cover_pct=gold_cover_pct,
            gold_mining_mode=gold_mining_mode,
            gold_hoarding_runs=gold_hoarding_runs,
            gold_shock_mode=gold_shock_mode,
        )


METRIC_KEYS: List[str] = [
    # Macro & Nominal
    "ngdp_cagr_pct",
    "ngdp_yoy_mean_pct",
    "ngdp_yoy_std_pct",
    "cpi_inflation_cagr_pct",
    "cpi_yoy_std_pct",
    "cpi_min",
    "cpi_max",
    "cpi_end",
    "deflation_qtrs",
    "severe_deflation_qtrs",
    "policy_rate_avg_pct",
    "policy_rate_max_pct",
    "policy_rate_std_pct",
    "policy_rate_end_pct",
    "zlb_quarters",
    "base_money_cagr_pct",
    "tbill_yield_avg_pct",
    "corp_bond_yield_avg_pct",
    # Real Economy, Welfare & Inequality
    "real_output_per_adult_avg",
    "real_output_per_adult_end",
    "real_output_yoy_std_pct",
    "real_consumption_per_adult_end",
    "mean_tfp_end",
    "med_frontier_tfp_end",
    "capital_per_adult_end",
    "unemp_rate_avg_pct",
    "unemp_rate_max_pct",
    "unemp_rate_std_pct",
    "unemp_rate_end_pct",
    "le_median_yrs",
    "le_end_yrs",
    "souls_end",
    "pop_growth_pct",
    "wealth_gini_end",
    "top1_wealth_share_end_pct",
    "famine_quarters",
    "homeownership_end_pct",
    "real_ubi_per_adult_avg",
    # Financial, Fiscal & Debt-Deflation Stress
    "bank_failures_total",
    "real_fdic_bailout_total_k",
    "bail_in_total_k",
    "real_bail_in_total_k",
    "bank_car_avg_pct",
    "actual_reserve_ratio_avg_pct",
    "sovereign_defaults_cum_k",
    "real_sovereign_defaults_cum_k",
    "sovereign_default_qtrs",
    "austerity_quarters",
    "pub_debt_gdp_avg_pct",
    "pub_debt_gdp_end_pct",
    "priv_debt_gdp_avg_pct",
    "priv_debt_gdp_end_pct",
    "debt_service_to_tax_avg_pct",
    "foreclosures_total",
    "foreclosures_per_q_defl",
    "foreclosures_per_q_infl",
    "foreclosures_defl_minus_infl",
    "bank_loss_rate_ann_avg_pct",
    "bank_loss_rate_defl_pct",
    "bank_loss_rate_infl_pct",
    "corp_bond_loss_ann_avg_pct",
    "corp_bond_loss_defl_pct",
    "corp_bond_loss_infl_pct",
    "priv_debt_gdp_defl_pct",
    "priv_debt_gdp_infl_pct",
    # Gold Standard Telemetry
    "gold_cover_actual_avg_pct",
    "gold_cover_actual_min_pct",
    "gold_cover_breach_qtrs",
    "fed_gold_oz_start",
    "fed_gold_oz_end",
    "fed_gold_oz_min",
    "fed_gold_oz_max",
    "hh_gold_coin_oz_avg",
    "hh_gold_coin_oz_max",
    "hh_gold_coin_share_max_pct",
    "gold_mining_gdp_avg_pct",
    "gold_mining_gdp_max_pct",
    "gold_mined_oz_avg_q",
    "gold_mined_oz_total",
    "gold_convertibility_suspended_qtrs",
    "gold_wall_hits_total",
    "gold_wall_hit_qtrs",
    "gold_run_unmet_cum_k",
    "fed_monetized_cents",
    "fed_monetized_share_pct",
    # Shock Impulse-Response Window Q160..200 (Drain 1929)
    "w160_200_cpi_chg_pct",
    "w160_200_cpi_min",
    "w160_200_defl_qtrs",
    "w160_200_sev_defl_qtrs",
    "w160_200_rate_avg_pct",
    "w160_200_rate_max_pct",
    "w160_200_real_out_pa_avg",
    "w160_200_unemp_avg_pct",
    "w160_200_unemp_max_pct",
    "w160_200_tfp_end",
    "w160_200_bank_failures",
    "w160_200_foreclosures",
    "w160_200_cover_min_pct",
    "w160_200_hoard_max_oz",
    "w160_200_wall_hits",
    "w160_200_susp_qtrs",
    "w160_200_mining_gdp_avg_pct",
    # Shock Impulse-Response Window Q160..220 (Klondike Discovery Boom)
    "w160_220_cpi_chg_pct",
    "w160_220_cpi_max",
    "w160_220_defl_qtrs",
    "w160_220_rate_avg_pct",
    "w160_220_rate_max_pct",
    "w160_220_real_out_pa_avg",
    "w160_220_unemp_avg_pct",
    "w160_220_tfp_end",
    "w160_220_bank_failures",
    "w160_220_cover_avg_pct",
    "w160_220_mining_gdp_avg_pct",
    "w160_220_mining_gdp_max_pct",
    "w160_220_gold_mined_oz_sum",
    # Integrity
    "total_tx",
    "max_sfc_drift_cents",
    "nan_inf_count",
    "zombie_bank_qtrs",
    "ghost_zombie_qtrs",
]

STAT_METRICS: List[str] = [
    "ngdp_cagr_pct",
    "cpi_inflation_cagr_pct",
    "cpi_yoy_std_pct",
    "cpi_min",
    "cpi_max",
    "cpi_end",
    "deflation_qtrs",
    "severe_deflation_qtrs",
    "policy_rate_avg_pct",
    "policy_rate_max_pct",
    "policy_rate_std_pct",
    "zlb_quarters",
    "real_output_per_adult_avg",
    "real_output_per_adult_end",
    "real_output_yoy_std_pct",
    "mean_tfp_end",
    "unemp_rate_avg_pct",
    "unemp_rate_max_pct",
    "le_end_yrs",
    "souls_end",
    "wealth_gini_end",
    "famine_quarters",
    "bank_failures_total",
    "real_bail_in_total_k",
    "sovereign_default_qtrs",
    "real_sovereign_defaults_cum_k",
    "pub_debt_gdp_end_pct",
    "priv_debt_gdp_end_pct",
    "foreclosures_total",
    "foreclosures_defl_minus_infl",
    "bank_loss_rate_ann_avg_pct",
    "gold_cover_actual_avg_pct",
    "gold_cover_actual_min_pct",
    "gold_cover_breach_qtrs",
    "fed_gold_oz_end",
    "hh_gold_coin_oz_avg",
    "hh_gold_coin_oz_max",
    "gold_mining_gdp_avg_pct",
    "gold_mining_gdp_max_pct",
    "gold_convertibility_suspended_qtrs",
    "gold_wall_hits_total",
    # Shock window metrics
    "w160_200_cpi_chg_pct",
    "w160_200_defl_qtrs",
    "w160_200_sev_defl_qtrs",
    "w160_200_rate_avg_pct",
    "w160_200_rate_max_pct",
    "w160_200_real_out_pa_avg",
    "w160_200_unemp_avg_pct",
    "w160_200_unemp_max_pct",
    "w160_200_tfp_end",
    "w160_200_bank_failures",
    "w160_200_foreclosures",
    "w160_200_cover_min_pct",
    "w160_200_hoard_max_oz",
    "w160_200_wall_hits",
    "w160_200_susp_qtrs",
    "w160_220_cpi_chg_pct",
    "w160_220_cpi_max",
    "w160_220_rate_avg_pct",
    "w160_220_real_out_pa_avg",
    "w160_220_unemp_avg_pct",
    "w160_220_tfp_end",
    "w160_220_bank_failures",
    "w160_220_cover_avg_pct",
    "w160_220_mining_gdp_avg_pct",
    "w160_220_mining_gdp_max_pct",
    "w160_220_gold_mined_oz_sum",
]

TRAJ_FIELDS: List[str] = [
    "ngdp_ann_k",
    "cpi",
    "cpi_yoy_pct",
    "policy_rate_pct",
    "real_out_pa",
    "unemp_pct",
    "mean_tfp",
    "souls",
    "pub_debt_gdp_pct",
    "priv_debt_gdp_pct",
    "bank_failures_cum",
    "foreclosures",
    "gold_cover_actual_pct",
    "fed_gold_oz",
    "hh_gold_coin_oz",
    "gold_mining_gdp_pct",
    "gold_mined_oz_q",
    "gold_wall_hits",
    "gold_susp_cum",
    "bail_in_k",
]


def _safe_float(x: float, cap: float = 1e15) -> float:
    if math.isnan(x):
        return 0.0
    if math.isinf(x):
        return cap if x > 0 else -cap
    return max(-cap, min(cap, x))


def _mean_or_zero(xs: List[float]) -> float:
    return statistics.mean(xs) if xs else 0.0


def run_gold_world(spec: Dict[str, Any]) -> Dict[str, Any]:
    cell_id = str(spec["cell_id"])
    block = str(spec["block"])
    monetary_regime = str(spec["monetary_regime"])
    monetary_target_pct = float(spec.get("monetary_target_pct", 4.0))
    init_fed_pct = float(spec.get("init_fed_pct", INIT_FED_RATE_PCT))
    top_tax_pct = float(spec["top_tax_pct"])
    fed_backstop = bool(spec.get("fed_backstop", False))
    pay_ior = bool(spec.get("pay_ior", False))
    sterilize_ior = bool(spec.get("sterilize_ior", False))
    gold_cover_pct = float(spec.get("gold_cover_pct", 40.0))
    gold_mining_mode = str(spec.get("gold_mining_mode", "elastic"))
    gold_hoarding_runs = bool(spec.get("gold_hoarding_runs", True))
    gold_shock_mode = str(spec.get("gold_shock_mode", "none"))
    world_seed = int(spec["world_seed"])
    nat_seed = int(spec.get("nat_seed", 90_000 + world_seed))
    quarters = int(spec.get("quarters", HORIZON_QUARTERS))

    t0 = time.perf_counter()
    try:
        sim = GoldInstrumentedEconomyV53(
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
            gold_cover_pct=gold_cover_pct,
            gold_mining_mode=gold_mining_mode,
            gold_hoarding_runs=gold_hoarding_runs,
            gold_shock_mode=gold_shock_mode,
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
            gold_cover_pct=gold_cover_pct,
            gold_mining_mode=gold_mining_mode,
            gold_hoarding_runs=gold_hoarding_runs,
            gold_shock_mode=gold_shock_mode,
        )

        init_alive = [c for c in sim.citizens.values() if c.alive]
        souls_start = len(init_alive) + sum(len(c.dependents_qtrs) for c in init_alive)
        cpi_start = max(1e-6, float(sim.price_index))
        fed_gold_oz_start = float(sim.fed_gold_oz)
        tail_start_q = max(1, quarters - 15)

        # Accumulators
        ngdp_yoy_l: List[float] = []
        cpi_hist: List[float] = [cpi_start]
        cpi_yoy_l: List[float] = []
        cpi_q_vals: List[float] = []
        deflation_qtrs = 0
        severe_deflation_qtrs = 0

        real_out_pa_hist: List[float] = []
        real_out_yoy_l: List[float] = []
        pol_rate_q: List[float] = []
        tbill_yield_q: List[float] = []
        corp_bond_yield_q: List[float] = []
        pub_debt_gdp_q: List[float] = []
        priv_debt_gdp_q: List[float] = []
        tbill_int_k_q: List[float] = []
        tax_rev_k_q: List[float] = []
        real_ubi_pa_q: List[float] = []
        real_sov_def_cum_k = 0.0
        real_fdic_cum_k = 0.0
        bail_in_cum_k = 0.0
        real_bail_in_cum_k = 0.0
        austerity_quarters = 0
        zlb_quarters = 0

        bank_car_q: List[float] = []
        actual_rrr_q: List[float] = []
        unemp_rate_q: List[float] = []
        annual_le_samples: List[float] = []
        famine_quarters = 0

        # Debt-deflation stress accumulators
        foreclosures_total = 0
        foreclosures_defl_q: List[float] = []
        foreclosures_infl_q: List[float] = []
        bank_loss_ann_q: List[float] = []
        bank_loss_defl_q: List[float] = []
        bank_loss_infl_q: List[float] = []
        cb_loss_ann_q: List[float] = []
        cb_loss_defl_q: List[float] = []
        cb_loss_infl_q: List[float] = []
        priv_debt_defl_q: List[float] = []
        priv_debt_infl_q: List[float] = []

        # Gold telemetry accumulators
        gold_cover_q: List[float] = []
        gold_cover_breach_qtrs = 0
        fed_gold_q: List[float] = []
        hh_gold_q: List[float] = []
        hh_gold_share_q: List[float] = []
        gold_mining_gdp_q: List[float] = []
        gold_mined_oz_q: List[float] = []
        gold_wall_hits_total = 0
        gold_wall_hit_qtrs = 0
        gold_run_unmet_cum_cents = 0

        # Impulse-response window accumulators
        cpi_q159 = cpi_start
        w200_cpi: List[float] = []
        w200_defl_q = 0
        w200_sev_defl_q = 0
        w200_rate: List[float] = []
        w200_real_out: List[float] = []
        w200_unemp: List[float] = []
        w200_tfp_end = 1.0
        w200_bank_fail = 0
        w200_forecl = 0
        w200_cover: List[float] = []
        w200_hoard: List[float] = []
        w200_wall_hits = 0
        w200_susp_q = 0
        w200_mining_gdp: List[float] = []

        w220_cpi: List[float] = []
        w220_defl_q = 0
        w220_rate: List[float] = []
        w220_real_out: List[float] = []
        w220_unemp: List[float] = []
        w220_tfp_end = 1.0
        w220_bank_fail = 0
        w220_cover: List[float] = []
        w220_mining_gdp: List[float] = []
        w220_mined_oz_sum = 0.0

        # Tail smoothing (final 16 quarters = Y97..Y100)
        tail_pol_rate: List[float] = []
        tail_pub_debt_gdp: List[float] = []
        tail_priv_debt_gdp: List[float] = []
        tail_real_out_pa: List[float] = []
        tail_real_cons_pa: List[float] = []
        tail_capital_pa: List[float] = []
        tail_unemp: List[float] = []
        tail_own: List[float] = []

        ngdp_q4_k = 0.0
        bm_q4_k = 0.0
        prev_susp_cum = 0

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
            cpi_q_vals.append(cpi_now)
            cpi_yoy_now = (
                ((cpi_hist[-1] / max(1e-6, cpi_hist[-5])) - 1.0) * 100.0
                if len(cpi_hist) >= 5
                else float(state["inflation_ann_pct"])
            )
            if q == 159:
                cpi_q159 = cpi_now

            ngdp_k_now = float(diag["ngdp_ann_k"])
            if q == 4:
                ngdp_q4_k = max(1e-6, ngdp_k_now)
                bm_q4_k = max(1e-6, float(diag["base_money_k"]))
            if q >= 8:
                ngdp_yoy_l.append(_safe_float(float(diag["ngdp_yoy_pct"]), cap=1e4))
                cpi_yoy_l.append(_safe_float(cpi_yoy_now, cap=1e4))
            if q >= 5:
                if cpi_yoy_now < 0.0:
                    deflation_qtrs += 1
                if cpi_yoy_now < -2.0:
                    severe_deflation_qtrs += 1

            pr_now = float(diag["policy_rate_pct"])
            pol_rate_q.append(pr_now)
            if pr_now <= 0.25:
                zlb_quarters += 1

            tbill_yield_q.append(float(diag["tbill_yield_pct"]))
            corp_bond_yield_q.append(float(diag["corp_bond_yield_pct"]))

            pub_gdp_now = float(diag["pub_debt_gdp_pct"])
            priv_gdp_now = float(diag["priv_debt_gdp_pct"])
            pub_debt_gdp_q.append(pub_gdp_now)
            priv_debt_gdp_q.append(priv_gdp_now)
            tbill_int_k_q.append(float(diag["tbill_interest_k"]))
            tax_rev_k_q.append(float(diag["tax_rev_k"]))
            real_ubi_pa_q.append(float(diag.get("ubi_per_adult_usd", 0.0)) / cpi_fac)
            real_sov_def_cum_k += float(diag.get("sovereign_defaults_k", 0.0)) / cpi_fac
            real_fdic_cum_k += float(diag.get("fdic_bailout_k", 0.0)) / cpi_fac
            bi_k_now = float(diag.get("bail_in_haircut_k", 0.0))
            bail_in_cum_k += bi_k_now
            real_bail_in_cum_k += bi_k_now / cpi_fac
            if float(diag.get("treasury_austerity_mult", 1.0)) < 0.99:
                austerity_quarters += 1

            bank_car_q.append(float(state["bank_car_pct"]))
            actual_rrr_q.append(float(diag["actual_reserve_ratio_pct"]))

            real_out_pa = (sim._q_real_out_base_cents / 100.0) / n_adults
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

            # Debt-deflation stress metrics
            forecl_q = int(state["foreclosures"]) + int(diag.get("btl_foreclosures", 0))
            foreclosures_total += forecl_q
            tot_bank_credit = max(
                1_00,
                sum(sim.ledger.get(b, "loans") + sim.ledger.get(b, "mortgages") for b in sim.banks),
            )
            tot_bank_losses = sum(sim.bank_q_losses_cents.get(b, 0) for b in sim.banks)
            bank_loss_ann_now = min(100.0, 400.0 * tot_bank_losses / float(tot_bank_credit))
            cb_loss_ann_now = float(diag.get("corp_bond_loss_ann_pct", 0.0))
            bank_loss_ann_q.append(bank_loss_ann_now)
            cb_loss_ann_q.append(cb_loss_ann_now)
            if q >= 5:
                if cpi_yoy_now < 0.0:
                    foreclosures_defl_q.append(float(forecl_q))
                    bank_loss_defl_q.append(bank_loss_ann_now)
                    cb_loss_defl_q.append(cb_loss_ann_now)
                    priv_debt_defl_q.append(priv_gdp_now)
                else:
                    foreclosures_infl_q.append(float(forecl_q))
                    bank_loss_infl_q.append(bank_loss_ann_now)
                    cb_loss_infl_q.append(cb_loss_ann_now)
                    priv_debt_infl_q.append(priv_gdp_now)

            # Gold Standard telemetry
            g_cov_now = float(diag.get("gold_cover_actual_pct", 0.0))
            fed_g_now = float(diag.get("fed_gold_oz", 0.0))
            hh_g_now = float(diag.get("hh_gold_coin_oz", 0.0))
            g_mine_gdp_now = float(diag.get("gold_mining_gdp_pct", 0.0))
            g_mined_oz_now = float(diag.get("gold_mined_oz_q", 0.0))
            g_wall_now = int(diag.get("gold_wall_hits", 0))
            g_unmet_now = int(diag.get("gold_run_unmet_cents", 0))
            g_susp_cum_now = int(diag.get("gold_convertibility_suspended_qtrs", 0))
            g_susp_this_q = max(0, g_susp_cum_now - prev_susp_cum)
            prev_susp_cum = g_susp_cum_now

            gold_cover_q.append(g_cov_now)
            if monetary_regime == "gold_standard" and g_cov_now < gold_cover_pct - 1e-6:
                gold_cover_breach_qtrs += 1
            fed_gold_q.append(fed_g_now)
            hh_gold_q.append(hh_g_now)
            tot_g_oz = fed_g_now + hh_g_now
            hh_gold_share_q.append(100.0 * hh_g_now / tot_g_oz if tot_g_oz > 1e-9 else 0.0)
            gold_mining_gdp_q.append(g_mine_gdp_now)
            gold_mined_oz_q.append(g_mined_oz_now)
            gold_wall_hits_total += g_wall_now
            if g_wall_now > 0:
                gold_wall_hit_qtrs += 1
            gold_run_unmet_cum_cents += g_unmet_now

            # Impulse-response windows (Q160..200 and Q160..220)
            bf_q = int(diag.get("bank_failures", 0))
            if 160 <= q <= 200:
                w200_cpi.append(cpi_now)
                if cpi_yoy_now < 0.0:
                    w200_defl_q += 1
                if cpi_yoy_now < -2.0:
                    w200_sev_defl_q += 1
                w200_rate.append(pr_now)
                w200_real_out.append(real_out_pa)
                w200_unemp.append(u_rate)
                w200_tfp_end = float(state["economy_mean_tfp"])
                w200_bank_fail += bf_q
                w200_forecl += forecl_q
                w200_cover.append(g_cov_now)
                w200_hoard.append(hh_g_now)
                w200_wall_hits += g_wall_now
                w200_susp_q += g_susp_this_q
                w200_mining_gdp.append(g_mine_gdp_now)
            if 160 <= q <= 220:
                w220_cpi.append(cpi_now)
                if cpi_yoy_now < 0.0:
                    w220_defl_q += 1
                w220_rate.append(pr_now)
                w220_real_out.append(real_out_pa)
                w220_unemp.append(u_rate)
                w220_tfp_end = float(state["economy_mean_tfp"])
                w220_bank_fail += bf_q
                w220_cover.append(g_cov_now)
                w220_mining_gdp.append(g_mine_gdp_now)
                w220_mined_oz_sum += g_mined_oz_now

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
            traj["cpi"].append(round(_safe_float(cpi_now, cap=1e12), 2))
            traj["cpi_yoy_pct"].append(round(_safe_float(cpi_yoy_now, cap=1e4), 2))
            traj["policy_rate_pct"].append(round(_safe_float(pr_now, cap=1e4), 2))
            traj["real_out_pa"].append(round(real_out_pa, 2))
            traj["unemp_pct"].append(round(u_rate, 2))
            traj["mean_tfp"].append(round(float(state["economy_mean_tfp"]), 4))
            traj["souls"].append(int(n_souls))
            traj["pub_debt_gdp_pct"].append(round(_safe_float(pub_gdp_now, cap=1e5), 2))
            traj["priv_debt_gdp_pct"].append(round(_safe_float(priv_gdp_now, cap=1e5), 2))
            traj["bank_failures_cum"].append(int(diag["bank_failures_cum"]))
            traj["foreclosures"].append(int(forecl_q))
            traj["gold_cover_actual_pct"].append(round(_safe_float(g_cov_now, cap=1e4), 2))
            traj["fed_gold_oz"].append(round(fed_g_now, 1))
            traj["hh_gold_coin_oz"].append(round(hh_g_now, 1))
            traj["gold_mining_gdp_pct"].append(round(g_mine_gdp_now, 3))
            traj["gold_mined_oz_q"].append(round(g_mined_oz_now, 2))
            traj["gold_wall_hits"].append(int(g_wall_now))
            traj["gold_susp_cum"].append(int(g_susp_cum_now))
            traj["bail_in_k"].append(round(bi_k_now, 2))

            if q >= tail_start_q:
                firms_l = list(sim.firms.values())
                tail_pol_rate.append(pr_now)
                tail_pub_debt_gdp.append(pub_gdp_now)
                tail_priv_debt_gdp.append(priv_gdp_now)
                tail_real_out_pa.append(real_out_pa)
                tail_real_cons_pa.append((sim._q_hh_cons_real_base_cents / 100.0) / n_adults)
                tail_capital_pa.append(sum(f.machinery + f.structures for f in firms_l) / n_adults)
                tail_unemp.append(u_rate)
                tail_own.append(float(diag["homeownership_pct"]))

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

        tot_fin_cum = int(sim.cum_fed_monetized_cents) + int(sim.cum_tbill_issued_priv_cents)
        fed_monetized_share_pct = (
            100.0 * float(sim.cum_fed_monetized_cents) / float(tot_fin_cum)
            if tot_fin_cum > 0
            else 0.0
        )
        ds_tax_avg = 100.0 * sum(tbill_int_k_q) / max(0.01, sum(tax_rev_k_q))

        if alive_end:
            net_worths_usd = sorted(sim._citizen_net_worth_cents(c) / 100.0 for c in alive_end)
            pos_nw = [max(0.0, w) for w in net_worths_usd]
            tot_pos_nw = sum(pos_nw)
            n_top1 = max(1, int(math.ceil(0.01 * len(pos_nw))))
            top1_share = (100.0 * sum(pos_nw[-n_top1:]) / max(1.0, tot_pos_nw)) if pos_nw else 0.0
            gini_end = compute_gini(net_worths_usd)
        else:
            top1_share = 0.0
            gini_end = 0.0

        f_defl = _mean_or_zero(foreclosures_defl_q)
        f_infl = _mean_or_zero(foreclosures_infl_q)

        w200_cpi_chg = ((w200_cpi[-1] / max(1e-6, cpi_q159)) - 1.0) * 100.0 if w200_cpi else 0.0
        w220_cpi_chg = ((w220_cpi[-1] / max(1e-6, cpi_q159)) - 1.0) * 100.0 if w220_cpi else 0.0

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
            "gold_cover_pct": gold_cover_pct if monetary_regime == "gold_standard" else 0.0,
            "gold_mining_mode": gold_mining_mode if monetary_regime == "gold_standard" else "n/a",
            "gold_hoarding_runs": gold_hoarding_runs if monetary_regime == "gold_standard" else False,
            "gold_shock_mode": gold_shock_mode if monetary_regime == "gold_standard" else "none",
            "world_seed": world_seed,
            "nat_seed": nat_seed,
            "quarters": quarters,
            "runtime_sec": round(time.perf_counter() - t0, 2),
            # Macro & Nominal
            "ngdp_cagr_pct": round(_safe_float(ngdp_cagr_pct, cap=1e4), 3),
            "ngdp_yoy_mean_pct": round(_safe_float(_mean_or_zero(ngdp_yoy_l), cap=1e4), 2),
            "ngdp_yoy_std_pct": round(_safe_float(statistics.stdev(ngdp_yoy_l) if len(ngdp_yoy_l) >= 2 else 0.0, cap=1e4), 2),
            "cpi_inflation_cagr_pct": round(_safe_float(cpi_cagr_pct, cap=1e4), 3),
            "cpi_yoy_std_pct": round(_safe_float(statistics.stdev(cpi_yoy_l) if len(cpi_yoy_l) >= 2 else 0.0, cap=1e4), 2),
            "cpi_min": round(_safe_float(min(cpi_q_vals), cap=1e12), 2),
            "cpi_max": round(_safe_float(max(cpi_q_vals), cap=1e12), 2),
            "cpi_end": round(_safe_float(cpi_end, cap=1e12), 2),
            "deflation_qtrs": int(deflation_qtrs),
            "severe_deflation_qtrs": int(severe_deflation_qtrs),
            "policy_rate_avg_pct": round(_safe_float(statistics.mean(pol_rate_q), cap=1e4), 2),
            "policy_rate_max_pct": round(_safe_float(max(pol_rate_q), cap=1e4), 2),
            "policy_rate_std_pct": round(_safe_float(statistics.stdev(pol_rate_q) if len(pol_rate_q) >= 2 else 0.0, cap=1e4), 2),
            "policy_rate_end_pct": round(_safe_float(statistics.mean(tail_pol_rate), cap=1e4), 2),
            "zlb_quarters": int(zlb_quarters),
            "base_money_cagr_pct": round(_safe_float(bm_cagr_pct, cap=1e4), 3),
            "tbill_yield_avg_pct": round(_safe_float(statistics.mean(tbill_yield_q), cap=1e4), 2),
            "corp_bond_yield_avg_pct": round(_safe_float(statistics.mean(corp_bond_yield_q), cap=1e4), 2),
            # Real Economy, Welfare & Inequality
            "real_output_per_adult_avg": round(statistics.mean(real_out_pa_hist), 2),
            "real_output_per_adult_end": round(statistics.mean(tail_real_out_pa), 2),
            "real_output_yoy_std_pct": round(statistics.stdev(real_out_yoy_l) if len(real_out_yoy_l) >= 2 else 0.0, 2),
            "real_consumption_per_adult_end": round(statistics.mean(tail_real_cons_pa), 2),
            "mean_tfp_end": round(float(last_state["economy_mean_tfp"]), 4),
            "med_frontier_tfp_end": round(float(last_state["med_frontier_tfp"]), 4),
            "capital_per_adult_end": round(statistics.mean(tail_capital_pa), 3),
            "unemp_rate_avg_pct": round(statistics.mean(unemp_rate_q), 2),
            "unemp_rate_max_pct": round(max(unemp_rate_q), 2),
            "unemp_rate_std_pct": round(statistics.stdev(unemp_rate_q) if len(unemp_rate_q) >= 2 else 0.0, 2),
            "unemp_rate_end_pct": round(statistics.mean(tail_unemp), 2),
            "le_median_yrs": round(statistics.median(annual_le_samples), 2) if annual_le_samples else 0.0,
            "le_end_yrs": round(statistics.mean(annual_le_samples[-4:]), 2) if annual_le_samples else 0.0,
            "souls_end": int(souls_end),
            "pop_growth_pct": round(pop_growth_pct, 2),
            "wealth_gini_end": round(gini_end, 4),
            "top1_wealth_share_end_pct": round(top1_share, 2),
            "famine_quarters": int(famine_quarters),
            "homeownership_end_pct": round(statistics.mean(tail_own), 2),
            "real_ubi_per_adult_avg": round(_safe_float(statistics.mean(real_ubi_pa_q), cap=1e9), 2),
            # Financial, Fiscal & Debt-Deflation Stress
            "bank_failures_total": int(last_diag["bank_failures_cum"]),
            "real_fdic_bailout_total_k": round(_safe_float(real_fdic_cum_k, cap=1e12), 2),
            "bail_in_total_k": round(_safe_float(bail_in_cum_k, cap=1e12), 2),
            "real_bail_in_total_k": round(_safe_float(real_bail_in_cum_k, cap=1e12), 2),
            "bank_car_avg_pct": round(_safe_float(statistics.mean(bank_car_q), cap=1e4), 2),
            "actual_reserve_ratio_avg_pct": round(_safe_float(statistics.mean(actual_rrr_q), cap=1e4), 2),
            "sovereign_defaults_cum_k": round(_safe_float(float(last_diag.get("sovereign_defaults_cum_k", 0.0)), cap=1e12), 2),
            "real_sovereign_defaults_cum_k": round(_safe_float(real_sov_def_cum_k, cap=1e12), 2),
            "sovereign_default_qtrs": int(sim.cum_sovereign_default_qtrs),
            "austerity_quarters": int(austerity_quarters),
            "pub_debt_gdp_avg_pct": round(_safe_float(statistics.mean(pub_debt_gdp_q), cap=1e5), 2),
            "pub_debt_gdp_end_pct": round(_safe_float(statistics.mean(tail_pub_debt_gdp), cap=1e5), 2),
            "priv_debt_gdp_avg_pct": round(_safe_float(statistics.mean(priv_debt_gdp_q), cap=1e5), 2),
            "priv_debt_gdp_end_pct": round(_safe_float(statistics.mean(tail_priv_debt_gdp), cap=1e5), 2),
            "debt_service_to_tax_avg_pct": round(_safe_float(ds_tax_avg, cap=1e5), 2),
            "foreclosures_total": int(foreclosures_total),
            "foreclosures_per_q_defl": round(f_defl, 3),
            "foreclosures_per_q_infl": round(f_infl, 3),
            "foreclosures_defl_minus_infl": round(f_defl - f_infl, 3),
            "bank_loss_rate_ann_avg_pct": round(_mean_or_zero(bank_loss_ann_q), 3),
            "bank_loss_rate_defl_pct": round(_mean_or_zero(bank_loss_defl_q), 3),
            "bank_loss_rate_infl_pct": round(_mean_or_zero(bank_loss_infl_q), 3),
            "corp_bond_loss_ann_avg_pct": round(_mean_or_zero(cb_loss_ann_q), 3),
            "corp_bond_loss_defl_pct": round(_mean_or_zero(cb_loss_defl_q), 3),
            "corp_bond_loss_infl_pct": round(_mean_or_zero(cb_loss_infl_q), 3),
            "priv_debt_gdp_defl_pct": round(_mean_or_zero(priv_debt_defl_q), 2),
            "priv_debt_gdp_infl_pct": round(_mean_or_zero(priv_debt_infl_q), 2),
            # Gold Standard Telemetry
            "gold_cover_actual_avg_pct": round(_mean_or_zero(gold_cover_q), 2),
            "gold_cover_actual_min_pct": round(min(gold_cover_q) if gold_cover_q else 0.0, 2),
            "gold_cover_breach_qtrs": int(gold_cover_breach_qtrs),
            "fed_gold_oz_start": round(fed_gold_oz_start, 2),
            "fed_gold_oz_end": round(float(last_diag.get("fed_gold_oz", 0.0)), 2),
            "fed_gold_oz_min": round(min(fed_gold_q) if fed_gold_q else 0.0, 2),
            "fed_gold_oz_max": round(max(fed_gold_q) if fed_gold_q else 0.0, 2),
            "hh_gold_coin_oz_avg": round(_mean_or_zero(hh_gold_q), 2),
            "hh_gold_coin_oz_max": round(max(hh_gold_q) if hh_gold_q else 0.0, 2),
            "hh_gold_coin_share_max_pct": round(max(hh_gold_share_q) if hh_gold_share_q else 0.0, 2),
            "gold_mining_gdp_avg_pct": round(_mean_or_zero(gold_mining_gdp_q), 3),
            "gold_mining_gdp_max_pct": round(max(gold_mining_gdp_q) if gold_mining_gdp_q else 0.0, 3),
            "gold_mined_oz_avg_q": round(_mean_or_zero(gold_mined_oz_q), 3),
            "gold_mined_oz_total": round(sum(gold_mined_oz_q), 2),
            "gold_convertibility_suspended_qtrs": int(last_diag.get("gold_convertibility_suspended_qtrs", 0)),
            "gold_wall_hits_total": int(gold_wall_hits_total),
            "gold_wall_hit_qtrs": int(gold_wall_hit_qtrs),
            "gold_run_unmet_cum_k": round(gold_run_unmet_cum_cents / 100_000.0, 2),
            "fed_monetized_cents": int(sim.cum_fed_monetized_cents),
            "fed_monetized_share_pct": round(fed_monetized_share_pct, 2),
            # Shock Impulse-Response Window Q160..200
            "w160_200_cpi_chg_pct": round(_safe_float(w200_cpi_chg, cap=1e4), 2),
            "w160_200_cpi_min": round(min(w200_cpi) if w200_cpi else 0.0, 2),
            "w160_200_defl_qtrs": int(w200_defl_q),
            "w160_200_sev_defl_qtrs": int(w200_sev_defl_q),
            "w160_200_rate_avg_pct": round(_mean_or_zero(w200_rate), 2),
            "w160_200_rate_max_pct": round(max(w200_rate) if w200_rate else 0.0, 2),
            "w160_200_real_out_pa_avg": round(_mean_or_zero(w200_real_out), 2),
            "w160_200_unemp_avg_pct": round(_mean_or_zero(w200_unemp), 2),
            "w160_200_unemp_max_pct": round(max(w200_unemp) if w200_unemp else 0.0, 2),
            "w160_200_tfp_end": round(w200_tfp_end, 4),
            "w160_200_bank_failures": int(w200_bank_fail),
            "w160_200_foreclosures": int(w200_forecl),
            "w160_200_cover_min_pct": round(min(w200_cover) if w200_cover else 0.0, 2),
            "w160_200_hoard_max_oz": round(max(w200_hoard) if w200_hoard else 0.0, 2),
            "w160_200_wall_hits": int(w200_wall_hits),
            "w160_200_susp_qtrs": int(w200_susp_q),
            "w160_200_mining_gdp_avg_pct": round(_mean_or_zero(w200_mining_gdp), 3),
            # Shock Impulse-Response Window Q160..220
            "w160_220_cpi_chg_pct": round(_safe_float(w220_cpi_chg, cap=1e4), 2),
            "w160_220_cpi_max": round(max(w220_cpi) if w220_cpi else 0.0, 2),
            "w160_220_defl_qtrs": int(w220_defl_q),
            "w160_220_rate_avg_pct": round(_mean_or_zero(w220_rate), 2),
            "w160_220_rate_max_pct": round(max(w220_rate) if w220_rate else 0.0, 2),
            "w160_220_real_out_pa_avg": round(_mean_or_zero(w220_real_out), 2),
            "w160_220_unemp_avg_pct": round(_mean_or_zero(w220_unemp), 2),
            "w160_220_tfp_end": round(w220_tfp_end, 4),
            "w160_220_bank_failures": int(w220_bank_fail),
            "w160_220_cover_avg_pct": round(_mean_or_zero(w220_cover), 2),
            "w160_220_mining_gdp_avg_pct": round(_mean_or_zero(w220_mining_gdp), 3),
            "w160_220_mining_gdp_max_pct": round(max(w220_mining_gdp) if w220_mining_gdp else 0.0, 3),
            "w160_220_gold_mined_oz_sum": round(w220_mined_oz_sum, 2),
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
                "top_tax_pct": top_tax_pct,
                "world_seed": world_seed,
                "quarters": quarters,
                "runtime_sec": round(time.perf_counter() - t0, 2),
                "total_tx": 0,
                "max_sfc_drift_cents": -1,
                "nan_inf_count": 0,
                "zombie_bank_qtrs": 0,
                "ghost_zombie_qtrs": 0,
                "fed_monetized_cents": 0,
                "crashed": True,
                "error": repr(exc),
            },
            "traj": {},
        }


def build_specs(quarters: int, smoke: bool = False) -> List[Dict[str, Any]]:
    seeds = [101] if smoke else MATCHED_SEEDS
    cell_defs: List[Dict[str, Any]] = [
        # Block A — Gold Standard Anatomy, Mechanisms & External Shocks (Tax=35%, IOR=Off, Backstop=Off)
        {
            "cell_id": "gold40_base", "block": "A", "label": "Gold 40% (Classical 1913 Fed)",
            "monetary_regime": "gold_standard", "monetary_target_pct": 1.5, "top_tax_pct": 35.0,
            "gold_cover_pct": 40.0, "gold_mining_mode": "elastic", "gold_hoarding_runs": True,
            "gold_shock_mode": "none", "pay_ior": False, "sterilize_ior": False,
        },
        {
            "cell_id": "gold100_base", "block": "A", "label": "Gold 100% (Peel's Act Full Cover)",
            "monetary_regime": "gold_standard", "monetary_target_pct": 1.5, "top_tax_pct": 35.0,
            "gold_cover_pct": 100.0, "gold_mining_mode": "elastic", "gold_hoarding_runs": True,
            "gold_shock_mode": "none", "pay_ior": False, "sterilize_ior": False,
        },
        {
            "cell_id": "gold40_no_hoard", "block": "A", "label": "Gold 40% (No Hoarding Runs)",
            "monetary_regime": "gold_standard", "monetary_target_pct": 1.5, "top_tax_pct": 35.0,
            "gold_cover_pct": 40.0, "gold_mining_mode": "elastic", "gold_hoarding_runs": False,
            "gold_shock_mode": "none", "pay_ior": False, "sterilize_ior": False,
        },
        {
            "cell_id": "gold40_fixed_mine", "block": "A", "label": "Gold 40% (Fixed 1.5%/yr Mining)",
            "monetary_regime": "gold_standard", "monetary_target_pct": 1.5, "top_tax_pct": 35.0,
            "gold_cover_pct": 40.0, "gold_mining_mode": "fixed", "gold_hoarding_runs": True,
            "gold_shock_mode": "none", "pay_ior": False, "sterilize_ior": False,
        },
        {
            "cell_id": "gold40_drain1929", "block": "A", "label": "Gold 40% (1929-31 Drain -30%)",
            "monetary_regime": "gold_standard", "monetary_target_pct": 1.5, "top_tax_pct": 35.0,
            "gold_cover_pct": 40.0, "gold_mining_mode": "elastic", "gold_hoarding_runs": True,
            "gold_shock_mode": "drain_1929", "pay_ior": False, "sterilize_ior": False,
        },
        {
            "cell_id": "gold40_klondike", "block": "A", "label": "Gold 40% (Klondike 3x Boom)",
            "monetary_regime": "gold_standard", "monetary_target_pct": 1.5, "top_tax_pct": 35.0,
            "gold_cover_pct": 40.0, "gold_mining_mode": "elastic", "gold_hoarding_runs": True,
            "gold_shock_mode": "discovery_boom", "pay_ior": False, "sterilize_ior": False,
        },
        # Block B — Fiscal-Gold Collision (Elastic Mining, Hoarding=True, Shock=None)
        {
            "cell_id": "gold40_tax15", "block": "B", "label": "Gold 40% · Tax 15% (Deficit Collision)",
            "monetary_regime": "gold_standard", "monetary_target_pct": 1.5, "top_tax_pct": 15.0,
            "gold_cover_pct": 40.0, "gold_mining_mode": "elastic", "gold_hoarding_runs": True,
            "gold_shock_mode": "none", "pay_ior": False, "sterilize_ior": False,
        },
        {
            "cell_id": "gold40_tax55", "block": "B", "label": "Gold 40% · Tax 55% (Surplus/UBI)",
            "monetary_regime": "gold_standard", "monetary_target_pct": 1.5, "top_tax_pct": 55.0,
            "gold_cover_pct": 40.0, "gold_mining_mode": "elastic", "gold_hoarding_runs": True,
            "gold_shock_mode": "none", "pay_ior": False, "sterilize_ior": False,
        },
        {
            "cell_id": "gold100_tax15", "block": "B", "label": "Gold 100% · Tax 15% (Peel + Deficit)",
            "monetary_regime": "gold_standard", "monetary_target_pct": 1.5, "top_tax_pct": 15.0,
            "gold_cover_pct": 100.0, "gold_mining_mode": "elastic", "gold_hoarding_runs": True,
            "gold_shock_mode": "none", "pay_ior": False, "sterilize_ior": False,
        },
        # Block C — Century Fiat & Rule Benchmarks (Tax=35%, exact same 3 paired seeds)
        {
            "cell_id": "ngdp_lvl4", "block": "C", "label": "NGDP Level 4% (IOR Off)",
            "monetary_regime": "ngdp_level", "monetary_target_pct": 4.0, "top_tax_pct": 35.0,
            "pay_ior": False, "sterilize_ior": False,
        },
        {
            "cell_id": "ngdp_lvl4_sterior", "block": "C", "label": "NGDP Level 4% (+ Sterilized IOR)",
            "monetary_regime": "ngdp_level", "monetary_target_pct": 4.0, "top_tax_pct": 35.0,
            "pay_ior": True, "sterilize_ior": True,
        },
        {
            "cell_id": "friedman_k4", "block": "C", "label": "Friedman Base Money 4%",
            "monetary_regime": "base_money_growth", "monetary_target_pct": 4.0, "top_tax_pct": 35.0,
            "pay_ior": False, "sterilize_ior": False,
        },
        {
            "cell_id": "taylor_2pct", "block": "C", "label": "Taylor Rule 2% CPI",
            "monetary_regime": "taylor_rule", "monetary_target_pct": 2.0, "top_tax_pct": 35.0,
            "pay_ior": False, "sterilize_ior": False,
        },
        {
            "cell_id": "fixed_45", "block": "C", "label": "Fixed Fed Rate 4.5%",
            "monetary_regime": "fixed_rate", "monetary_target_pct": 4.0, "top_tax_pct": 35.0,
            "init_fed_pct": 4.5, "pay_ior": False, "sterilize_ior": False,
        },
    ]

    if smoke:
        smoke_ids = {"gold40_base", "gold100_base", "gold40_drain1929", "gold40_tax15", "ngdp_lvl4"}
        cell_defs = [c for c in cell_defs if c["cell_id"] in smoke_ids]

    specs: List[Dict[str, Any]] = []
    for cdef in cell_defs:
        for s in seeds:
            sp = dict(cdef)
            sp.setdefault("init_fed_pct", INIT_FED_RATE_PCT)
            sp.setdefault("fed_backstop", False)
            sp.setdefault("gold_cover_pct", 40.0)
            sp.setdefault("gold_mining_mode", "elastic")
            sp.setdefault("gold_hoarding_runs", True)
            sp.setdefault("gold_shock_mode", "none")
            sp["world_seed"] = s
            sp["nat_seed"] = 90_000 + s
            sp["quarters"] = quarters
            specs.append(sp)
    return specs


def aggregate_cell(
    runs: List[Dict[str, Any]],
    trajs_by_seed: Dict[int, Dict[str, List[float]]],
    label: str,
) -> Dict[str, Any]:
    ok_runs = [r for r in runs if not r.get("crashed", False)]
    ref = runs[0]
    agg: Dict[str, Any] = {
        "cell_id": ref["cell_id"],
        "block": ref["block"],
        "label": label,
        "monetary_regime": ref["monetary_regime"],
        "monetary_target_pct": float(ref["monetary_target_pct"]),
        "top_tax_pct": float(ref["top_tax_pct"]),
        "pay_ior": bool(ref["pay_ior"]),
        "sterilize_ior": bool(ref["sterilize_ior"]),
        "gold_cover_pct": float(ref["gold_cover_pct"]),
        "gold_mining_mode": str(ref["gold_mining_mode"]),
        "gold_hoarding_runs": bool(ref["gold_hoarding_runs"]),
        "gold_shock_mode": str(ref["gold_shock_mode"]),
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
            ndig = 4 if fk == "mean_tfp" else (3 if fk == "gold_mining_gdp_pct" else 2)
            agg["traj_mean"][fk] = [
                round(statistics.mean(t[fk][i] for t in ok_trajs), ndig)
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
        # Gold 40% vs Century Fiat Benchmarks
        "gold40_vs_ngdp_lvl4": _pair("gold40_base", "ngdp_lvl4"),
        "gold40_vs_ngdp_lvl4_sterior": _pair("gold40_base", "ngdp_lvl4_sterior"),
        "gold40_vs_friedman_k4": _pair("gold40_base", "friedman_k4"),
        "gold40_vs_taylor_2pct": _pair("gold40_base", "taylor_2pct"),
        "gold40_vs_fixed_45": _pair("gold40_base", "fixed_45"),
        "gold100_vs_ngdp_lvl4": _pair("gold100_base", "ngdp_lvl4"),
        # Gold Mechanism Isolation
        "gold100_vs_gold40": _pair("gold100_base", "gold40_base"),
        "gold40_vs_no_hoard": _pair("gold40_base", "gold40_no_hoard"),
        "gold40_vs_fixed_mine": _pair("gold40_base", "gold40_fixed_mine"),
        # Historical External Shocks
        "drain1929_vs_gold40": _pair("gold40_drain1929", "gold40_base"),
        "klondike_vs_gold40": _pair("gold40_klondike", "gold40_base"),
        # Fiscal-Gold Collision
        "gold40_tax15_vs_tax35": _pair("gold40_tax15", "gold40_base"),
        "gold40_tax55_vs_tax35": _pair("gold40_tax55", "gold40_base"),
        "gold100_tax15_vs_gold40_tax15": _pair("gold100_tax15", "gold40_tax15"),
        "gold100_tax15_vs_gold100_tax35": _pair("gold100_tax15", "gold100_base"),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Experiment 5: 100-Year (400q) Gold Standard Century Experiment")
    parser.add_argument("--workers", type=int, default=12, help="Max worker processes (default: 12)")
    parser.add_argument("--years", type=int, default=HORIZON_YEARS, help="Horizon in years (default: 100)")
    parser.add_argument("--out-json", type=str, default="results/exp5_gold_standard.json")
    parser.add_argument("--smoke", action="store_true", help="Run quick 5-world 24q smoke check")
    args = parser.parse_args()

    quarters = 24 if (args.smoke and args.years == HORIZON_YEARS) else args.years * 4
    max_workers = max(1, min(args.workers, os.cpu_count() or 12))
    specs = build_specs(quarters=quarters, smoke=args.smoke)
    labels_by_cid = {sp["cell_id"]: sp["label"] for sp in specs}

    print(
        f"Starting Experiment 5 (100-Year Gold Standard Century Study): "
        f"{len(specs)} worlds x {quarters}q ({len(specs) * quarters:,} total quarters) | workers={max_workers}",
        flush=True,
    )
    t0 = time.perf_counter()
    worlds: List[Dict[str, Any]] = []
    trajs_by_cell_seed: Dict[str, Dict[int, Dict[str, List[float]]]] = {}

    with ProcessPoolExecutor(max_workers=max_workers) as pool:
        for idx, res in enumerate(pool.map(run_gold_world, specs, chunksize=1), start=1):
            m = res["metrics"]
            worlds.append(m)
            cid = str(m["cell_id"])
            if not m["crashed"]:
                trajs_by_cell_seed.setdefault(cid, {})[int(m["world_seed"])] = res["traj"]
                info = (
                    f"tx={m['total_tx']:,} dr={m['max_sfc_drift_cents']}c mon={m['fed_monetized_cents']}c | "
                    f"CPI={m['cpi_inflation_cagr_pct']:>+5.2f}% DefQ={m['deflation_qtrs']:>3} "
                    f"Rate={m['policy_rate_avg_pct']:>5.1f}%(max {m['policy_rate_max_pct']:>5.1f}%) | "
                    f"Cov={m['gold_cover_actual_avg_pct']:>5.1f}% Mine={m['gold_mining_gdp_avg_pct']:>4.2f}% "
                    f"Fail={m['bank_failures_total']:>3} | Y/Ad={m['real_output_per_adult_avg']:>5.1f} "
                    f"TFP={m['mean_tfp_end']:>5.3f} U={m['unemp_rate_avg_pct']:>4.1f}% LE={m['le_end_yrs']:>4.1f}y"
                )
            else:
                info = f"CRASH: {m['error']}"
            print(
                f"[{idx:>2}/{len(specs)}] {cid:<18} seed={m['world_seed']:<3} ({m['runtime_sec']:>5.1f}s) | {info}",
                flush=True,
            )

    runtime_sec = round(time.perf_counter() - t0, 2)
    total_crashes = sum(1 for r in worlds if r["crashed"])
    total_nan_inf = sum(int(r.get("nan_inf_count", 0)) for r in worlds)
    total_zombies = sum(int(r.get("zombie_bank_qtrs", 0)) for r in worlds)
    total_ghost = sum(int(r.get("ghost_zombie_qtrs", 0)) for r in worlds)
    max_drift = max((int(r.get("max_sfc_drift_cents", 0)) for r in worlds if not r["crashed"]), default=-1)
    max_gold_mon = max(
        (int(r.get("fed_monetized_cents", 0)) for r in worlds if not r["crashed"] and r["monetary_regime"] == "gold_standard"),
        default=0,
    )
    total_tx = sum(int(r.get("total_tx", 0)) for r in worlds)

    if args.smoke:
        print(
            f"\nSMOKE COMPLETE in {runtime_sec:.1f}s | Worlds={len(worlds)} | Crashes={total_crashes} | "
            f"NaN/Inf={total_nan_inf} | Zombies={total_zombies} | MaxDrift=${max_drift/100:.2f} | "
            f"MaxGoldMon=${max_gold_mon/100:.2f} | TotalTx={total_tx:,}",
            flush=True,
        )
        if total_crashes > 0 or total_nan_inf > 0 or max_drift != 0 or max_gold_mon != 0:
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
        cells[cid] = aggregate_cell(runs, trajs_by_cell_seed.get(cid, {}), labels_by_cid[cid])

    stats = compute_stats(worlds, MATCHED_SEEDS)

    print("\n" + "=" * 150)
    print("EXPERIMENT 5 SUMMARY TABLE — 100-YEAR GOLD STANDARD CENTURY STUDY (400Q, 3-SEED MEANS)")
    print("=" * 150)
    print(
        f"{'Cell':<18} | {'NGDP%':>6} {'CPI%':>6} {'DefQ':>4} {'SvDf':>4} {'Rate%':>6} {'RMax%':>6} | "
        f"{'Cov%':>5} {'Mine%':>5} {'Susp':>4} {'Wall':>5} | {'Fail':>5} {'SovQ':>4} {'PubD%':>6} | "
        f"{'Y/Ad':>6} {'TFP':>5} {'U%':>5} {'LE':>5} {'Gini':>6} {'Souls':>6}"
    )
    print("-" * 150)
    for cid in cell_order:
        m = cells[cid]["mean"]
        print(
            f"{cid:<18} | {m['ngdp_cagr_pct']:>6.2f} {m['cpi_inflation_cagr_pct']:>+6.2f} {m['deflation_qtrs']:>4.0f} "
            f"{m['severe_deflation_qtrs']:>4.0f} {m['policy_rate_avg_pct']:>6.1f} {m['policy_rate_max_pct']:>6.1f} | "
            f"{m['gold_cover_actual_avg_pct']:>5.1f} {m['gold_mining_gdp_avg_pct']:>5.2f} "
            f"{m['gold_convertibility_suspended_qtrs']:>4.0f} {m['gold_wall_hits_total']:>5.0f} | "
            f"{m['bank_failures_total']:>5.1f} {m['sovereign_default_qtrs']:>4.1f} {m['pub_debt_gdp_end_pct']:>6.1f} | "
            f"{m['real_output_per_adult_avg']:>6.1f} {m['mean_tfp_end']:>5.3f} {m['unemp_rate_avg_pct']:>5.1f} "
            f"{m['le_end_yrs']:>5.1f} {m['wealth_gini_end']:>6.4f} {m['souls_end']:>6.0f}"
        )

    payload: Dict[str, Any] = {
        "meta": {
            "experiment": "exp5_gold_standard",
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
            "max_gold_fed_monetized_cents": max_gold_mon,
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
        f"MaxDrift=${max_drift/100:.2f} | MaxGoldMon=${max_gold_mon/100:.2f} | TotalTx={total_tx:,} -> {out_p}",
        flush=True,
    )
    if total_crashes > 0 or total_nan_inf > 0 or total_zombies > 0 or max_drift != 0 or max_gold_mon != 0:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
