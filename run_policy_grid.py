"""
run_policy_grid.py
Systematic paired multi-seed macroeconomic experiment grid testing:
  1. Primary 5 x 5 Factorial Grid: Top Income Tax Rate (`top_tax_pct`) x Statutory Bank Reserve Requirement (`reserve_req_pct`)
     with coupled fiscal spending (`gov_spend_mult = 1.0`, so `fisc_scale = 0.50 + 0.50 * tax_mult`).
  2. Fiscal Decomposition Slice: Fixed real public spending (`fisc_scale = 1.0`) at `reserve_req_pct = 10.0`
     across the same 5 tax rates (`gov_spend_mult = 1.0 / (0.50 + 0.50 * (top_tax_pct / 38.0))`).

Controlled Monetary Policy: `fed_rate_pct = 4.0` fixed across all cells.
Paired Seeds: `world_seed` in `[42, 101, 202, 303, 404]`, `nat_seed = 90000 + world_seed`.
Horizon: 40 years (160 quarters) per world.

Usage:
  .venv/bin/python run_policy_grid.py --smoke        # Quick 5-corner 1-seed smoke test
  .venv/bin/python run_policy_grid.py                # Full 150-world paired experiment + JSON + HTML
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

from clean_sfc_v5_0 import SECTORS, SECTOR_INIT_PRICE_CENTS
from explorer_v53 import compute_gini, compute_period_life_expectancy_yrs
from manual_policy_sim_v53 import ControllableMacroEconomyV53


TAX_LEVELS: List[float] = [10.0, 20.0, 35.0, 50.0, 65.0]
RRR_LEVELS: List[float] = [0.0, 5.0, 10.0, 25.0, 50.0]
PAIRED_SEEDS: List[int] = [42, 101, 202, 303, 404]
FED_RATE_PCT: float = 4.0
HORIZON_YEARS: int = 40
HORIZON_QUARTERS: int = HORIZON_YEARS * 4


def fixed_spend_gov_mult(top_tax_pct: float) -> float:
    """Computes `gov_spend_mult` that pins `fisc_scale = (0.50 + 0.50 * (top_tax_pct / 38.0)) * gov_spend_mult = 1.0`."""
    tax_mult = top_tax_pct / 38.0
    return 1.0 / (0.50 + 0.50 * tax_mult)


class InstrumentedPolicyEconomyV53(ControllableMacroEconomyV53):
    """
    Zero-physics-change observer subclass of ControllableMacroEconomyV53.
    Hooks deterministic phase boundaries in `step_town()` to record exact per-quarter:
      - Physical output by sector (`_q_out_by_sector`), Laspeyres real output (`SECTOR_INIT_PRICE_CENTS`),
        and nominal gross output (`out * price_cents`).
      - Intermediate B2B spending (`_q_b2b_cents`) and government payroll (`_q_gov_wages_cents`)
        for exact Value-Added nominal GDP (`nom_gross_output - b2b + gov_wages`).
      - Household consumption & residential purchases (`_q_hh_cons_nom_cents`, `_q_hh_cons_real_base_cents`),
        adjusting merchant grain sales into FOOD at `SECTOR_INIT_PRICE_CENTS["FOOD"]`.
      - Exact tax revenue collected via `_collect_tax` (total and living-citizen income tax).
    """

    def __init__(
        self,
        world_seed: int = 42,
        nat_seed: int = 90042,
        init_reserve_req_pct: float = 10.0,
        init_gov_spend_mult: float = 1.0,
        market_clearing_treasury: bool = False,
        coupled_spending: bool = True,
        spending_coupling: Optional[float] = None,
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
        realistic_init_demographics: bool = False,
        staple_pantry_mult: float = 2.0,
        food_price_extrapolation: bool = False,
        tax_progressivity: float = 1.0,
        rd_divide_by_capital: bool = False,
        rd_speed_mult: Optional[float] = None,
        rd_power_mult: Optional[float] = None,
        use_bea_depreciation: bool = True,
        enable_grain_futures: bool = True,
        enable_deep_futures: bool = True,
        enable_going_concern_ma: bool = True,
        enable_dynamic_banking: bool = True,
        init_banks: Optional[int] = None,
        enable_smooth_fiscal_school: bool = True,
        enable_gig_clearing: bool = True,
        enable_organic_dynamics: bool = True,
        init_adults: int = 1000,
        init_merchant_grain_qtrs: float = 0.85,
        enable_v60_livestock: bool = True,
        enable_v60_heirloom: bool = True,
        enable_v60_cold_chain: bool = True,
        enable_v60_social_forage: bool = True,
        enable_targeted_food_relief: bool = False,
        enable_rent_tax_evasion: bool = False,
        enable_realistic_visibility: bool = True,
        enable_bank_audits: bool = False,
        enable_mkt_stats_bureau: bool = False,
        enable_active_survival: bool = True,
        enable_food_riots: bool = True,
        enable_historical_eras: bool = True,
        historical_era_mode: str = "endogenous",
        enable_speculator_banks: bool = True,
        usury_cap_pct: float = 36.0,
        enable_criminal_record: bool = True,
    ) -> None:
        self._q_phase: int = 0
        self._q_resolved_early: bool = False
        self._q_in_prod: bool = False
        self._q_pending_firm: Optional[Tuple[Any, str, float, int]] = None
        self._reset_q_metrics()
        super().__init__(
            world_seed=world_seed,
            nat_seed=nat_seed,
            init_reserve_req_pct=init_reserve_req_pct,
            init_gov_spend_mult=init_gov_spend_mult,
            market_clearing_treasury=market_clearing_treasury,
            coupled_spending=coupled_spending,
            spending_coupling=spending_coupling,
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
            realistic_init_demographics=realistic_init_demographics,
            staple_pantry_mult=staple_pantry_mult,
            food_price_extrapolation=food_price_extrapolation,
            tax_progressivity=tax_progressivity,
            rd_divide_by_capital=rd_divide_by_capital,
            rd_speed_mult=rd_speed_mult,
            rd_power_mult=rd_power_mult,
            use_bea_depreciation=use_bea_depreciation,
            enable_grain_futures=enable_grain_futures,
            enable_deep_futures=enable_deep_futures,
            enable_going_concern_ma=enable_going_concern_ma,
            enable_dynamic_banking=enable_dynamic_banking,
            init_banks=init_banks,
            enable_smooth_fiscal_school=enable_smooth_fiscal_school,
            enable_gig_clearing=enable_gig_clearing,
            enable_organic_dynamics=enable_organic_dynamics,
            init_adults=init_adults,
            init_merchant_grain_qtrs=init_merchant_grain_qtrs,
            enable_v60_livestock=enable_v60_livestock,
            enable_v60_heirloom=enable_v60_heirloom,
            enable_v60_cold_chain=enable_v60_cold_chain,
            enable_v60_social_forage=enable_v60_social_forage,
            enable_targeted_food_relief=enable_targeted_food_relief,
            enable_rent_tax_evasion=enable_rent_tax_evasion,
            enable_realistic_visibility=enable_realistic_visibility,
            enable_bank_audits=enable_bank_audits,
            enable_mkt_stats_bureau=enable_mkt_stats_bureau,
            enable_active_survival=enable_active_survival,
            enable_food_riots=enable_food_riots,
            enable_historical_eras=enable_historical_eras,
            historical_era_mode=historical_era_mode,
            enable_speculator_banks=enable_speculator_banks,
            usury_cap_pct=usury_cap_pct,
            enable_criminal_record=enable_criminal_record,
        )

    def _reset_q_metrics(self) -> None:
        self._q_phase = 0
        self._q_resolved_early = False
        self._q_in_prod = False
        self._q_pending_firm = None
        self._q_out_by_sector: Dict[str, float] = {s: 0.0 for s in SECTORS}
        self._q_nom_out_cents: float = 0.0
        self._q_real_out_base_cents: float = 0.0
        self._q_b2b_cents: int = 0
        self._q_gov_wages_cents: int = 0
        self._q_gov_goods_cents: int = 0
        self._q_gov_transfers_cents: int = 0
        self._q_tax_total_cents: int = 0
        self._q_income_tax_cents: int = 0
        self._q_hh_cons_nom_cents: int = 0
        self._q_hh_cons_real_base_cents: float = 0.0

    def _flush_pending_firm(self) -> None:
        if self._q_pending_firm is not None:
            f_prev, sec, pre_inv, p_cents = self._q_pending_firm
            out = max(0.0, f_prev.inventory - pre_inv)
            self._q_out_by_sector[sec] += out
            self._q_nom_out_cents += out * p_cents
            self._q_real_out_base_cents += out * SECTOR_INIT_PRICE_CENTS[sec]
            self._q_pending_firm = None

    def _resolve_bank_if_failed(self, bank: str) -> int:
        if self._q_phase == 0:
            self._q_resolved_early = True
        return super()._resolve_bank_if_failed(bank)

    def average_soil_quality(self, land_total: float | None = None) -> float:
        res = super().average_soil_quality(land_total)
        if land_total is None:
            self._q_phase += 1
            if self._q_phase == 2:
                self._q_in_prod = True
                self._q_pending_firm = None
            elif self._q_in_prod:
                self._flush_pending_firm()
                self._q_in_prod = False
        return res

    def _firm_tfp_out(self, f: Any, infra_mult: float) -> float:
        if self._q_in_prod:
            self._flush_pending_firm()
            self._q_pending_firm = (f, f.sector, f.inventory, f.price_cents)
        return super()._firm_tfp_out(f, infra_mult)

    def _logit_order_firms(self, *args: Any, **kwargs: Any) -> List[Any]:
        if self._q_in_prod and kwargs.get("include_tail", False):
            self._flush_pending_firm()
            self._q_in_prod = False
        return super()._logit_order_firms(*args, **kwargs)

    def _match_two_pointer_transfers(self, *args: Any, **kwargs: Any) -> int:
        if self._q_in_prod:
            self._flush_pending_firm()
            self._q_in_prod = False
        return super()._match_two_pointer_transfers(*args, **kwargs)

    def _gov_pay(self, payee: str, r_bank: str, cents: int) -> int:
        if self._q_in_prod:
            self._flush_pending_firm()
            self._q_in_prod = False
        paid = super()._gov_pay(payee, r_bank, cents)
        if paid > 0:
            if self._q_phase == 0 and self._q_resolved_early and payee.startswith("H"):
                self._q_gov_wages_cents += paid
            elif self._q_phase == 2:
                if payee.startswith("F"):
                    self._q_gov_goods_cents += paid
                elif payee.startswith("H"):
                    self._q_gov_transfers_cents += paid
        return paid

    def _collect_tax(self, hid: str, cents: int) -> int:
        if self._q_in_prod:
            self._flush_pending_firm()
            self._q_in_prod = False
        paid = super()._collect_tax(hid, cents)
        if paid > 0:
            self._q_tax_total_cents += paid
            if self.citizens[hid].alive:
                self._q_income_tax_cents += paid
        return paid

    def _transfer(self, src: str, s_bank: str, dst: str, d_bank: str, cents: int) -> bool:
        ok = super()._transfer(src, s_bank, dst, d_bank, cents)
        if ok and cents > 0:
            if self._q_in_prod and src.startswith("F") and dst.startswith("F"):
                self._q_b2b_cents += cents
            elif (
                self._q_phase == 2
                and (not self._q_in_prod)
                and src.startswith("H")
                and dst.startswith("F")
                and dst in self.firms
            ):
                f = self.firms[dst]
                self._q_hh_cons_nom_cents += cents
                self._q_hh_cons_real_base_cents += (cents / max(1, f.price_cents)) * SECTOR_INIT_PRICE_CENTS[f.sector]
        return ok

    def step_town(self) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        self._reset_q_metrics()
        state, diag = super().step_town()
        assert not self._q_in_prod and self._q_pending_firm is None, (
            f"Production instrumentation did not flush at Q{self.quarter}"
        )

        # Correct merchant grain sales (recorded under FINANCE_BIZ firm transfer) into FOOD units
        if self.last_merchant_grain_sold_u > 0.0 and self.last_merchant_grain_rev_cents > 0:
            fin_firms = [f for f in self.firms.values() if f.sector == "FINANCE_BIZ"]
            avg_fin_p = (
                sum(f.price_cents for f in fin_firms) / len(fin_firms)
                if fin_firms
                else float(SECTOR_INIT_PRICE_CENTS["FINANCE_BIZ"])
            )
            misval = (self.last_merchant_grain_rev_cents / max(1.0, avg_fin_p)) * SECTOR_INIT_PRICE_CENTS["FINANCE_BIZ"]
            true_val = self.last_merchant_grain_sold_u * SECTOR_INIT_PRICE_CENTS["FOOD"]
            self._q_hh_cons_real_base_cents = max(0.0, self._q_hh_cons_real_base_cents - misval + true_val)

        # Include v6.0 post-harvest agro-ecosystem food production (heirloom, milk, slaughter, FFW, foraging) in Laspeyres real output
        extra_v60_food_u = (
            float(getattr(self, "last_heirloom_prod_u", 0.0))
            + float(getattr(self, "last_livestock_milk_u", 0.0))
            + float(getattr(self, "last_livestock_slaughter_meat_u", 0.0))
            + float(getattr(self, "last_ffw_food_u", 0.0))
            + float(getattr(self, "last_foraging_food_u", 0.0))
        )
        if extra_v60_food_u > 0.0:
            self._q_out_by_sector["FOOD"] += extra_v60_food_u
            self._q_real_out_base_cents += extra_v60_food_u * SECTOR_INIT_PRICE_CENTS["FOOD"]

        return state, diag


def _is_bad_float(val: Any) -> bool:
    return isinstance(val, float) and (math.isnan(val) or math.isinf(val))


def run_single_world(spec: Dict[str, Any]) -> Dict[str, Any]:
    """Executes one 40-year simulation world and returns all terminal & full-horizon metrics."""
    top_tax_pct = float(spec["top_tax_pct"])
    reserve_req_pct = float(spec["reserve_req_pct"])
    fed_rate_pct = float(spec.get("fed_rate_pct", FED_RATE_PCT))
    regime_type = str(spec.get("regime_type", "coupled"))
    gov_spend_mult = float(spec.get("gov_spend_mult", 1.0))
    market_clearing_treasury = bool(spec.get("market_clearing_treasury", False))
    raw_sc = spec.get("spending_coupling", None)
    if raw_sc is not None:
        spending_coupling = max(0.0, float(raw_sc))
        coupled_spending = spending_coupling > 0.0
    else:
        coupled_spending = bool(spec.get("coupled_spending", regime_type != "fixed_spend"))
        spending_coupling = 1.0 if coupled_spending else 0.0
    fed_backstop = bool(spec.get("fed_backstop", False))
    enable_vice_markets = bool(spec.get("enable_vice_markets", True))
    vice_legal = bool(spec.get("vice_legal", False))
    pay_ior = bool(spec.get("pay_ior", False))
    realistic_init_demographics = bool(spec.get("realistic_init_demographics", False))
    staple_pantry_mult = max(0.0, float(spec.get("staple_pantry_mult", 2.0)))
    food_price_extrapolation = bool(spec.get("food_price_extrapolation", False))
    tax_progressivity = max(-0.5, min(2.5, float(spec.get("tax_progressivity", 1.0))))
    rd_divide_by_capital = bool(spec.get("rd_divide_by_capital", False))
    rd_speed_mult = spec.get("rd_speed_mult", None)
    rd_power_mult = spec.get("rd_power_mult", None)
    use_bea_depreciation = bool(spec.get("use_bea_depreciation", True))
    enable_grain_futures = bool(spec.get("enable_grain_futures", True))
    enable_deep_futures = bool(spec.get("enable_deep_futures", True))
    enable_going_concern_ma = bool(spec.get("enable_going_concern_ma", True))
    init_merchant_grain_qtrs = float(spec.get("init_merchant_grain_qtrs", 0.85))
    enable_v60_livestock = bool(spec.get("enable_v60_livestock", True))
    enable_v60_heirloom = bool(spec.get("enable_v60_heirloom", True))
    enable_v60_cold_chain = bool(spec.get("enable_v60_cold_chain", True))
    enable_v60_social_forage = bool(spec.get("enable_v60_social_forage", True))
    enable_targeted_food_relief = bool(spec.get("enable_targeted_food_relief", False))
    enable_rent_tax_evasion = bool(spec.get("enable_rent_tax_evasion", False))
    enable_realistic_visibility = bool(spec.get("enable_realistic_visibility", True))
    enable_bank_audits = bool(spec.get("enable_bank_audits", False))
    enable_mkt_stats_bureau = bool(spec.get("enable_mkt_stats_bureau", False))
    enable_active_survival = bool(spec.get("enable_active_survival", True))
    enable_food_riots = bool(spec.get("enable_food_riots", True))
    enable_historical_eras = bool(spec.get("enable_historical_eras", False))
    historical_era_mode = str(spec.get("historical_era_mode", "endogenous"))
    enable_speculator_banks = bool(spec.get("enable_speculator_banks", True))
    usury_cap_pct = float(spec.get("usury_cap_pct", 36.0))
    enable_criminal_record = bool(spec.get("enable_criminal_record", True))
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
            market_clearing_treasury=market_clearing_treasury,
            coupled_spending=coupled_spending,
            spending_coupling=spending_coupling,
            fed_backstop=fed_backstop,
            enable_vice_markets=enable_vice_markets,
            vice_legal=vice_legal,
            pay_ior=pay_ior,
            realistic_init_demographics=realistic_init_demographics,
            staple_pantry_mult=staple_pantry_mult,
            food_price_extrapolation=food_price_extrapolation,
            tax_progressivity=tax_progressivity,
            rd_divide_by_capital=rd_divide_by_capital,
            rd_speed_mult=rd_speed_mult,
            rd_power_mult=rd_power_mult,
            use_bea_depreciation=use_bea_depreciation,
            enable_grain_futures=enable_grain_futures,
            enable_deep_futures=enable_deep_futures,
            enable_going_concern_ma=enable_going_concern_ma,
            init_merchant_grain_qtrs=init_merchant_grain_qtrs,
            enable_v60_livestock=enable_v60_livestock,
            enable_v60_heirloom=enable_v60_heirloom,
            enable_v60_cold_chain=enable_v60_cold_chain,
            enable_v60_social_forage=enable_v60_social_forage,
            enable_targeted_food_relief=enable_targeted_food_relief,
            enable_rent_tax_evasion=enable_rent_tax_evasion,
            enable_realistic_visibility=enable_realistic_visibility,
            enable_bank_audits=enable_bank_audits,
            enable_mkt_stats_bureau=enable_mkt_stats_bureau,
            enable_active_survival=enable_active_survival,
            enable_food_riots=enable_food_riots,
            enable_historical_eras=enable_historical_eras,
            historical_era_mode=historical_era_mode,
            enable_speculator_banks=enable_speculator_banks,
            usury_cap_pct=usury_cap_pct,
            enable_criminal_record=enable_criminal_record,
        )
        sim.set_manual_policy(
            fed_rate_pct=fed_rate_pct,
            top_tax_pct=top_tax_pct,
            reserve_req_pct=reserve_req_pct,
            gov_spend_mult=gov_spend_mult,
            market_clearing_treasury=market_clearing_treasury,
            coupled_spending=coupled_spending,
            spending_coupling=spending_coupling,
            fed_backstop=fed_backstop,
            enable_vice_markets=enable_vice_markets,
            vice_legal=vice_legal,
            pay_ior=pay_ior,
            staple_pantry_mult=staple_pantry_mult,
            food_price_extrapolation=food_price_extrapolation,
            tax_progressivity=tax_progressivity,
            rd_divide_by_capital=rd_divide_by_capital,
            rd_speed_mult=rd_speed_mult,
            rd_power_mult=rd_power_mult,
            use_bea_depreciation=use_bea_depreciation,
            enable_grain_futures=enable_grain_futures,
            enable_deep_futures=enable_deep_futures,
            enable_going_concern_ma=enable_going_concern_ma,
            enable_v60_livestock=enable_v60_livestock,
            enable_v60_heirloom=enable_v60_heirloom,
            enable_v60_cold_chain=enable_v60_cold_chain,
            enable_v60_social_forage=enable_v60_social_forage,
            enable_targeted_food_relief=enable_targeted_food_relief,
            enable_rent_tax_evasion=enable_rent_tax_evasion,
            enable_realistic_visibility=enable_realistic_visibility,
            enable_bank_audits=enable_bank_audits,
            enable_mkt_stats_bureau=enable_mkt_stats_bureau,
            enable_active_survival=enable_active_survival,
            enable_food_riots=enable_food_riots,
            enable_historical_eras=enable_historical_eras,
            historical_era_mode=historical_era_mode,
            enable_speculator_banks=enable_speculator_banks,
            usury_cap_pct=usury_cap_pct,
            enable_criminal_record=enable_criminal_record,
        )

        # Initial population baseline before Q1
        init_alive = [c for c in sim.citizens.values() if c.alive]
        souls_start = len(init_alive) + sum(len(c.dependents_qtrs) for c in init_alive)
        cpi_start = float(sim.price_index)
        known_alive = {c.hid for c in init_alive}

        # Tracking accumulators
        all_death_ages: List[float] = []
        annual_le_samples: List[float] = []
        famine_quarters = 0
        nutr_q: List[float] = []
        unemp_rate_q: List[float] = []
        work_hours_q: List[float] = []
        corp_bond_yield_q: List[float] = []
        corp_bond_stock_k_q: List[float] = []
        cum_corp_bond_defaults_k = 0.0
        cum_corp_bond_issued_k = 0.0
        actual_rrr_q: List[float] = []
        bank_car_q: List[float] = []
        fed_disc_k_q: List[float] = []
        real_fed_disc_k_q: List[float] = []
        fdic_bailout_total_k = 0.0
        real_fdic_bailout_total_k = 0.0
        all_roi_q: List[float] = []
        mach_roi_q: List[float] = []
        fin_roi_q: List[float] = []
        rd_active_firms_q: List[float] = []
        real_capex_rd_per_adult_q: List[float] = []
        crime_incidents_q: List[float] = []
        gov_police_q: List[float] = []
        gov_teachers_q: List[float] = []
        med_coverage_q: List[float] = []
        real_out_per_adult_q: List[float] = []

        real_tax_cpi_per_adult_q: List[float] = []
        real_tax_wage_per_adult_q: List[float] = []
        nom_tax_to_gdp_q: List[float] = []
        nom_tax_to_gross_out_q: List[float] = []

        # Final 4 years (Y37-Y40 = Q145..Q160) smoothing buffers
        tail_start_q = max(1, quarters - 15)
        tail_real_out_per_adult: List[float] = []
        tail_real_cons_per_adult: List[float] = []
        tail_real_house_price: List[float] = []
        tail_nom_gdp_usd: List[float] = []
        tail_nom_gross_out_usd: List[float] = []
        tail_real_tax_cpi_per_adult: List[float] = []
        tail_work_hours: List[float] = []
        tail_bond_share_firm_debt: List[float] = []
        tail_capital_per_adult: List[float] = []
        tail_homeownership_pct: List[float] = []
        tail_unemp_rate_pct: List[float] = []

        max_sfc_drift_cents = 0
        nan_inf_count = 0
        last_state: Dict[str, Any] = {}
        last_diag: Dict[str, Any] = {}

        for q in range(1, quarters + 1):
            state, diag = sim.step_town()
            last_state, last_diag = state, diag

            # SFC drift & NaN/Inf check every quarter
            drift = abs(sum(sim.ledger.balances.values()))
            if drift > max_sfc_drift_cents:
                max_sfc_drift_cents = drift
            for v in state.values():
                if _is_bad_float(v):
                    nan_inf_count += 1
            for v in diag.values():
                if _is_bad_float(v):
                    nan_inf_count += 1

            # Alive citizens & death tracking
            cur_alive_ids = {k for k, c in sim.citizens.items() if c.alive}
            just_died = known_alive - cur_alive_ids
            for hid in just_died:
                all_death_ages.append(sim.citizens[hid].age_qtrs / 4.0)
            known_alive = cur_alive_ids

            alive_c = [sim.citizens[hid] for hid in cur_alive_ids]
            n_adults = max(1, len(alive_c))

            # Nutrition & famine
            mean_nutr = sum(c.nutrition for c in alive_c) / n_adults
            nutr_q.append(mean_nutr)
            if mean_nutr < 0.85:
                famine_quarters += 1

            # Yearly period life expectancy sample (Q4, Q8, ..., Q160)
            if q % 4 == 0:
                le_yr = compute_period_life_expectancy_yrs(
                    alive_c,
                    med_frontier_tfp=float(state["med_frontier_tfp"]),
                    med_coverage=float(getattr(sim, "last_med_coverage", 1.0)),
                )
                annual_le_samples.append(le_yr)

            # Labor force & unemployment (exact ILO definition matching clean_sfc_v5_3.py)
            unemp_cnt = int(state["unemployed"])
            labor_force = sum(
                1 for c in alive_c
                if (not c.retired)
                and c.apprentice_in is None
                and (c.employed_at is not None or c.health >= 0.45)
            )
            u_rate = 100.0 * unemp_cnt / max(1, labor_force)
            unemp_rate_q.append(u_rate)
            wh_frac = float(diag["avg_work_hours_pct"]) / 100.0
            work_hours_q.append(wh_frac)

            # Banking, credit, corporate bonds
            cb_k = float(diag["corp_bonds_k"])
            corp_bond_stock_k_q.append(cb_k)
            corp_bond_yield_q.append(float(diag["corp_bond_yield_pct"]))
            cum_corp_bond_defaults_k += float(diag["corp_bond_defaults_k"])
            cum_corp_bond_issued_k += float(diag["corp_bond_issued_k"])
            actual_rrr_q.append(float(diag["actual_reserve_ratio_pct"]))
            bank_car_q.append(float(state["bank_car_pct"]))
            cpi_now = max(1e-6, float(sim.price_index))
            cpi_fac = cpi_now / 100.0
            disc_k_now = sim.ledger.get("Fed", "discount_loans") / 100_000.0
            fed_disc_k_q.append(disc_k_now)
            real_fed_disc_k_q.append(disc_k_now / cpi_fac)
            fdic_k_now = float(diag["fdic_bailout_k"])
            fdic_bailout_total_k += fdic_k_now
            real_fdic_bailout_total_k += fdic_k_now / cpi_fac

            rd_active_firms_q.append(float(diag.get("rd_active_firms", 0)))
            real_capex_rd_per_adult_q.append((float(state.get("capex_rd_k", 0.0)) * 1000.0 / cpi_fac) / n_adults)
            crime_incidents_q.append(float(diag.get("crime_incidents", 0)))
            gov_police_q.append(float(diag.get("gov_police", 0)))
            gov_teachers_q.append(float(diag.get("gov_teachers", 0)))
            med_coverage_q.append(float(diag.get("med_coverage_pct", 100.0)))

            # Sectoral ROIs (cross-sectional mean per quarter, matching explorer_v53.py)
            firms_list = list(sim.firms.values())
            if firms_list:
                all_roi_q.append(100.0 * sum(f.expected_roi for f in firms_list) / len(firms_list))
            mach_f = [f for f in firms_list if f.sector == "MACHINERY"]
            if mach_f:
                mach_roi_q.append(100.0 * sum(f.expected_roi for f in mach_f) / len(mach_f))
            fin_f = [f for f in firms_list if f.sector == "FINANCE_BIZ"]
            if fin_f:
                fin_roi_q.append(100.0 * sum(f.expected_roi for f in fin_f) / len(fin_f))

            # Output, GDP, consumption & fiscal metrics
            unsk_wage_cents = max(1.0, float(sim._guild_weighted_wage("UNSKILLED")))

            q_real_out_usd = sim._q_real_out_base_cents / 100.0
            real_out_per_adult_q.append(q_real_out_usd / n_adults)
            q_real_cons_usd = sim._q_hh_cons_real_base_cents / 100.0
            q_nom_gross_out_usd = max(1.0, sim._q_nom_out_cents / 100.0)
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

            # CPI-deflated and unskilled-wage-deflated real tax revenue per adult
            real_tax_cpi = (q_tax_usd / cpi_fac) / n_adults
            real_tax_wage = (sim._q_tax_total_cents / unsk_wage_cents) / n_adults
            real_tax_cpi_per_adult_q.append(real_tax_cpi)
            real_tax_wage_per_adult_q.append(real_tax_wage)
            nom_tax_to_gdp_q.append(100.0 * q_tax_usd / q_nom_gdp_usd)
            nom_tax_to_gross_out_q.append(100.0 * q_tax_usd / q_nom_gross_out_usd)

            # Final 4-year averaging window (Y37-Y40)
            if q >= tail_start_q:
                tail_real_out_per_adult.append(q_real_out_usd / n_adults)
                tail_real_cons_per_adult.append(q_real_cons_usd / n_adults)
                tail_real_house_price.append(sim.house_price_cents / unsk_wage_cents)
                tail_nom_gdp_usd.append(q_nom_gdp_usd)
                tail_nom_gross_out_usd.append(q_nom_gross_out_usd)
                tail_real_tax_cpi_per_adult.append(real_tax_cpi)
                tail_work_hours.append(wh_frac)
                tail_homeownership_pct.append(float(diag["homeownership_pct"]))
                tail_unemp_rate_pct.append(u_rate)

                firm_bk_loans_c = sum(-sim.ledger.get(f.fid, "loan_liab") for f in firms_list)
                firm_cb_c = sum(-sim.ledger.get(f.fid, "corp_bond_liab") for f in firms_list)
                tot_firm_debt_c = firm_bk_loans_c + firm_cb_c
                tail_bond_share_firm_debt.append(
                    (100.0 * firm_cb_c / tot_firm_debt_c) if tot_firm_debt_c > 0 else 0.0
                )
                tot_k_phys = sum(f.machinery + f.structures for f in firms_list)
                tail_capital_per_adult.append(tot_k_phys / n_adults)

        # Terminal Q160 snapshot
        alive_end = [c for c in sim.citizens.values() if c.alive]
        adults_end = len(alive_end)
        kids_end = sum(len(c.dependents_qtrs) for c in alive_end)
        souls_end = adults_end + kids_end
        pop_growth_pct = 100.0 * (souls_end - souls_start) / max(1, souls_start)

        working_age_end = [c for c in alive_end if not c.retired]
        eng_cnt_end = sum(1 for c in working_age_end if c.guild == "ENG")
        eng_share_end_pct = 100.0 * eng_cnt_end / max(1, len(working_age_end))

        # Terminal credit & banking stocks
        bank_loans_end_k = sum(sim.ledger.get(b, "loans") for b in sim.banks) / 100_000.0
        firm_bank_loans_end_k = sum(-sim.ledger.get(f.fid, "loan_liab") for f in sim.firms.values()) / 100_000.0
        mortgages_end_k = sum(sim.ledger.get(b, "mortgages") for b in sim.banks) / 100_000.0
        corp_bonds_end_k = float(last_diag["corp_bonds_k"])

        # Annualized realized corporate bond default rate
        sum_cb_stock_k = sum(corp_bond_stock_k_q)
        bond_default_rate_pct = (
            100.0 * 4.0 * cum_corp_bond_defaults_k / sum_cb_stock_k
            if sum_cb_stock_k > 1e-6
            else 0.0
        )

        # Inflation CAGR over 40 years
        cpi_end = max(1e-6, float(sim.price_index))
        cpi_inflation_cagr_pct = 100.0 * ((cpi_end / max(1e-6, cpi_start)) ** (1.0 / (quarters / 4.0)) - 1.0)

        # Terminal Fiscal & Debt-to-GDP (annualized Y37-Y40 Value-Added GDP)
        treasury_debt_usd = (-sim.ledger.get("Treasury", "tbill_liab")) / 100.0
        ann_nom_gdp_end_usd = 4.0 * statistics.mean(tail_nom_gdp_usd)
        ann_nom_gross_out_end_usd = 4.0 * statistics.mean(tail_nom_gross_out_usd)
        public_debt_to_gdp_end_pct = 100.0 * treasury_debt_usd / max(1.0, ann_nom_gdp_end_usd)
        public_debt_to_gross_out_end_pct = 100.0 * treasury_debt_usd / max(1.0, ann_nom_gross_out_end_usd)

        # Wealth distribution & Gini at Q160 (matching explorer_v53.py)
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
        top1_person_wealth_share_end_pct = (100.0 * pos_nw[-1] / max(1.0, tot_pos_nw)) if pos_nw else 0.0
        wealth_gini_end = compute_gini(net_worths_usd)

        # Finalize metrics dictionary
        metrics: Dict[str, Any] = {
            # Identifiers
            "regime_type": regime_type,
            "top_tax_pct": top_tax_pct,
            "reserve_req_pct": reserve_req_pct,
            "fed_rate_pct": fed_rate_pct,
            "gov_spend_mult": round(sim.gov_spend_mult, 4),
            "market_clearing_treasury": market_clearing_treasury,
            "coupled_spending": coupled_spending,
            "spending_coupling": round(spending_coupling, 3),
            "fed_backstop": fed_backstop,
            "effective_fisc_scale": round(
                (
                    1.0
                    if spending_coupling == 0.0
                    else (
                        (0.72 + 0.28 * (top_tax_pct / 38.0))
                        if spending_coupling == 1.0
                        else max(0.10, 1.0 + spending_coupling * 0.28 * ((top_tax_pct / 38.0) - 1.0))
                    )
                )
                * sim.gov_spend_mult,
                4,
            ),
            "world_seed": world_seed,
            "nat_seed": nat_seed,
            "quarters": quarters,
            "runtime_sec": round(time.perf_counter() - t0, 3),

            # Demographics & Health
            "souls_start": souls_start,
            "souls_end": souls_end,
            "adults_end": adults_end,
            "pop_growth_pct": round(pop_growth_pct, 2),
            "le_median_yrs": round(statistics.median(annual_le_samples), 2) if annual_le_samples else 0.0,
            "le_end_yrs": round(statistics.mean(annual_le_samples[-4:]), 2) if annual_le_samples else 0.0,
            "median_death_age_yrs": round(statistics.median(all_death_ages), 2) if all_death_ages else 0.0,
            "famine_quarters": famine_quarters,
            "mean_nutrition_avg": round(statistics.mean(nutr_q), 4),

            # Real Economic Output, Productivity & Labor
            "mean_tfp_end": round(float(last_state["economy_mean_tfp"]), 4),
            "med_tfp_end": round(float(last_state["med_frontier_tfp"]), 4),
            "real_output_per_adult_end": round(statistics.mean(tail_real_out_per_adult), 2),
            "real_output_per_adult_avg": round(statistics.mean(real_out_per_adult_q), 2),
            "real_consumption_per_adult_end": round(statistics.mean(tail_real_cons_per_adult), 2),
            "capital_per_adult_end": round(statistics.mean(tail_capital_per_adult), 3),
            "real_capex_rd_per_adult_avg": round(statistics.mean(real_capex_rd_per_adult_q), 2),
            "rd_active_firms_avg": round(statistics.mean(rd_active_firms_q), 2),
            "unemployment_rate_avg_pct": round(statistics.mean(unemp_rate_q), 2),
            "unemployment_rate_end_pct": round(statistics.mean(tail_unemp_rate_pct), 2),
            "avg_work_hours_frac": round(statistics.mean(work_hours_q), 4),
            "avg_work_hours_frac_end": round(statistics.mean(tail_work_hours), 4),
            "eng_share_end_pct": round(eng_share_end_pct, 2),
            "active_firms_end": len(sim.firms),
            "cultivated_land_end": round(float(sim.cultivated_land), 2),
            "public_infra_end": round(float(sim.public_infra), 2),
            "crime_incidents_avg": round(statistics.mean(crime_incidents_q), 2),
            "gov_police_avg": round(statistics.mean(gov_police_q), 2),
            "gov_teachers_avg": round(statistics.mean(gov_teachers_q), 2),
            "med_coverage_avg_pct": round(statistics.mean(med_coverage_q), 2),

            # Credit, Banking & Bond-Market Disintermediation
            "bank_loans_end_k": round(bank_loans_end_k, 2),
            "real_bank_loans_end_k": round(bank_loans_end_k / (cpi_end / 100.0), 2),
            "bank_loans_to_gdp_end_pct": round(100.0 * (bank_loans_end_k * 1000.0) / max(1.0, ann_nom_gdp_end_usd), 2),
            "firm_bank_loans_end_k": round(firm_bank_loans_end_k, 2),
            "real_firm_bank_loans_end_k": round(firm_bank_loans_end_k / (cpi_end / 100.0), 2),
            "mortgages_end_k": round(mortgages_end_k, 2),
            "real_mortgages_end_k": round(mortgages_end_k / (cpi_end / 100.0), 2),
            "mortgages_to_gdp_end_pct": round(100.0 * (mortgages_end_k * 1000.0) / max(1.0, ann_nom_gdp_end_usd), 2),
            "corp_bonds_end_k": round(corp_bonds_end_k, 2),
            "real_corp_bonds_end_k": round(corp_bonds_end_k / (cpi_end / 100.0), 2),
            "corp_bonds_to_gdp_end_pct": round(100.0 * (corp_bonds_end_k * 1000.0) / max(1.0, ann_nom_gdp_end_usd), 2),
            "bond_share_of_firm_debt_end_pct": round(statistics.mean(tail_bond_share_firm_debt), 2),
            "corp_bond_yield_avg_pct": round(statistics.mean(corp_bond_yield_q), 2),
            "cum_corp_bond_issued_k": round(cum_corp_bond_issued_k, 2),
            "cum_corp_bond_defaults_k": round(cum_corp_bond_defaults_k, 2),
            "bond_default_rate_pct": round(bond_default_rate_pct, 2),
            "actual_reserve_ratio_avg_pct": round(statistics.mean(actual_rrr_q), 2),
            "bank_car_avg_pct": round(statistics.mean(bank_car_q), 2),
            "bank_failures_total": int(last_diag["bank_failures_cum"]),
            "fed_discount_borrow_avg_k": round(statistics.mean(fed_disc_k_q), 2),
            "real_fed_discount_borrow_avg_k": round(statistics.mean(real_fed_disc_k_q), 2),
            "fdic_bailout_total_k": round(fdic_bailout_total_k, 2),
            "real_fdic_bailout_total_k": round(real_fdic_bailout_total_k, 2),

            # Prices, Housing & Returns
            "cpi_end": round(cpi_end, 2),
            "cpi_inflation_cagr_pct": round(cpi_inflation_cagr_pct, 3),
            "real_house_price_end": round(statistics.mean(tail_real_house_price), 3),
            "homeownership_end_pct": round(statistics.mean(tail_homeownership_pct), 2),
            "all_roi_median_pct": round(statistics.median(all_roi_q), 2) if all_roi_q else 0.0,
            "mach_roi_median_pct": round(statistics.median(mach_roi_q), 2) if mach_roi_q else 0.0,
            "fin_roi_median_pct": round(statistics.median(fin_roi_q), 2) if fin_roi_q else 0.0,

            # Fiscal (Laffer Curve) & Inequality
            "real_tax_rev_per_adult_avg": round(statistics.mean(real_tax_cpi_per_adult_q), 2),
            "real_tax_rev_per_adult_end": round(statistics.mean(tail_real_tax_cpi_per_adult), 2),
            "real_tax_rev_wage_units_avg": round(statistics.mean(real_tax_wage_per_adult_q), 4),
            "nominal_tax_rev_to_output_pct": round(statistics.mean(nom_tax_to_gdp_q), 2),
            "nominal_tax_rev_to_gross_out_pct": round(statistics.mean(nom_tax_to_gross_out_q), 2),
            "public_debt_to_gdp_end_pct": round(public_debt_to_gdp_end_pct, 2),
            "public_debt_to_gross_out_end_pct": round(public_debt_to_gross_out_end_pct, 2),
            "tbills_total_end_k": round(treasury_debt_usd / 1000.0, 2),
            "wealth_gini_end": round(wealth_gini_end, 4),
            "top1_wealth_share_end_pct": round(top1_wealth_share_end_pct, 2),
            "top1_person_wealth_share_end_pct": round(top1_person_wealth_share_end_pct, 2),
            "equity_holders_end": int(last_diag["equity_holders_count"]),

            # Integrity
            "total_tx": int(sim.ledger.tx_seq),
            "max_sfc_drift_cents": int(max_sfc_drift_cents),
            "nan_inf_count": int(nan_inf_count),
            "crashed": False,
            "error": None,
        }

        # Double-check none of the computed metrics are NaN/Inf
        for k, v in metrics.items():
            if _is_bad_float(v):
                metrics["nan_inf_count"] += 1

        return metrics

    except Exception as exc:
        return {
            "regime_type": regime_type,
            "top_tax_pct": top_tax_pct,
            "reserve_req_pct": reserve_req_pct,
            "fed_rate_pct": fed_rate_pct,
            "gov_spend_mult": gov_spend_mult,
            "world_seed": world_seed,
            "nat_seed": nat_seed,
            "quarters": quarters,
            "runtime_sec": round(time.perf_counter() - t0, 3),
            "total_tx": 0,
            "max_sfc_drift_cents": -1,
            "nan_inf_count": 0,
            "crashed": True,
            "error": repr(exc),
        }


NUMERIC_METRIC_KEYS: List[str] = [
    # Demographics & Health
    "souls_end", "adults_end", "pop_growth_pct", "le_median_yrs", "le_end_yrs",
    "median_death_age_yrs", "famine_quarters", "mean_nutrition_avg",
    # Real Output, Productivity & Labor
    "mean_tfp_end", "med_tfp_end", "real_output_per_adult_end", "real_output_per_adult_avg",
    "real_consumption_per_adult_end", "capital_per_adult_end", "real_capex_rd_per_adult_avg",
    "rd_active_firms_avg", "unemployment_rate_avg_pct", "unemployment_rate_end_pct",
    "avg_work_hours_frac", "avg_work_hours_frac_end", "eng_share_end_pct",
    "active_firms_end", "cultivated_land_end", "public_infra_end",
    "crime_incidents_avg", "gov_police_avg", "gov_teachers_avg", "med_coverage_avg_pct",
    # Credit, Banking & Bond-Market Disintermediation
    "bank_loans_end_k", "real_bank_loans_end_k", "bank_loans_to_gdp_end_pct",
    "firm_bank_loans_end_k", "real_firm_bank_loans_end_k",
    "mortgages_end_k", "real_mortgages_end_k", "mortgages_to_gdp_end_pct",
    "corp_bonds_end_k", "real_corp_bonds_end_k", "corp_bonds_to_gdp_end_pct",
    "bond_share_of_firm_debt_end_pct", "corp_bond_yield_avg_pct", "cum_corp_bond_issued_k",
    "cum_corp_bond_defaults_k", "bond_default_rate_pct", "actual_reserve_ratio_avg_pct",
    "bank_car_avg_pct", "bank_failures_total", "fed_discount_borrow_avg_k",
    "real_fed_discount_borrow_avg_k", "fdic_bailout_total_k", "real_fdic_bailout_total_k",
    # Prices, Housing & Returns
    "cpi_end", "cpi_inflation_cagr_pct", "real_house_price_end", "homeownership_end_pct",
    "all_roi_median_pct", "mach_roi_median_pct", "fin_roi_median_pct",
    # Fiscal (Laffer Curve) & Inequality
    "real_tax_rev_per_adult_avg", "real_tax_rev_per_adult_end", "real_tax_rev_wage_units_avg",
    "nominal_tax_rev_to_output_pct", "nominal_tax_rev_to_gross_out_pct",
    "public_debt_to_gdp_end_pct", "public_debt_to_gross_out_end_pct", "tbills_total_end_k",
    "wealth_gini_end", "top1_wealth_share_end_pct", "top1_person_wealth_share_end_pct",
    "equity_holders_end",
    # Integrity
    "total_tx", "max_sfc_drift_cents", "nan_inf_count",
]


def aggregate_cell(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    ok_rows = [r for r in rows if not r.get("crashed", False)]
    first = rows[0]
    agg: Dict[str, Any] = {
        "regime_type": first["regime_type"],
        "top_tax_pct": first["top_tax_pct"],
        "reserve_req_pct": first["reserve_req_pct"],
        "fed_rate_pct": first["fed_rate_pct"],
        "gov_spend_mult": first["gov_spend_mult"],
        "effective_fisc_scale": first.get("effective_fisc_scale", 1.0),
        "n_runs": len(rows),
        "n_ok": len(ok_rows),
        "n_crashed": len(rows) - len(ok_rows),
        "mean": {},
        "median": {},
        "std": {},
    }
    if not ok_rows:
        return agg

    for k in NUMERIC_METRIC_KEYS:
        vals = [float(r[k]) for r in ok_rows if k in r and r[k] is not None]
        if not vals:
            continue
        agg["mean"][k] = round(statistics.mean(vals), 4)
        agg["median"][k] = round(statistics.median(vals), 4)
        agg["std"][k] = round(statistics.stdev(vals), 4) if len(vals) >= 2 else 0.0
    return agg


def build_smoke_specs(
    market_clearing_treasury: bool = False,
    coupled_spending: bool = True,
    spending_coupling: Optional[float] = None,
    fed_backstop: bool = False,
    enable_vice_markets: bool = True,
    vice_legal: bool = False,
    pay_ior: bool = False,
) -> List[Dict[str, Any]]:
    sc_eff = max(0.0, float(spending_coupling)) if spending_coupling is not None else (1.0 if coupled_spending else 0.0)
    corners = [
        ("coupled", 10.0, 0.0, 1.0, sc_eff > 0.0, sc_eff),
        ("coupled", 10.0, 50.0, 1.0, sc_eff > 0.0, sc_eff),
        ("coupled", 65.0, 0.0, 1.0, sc_eff > 0.0, sc_eff),
        ("coupled", 65.0, 50.0, 1.0, sc_eff > 0.0, sc_eff),
        ("fixed_spend", 10.0, 10.0, 1.0, False, 0.0),
    ]
    return [
        {
            "regime_type": reg,
            "top_tax_pct": tax,
            "reserve_req_pct": rrr,
            "fed_rate_pct": FED_RATE_PCT,
            "gov_spend_mult": gsm,
            "market_clearing_treasury": market_clearing_treasury,
            "coupled_spending": c_flag,
            "spending_coupling": sc_c,
            "fed_backstop": fed_backstop,
            "enable_vice_markets": enable_vice_markets,
            "vice_legal": vice_legal,
            "pay_ior": pay_ior,
            "world_seed": 42,
            "nat_seed": 90_042,
            "quarters": HORIZON_QUARTERS,
        }
        for reg, tax, rrr, gsm, c_flag, sc_c in corners
    ]


def build_full_specs(
    market_clearing_treasury: bool = False,
    coupled_spending: bool = True,
    spending_coupling: Optional[float] = None,
    fed_backstop: bool = False,
    enable_vice_markets: bool = True,
    vice_legal: bool = False,
    pay_ior: bool = False,
) -> List[Dict[str, Any]]:
    sc_eff = max(0.0, float(spending_coupling)) if spending_coupling is not None else (1.0 if coupled_spending else 0.0)
    specs: List[Dict[str, Any]] = []
    # 1. Primary 5 x 5 Coupled Factorial Grid (125 runs)
    for tax in TAX_LEVELS:
        for rrr in RRR_LEVELS:
            for seed in PAIRED_SEEDS:
                specs.append({
                    "regime_type": "coupled",
                    "top_tax_pct": tax,
                    "reserve_req_pct": rrr,
                    "fed_rate_pct": FED_RATE_PCT,
                    "gov_spend_mult": 1.0,
                    "market_clearing_treasury": market_clearing_treasury,
                    "coupled_spending": sc_eff > 0.0,
                    "spending_coupling": sc_eff,
                    "fed_backstop": fed_backstop,
                    "enable_vice_markets": enable_vice_markets,
                    "vice_legal": vice_legal,
                    "pay_ior": pay_ior,
                    "world_seed": seed,
                    "nat_seed": 90_000 + seed,
                    "quarters": HORIZON_QUARTERS,
                })
    # 2. Fiscal Decomposition Slice (Fixed Real Spending, RRR=10%, 25 runs)
    for tax in TAX_LEVELS:
        for seed in PAIRED_SEEDS:
            specs.append({
                "regime_type": "fixed_spend",
                "top_tax_pct": tax,
                "reserve_req_pct": 10.0,
                "fed_rate_pct": FED_RATE_PCT,
                "gov_spend_mult": 1.0,
                "market_clearing_treasury": market_clearing_treasury,
                "coupled_spending": False,
                "spending_coupling": 0.0,
                "fed_backstop": fed_backstop,
                "enable_vice_markets": enable_vice_markets,
                "vice_legal": vice_legal,
                "pay_ior": pay_ior,
                "world_seed": seed,
                "nat_seed": 90_000 + seed,
                "quarters": HORIZON_QUARTERS,
            })
    return specs


def build_standalone_html(payload: Dict[str, Any], out_html: Path) -> None:
    """Generates a compact, self-contained interactive heatmap & slice explorer HTML file."""
    # Embed summary + cells (exclude per-world rows if keeping compact, or include lightweight per-world summary)
    viewer_data = {
        "meta": payload["meta"],
        "coupled_cells": payload["coupled_cells"],
        "fixed_spend_cells": payload["fixed_spend_cells"],
    }
    data_json = json.dumps(viewer_data, separators=(",", ":"))

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>AB-SFC v5.3 Policy Grid: Tax Rates x Reserve Requirements</title>
<style>
  :root {{
    --bg: #0b1020; --panel: #131a2e; --panel2: #19233d; --border: #2a375a;
    --text: #e6edf7; --muted: #93a4c4; --accent: #5ab0ff; --green: #3ddc97; --amber: #ffbe55; --red: #ff6b7a;
  }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background: var(--bg); color: var(--text); padding: 20px; line-height: 1.45; }}
  .wrap {{ max-width: 1220px; margin: 0 auto; }}
  h1 {{ margin: 0 0 6px; font-size: 22px; font-weight: 700; letter-spacing: -0.02em; }}
  .sub {{ color: var(--muted); font-size: 13px; margin-bottom: 16px; }}
  .kpis {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(175px, 1fr)); gap: 10px; margin-bottom: 18px; }}
  .kpi {{ background: var(--panel); border: 1px solid var(--border); border-radius: 10px; padding: 12px 14px; }}
  .kpi .lbl {{ font-size: 11px; text-transform: uppercase; letter-spacing: 0.05em; color: var(--muted); }}
  .kpi .val {{ font-size: 18px; font-weight: 700; margin-top: 3px; }}
  .kpi .val.ok {{ color: var(--green); }}
  .controls {{ display: flex; flex-wrap: wrap; gap: 10px; align-items: center; background: var(--panel); border: 1px solid var(--border); border-radius: 10px; padding: 12px 14px; margin-bottom: 16px; }}
  select, button {{ background: var(--panel2); color: var(--text); border: 1px solid var(--border); border-radius: 7px; padding: 7px 11px; font-size: 13px; cursor: pointer; }}
  button.active {{ border-color: var(--accent); background: #1e3358; color: #fff; font-weight: 600; }}
  .grid-card {{ background: var(--panel); border: 1px solid var(--border); border-radius: 12px; padding: 16px; margin-bottom: 18px; }}
  .grid-title {{ font-size: 15px; font-weight: 600; margin: 0 0 4px; }}
  .grid-desc {{ font-size: 12px; color: var(--muted); margin: 0 0 12px; }}
  table.hm {{ width: 100%; border-collapse: separate; border-spacing: 6px; table-layout: fixed; }}
  table.hm th {{ font-size: 12px; color: var(--muted); font-weight: 600; padding: 6px; text-align: center; }}
  table.hm th.row-hdr {{ text-align: right; padding-right: 10px; width: 110px; color: var(--text); }}
  table.hm td.cell {{ border-radius: 8px; padding: 12px 8px; text-align: center; border: 1px solid rgba(255,255,255,0.08); cursor: pointer; transition: transform 0.1s ease, border-color 0.1s ease; }}
  table.hm td.cell:hover {{ transform: translateY(-1px); border-color: #fff; }}
  table.hm td.cell .main {{ font-size: 16px; font-weight: 700; color: #fff; text-shadow: 0 1px 2px rgba(0,0,0,0.65); }}
  table.hm td.cell .subv {{ font-size: 11px; color: rgba(255,255,255,0.85); text-shadow: 0 1px 2px rgba(0,0,0,0.65); margin-top: 2px; }}
  .two-col {{ display: grid; grid-template-columns: 1.25fr 1fr; gap: 16px; }}
  @media (max-width: 920px) {{ .two-col {{ grid-template-columns: 1fr; }} }}
  table.cmp {{ width: 100%; border-collapse: collapse; font-size: 12.5px; }}
  table.cmp th, table.cmp td {{ padding: 8px 9px; border-bottom: 1px solid var(--border); text-align: right; }}
  table.cmp th:first-child, table.cmp td:first-child {{ text-align: left; }}
  table.cmp th {{ color: var(--muted); font-weight: 600; }}
  .detail-grid {{ display: grid; grid-template-columns: repeat(2, 1fr); gap: 8px; font-size: 12.5px; }}
  .d-item {{ background: var(--panel2); border-radius: 7px; padding: 8px 10px; display: flex; justify-content: space-between; }}
  .d-item span:first-child {{ color: var(--muted); }}
  .d-item span:last-child {{ font-weight: 600; }}
  .bar-wrap {{ display: flex; align-items: center; gap: 6px; justify-content: flex-end; }}
  .bar {{ height: 8px; border-radius: 4px; background: var(--accent); }}
  .bar.fixed {{ background: var(--green); }}
  .legend {{ display: flex; align-items: center; gap: 8px; font-size: 11.5px; color: var(--muted); margin-top: 8px; }}
  .grad {{ height: 10px; width: 160px; border-radius: 5px; }}
</style>
</head>
<body>
<div class="wrap">
  <h1>AB-SFC v5.3 Macroeconomic Policy Grid: Tax Rates &times; Reserve Requirements</h1>
  <div class="sub" id="subtitle"></div>
  <div class="kpis" id="kpis"></div>

  <div class="controls">
    <label style="font-size:12px;color:var(--muted);">Metric:</label>
    <select id="metricSelect"></select>
    <label style="font-size:12px;color:var(--muted);margin-left:8px;">Stat:</label>
    <button id="btnMean" class="active">Mean &plusmn; Std</button>
    <button id="btnMedian">Median</button>
  </div>

  <div class="grid-card">
    <div class="grid-title" id="hmTitle"></div>
    <div class="grid-desc" id="hmDesc"></div>
    <table class="hm" id="heatmapTable"></table>
    <div class="legend" id="hmLegend"></div>
  </div>

  <div class="two-col">
    <div class="grid-card">
      <div class="grid-title">Fiscal Decomposition at RRR = 10%: Coupled vs. Fixed Real Spending</div>
      <div class="grid-desc">Isolates pure tax-wedge &amp; fiscal-deficit channels (fisc_scale = 1.00) from tax-funded public goods (schools, infrastructure, public health).</div>
      <table class="cmp" id="decompTable"></table>
    </div>
    <div class="grid-card">
      <div class="grid-title" id="cellDetailTitle">Selected Cell Inspector</div>
      <div class="grid-desc" id="cellDetailSub">Click any cell in the 5&times;5 heatmap to inspect full macro telemetry.</div>
      <div class="detail-grid" id="cellDetail"></div>
    </div>
  </div>
</div>

<script>
const DATA = {data_json};

const METRICS = [
  {{ key: "real_output_per_adult_end", label: "Real Output / Adult (Y37-40, $ base)", fmt: v => "$" + v.toFixed(0), higherGood: true, desc: "Laspeyres real physical output across all 9 sectors valued at initial prices, per adult (Y37-Y40 avg)." }},
  {{ key: "real_consumption_per_adult_end", label: "Real Consumption / Adult (Y37-40, $ base)", fmt: v => "$" + v.toFixed(0), higherGood: true, desc: "Laspeyres real household consumption & residential purchases per adult (Y37-Y40 avg)." }},
  {{ key: "real_tax_rev_per_adult_avg", label: "Real Tax Revenue / Adult (Laffer Curve, $ CPI-def)", fmt: v => "$" + v.toFixed(1), higherGood: true, desc: "40-year average CPI-deflated quarterly tax revenue per adult." }},
  {{ key: "public_debt_to_gdp_end_pct", label: "Public Debt / GDP (Y40, %)", fmt: v => v.toFixed(1) + "%", higherGood: false, desc: "Terminal Treasury T-bill debt divided by annualized Y37-Y40 nominal Value-Added GDP." }},
  {{ key: "bond_share_of_firm_debt_end_pct", label: "Corp Bond Share of Firm Debt (Y37-40, %)", fmt: v => v.toFixed(1) + "%", higherGood: null, desc: "Share of firm debt financed via corporate bonds vs. bank loans (captures disintermediation)." }},
  {{ key: "corp_bonds_to_gdp_end_pct", label: "Corporate Bonds / GDP (Y40, %)", fmt: v => v.toFixed(1) + "%", higherGood: null, desc: "Terminal corporate bonds outstanding as % of annualized nominal GDP (inflation-free)." }},
  {{ key: "bank_loans_to_gdp_end_pct", label: "Bank Loans / GDP (Y40, %)", fmt: v => v.toFixed(1) + "%", higherGood: null, desc: "Terminal bank commercial+consumer loans as % of annualized nominal GDP (inflation-free)." }},
  {{ key: "corp_bonds_end_k", label: "Corporate Bonds Outstanding (Y40, $k nom)", fmt: v => "$" + v.toFixed(0) + "k", higherGood: null, desc: "Terminal corporate bond market size ($k nominal)." }},
  {{ key: "real_capex_rd_per_adult_avg", label: "Real CapEx + R&D / Adult (40y Avg, $ base)", fmt: v => "$" + v.toFixed(1), higherGood: true, desc: "40-year average CPI-deflated quarterly CapEx + R&D spending per adult." }},
  {{ key: "public_infra_end", label: "Public Infrastructure Stock (Y40)", fmt: v => v.toFixed(0), higherGood: true, desc: "Terminal public infrastructure stock (boosts TFP via infra_mult)." }},
  {{ key: "crime_incidents_avg", label: "Crime Incidents / Qtr (40y Avg)", fmt: v => v.toFixed(1), higherGood: false, desc: "40-year average quarterly crime incidents (damped by police hiring)." }},
  {{ key: "real_fdic_bailout_total_k", label: "Real FDIC Bailout Total (40y, $k base)", fmt: v => "$" + v.toFixed(1) + "k", higherGood: false, desc: "Cumulative 40-year CPI-deflated FDIC resolution costs." }},
  {{ key: "corp_bond_yield_avg_pct", label: "Corporate Bond Yield (40y Avg, %)", fmt: v => v.toFixed(2) + "%", higherGood: false, desc: "40-year average endogenous corporate bond yield." }},
  {{ key: "bond_default_rate_pct", label: "Corporate Bond Default Rate (Ann., %)", fmt: v => v.toFixed(2) + "%", higherGood: false, desc: "Realized annualized corporate bond default rate across 40 years." }},
  {{ key: "bank_failures_total", label: "Bank Failures (40y Total)", fmt: v => v.toFixed(2), higherGood: false, desc: "Cumulative commercial bank failures resolved by FDIC over 40 years." }},
  {{ key: "actual_reserve_ratio_avg_pct", label: "Actual Bank Reserve Ratio (40y Avg, %)", fmt: v => v.toFixed(1) + "%", higherGood: null, desc: "40-year average commercial bank reserves / deposit liabilities." }},
  {{ key: "fed_discount_borrow_avg_k", label: "Fed Discount Window Borrowing (40y Avg, $k)", fmt: v => "$" + v.toFixed(1) + "k", higherGood: false, desc: "40-year average commercial bank borrowing at the Fed discount window." }},
  {{ key: "cpi_inflation_cagr_pct", label: "CPI Inflation CAGR (40y, %/yr)", fmt: v => v.toFixed(2) + "%", higherGood: false, desc: "40-year annualized compound CPI inflation rate." }},
  {{ key: "mean_tfp_end", label: "Economy Mean TFP (Y40)", fmt: v => v.toFixed(3), higherGood: true, desc: "Terminal mean Total Factor Productivity across all active firms." }},
  {{ key: "med_tfp_end", label: "Medicine Frontier TFP (Y40)", fmt: v => v.toFixed(3), higherGood: true, desc: "Terminal Medicine sector R&D frontier TFP." }},
  {{ key: "capital_per_adult_end", label: "Physical Capital / Adult (Y37-40)", fmt: v => v.toFixed(2), higherGood: true, desc: "Physical machinery + structures across active firms per adult." }},
  {{ key: "avg_work_hours_frac", label: "Avg Work Hours Fraction (40y Avg)", fmt: v => (v * 100).toFixed(1) + "%", higherGood: true, desc: "Average labor hours supplied by employed adults (captures tax-driven leisure substitution)." }},
  {{ key: "unemployment_rate_avg_pct", label: "Unemployment Rate (40y Avg, %)", fmt: v => v.toFixed(2) + "%", higherGood: false, desc: "40-year average ILO unemployment rate." }},
  {{ key: "homeownership_end_pct", label: "Homeownership Rate (Y37-40, %)", fmt: v => v.toFixed(1) + "%", higherGood: true, desc: "Share of living adults owning owner-occupied housing." }},
  {{ key: "real_house_price_end", label: "Real House Price (Qtrs of Unskilled Wage)", fmt: v => v.toFixed(2) + "q", higherGood: false, desc: "House price divided by average unskilled quarterly wage (Y37-Y40 avg)." }},
  {{ key: "wealth_gini_end", label: "Wealth Gini (Y40)", fmt: v => v.toFixed(3), higherGood: false, desc: "Terminal net-worth Gini coefficient across living adults." }},
  {{ key: "top1_wealth_share_end_pct", label: "Top 1% Wealth Share (Y40, %)", fmt: v => v.toFixed(1) + "%", higherGood: false, desc: "Share of positive household net worth held by top 1% of living adults." }},
  {{ key: "le_end_yrs", label: "Period Life Expectancy (Y37-40, yrs)", fmt: v => v.toFixed(1) + "y", higherGood: true, desc: "Actuarial period life expectancy at age 18 (Y37-Y40 average)." }},
  {{ key: "souls_end", label: "Total Population (Y40 Souls)", fmt: v => v.toFixed(0), higherGood: true, desc: "Terminal living adults + minor dependents." }},
  {{ key: "famine_quarters", label: "Famine Quarters (Nutr < 0.85)", fmt: v => v.toFixed(1), higherGood: false, desc: "Quarters out of 160 with mean nutrition below 0.85." }},
  {{ key: "nominal_tax_rev_to_output_pct", label: "Effective Tax / GDP (40y Avg, %)", fmt: v => v.toFixed(1) + "%", higherGood: null, desc: "40-year average nominal tax revenue as % of nominal Value-Added GDP." }},
  {{ key: "all_roi_median_pct", label: "All-Sector Median ROI (40y, %)", fmt: v => v.toFixed(1) + "%", higherGood: true, desc: "Median quarterly cross-sectional firm ROI across all 9 sectors." }},
  {{ key: "eng_share_end_pct", label: "ENG Guild Share (Y40, %)", fmt: v => v.toFixed(1) + "%", higherGood: true, desc: "Share of working-age adults in the Engineering guild at Y40." }},
];

let curMetric = METRICS[0];
let curStat = "mean";
let selectedCell = null;

const taxes = DATA.meta.tax_levels;
const rrrs = DATA.meta.rrr_levels;
const coupledMap = {{}};
DATA.coupled_cells.forEach(c => {{ coupledMap[c.top_tax_pct + "_" + c.reserve_req_pct] = c; }});
const fixedMap = {{}};
DATA.fixed_spend_cells.forEach(c => {{ fixedMap[c.top_tax_pct] = c; }});

function colorFor(t, higherGood) {{
  t = Math.max(0, Math.min(1, t));
  if (higherGood === true) {{
    // Red -> Amber -> Teal/Green
    const r = Math.round(t < 0.5 ? 185 + 30 * (t * 2) : 215 - 175 * ((t - 0.5) * 2));
    const g = Math.round(t < 0.5 ? 58 + 115 * (t * 2) : 173 + 12 * ((t - 0.5) * 2));
    const b = Math.round(t < 0.5 ? 72 - 12 * (t * 2) : 60 + 80 * ((t - 0.5) * 2));
    return `rgb(${{r}},${{g}},${{b}})`;
  }} else if (higherGood === false) {{
    return colorFor(1 - t, true);
  }} else {{
    // Deep indigo -> vibrant cyan-blue
    const r = Math.round(35 + 45 * t);
    const g = Math.round(55 + 115 * t);
    const b = Math.round(125 + 100 * t);
    return `rgb(${{r}},${{g}},${{b}})`;
  }}
}}

function renderHeader() {{
  const m = DATA.meta;
  document.getElementById("subtitle").textContent =
    `${{m.total_runs}} paired 40-year worlds (${{m.coupled_runs}} coupled 5x5 + ${{m.fixed_spend_runs}} fixed-spending slice) | Fed Rate fixed at ${{m.fed_rate_pct.toFixed(1)}}% | Seeds: ${{m.seeds.join(", ")}}`;
  const kpis = [
    ["Total Worlds", `${{m.total_runs}} (${{m.horizon_quarters}}q each)`, ""],
    ["Total Ledger Tx", (m.total_tx / 1e6).toFixed(1) + "M", ""],
    ["Crashes / NaN", `${{m.total_crashes}} / ${{m.total_nan_inf}}`, m.total_crashes === 0 && m.total_nan_inf === 0 ? "ok" : ""],
    ["Max SFC Drift", `$${{(m.max_sfc_drift_cents / 100).toFixed(2)}}`, m.max_sfc_drift_cents === 0 ? "ok" : ""],
    ["Wall Runtime", `${{m.runtime_sec.toFixed(1)}}s`, ""],
  ];
  document.getElementById("kpis").innerHTML = kpis.map(([l, v, cls]) =>
    `<div class="kpi"><div class="lbl">${{l}}</div><div class="val ${{cls}}">${{v}}</div></div>`
  ).join("");
}}

function renderHeatmap() {{
  const key = curMetric.key;
  const vals = DATA.coupled_cells.map(c => c[curStat][key]).filter(v => v !== undefined);
  const vmin = Math.min(...vals);
  const vmax = Math.max(...vals);
  const span = Math.max(1e-9, vmax - vmin);

  document.getElementById("hmTitle").textContent = curMetric.label + (curStat === "mean" ? " (5-Seed Mean ± Std)" : " (5-Seed Median)");
  document.getElementById("hmDesc").textContent = curMetric.desc + " Rows = Top Tax Bracket (coupled spending); Columns = Statutory Bank Reserve Requirement.";

  let html = "<thead><tr><th class='row-hdr'>Tax \\ RRR</th>";
  rrrs.forEach(r => {{ html += `<th>RRR ${{r.toFixed(0)}}%</th>`; }});
  html += "</tr></thead><tbody>";

  taxes.forEach(tax => {{
    html += `<tr><th class='row-hdr'>Tax ${{tax.toFixed(0)}}%</th>`;
    rrrs.forEach(rrr => {{
      const cell = coupledMap[tax + "_" + rrr];
      const v = cell[curStat][key];
      const sd = cell.std[key];
      const t = (v - vmin) / span;
      const bg = colorFor(t, curMetric.higherGood);
      const subText = curStat === "mean" ? `&plusmn;${{sd.toFixed(sd >= 10 ? 1 : 2)}}` : `mean ${{curMetric.fmt(cell.mean[key])}}`;
      html += `<td class="cell" style="background:${{bg}}" data-tax="${{tax}}" data-rrr="${{rrr}}">`
            + `<div class="main">${{curMetric.fmt(v)}}</div>`
            + `<div class="subv">${{subText}}</div></td>`;
    }});
    html += "</tr>";
  }});
  html += "</tbody>";
  const tbl = document.getElementById("heatmapTable");
  tbl.innerHTML = html;
  tbl.querySelectorAll("td.cell").forEach(td => {{
    td.addEventListener("click", () => {{
      selectedCell = coupledMap[td.dataset.tax + "_" + td.dataset.rrr];
      renderCellDetail();
    }});
  }});

  const c0 = colorFor(0, curMetric.higherGood), c5 = colorFor(0.5, curMetric.higherGood), c1 = colorFor(1, curMetric.higherGood);
  document.getElementById("hmLegend").innerHTML =
    `<span>Low (${{curMetric.fmt(vmin)}})</span>`
    + `<div class="grad" style="background:linear-gradient(90deg,${{c0}},${{c5}},${{c1}})"></div>`
    + `<span>High (${{curMetric.fmt(vmax)}})</span>`;
}}

function renderDecomp() {{
  const key = curMetric.key;
  let html = `<thead><tr><th>Top Tax %</th><th>Coupled (fisc_scale varies)</th><th>Fixed Spend (fisc_scale=1.0)</th><th>Diff (Fixed - Coupled)</th></tr></thead><tbody>`;
  taxes.forEach(tax => {{
    const c = coupledMap[tax + "_10"];
    const f = fixedMap[tax];
    const vc = c[curStat][key];
    const vf = f[curStat][key];
    const diff = vf - vc;
    const sign = diff >= 0 ? "+" : "";
    html += `<tr><td><strong>${{tax.toFixed(0)}}%</strong> <span style="color:var(--muted);font-size:11px">(fs=${{c.effective_fisc_scale.toFixed(2)}})</span></td>`
          + `<td>${{curMetric.fmt(vc)}}</td>`
          + `<td>${{curMetric.fmt(vf)}}</td>`
          + `<td style="color:${{Math.abs(diff) < 1e-6 ? 'var(--muted)' : (diff > 0 ? 'var(--green)' : 'var(--amber)')}}">${{sign}}${{diff.toFixed(2)}}</td></tr>`;
  }});
  html += "</tbody>";
  document.getElementById("decompTable").innerHTML = html;
}}

function renderCellDetail() {{
  if (!selectedCell) selectedCell = coupledMap["35_10"] || DATA.coupled_cells[0];
  const m = selectedCell[curStat];
  document.getElementById("cellDetailTitle").textContent =
    `Cell: Top Tax ${{selectedCell.top_tax_pct.toFixed(0)}}% × RRR ${{selectedCell.reserve_req_pct.toFixed(0)}}% (${{selectedCell.regime_type}})`;
  document.getElementById("cellDetailSub").textContent =
    `Fed = ${{selectedCell.fed_rate_pct.toFixed(1)}}% | fisc_scale = ${{selectedCell.effective_fisc_scale.toFixed(2)}} | ${{selectedCell.n_ok}}/${{selectedCell.n_runs}} OK | Max SFC Drift = $${{(selectedCell.mean.max_sfc_drift_cents/100).toFixed(2)}}`;
  const rows = [
    ["Real Output / Adult", "$" + m.real_output_per_adult_end.toFixed(1)],
    ["Real Cons. / Adult", "$" + m.real_consumption_per_adult_end.toFixed(1)],
    ["Real Tax / Adult", "$" + m.real_tax_rev_per_adult_avg.toFixed(1)],
    ["Public Debt / GDP", m.public_debt_to_gdp_end_pct.toFixed(1) + "%"],
    ["Mean TFP (Y40)", m.mean_tfp_end.toFixed(3)],
    ["Med TFP (Y40)", m.med_tfp_end.toFixed(3)],
    ["Work Hours Frac", (m.avg_work_hours_frac * 100).toFixed(1) + "%"],
    ["Unemployment Avg", m.unemployment_rate_avg_pct.toFixed(2) + "%"],
    ["Bond Share Firm Debt", m.bond_share_of_firm_debt_end_pct.toFixed(1) + "%"],
    ["Corp Bond Yield", m.corp_bond_yield_avg_pct.toFixed(2) + "%"],
    ["Bond Default Rate", m.bond_default_rate_pct.toFixed(2) + "%"],
    ["Bank Failures", m.bank_failures_total.toFixed(2)],
    ["Actual Reserve Ratio", m.actual_reserve_ratio_avg_pct.toFixed(1) + "%"],
    ["Fed Discount Avg", "$" + m.fed_discount_borrow_avg_k.toFixed(1) + "k"],
    ["CPI CAGR (40y)", m.cpi_inflation_cagr_pct.toFixed(2) + "%"],
    ["Homeownership", m.homeownership_end_pct.toFixed(1) + "%"],
    ["Wealth Gini (Y40)", m.wealth_gini_end.toFixed(3)],
    ["Life Expectancy (End)", m.le_end_yrs.toFixed(1) + " yrs"],
  ];
  document.getElementById("cellDetail").innerHTML = rows.map(([k, v]) =>
    `<div class="d-item"><span>${{k}}</span><span>${{v}}</span></div>`
  ).join("");
}}

function init() {{
  const sel = document.getElementById("metricSelect");
  METRICS.forEach((m, idx) => {{
    const opt = document.createElement("option");
    opt.value = idx;
    opt.textContent = m.label;
    sel.appendChild(opt);
  }});
  sel.addEventListener("change", () => {{
    curMetric = METRICS[Number(sel.value)];
    renderHeatmap();
    renderDecomp();
  }});
  document.getElementById("btnMean").addEventListener("click", () => {{
    curStat = "mean";
    document.getElementById("btnMean").classList.add("active");
    document.getElementById("btnMedian").classList.remove("active");
    renderHeatmap(); renderDecomp(); renderCellDetail();
  }});
  document.getElementById("btnMedian").addEventListener("click", () => {{
    curStat = "median";
    document.getElementById("btnMedian").classList.add("active");
    document.getElementById("btnMean").classList.remove("active");
    renderHeatmap(); renderDecomp(); renderCellDetail();
  }});
  renderHeader();
  renderHeatmap();
  renderDecomp();
  renderCellDetail();
}}
init();
</script>
</body>
</html>
"""
    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_html.write_text(html, encoding="utf-8")


def print_grid_table(coupled_cells: List[Dict[str, Any]], metric: str, title: str, fmt: str = "{:.1f}") -> None:
    cell_map = {(c["top_tax_pct"], c["reserve_req_pct"]): c for c in coupled_cells}
    print(f"\n=== {title} (5-seed Mean ± Std) ===")
    hdr = f"{'Tax \\ RRR':>10} | " + " | ".join(f"{f'RRR={r:.0f}%':>15}" for r in RRR_LEVELS)
    print(hdr)
    print("-" * len(hdr))
    for tax in TAX_LEVELS:
        cols = []
        for rrr in RRR_LEVELS:
            c = cell_map[(tax, rrr)]
            m = c["mean"].get(metric, float("nan"))
            s = c["std"].get(metric, float("nan"))
            cols.append(f"{fmt.format(m)}±{fmt.format(s):>5}")
        print(f"{f'Tax={tax:.0f}%':>10} | " + " | ".join(f"{col:>15}" for col in cols))


def main() -> None:
    parser = argparse.ArgumentParser(description="AB-SFC v5.3 Paired Multi-Seed Policy Grid (Tax x RRR)")
    parser.add_argument("--smoke", action="store_true", help="Run quick 5-corner 1-seed smoke test only")
    parser.add_argument("--workers", type=int, default=10, help="Max worker processes (default: 10)")
    parser.add_argument(
        "--market-clearing-treasury",
        action=argparse.BooleanOptionalAction,
        default=False,
        help="Enable market-clearing sovereign bond auctions & endogenous T-bill yields",
    )
    parser.add_argument(
        "--fed-backstop",
        action=argparse.BooleanOptionalAction,
        default=False,
        help="Enable Emergency Fed Monetization + Option C real-asset flight under --market-clearing-treasury",
    )
    parser.add_argument(
        "--coupled-spending",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Couple primary-grid real government spending to tax_mult (use --no-coupled-spending for fixed spending)",
    )
    parser.add_argument(
        "--decoupled-spending",
        action="store_true",
        help="Alias for --no-coupled-spending",
    )
    parser.add_argument(
        "--spending-coupling",
        type=float,
        default=None,
        help="Continuous tax->spending coupling strength in [0.0, 3.0] (0.0=Off, 1.0=Standard, 3.0=Full)",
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
    parser.add_argument("--out-json", type=str, default="results/policy_grid_tax_rrr.json")
    parser.add_argument("--out-html", type=str, default="results/policy_grid_tax_rrr.html")
    args = parser.parse_args()

    max_workers = max(1, min(args.workers, os.cpu_count() or 10))
    if args.spending_coupling is not None:
        sc_arg = max(0.0, float(args.spending_coupling))
        coupled_flag = sc_arg > 0.0
    else:
        coupled_flag = False if args.decoupled_spending else bool(args.coupled_spending)
        sc_arg = 1.0 if coupled_flag else 0.0
    mkt_flag = bool(args.market_clearing_treasury)
    bs_flag = bool(args.fed_backstop)
    vm_flag = bool(args.vice_markets)
    vl_flag = bool(args.vice_legal)
    ior_flag = bool(args.pay_ior)
    specs = (
        build_smoke_specs(
            market_clearing_treasury=mkt_flag,
            coupled_spending=coupled_flag,
            spending_coupling=sc_arg,
            fed_backstop=bs_flag,
            enable_vice_markets=vm_flag,
            vice_legal=vl_flag,
            pay_ior=ior_flag,
        )
        if args.smoke
        else build_full_specs(
            market_clearing_treasury=mkt_flag,
            coupled_spending=coupled_flag,
            spending_coupling=sc_arg,
            fed_backstop=bs_flag,
            enable_vice_markets=vm_flag,
            vice_legal=vl_flag,
            pay_ior=ior_flag,
        )
    )
    mode_lbl = "SMOKE TEST (5 extreme corners, seed=42)" if args.smoke else f"FULL GRID ({len(specs)} paired worlds)"
    print(f"Starting {mode_lbl} | horizon={HORIZON_YEARS}y ({HORIZON_QUARTERS}q) | fed={FED_RATE_PCT}% | workers={max_workers}")

    t0 = time.perf_counter()
    results: List[Dict[str, Any]] = []
    with ProcessPoolExecutor(max_workers=max_workers) as pool:
        for idx, res in enumerate(pool.map(run_single_world, specs, chunksize=1), start=1):
            results.append(res)
            if args.smoke or (idx % 15 == 0) or (idx == len(specs)):
                status = "CRASH" if res["crashed"] else "OK"
                extra = (
                    f"err={res['error']}"
                    if res["crashed"]
                    else (
                        f"tx={res['total_tx']:,} drift={res['max_sfc_drift_cents']}c nan={res['nan_inf_count']} "
                        f"Y/Ad=${res['real_output_per_adult_end']:.0f} Tax/Ad=${res['real_tax_rev_per_adult_avg']:.1f} "
                        f"Debt/GDP={res['public_debt_to_gdp_end_pct']:.0f}% BondSh={res['bond_share_of_firm_debt_end_pct']:.1f}% "
                        f"Fail={res['bank_failures_total']} CPI={res['cpi_inflation_cagr_pct']:.2f}%/y"
                    )
                )
                print(
                    f"[{idx:>3}/{len(specs)}] {status} {res['regime_type']:<11} "
                    f"Tax={res['top_tax_pct']:>4.0f}% RRR={res['reserve_req_pct']:>4.0f}% "
                    f"seed={res['world_seed']:<3} ({res['runtime_sec']:.1f}s) | {extra}",
                    flush=True,
                )

    runtime_sec = round(time.perf_counter() - t0, 2)
    total_crashes = sum(1 for r in results if r["crashed"])
    total_nan_inf = sum(int(r.get("nan_inf_count", 0)) for r in results)
    max_drift = max((int(r.get("max_sfc_drift_cents", 0)) for r in results if not r["crashed"]), default=-1)
    total_tx = sum(int(r.get("total_tx", 0)) for r in results)

    print(
        f"\nCompleted {len(results)} worlds in {runtime_sec:.2f}s | Total Tx: {total_tx:,} | "
        f"Crashes: {total_crashes} | NaN/Inf: {total_nan_inf} | Max SFC Drift: ${max_drift / 100.0:.2f}"
    )

    if args.smoke:
        print("\nSmoke test detailed summary:")
        for r in results:
            if not r["crashed"]:
                print(
                    f"  {r['regime_type']:<11} Tax={r['top_tax_pct']:>2.0f}% RRR={r['reserve_req_pct']:>2.0f}% "
                    f"fs={r['effective_fisc_scale']:.2f} | Souls={r['souls_end']} LE={r['le_end_yrs']}y "
                    f"TFP={r['mean_tfp_end']:.3f} Hrs={r['avg_work_hours_frac']:.3f} U={r['unemployment_rate_avg_pct']:.1f}% "
                    f"Own={r['homeownership_end_pct']:.1f}% Gini={r['wealth_gini_end']:.3f} "
                    f"ActRRR={r['actual_reserve_ratio_avg_pct']:.1f}% Disc=${r['fed_discount_borrow_avg_k']:.1f}k "
                    f"FDIC=${r['fdic_bailout_total_k']:.1f}k"
                )
        if total_crashes > 0 or total_nan_inf > 0 or max_drift != 0:
            raise SystemExit(1)
        return

    # Group and aggregate full grid
    coupled_groups: Dict[Tuple[float, float], List[Dict[str, Any]]] = {}
    fixed_groups: Dict[float, List[Dict[str, Any]]] = {}
    for r in results:
        if r["regime_type"] == "coupled":
            coupled_groups.setdefault((r["top_tax_pct"], r["reserve_req_pct"]), []).append(r)
        else:
            fixed_groups.setdefault(r["top_tax_pct"], []).append(r)

    coupled_cells = [
        aggregate_cell(coupled_groups[(tax, rrr)])
        for tax in TAX_LEVELS
        for rrr in RRR_LEVELS
    ]
    fixed_spend_cells = [
        aggregate_cell(fixed_groups[tax])
        for tax in TAX_LEVELS
    ]

    payload: Dict[str, Any] = {
        "meta": {
            "simulator": "ControllableMacroEconomyV53",
            "fed_rate_pct": FED_RATE_PCT,
            "tax_levels": TAX_LEVELS,
            "rrr_levels": RRR_LEVELS,
            "seeds": PAIRED_SEEDS,
            "horizon_years": HORIZON_YEARS,
            "horizon_quarters": HORIZON_QUARTERS,
            "total_runs": len(results),
            "coupled_runs": sum(len(v) for v in coupled_groups.values()),
            "fixed_spend_runs": sum(len(v) for v in fixed_groups.values()),
            "total_tx": total_tx,
            "total_crashes": total_crashes,
            "total_nan_inf": total_nan_inf,
            "max_sfc_drift_cents": max_drift,
            "runtime_sec": runtime_sec,
        },
        "coupled_cells": coupled_cells,
        "fixed_spend_cells": fixed_spend_cells,
        "worlds": results,
    }

    out_json = Path(args.out_json)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"Saved full grid JSON -> {out_json} ({out_json.stat().st_size / 1024:.1f} KB)")

    out_html = Path(args.out_html)
    build_standalone_html(payload, out_html)
    print(f"Saved standalone HTML viewer -> {out_html} ({out_html.stat().st_size / 1024:.1f} KB)")

    # Print key 5x5 summary tables to stdout
    print_grid_table(coupled_cells, "real_output_per_adult_end", "Real Output / Adult (Y37-40, $ base)", "{:.0f}")
    print_grid_table(coupled_cells, "real_tax_rev_per_adult_avg", "Real Tax Revenue / Adult (40y avg, $ CPI-def)", "{:.1f}")
    print_grid_table(coupled_cells, "bond_share_of_firm_debt_end_pct", "Corp Bond Share of Firm Debt (Y37-40, %)", "{:.1f}")
    print_grid_table(coupled_cells, "public_debt_to_gdp_end_pct", "Public Debt / GDP (Y40, %)", "{:.0f}")
    print_grid_table(coupled_cells, "cpi_inflation_cagr_pct", "CPI Inflation CAGR (40y, %/yr)", "{:.2f}")
    print_grid_table(coupled_cells, "wealth_gini_end", "Wealth Gini (Y40)", "{:.3f}")


if __name__ == "__main__":
    main()
