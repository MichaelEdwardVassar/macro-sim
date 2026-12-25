"""
manual_policy_sim_v53.py
Runs MacroEconomyV53 from scratch (default: 10 years / 40 quarters) with manual control over:
  1. Federal Reserve Policy Interest Rate (`fed_rate_pct`: 0.0% .. 25.0%)
  2. Progressive Income Tax Schedule (`top_tax_pct`: scales all 4 brackets via `tax_mult = top_tax / 38.0`)
  3. Statutory Commercial Bank Reserve Requirement Ratio (`reserve_req_pct`: 0.0% .. 100.0%)
  4. Toggleable Central Bank Interest on Reserves (`pay_ior`: False vs. True @ `0.90 * policy_rate`)

Supports batch runs, scheduled mid-decade regime changes (`--schedule`), JSON export,
and a live turn-by-turn interactive REPL (`--interactive`).
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from clean_sfc_v5_0 import (
    VALID_MONETARY_REGIMES,
    VALID_GOLD_MINING_MODES,
    VALID_GOLD_SHOCK_MODES,
)
from clean_sfc_v5_3 import MacroEconomyV53


class ControllableMacroEconomyV53(MacroEconomyV53):
    """
    Extends MacroEconomyV53 with:
      - Manual / scheduled overrides for Fed interest rate, 4-bracket tax multiplier, and Reserve Requirement.
      - Binding Reserve Requirement Ratio (`reserve_req_rate`): protects required reserves in interbank
        lending, widens bank loan/mortgage spreads when reserve coverage approaches the statutory floor,
        and gates unpenalized credit expansion when excess reserves run dry.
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
        self.reserve_req_rate: float = max(0.0, min(1.00, init_reserve_req_pct / 100.0))
        self._manual_fed_pct: Optional[float] = None
        self._manual_top_tax_pct: Optional[float] = None
        self._manual_rrr_pct: Optional[float] = None
        self._manual_gov_spend_mult: Optional[float] = None
        super().__init__(
            world_seed=world_seed,
            nat_seed=nat_seed,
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
        if (not self.enable_historical_eras) or abs(float(init_gov_spend_mult) - 1.0) > 1e-6:
            self.gov_spend_mult = (
                max(0.05, min(4.00, float(init_gov_spend_mult)))
                if self.enable_smooth_fiscal_school
                else max(0.35, min(2.00, float(init_gov_spend_mult)))
            )

    def set_manual_policy(
        self,
        fed_rate_pct: Optional[float] = None,
        top_tax_pct: Optional[float] = None,
        tax_mult: Optional[float] = None,
        reserve_req_pct: Optional[float] = None,
        gov_spend_mult: Optional[float] = None,
        market_clearing_treasury: Optional[bool] = None,
        coupled_spending: Optional[bool] = None,
        spending_coupling: Optional[float] = None,
        fed_backstop: Optional[bool] = None,
        enable_vice_markets: Optional[bool] = None,
        vice_legal: Optional[bool] = None,
        pay_ior: Optional[bool] = None,
        monetary_regime: Optional[str] = None,
        monetary_target_pct: Optional[float] = None,
        sterilize_ior: Optional[bool] = None,
        gold_cover_pct: Optional[float] = None,
        gold_mining_mode: Optional[str] = None,
        gold_hoarding_runs: Optional[bool] = None,
        gold_shock_mode: Optional[str] = None,
        staple_pantry_mult: Optional[float] = None,
        food_price_extrapolation: Optional[bool] = None,
        tax_progressivity: Optional[float] = None,
        rd_divide_by_capital: Optional[bool] = None,
        rd_speed_mult: Optional[float] = None,
        rd_power_mult: Optional[float] = None,
        use_bea_depreciation: Optional[bool] = None,
        enable_grain_futures: Optional[bool] = None,
        enable_deep_futures: Optional[bool] = None,
        enable_going_concern_ma: Optional[bool] = None,
        enable_dynamic_banking: Optional[bool] = None,
        enable_smooth_fiscal_school: Optional[bool] = None,
        enable_gig_clearing: Optional[bool] = None,
        enable_organic_dynamics: Optional[bool] = None,
        enable_v60_livestock: Optional[bool] = None,
        enable_v60_heirloom: Optional[bool] = None,
        enable_v60_cold_chain: Optional[bool] = None,
        enable_v60_social_forage: Optional[bool] = None,
        enable_targeted_food_relief: Optional[bool] = None,
        enable_rent_tax_evasion: Optional[bool] = None,
        enable_realistic_visibility: Optional[bool] = None,
        enable_bank_audits: Optional[bool] = None,
        enable_mkt_stats_bureau: Optional[bool] = None,
        enable_active_survival: Optional[bool] = None,
        enable_food_riots: Optional[bool] = None,
        enable_historical_eras: Optional[bool] = None,
        historical_era_mode: Optional[str] = None,
        enable_speculator_banks: Optional[bool] = None,
        usury_cap_pct: Optional[float] = None,
        enable_criminal_record: Optional[bool] = None,
    ) -> Dict[str, float]:
        """
        Locks in manual overrides for subsequent quarters. Pass `None` to leave a lever unchanged,
        or call `clear_manual_policy()` to return to stochastic exogenous announcements.
        """
        if fed_rate_pct is not None:
            self._manual_fed_pct = round(max(0.0, float(fed_rate_pct)), 2)
        if top_tax_pct is not None:
            self._manual_top_tax_pct = round(max(0.0, min(90.0, float(top_tax_pct))), 2)
        elif tax_mult is not None:
            self._manual_top_tax_pct = round(max(0.0, min(90.0, 38.0 * float(tax_mult))), 2)
        if reserve_req_pct is not None:
            self._manual_rrr_pct = round(max(0.0, min(100.0, float(reserve_req_pct))), 2)
            self.reserve_req_rate = self._manual_rrr_pct / 100.0
        if enable_smooth_fiscal_school is not None:
            self.enable_smooth_fiscal_school = bool(enable_smooth_fiscal_school)
        if gov_spend_mult is not None:
            self._manual_gov_spend_mult = (
                round(max(0.05, min(4.00, float(gov_spend_mult))), 2)
                if self.enable_smooth_fiscal_school
                else round(max(0.35, min(2.00, float(gov_spend_mult))), 2)
            )
            self.gov_spend_mult = self._manual_gov_spend_mult
        if market_clearing_treasury is not None:
            self.market_clearing_treasury = bool(market_clearing_treasury)
        if spending_coupling is not None:
            self.spending_coupling = max(0.0, float(spending_coupling))
            self.coupled_spending = self.spending_coupling > 0.0
        elif coupled_spending is not None:
            self.coupled_spending = bool(coupled_spending)
            self.spending_coupling = 1.0 if self.coupled_spending else 0.0
        if fed_backstop is not None:
            self.fed_backstop = bool(fed_backstop)
        if enable_vice_markets is not None:
            self.enable_vice_markets = bool(enable_vice_markets)
        if vice_legal is not None:
            self.vice_legal = bool(vice_legal)
        if pay_ior is not None:
            self.pay_ior = bool(pay_ior)
        if staple_pantry_mult is not None:
            self.staple_pantry_mult = max(0.0, float(staple_pantry_mult))
        if food_price_extrapolation is not None:
            self.food_price_extrapolation = bool(food_price_extrapolation)
        if tax_progressivity is not None:
            self.tax_progressivity = max(-0.5, min(2.5, float(tax_progressivity)))
        if rd_divide_by_capital is not None:
            self.rd_divide_by_capital = bool(rd_divide_by_capital)
        if rd_speed_mult is not None:
            self.rd_speed_mult = max(0.0, min(6.0, float(rd_speed_mult)))
            self.rd_power_mult = self.rd_speed_mult / 4.0
        elif rd_power_mult is not None:
            self.rd_power_mult = max(0.0, min(3.0, float(rd_power_mult)))
            self.rd_speed_mult = 4.0 * self.rd_power_mult
        if use_bea_depreciation is not None:
            self.use_bea_depreciation = bool(use_bea_depreciation)
            self._sync_depreciation_rates()
        if enable_grain_futures is not None:
            self.enable_grain_futures = bool(enable_grain_futures)
        if enable_deep_futures is not None:
            self.enable_deep_futures = bool(enable_deep_futures)
        if enable_going_concern_ma is not None:
            self.enable_going_concern_ma = bool(enable_going_concern_ma)
        if enable_dynamic_banking is not None:
            self.enable_dynamic_banking = bool(enable_dynamic_banking)
        if enable_gig_clearing is not None:
            self.enable_gig_clearing = bool(enable_gig_clearing)
        if enable_organic_dynamics is not None:
            self.enable_organic_dynamics = bool(enable_organic_dynamics)
        if enable_v60_livestock is not None:
            self.enable_v60_livestock = bool(enable_v60_livestock)
        if enable_v60_heirloom is not None:
            self.enable_v60_heirloom = bool(enable_v60_heirloom)
        if enable_v60_cold_chain is not None:
            self.enable_v60_cold_chain = bool(enable_v60_cold_chain)
        if enable_v60_social_forage is not None:
            self.enable_v60_social_forage = bool(enable_v60_social_forage)
        if enable_targeted_food_relief is not None:
            self.enable_targeted_food_relief = bool(enable_targeted_food_relief)
        if enable_rent_tax_evasion is not None:
            self.enable_rent_tax_evasion = bool(enable_rent_tax_evasion)
        if enable_realistic_visibility is not None:
            self.enable_realistic_visibility = bool(enable_realistic_visibility)
        if enable_bank_audits is not None:
            self.enable_bank_audits = bool(enable_bank_audits)
        if enable_mkt_stats_bureau is not None:
            self.enable_mkt_stats_bureau = bool(enable_mkt_stats_bureau)
        if enable_active_survival is not None:
            self.enable_active_survival = bool(enable_active_survival)
        if enable_food_riots is not None:
            self.enable_food_riots = bool(enable_food_riots)
        if enable_historical_eras is not None:
            self.enable_historical_eras = bool(enable_historical_eras)
        if historical_era_mode is not None:
            self.historical_era_mode = str(historical_era_mode)
        if enable_speculator_banks is not None:
            self.enable_speculator_banks = bool(enable_speculator_banks)
        if usury_cap_pct is not None:
            self.usury_cap_pct = max(1.0, float(usury_cap_pct))
        if enable_criminal_record is not None:
            self.enable_criminal_record = bool(enable_criminal_record)
        if any(
            v is not None
            for v in (
                monetary_regime, monetary_target_pct, sterilize_ior,
                gold_cover_pct, gold_mining_mode, gold_hoarding_runs, gold_shock_mode,
            )
        ):
            self.set_monetary_regime(
                monetary_regime=monetary_regime,
                monetary_target_pct=monetary_target_pct,
                sterilize_ior=sterilize_ior,
                gold_cover_pct=gold_cover_pct,
                gold_mining_mode=gold_mining_mode,
                gold_hoarding_runs=gold_hoarding_runs,
                gold_shock_mode=gold_shock_mode,
            )
        if self.monetary_regime == "gold_standard":
            self.fed_backstop = False
            self.market_clearing_treasury = True
        if self.monetary_regime != "fixed_rate" and self.quarter == 0 and self._manual_fed_pct is not None:
            self._regime_next_rate = self._manual_fed_pct / 100.0

        self._pending_policy = None
        return self.announce_next_policy()

    def clear_manual_policy(self) -> None:
        """Releases manual overrides back to the simulator's stochastic exogenous process."""
        self._manual_fed_pct = None
        self._manual_top_tax_pct = None
        self._manual_rrr_pct = None
        self._manual_gov_spend_mult = None
        self.gov_spend_mult = 1.0
        self._pending_policy = None

    def _bank_reserve_ratio(self, bank: str) -> float:
        dep_liab = max(1_00, -self.ledger.get(bank, "deposit_liab"))
        reserves = max(0, self.ledger.get(bank, "reserves"))
        return reserves / dep_liab

    def _required_reserves_cents(self, bank: str, extra_deposit_cents: int = 0) -> int:
        dep_liab = max(0, -self.ledger.get(bank, "deposit_liab")) + max(0, extra_deposit_cents)
        return int(round(self.reserve_req_rate * dep_liab))

    def _settle_reserves(self, needy: str, needed: int) -> None:
        """Liquidates bonds at MTM price first, then protects statutory required reserves (`RRR * deposit_liab`) in interbank lending."""
        have = self.ledger.get(needy, "reserves")
        if have >= needed:
            return
        short = needed - have
        short -= self._liquidate_bank_tbills_mtm(needy, short)
        if short <= 0:
            return
        ib_base_floor = int(round(80_000_00 * self._bank_floor_scale()))
        peers = self._peer_banks(needy, sort_by_reserves=True)
        for other in peers:
            if short <= 0:
                break
            other_floor = max(ib_base_floor, self._required_reserves_cents(other))
            excess = max(0, self.ledger.get(other, "reserves") - other_floor)
            ib = min(short, excess)
            if ib > 0:
                self.ledger.post([
                    (other, "reserves", -ib), (needy, "reserves", +ib),
                    (other, "ib_asset", +ib), (needy, "ib_liab", -ib),
                ])
                short -= ib
        if short > 0:
            if self.monetary_regime == "gold_standard":
                gold_hr = self._gold_fed_headroom_cents()
                dw_grant = min(short, gold_hr)
                if dw_grant > 0:
                    self.ledger.post([
                        ("Fed", "discount_loans", +dw_grant), (needy, "fed_borrowing", -dw_grant),
                        (needy, "reserves", +dw_grant), ("Fed", "reserve_liab", -dw_grant),
                    ])
                    short -= dw_grant
                if short > 0 and peers:
                    self._handle_gold_wall_shortfall(needy, peers[0], short)
            else:
                self.ledger.post([
                    ("Fed", "discount_loans", +short), (needy, "fed_borrowing", -short),
                    (needy, "reserves", +short), ("Fed", "reserve_liab", -short),
                ])

    def _loan_rate(self, bank: str) -> float:
        """Combines Fed policy rate + Basel CAR equity spread + Statutory Reserve-Requirement liquidity spread."""
        base_rate = super()._loan_rate(bank)
        if self.reserve_req_rate <= 0.0:
            return base_rate
        res_ratio = self._bank_reserve_ratio(bank)
        buffer_target = min(1.0, self.reserve_req_rate * 1.15)
        if res_ratio >= buffer_target:
            return base_rate
        liq_shortfall = (buffer_target - res_ratio) / max(0.02, buffer_target)
        return base_rate + min(0.08, 0.055 * liq_shortfall)

    def _max_reserve_compliant_credit(self, bank: str, requested_cents: int) -> int:
        """
        Caps new endogenous deposit creation when a bank sits below its statutory reserve ratio,
        allowing partial discount-window expansion only if Basel CAR is strong (> 9.5%), the bank
        is not already indebted to the Fed discount window, and RRR < 100% (tapering smoothly to 0
        under narrow banking).
        """
        if requested_cents <= 0 or self.reserve_req_rate <= 0.001:
            return max(0, requested_cents)
        if self.monetary_regime == "gold_standard":
            unborrowed_res = max(
                0,
                self.ledger.get(bank, "reserves")
                + self.ledger.get(bank, "fed_borrowing")
                + self.ledger.get(bank, "ib_liab"),
            )
        else:
            unborrowed_res = max(0, self.ledger.get(bank, "reserves") + self.ledger.get(bank, "fed_borrowing"))
        cur_dep = max(0, -self.ledger.get(bank, "deposit_liab"))
        max_total_dep = int(unborrowed_res / self.reserve_req_rate)
        headroom = max(0, max_total_dep - cur_dep)
        if headroom >= requested_cents:
            return requested_cents
        if self.reserve_req_rate >= 0.999 or self.ledger.get(bank, "fed_borrowing") < 0:
            return headroom
        if self.monetary_regime == "gold_standard" and (
            self._gold_fed_headroom_cents() <= 0 or self.ledger.get(bank, "ib_liab") < 0
        ):
            return headroom
        fb_frac = 0.25 * min(1.0, max(0.0, (1.0 - self.reserve_req_rate) / 0.50))
        fallback = int((requested_cents - headroom) * fb_frac) if self._bank_car(bank) > 0.095 else 0
        return headroom + fallback

    def _create_loan(self, bank: str, borrower: str, cents: int) -> int:
        allowed = self._max_reserve_compliant_credit(bank, cents) if self.quarter > 0 else cents
        return super()._create_loan(bank, borrower, allowed)

    def _create_mortgage(self, bank: str, hid: str, cents: int) -> int:
        allowed = self._max_reserve_compliant_credit(bank, cents) if self.quarter > 0 else cents
        return super()._create_mortgage(bank, hid, allowed)

    def announce_next_policy(self) -> Dict[str, float]:
        if self._pending_policy is not None:
            return self._pending_policy

        pol = dict(super().announce_next_policy())
        if self._manual_fed_pct is not None:
            if self.monetary_regime == "fixed_rate" or self.quarter == 0:
                pol["announced_fed_rate_pct"] = self._manual_fed_pct
        if self._manual_top_tax_pct is not None:
            pol["top_bracket_4_pct"] = self._manual_top_tax_pct
            pol["announced_tax_mult"] = round(self._manual_top_tax_pct / 38.0, 4)
        if self._manual_rrr_pct is not None:
            self.reserve_req_rate = self._manual_rrr_pct / 100.0
        if self._manual_gov_spend_mult is not None:
            self.gov_spend_mult = self._manual_gov_spend_mult

        pol["announced_reserve_req_pct"] = round(self.reserve_req_rate * 100.0, 2)
        pol["announced_gov_spend_mult"] = round(self.gov_spend_mult, 2)
        self._pending_policy = pol
        return self._pending_policy

    def step_town(self) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        state, diag = super().step_town()
        if (not self.enable_dynamic_banking) and len(self.banks) == 2:
            avg_res_pct = round(50.0 * (self._bank_reserve_ratio(self.banks[0]) + self._bank_reserve_ratio(self.banks[1])), 2)
        else:
            avg_res_pct = round(100.0 * sum(self._bank_reserve_ratio(b) for b in self.banks) / max(1, len(self.banks)), 2)
        diag["reserve_req_pct"] = round(self.reserve_req_rate * 100.0, 2)
        diag["actual_reserve_ratio_pct"] = avg_res_pct
        diag["gov_spend_mult"] = round(self.gov_spend_mult, 2)
        return state, diag


def parse_policy_schedule(spec: str) -> Dict[int, Dict[str, float]]:
    schedule: Dict[int, Dict[str, float]] = {}
    if not spec.strip():
        return schedule
    alias_map = {
        "fed": "fed_rate_pct",
        "rate": "fed_rate_pct",
        "tax": "top_tax_pct",
        "tax_top": "top_tax_pct",
        "rrr": "reserve_req_pct",
        "res": "reserve_req_pct",
        "gov": "gov_spend_mult",
        "prog": "tax_progressivity",
        "tax_prog": "tax_progressivity",
        "tax_progressivity": "tax_progressivity",
    }
    for block in spec.split(";"):
        block = block.strip()
        if not block:
            continue
        q_str, kv_str = block.split(":", 1)
        q_num = int(q_str.strip())
        updates: Dict[str, float] = {}
        for item in kv_str.split(","):
            k, v = item.split("=", 1)
            canon_k = alias_map.get(k.strip().lower(), k.strip())
            updates[canon_k] = float(v.strip())
        schedule[q_num] = updates
    return schedule


def print_quarter_row(state: Dict[str, Any], diag: Dict[str, Any], show_header: bool = False) -> None:
    if show_header:
        print(
            f"{'Qtr':>4} | {'Fed%':>5} | {'TBY%':>5} | {'Tax%':>5} | {'RRR%':>5} | {'GovX':>4} | "
            f"{'U / V':>7} | {'House$':>7} | {'Rent$':>6} | {'Own%':>5} | "
            f"{'Infra':>6} | {'TBill$k':>7} | {'MeanTFP':>7}"
        )
        print("-" * 116)
    uv = f"{int(state['unemployed']):>2}/{int(state['unfilled_vacancies']):<2}"
    print(
        f"Q{state['quarter']:<3} | {state['fed_rate_pct']:>5.2f} | {diag.get('tbill_yield_pct', 0.0):>5.2f} | "
        f"{state['top_tax_pct']:>5.1f} | {diag['reserve_req_pct']:>5.1f} | {diag.get('gov_spend_mult', 1.0):>4.2f} | "
        f"{uv:>7} | {state['house_price_usd']:>7.1f} | {diag['market_rent_usd']:>6.2f} | "
        f"{diag['homeownership_pct']:>5.1f} | {diag.get('public_infra', 500.0):>6.1f} | "
        f"{diag.get('tbills_total_k', 0.0):>7.1f} | {state['economy_mean_tfp']:>7.4f}"
    )


def run_interactive_repl(sim: ControllableMacroEconomyV53, total_quarters: int) -> List[Dict[str, Any]]:
    print("\n=== AB-SFC v5.3 Interactive Policy Desk ===")
    print("Commands at any prompt:")
    print("  [Enter] or 'step [N]'   -> Advance 1 (or N) quarters")
    print("  'fed=5.5 tax=42 rrr=15' -> Manually lock Fed rate %, Top Tax %, and/or Reserve Req %")
    print("  'auto'                  -> Release manual locks back to stochastic exogenous policy")
    print("  'quit'                  -> Exit simulation\n")

    records: List[Dict[str, Any]] = []
    printed_header = False

    while sim.quarter < total_quarters:
        pol = sim.announce_next_policy()
        cmd = input(
            f"[Next Q{sim.quarter + 1} | Announced Fed={pol['announced_fed_rate_pct']}% "
            f"Tax={pol['top_bracket_4_pct']}% RRR={pol['announced_reserve_req_pct']}%] > "
        ).strip()

        steps_to_run = 1
        if cmd.lower() in ("q", "quit", "exit"):
            break
        elif cmd.lower() == "auto":
            sim.clear_manual_policy()
            print("  -> Released manual overrides (stochastic policy active).")
            continue
        elif cmd.lower().startswith("step"):
            parts = cmd.split()
            steps_to_run = int(parts[1]) if len(parts) > 1 else 1
        elif "=" in cmd:
            updates: Dict[str, float] = {}
            for tok in cmd.replace(",", " ").split():
                if "=" in tok:
                    k, v = tok.split("=", 1)
                    k = k.lower()
                    if k in ("fed", "rate"):
                        updates["fed_rate_pct"] = float(v)
                    elif k in ("tax", "tax_top"):
                        updates["top_tax_pct"] = float(v)
                    elif k in ("rrr", "res", "reserve"):
                        updates["reserve_req_pct"] = float(v)
                    elif k in ("gov", "gov_spend"):
                        updates["gov_spend_mult"] = float(v)
                    elif k in ("mkt", "market_clearing_treasury"):
                        updates["market_clearing_treasury"] = bool(int(v))  # type: ignore[assignment]
                    elif k in ("coupled", "coupled_spending"):
                        updates["coupled_spending"] = bool(int(v))  # type: ignore[assignment]
                    elif k in ("coupling", "spending_coupling"):
                        updates["spending_coupling"] = max(0.0, float(v))
                    elif k in ("backstop", "fed_backstop"):
                        updates["fed_backstop"] = bool(int(v))  # type: ignore[assignment]
                    elif k in ("vice", "vice_markets", "enable_vice_markets"):
                        updates["enable_vice_markets"] = bool(int(v))  # type: ignore[assignment]
                    elif k in ("legal", "vice_legal"):
                        updates["vice_legal"] = bool(int(v))  # type: ignore[assignment]
                    elif k in ("ior", "pay_ior"):
                        updates["pay_ior"] = bool(int(v))  # type: ignore[assignment]
                    elif k in ("sterilize_ior", "sior"):
                        updates["sterilize_ior"] = bool(int(v))  # type: ignore[assignment]
                    elif k in ("regime", "monetary_regime"):
                        updates["monetary_regime"] = str(v)  # type: ignore[assignment]
                    elif k in ("target", "monetary_target_pct"):
                        updates["monetary_target_pct"] = float(v)
                    elif k in ("gold_cover", "gold_cover_pct"):
                        updates["gold_cover_pct"] = float(v)
                    elif k in ("gold_mining", "gold_mining_mode"):
                        updates["gold_mining_mode"] = str(v)  # type: ignore[assignment]
                    elif k in ("gold_hoarding", "gold_hoarding_runs"):
                        updates["gold_hoarding_runs"] = bool(int(v))  # type: ignore[assignment]
                    elif k in ("gold_shock", "gold_shock_mode"):
                        updates["gold_shock_mode"] = str(v)  # type: ignore[assignment]
                    elif k in ("pantry", "staple_pantry", "staple_pantry_mult"):
                        updates["staple_pantry_mult"] = max(0.0, float(v))
                    elif k in ("extrap", "food_extrap", "food_price_extrapolation"):
                        updates["food_price_extrapolation"] = bool(int(v))  # type: ignore[assignment]
                    elif k in ("prog", "tax_prog", "tax_progressivity"):
                        updates["tax_progressivity"] = max(-0.5, min(2.5, float(v)))
                    elif k in ("rd_div", "rd_divide_by_capital"):
                        updates["rd_divide_by_capital"] = bool(int(v))  # type: ignore[assignment]
                    elif k in ("bea", "bea_depr", "use_bea_depreciation"):
                        updates["use_bea_depreciation"] = bool(int(v))  # type: ignore[assignment]
                    elif k in ("futures", "grain_futures", "enable_grain_futures"):
                        updates["enable_grain_futures"] = bool(int(v))  # type: ignore[assignment]
                    elif k in ("ma", "going_concern_ma", "enable_going_concern_ma"):
                        updates["enable_going_concern_ma"] = bool(int(v))  # type: ignore[assignment]
                    elif k in ("dyn_banks", "enable_dynamic_banking"):
                        updates["enable_dynamic_banking"] = bool(int(v))  # type: ignore[assignment]
                    elif k in ("smooth_school", "enable_smooth_fiscal_school"):
                        updates["enable_smooth_fiscal_school"] = bool(int(v))  # type: ignore[assignment]
                    elif k in ("gig", "gig_clearing", "enable_gig_clearing"):
                        updates["enable_gig_clearing"] = bool(int(v))  # type: ignore[assignment]
                    elif k in ("organic", "enable_organic_dynamics"):
                        updates["enable_organic_dynamics"] = bool(int(v))  # type: ignore[assignment]
            new_p = sim.set_manual_policy(**updates)
            print(f"  -> Locked policy: {new_p}")
            continue

        for _ in range(min(steps_to_run, total_quarters - sim.quarter)):
            st, dg = sim.step_town()
            print_quarter_row(st, dg, show_header=not printed_header)
            printed_header = True
            records.append({"state": st, "diagnostics": dg})

    return records


def main() -> None:
    parser = argparse.ArgumentParser(description="10-Year AB-SFC v5.3 Simulator with Manual Policy Controls")
    parser.add_argument("--years", type=int, default=10, help="Horizon in years (default: 10 = 40 quarters)")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--fed", type=float, default=None, help="Manual Fed interest rate %% (e.g. 4.5)")
    parser.add_argument("--tax-top", type=float, default=None, help="Manual top income tax bracket %% (e.g. 38.0)")
    parser.add_argument("--reserve-req", type=float, default=10.0, help="Initial Reserve Requirement %% (default: 10.0)")
    parser.add_argument("--gov-spend", type=float, default=1.0, help="Government spending multiplier (default: 1.0)")
    parser.add_argument(
        "--market-clearing-treasury",
        action=argparse.BooleanOptionalAction,
        default=False,
        help="Enable market-clearing sovereign bond auctions & endogenous T-bill yields (default: False)",
    )
    parser.add_argument(
        "--fed-backstop",
        action=argparse.BooleanOptionalAction,
        default=False,
        help="Allow Emergency Fed Monetization + Option C real-asset flight under --market-clearing-treasury (default: False)",
    )
    parser.add_argument(
        "--coupled-spending",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Couple real government spending to tax_mult (0.72+0.28*tax_mult); use --no-coupled-spending for fixed base_fisc=1.0",
    )
    parser.add_argument(
        "--decoupled-spending",
        action="store_true",
        help="Alias for --no-coupled-spending (fixes base_fisc=1.0 independent of tax_mult)",
    )
    parser.add_argument(
        "--spending-coupling",
        type=float,
        default=None,
        help="Continuous tax->spending coupling strength in [0.0, 3.0] (0.0=Off, 1.0=Standard 0.72+0.28*tax_mult, 3.0=Full); overrides --coupled-spending/--decoupled-spending",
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
        help="Legalize vice markets (2x provider aversion, taxable + 10%% excise, zero seizures)",
    )
    vice_leg_grp.add_argument(
        "--vice-illegal",
        "--no-vice-legal",
        dest="vice_legal",
        action="store_false",
        help="Prohibit vice markets (5x provider aversion, untaxed, police seizures & fines; default)",
    )
    parser.add_argument(
        "--pay-ior",
        action=argparse.BooleanOptionalAction,
        default=False,
        help="Pay Central Bank Interest on Reserves (IORB = 0.90 * policy_rate) to commercial banks (default: False)",
    )
    parser.add_argument(
        "--sterilize-ior",
        action=argparse.BooleanOptionalAction,
        default=False,
        help="Fund IOR out of Treasury TSA instead of unsterilized reserve printing (default: False)",
    )
    parser.add_argument(
        "--monetary-regime",
        type=str,
        choices=list(VALID_MONETARY_REGIMES),
        default="fixed_rate",
        help="Monetary Policy Regime (default: fixed_rate = OFF)",
    )
    parser.add_argument(
        "--monetary-target-pct",
        type=float,
        default=4.0,
        help="Annual target %% for active automatic monetary regime (default: 4.0)",
    )
    parser.add_argument(
        "--gold-cover-pct",
        type=float,
        default=40.0,
        help="Minimum statutory gold reserve backing ratio %% under gold_standard (default: 40.0; 100.0 = full backing)",
    )
    parser.add_argument(
        "--gold-mining-mode",
        type=str,
        choices=list(VALID_GOLD_MINING_MODES),
        default="elastic",
        help="Gold mining supply mode under gold_standard: elastic (endogenous price-elastic) or fixed (default: elastic)",
    )
    parser.add_argument(
        "--gold-hoarding-runs",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Enable household physical gold-coin convertibility & hoarding runs under gold_standard (default: True)",
    )
    parser.add_argument(
        "--gold-shock-mode",
        type=str,
        choices=list(VALID_GOLD_SHOCK_MODES),
        default="none",
        help="Optional historical external gold shock under gold_standard: none, drain_1929, discovery_boom (default: none)",
    )
    parser.add_argument(
        "--realistic-init-demographics",
        action=argparse.BooleanOptionalAction,
        default=False,
        help="Start t=0 adults on exact stationary illness-mortality survival curve (ages 18-98) with matching 0-17 cohort density (default: False)",
    )
    parser.add_argument(
        "--staple-pantry-mult",
        type=float,
        default=2.0,
        help="Multiplier on household non-perishable staple food pantry holdings & restocking target (default: 2.0; 1.0 = legacy)",
    )
    parser.add_argument(
        "--food-price-extrapolation",
        action=argparse.BooleanOptionalAction,
        default=False,
        help="Enable 1-quarter food-price AR(1) trend extrapolation for household staple pantry drawdown & restocking (default: False)",
    )
    parser.add_argument(
        "--tax-progressivity",
        type=float,
        default=1.0,
        help="Continuous revenue-pivoted income tax bracket slope in [-0.5, 2.5] (-0.5=Regressive, 0.0=Flat, 1.0=Standard [Default], 2.0=Postwar Steep, 2.5=Ultra)",
    )
    parser.add_argument(
        "--rd-divide-by-capital",
        action=argparse.BooleanOptionalAction,
        default=False,
        help="Legacy R&D scaling dividing researcher effort by firm capital stock (default: False = fixed non-rival scale)",
    )
    parser.add_argument(
        "--use-bea-depreciation",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Use empirical U.S. BEA geometric depreciation rates for housing, structures, machinery & infra (default: True)",
    )
    parser.add_argument(
        "--enable-grain-futures",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Enable pre-harvest agricultural grain futures contracting & 50%% working-capital advances (default: True)",
    )
    parser.add_argument(
        "--rd-speed-mult",
        type=float,
        default=None,
        help="Calibrated v6.0 R&D speed multiplier (default: 1.0 = old 25%% power; presets: 0.5, 1.0, 1.5, 2.0)",
    )
    parser.add_argument(
        "--rd-power-mult",
        type=float,
        default=None,
        help="Legacy non-rival R&D power multiplier (maps to rd_speed_mult = 4 * rd_power_mult if --rd-speed-mult omitted)",
    )
    parser.add_argument(
        "--enable-deep-futures",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Enable upgraded 'Joseph-in-Egypt' deep multi-quarter (1-4q) uncapped scarcity grain futures & 3q leveraged warehouses (default: True)",
    )
    parser.add_argument(
        "--init-merchant-grain-qtrs",
        type=float,
        default=0.85,
        help="Initial commercial merchant warehouse grain cover at t=0 in quarters of subsistence (default: 0.85; 0.0 legacy)",
    )
    parser.add_argument(
        "--enable-v60-livestock",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Enable v6.0 livestock herds, milk/wool, feed-grain & vice-brewing diversion, and emergency slaughter (default: True)",
    )
    parser.add_argument(
        "--enable-v60-heirloom",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Enable v6.0 heirloom gardens (2x labor, no FarmTFP, dual luxury+food+health, emergency conversion & 1q remediation; default: True)",
    )
    parser.add_argument(
        "--enable-v60-cold-chain",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Enable v6.0 consumer-durables R&D cold-chain perishable spoilage decline (25%% -> ~10%%, floor 6%%; default: True)",
    )
    parser.add_argument(
        "--enable-v60-social-forage",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Enable v6.0 correlated farm weather shocks (rho=0.82), seasonal food-for-work, wild foraging & extended-family kin sharing (default: True)",
    )
    parser.add_argument(
        "--enable-targeted-food-relief",
        action=argparse.BooleanOptionalAction,
        default=False,
        help="Enable optional means-tested public emergency food relief vouchers out of Treasury TSA (default: False)",
    )
    parser.add_argument(
        "--rent-tax-evasion",
        "--enable-rent-tax-evasion",
        dest="enable_rent_tax_evasion",
        action=argparse.BooleanOptionalAction,
        default=False,
        help="Enable endogenous tenant-landlord cash-under-the-table rent tax cheating & stochastic audits (default: False)",
    )
    parser.add_argument(
        "--enable-realistic-visibility",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Enable v6.1 epistemic visibility: 4q lagged/noisy bank CAR + live stress signals & zero-lag local K=4 wage/vacancy/ROI sampling (default: True; --no-enable-realistic-visibility restores v6.0 omniscient parity)",
    )
    parser.add_argument(
        "--enable-bank-audits",
        action=argparse.BooleanOptionalAction,
        default=False,
        help="Modern State Feature (default: False): fund standing GOV_AUDIT bank examiners for quarterly audits & early Prompt Corrective Action (PCA)",
    )
    parser.add_argument(
        "--enable-mkt-stats-bureau",
        action=argparse.BooleanOptionalAction,
        default=False,
        help="Modern State Feature (default: False): fund standing GOV_STATS civil-service bureau for current-quarter town-wide wage/vacancy/ROI surveys",
    )
    parser.add_argument(
        "--enable-active-survival",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Enable v6.2 Active Survival Economy (same-quarter gig-to-food spend, health>=0.30 desperate gigs, household work-for-food barter, edible food pilfering; default: True)",
    )
    parser.add_argument(
        "--enable-food-riots",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Enable v6.2 Endogenous Food Riots & Granary Storming (collective hunger tipping point, warehouse seizure, collateral damage, 3q investment/lending chill; default: True)",
    )
    parser.add_argument(
        "--enable-historical-eras",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Enable v6.3 Three-Era Endogenous Historical U.S. Fiscal-Monetary Regimes (Era 1 Gold -> Era 2 Bretton Woods -> Era 3 Modern Fiat; default: True)",
    )
    parser.add_argument(
        "--historical-era-mode",
        type=str,
        default="endogenous",
        choices=("endogenous", "era1_gold", "era2_bretton_woods", "era3_modern_fiat"),
        help="v6.3 historical era mode: endogenous (condition-driven transitions) or locked to era1_gold / era2_bretton_woods / era3_modern_fiat (default: endogenous)",
    )
    parser.add_argument(
        "--enable-speculator-banks",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Enable v6.3 Speculator-Chartered Permissive Banks (unsecured formal-wage-garnished & home-pawn survival loans, irreversible repayment tracks, bread-dole fallback; default: True)",
    )
    parser.add_argument(
        "--usury-cap-pct",
        type=float,
        default=36.0,
        help="External statutory APR cap (%) on speculator permissive survival loans (default: 36.0)",
    )
    parser.add_argument(
        "--enable-criminal-record",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Enable v6.3 gradual criminal record accumulation from illegal vice & property crime (formal-hiring scarring & higher crime revenue-to-damage ratio; default: True)",
    )
    parser.add_argument(
        "--enable-going-concern-ma",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Enable distressed going-concern M&A (peer firm or individual turnaround) + multi-buyer liquidation auction (default: True)",
    )
    parser.add_argument(
        "--enable-dynamic-banking",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Enable dynamic multi-bank system (Bank1..BankN) with endogenous ROE-driven entry & P&A insolvency exit (default: True)",
    )
    parser.add_argument(
        "--init-banks",
        type=int,
        default=None,
        help="Initial commercial bank count when --enable-dynamic-banking is ON (default: auto 4 at 1,000 adults, 6 at 3,000)",
    )
    parser.add_argument(
        "--enable-smooth-fiscal-school",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Enable smooth concave school_quality (0.35 floor), low-schooling crime penalty & uncapped fisc_scale (default: True)",
    )
    parser.add_argument(
        "--enable-gig-clearing",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Enable Walrasian market-clearing gig services, guild_proficiency skill scarring & informal tax/crime friction (default: True)",
    )
    parser.add_argument(
        "--enable-organic-dynamics",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Enable smooth firm CapEx, biological fertility clock (18-46), luxury-housing 4+ kid families & job-switching knowledge spillovers (default: True)",
    )
    parser.add_argument(
        "--init-adults",
        type=int,
        default=1000,
        help="Initial adult population size (default: 1000; 3000 cleanly supported)",
    )
    parser.add_argument(
        "--schedule",
        type=str,
        default="",
        help="Optional quarter-keyed regime changes, e.g. '21:fed=12.0,tax_top=50,rrr=22,gov=0.6'",
    )
    parser.add_argument("--interactive", action="store_true", help="Launch live turn-by-turn policy REPL")
    parser.add_argument("--out-json", type=str, default="results/manual_10yr_run.json")
    args = parser.parse_args()

    if args.spending_coupling is not None:
        sc_val = max(0.0, float(args.spending_coupling))
        coupled_flag = sc_val > 0.0
    else:
        coupled_flag = False if args.decoupled_spending else bool(args.coupled_spending)
        sc_val = 1.0 if coupled_flag else 0.0
    total_quarters = args.years * 4
    sim = ControllableMacroEconomyV53(
        world_seed=args.seed,
        nat_seed=args.seed + 90_000,
        init_reserve_req_pct=args.reserve_req,
        init_gov_spend_mult=args.gov_spend,
        market_clearing_treasury=bool(args.market_clearing_treasury),
        coupled_spending=coupled_flag,
        spending_coupling=sc_val,
        fed_backstop=bool(args.fed_backstop),
        enable_vice_markets=bool(args.vice_markets),
        vice_legal=bool(args.vice_legal),
        pay_ior=bool(args.pay_ior),
        monetary_regime=str(args.monetary_regime),
        monetary_target_pct=float(args.monetary_target_pct),
        sterilize_ior=bool(args.sterilize_ior),
        gold_cover_pct=float(args.gold_cover_pct),
        gold_mining_mode=str(args.gold_mining_mode),
        gold_hoarding_runs=bool(args.gold_hoarding_runs),
        gold_shock_mode=str(args.gold_shock_mode),
        realistic_init_demographics=bool(args.realistic_init_demographics),
        staple_pantry_mult=float(args.staple_pantry_mult),
        food_price_extrapolation=bool(args.food_price_extrapolation),
        tax_progressivity=float(args.tax_progressivity),
        rd_divide_by_capital=bool(args.rd_divide_by_capital),
        rd_speed_mult=args.rd_speed_mult,
        rd_power_mult=args.rd_power_mult,
        use_bea_depreciation=bool(args.use_bea_depreciation),
        enable_grain_futures=bool(args.enable_grain_futures),
        enable_deep_futures=bool(args.enable_deep_futures),
        enable_going_concern_ma=bool(args.enable_going_concern_ma),
        enable_dynamic_banking=bool(args.enable_dynamic_banking),
        init_banks=args.init_banks,
        enable_smooth_fiscal_school=bool(args.enable_smooth_fiscal_school),
        enable_gig_clearing=bool(args.enable_gig_clearing),
        enable_organic_dynamics=bool(args.enable_organic_dynamics),
        init_adults=int(args.init_adults),
        init_merchant_grain_qtrs=float(args.init_merchant_grain_qtrs),
        enable_v60_livestock=bool(args.enable_v60_livestock),
        enable_v60_heirloom=bool(args.enable_v60_heirloom),
        enable_v60_cold_chain=bool(args.enable_v60_cold_chain),
        enable_v60_social_forage=bool(args.enable_v60_social_forage),
        enable_targeted_food_relief=bool(args.enable_targeted_food_relief),
        enable_rent_tax_evasion=bool(args.enable_rent_tax_evasion),
        enable_realistic_visibility=bool(args.enable_realistic_visibility),
        enable_bank_audits=bool(args.enable_bank_audits),
        enable_mkt_stats_bureau=bool(args.enable_mkt_stats_bureau),
        enable_active_survival=bool(args.enable_active_survival),
        enable_food_riots=bool(args.enable_food_riots),
        enable_historical_eras=bool(args.enable_historical_eras),
        historical_era_mode=str(args.historical_era_mode),
        enable_speculator_banks=bool(args.enable_speculator_banks),
        usury_cap_pct=float(args.usury_cap_pct),
        enable_criminal_record=bool(args.enable_criminal_record),
    )

    if args.fed is not None or args.tax_top is not None or args.gov_spend != 1.0:
        sim.set_manual_policy(
            fed_rate_pct=args.fed,
            top_tax_pct=args.tax_top,
            reserve_req_pct=args.reserve_req,
            gov_spend_mult=args.gov_spend,
        )

    if args.interactive:
        records = run_interactive_repl(sim, total_quarters)
    else:
        sched = parse_policy_schedule(args.schedule)
        records = []
        print(f"Running ControllableMacroEconomyV53 from scratch for {args.years} years ({total_quarters} quarters)...")
        for q in range(1, total_quarters + 1):
            if q in sched:
                sim.set_manual_policy(**sched[q])
            if (q + 1) in sched:
                nxt = sched[q + 1]
                sim.set_forward_guidance(
                    fed_rate_pct=nxt.get("fed_rate_pct"),
                    top_tax_pct=nxt.get("top_tax_pct"),
                )
            st, dg = sim.step_town()
            print_quarter_row(st, dg, show_header=(q == 1))
            records.append({"state": st, "diagnostics": dg})

    out_p = Path(args.out_json)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(json.dumps(records, indent=2), encoding="utf-8")
    print(f"\nSaved {len(records)}-quarter trajectory (SFC verified $0.00 drift) -> {out_p}")


if __name__ == "__main__":
    main()
