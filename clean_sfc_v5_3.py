"""
clean_sfc_v5_3.py
Canonical MacroEconomyV53 Engine:
  - Removes ex-nihilo 0.45 starter house in `_graduate_child()`.
  - Enforces >= 1.0-unit lumpy first-time homebuying with 20% cash down payment + 40% DTI.
  - Three-Stage Tenure Ladder: Parental Co-Residence -> Landlord Rental -> Owner-Occupier.
  - Cross-bank reserve-settled REO foreclosure sales + 9-pair bilateral SFC verification.
"""
from __future__ import annotations
from typing import Any, Dict, List, Tuple
import math

from clean_sfc_v5_0 import (
    SECTORS, GUILDS, SECTOR_GUILD, GUILD_HOME_SECTOR,
    SECTOR_INIT_PRICE_CENTS, SECTOR_PROD_SCALE,
    DEPR_HOUSING, DEPR_STRUCT, DEPR_MACH, DEPR_INFRA, DEPR_WARDROBE, DEPR_LUXURY,
    sac_ar1_forecast,
    CitizenV5, FirmV5, ClosedMacroEconomyV50,
)
from clean_sfc_v5_2_patch import MacroEconomyV52Mixin


class BaseHardenedSFC(ClosedMacroEconomyV50):
    """FDIC recapitalization, DTI mortgage underwriting & bilateral SFC invariants."""

    def _on_bank_loss_check(self, bank: str) -> int:
        risk_assets = max(
            1_00,
            self.ledger.get(bank, "loans") + int(0.50 * self.ledger.get(bank, "mortgages")),
        )
        bank_eq = -self.ledger.get(bank, "bank_equity")
        min_eq = int(0.045 * risk_assets)
        if bank_eq >= min_eq:
            return 0
        target_eq = int(0.085 * risk_assets)
        inject = target_eq - bank_eq
        self.ledger.post([
            ("Treasury", "tbill_liab", -inject), ("Fed", "tbills", +inject),
            ("Treasury", "tsa_fed", +inject), ("Fed", "tsa_liab", -inject),
        ])
        self.ledger.post([
            ("Treasury", "tsa_fed", -inject), ("Fed", "tsa_liab", +inject),
            (bank, "reserves", +inject), ("Fed", "reserve_liab", -inject),
            (bank, "bank_equity", -inject), ("Shareholders", "bank_equity_asset", +inject),
        ])
        return inject

    def _calc_mortgage_draw(self, hid: str, house_gap: float, p_con: int) -> int:
        c = self.citizens[hid]
        if self._mortgage_rate(c.bank) >= 0.115:
            return 0
        cur_m = -self.ledger.get(hid, "mortgage_liab")
        max_ltv = int(0.80 * (c.housing_stock + house_gap) * self.house_price_cents) - cur_m
        q_service_rate = self._mortgage_rate(c.bank) / 4.0 + (1.0 / 80.0)
        max_dti_debt = int((max(0, c.last_net_cents) * 0.40) / max(0.015, q_service_rate)) - cur_m
        avail_const_inv = sum(f.inventory for f in self.firms.values() if f.sector == "CONSTRUCTION")
        executable_spend = int(min(house_gap, avail_const_inv * 0.25) * p_con)
        draw = min(max_ltv, max_dti_debt, int(executable_spend * 0.80))
        return draw if draw > 50_00 else 0

    def _allow_self_capex(self) -> bool:
        return True

    def _settle_estate_sfc(self, dec: CitizenV5) -> None:
        dec.alive = False
        dec.employed_at = None
        dec_tb = self.ledger.get(dec.hid, "tbills")
        if dec_tb > 0:
            self._redeem_citizen_tbills(dec.hid, dec_tb)
        cash = self.ledger.get(dec.hid, "deposit")

        for acct_asset, acct_liab in (("loans", "loan_liab"), ("mortgages", "mortgage_liab")):
            debt = -self.ledger.get(dec.hid, acct_liab)
            repay = min(cash, debt)
            if repay > 0:
                self.ledger.post([
                    (dec.hid, "deposit", -repay), (dec.bank, "deposit_liab", +repay),
                    (dec.bank, acct_asset, -repay), (dec.hid, acct_liab, +repay),
                ])
                cash -= repay
                debt -= repay
            if debt > 0:
                self._on_bank_loss_check(dec.bank)
                self.ledger.post([
                    (dec.bank, acct_asset, -debt), (dec.hid, acct_liab, +debt),
                    (dec.bank, "bank_equity", +debt), ("Shareholders", "bank_equity_asset", -debt),
                ])
                self._on_bank_loss_check(dec.bank)

        survivors = [c for c in self.citizens.values() if c.alive and c.hid != dec.hid]
        if survivors:
            target_heir_age = max(152, dec.age_qtrs - 112)
            heir = min(
                survivors,
                key=lambda x: (not dec.is_landlord or not x.is_landlord, abs(x.age_qtrs - target_heir_age)),
            )
            if cash > 1_000_00:
                cash -= self._collect_tax(dec.hid, int((cash - 1_000_00) * 0.15))
            if cash > 0:
                self._transfer(dec.hid, dec.bank, heir.hid, heir.bank, cash)
            bequeathed_homes = (
                ([dec.housing_stock] if dec.housing_stock >= 0.20 else [])
                + [h for h in dec.extra_whole_homes if h >= 0.20]
            )
            if heir.housing_stock < 0.20 and bequeathed_homes:
                heir.housing_stock = bequeathed_homes.pop(0)
            elif dec.housing_stock > 0.0 and dec.housing_stock < 0.20 and heir.housing_stock < 0.20:
                heir.housing_stock += dec.housing_stock
            if bequeathed_homes:
                heir.extra_whole_homes.extend(bequeathed_homes)
            heir.luxury_goods_stock += dec.luxury_goods_stock
            heir.land_parcels += dec.land_parcels
            if dec.land_parcels > 0:
                heir.is_landlord = True
            heir.dependents_qtrs.extend(dec.dependents_qtrs)
        elif cash > 0:
            self._collect_tax(dec.hid, cash)

        dec.housing_stock = 0.0
        dec.extra_whole_homes.clear()
        dec.luxury_goods_stock = 0.0
        dec.land_parcels = 0.0
        dec.dependents_qtrs.clear()

    def validate_sfc(self) -> None:
        bal = self.ledger.balances
        assert sum(bal.values()) == 0, f"Global SFC sum != 0: {sum(bal.values())}"

        pairs = (
            ("deposit", "deposit_liab"),
            ("loans", "loan_liab"),
            ("mortgages", "mortgage_liab"),
            ("ib_asset", "ib_liab"),
            ("reserves", "reserve_liab"),
            ("tbills", "tbill_liab"),
            ("tsa_fed", "tsa_liab"),
            ("discount_loans", "fed_borrowing"),
            ("bank_equity_asset", "bank_equity"),
        )
        for asset_k, liab_k in pairs:
            a_sum = sum(v for (_, a), v in bal.items() if a == asset_k)
            l_sum = -sum(v for (_, a), v in bal.items() if a == liab_k)
            assert a_sum == l_sum, f"SFC bilateral mismatch [{asset_k} vs {liab_k}]: {a_sum} != {l_sum}"

        alive = [c for c in self.citizens.values() if c.alive]
        for c in self.citizens.values():
            if not c.alive:
                for acct in ("deposit", "loan_liab", "mortgage_liab", "tbills"):
                    assert self.ledger.get(c.hid, acct) == 0, f"Dead citizen {c.hid} holds {acct}!"
        if alive:
            land_sum = sum(c.land_parcels for c in alive)
            assert abs(land_sum - self.TOTAL_LAND) < 1e-5, f"Land leak: {land_sum} != {self.TOTAL_LAND}"


class MacroEconomyV53(MacroEconomyV52Mixin, BaseHardenedSFC):
    """v5.3 Closed Economy with Lumpy 20%-Down Homebuying, Parental Co-Residence & Landlord Rental Market."""

    MIN_FIRST_HOME_UNITS = 1.00
    MIN_DOWN_PAYMENT_PCT = 0.20

    def __init__(self, world_seed: int = 42, nat_seed: int = 90042) -> None:
        self.rent_price_cents: int = 50_00
        super().__init__(world_seed=world_seed, nat_seed=nat_seed)

        landlords = [c for c in self.citizens.values() if c.is_landlord]
        older_owners = [
            c for c in self.citizens.values()
            if not c.is_landlord and c.age_qtrs >= 184 and c.housing_stock >= 0.90
        ]
        initial_renters = 0
        initial_cores = 0
        for c in self.citizens.values():
            c.rental_housing_stock = 0.0
            c.extra_whole_homes.clear()
            c.living_with_parent_id = None
            c.renting_units = 0.0
            if not c.is_landlord and 72 <= c.age_qtrs <= 184 and self.rng.random() < 0.65:
                # Unwind bootstrap homeowner mortgage so young non-owners genuinely save up 20% down payment
                cur_m = -self.ledger.get(c.hid, "mortgage_liab")
                cur_d = self.ledger.get(c.hid, "deposit")
                unwind = min(cur_m, cur_d)
                if unwind > 0:
                    self.ledger.post([
                        (c.hid, "deposit", -unwind), (c.bank, "deposit_liab", +unwind),
                        (c.bank, "mortgages", -unwind), (c.hid, "mortgage_liab", +unwind),
                    ])
                self._create_loan(c.bank, c.hid, 165_00)
                c.housing_stock = 0.0
                if c.age_qtrs < 100 and older_owners and self.rng.random() < 0.55:
                    parent_c = older_owners[initial_cores % len(older_owners)]
                    c.living_with_parent_id = parent_c.hid
                    parent_c.housing_stock = max(parent_c.housing_stock, 1.55)
                    initial_cores += 1
                else:
                    initial_renters += 1

        target_rental_per_ll = max(1.6, (initial_renters * 0.88) / max(1, len(landlords)))
        for ll in landlords:
            ll.rental_housing_stock = round(target_rental_per_ll, 2)
        self.validate_sfc()

    def _graduate_child(self, parent: CitizenV5, school_quality: float) -> CitizenV5:
        hid = f"H{self.next_hid_seq}"
        self.next_hid_seq += 1
        bank = self.banks[self.next_hid_seq % 2]
        lit = min(0.99, 0.35 + 0.45 * school_quality + 0.20 * parent.literacy)

        child = CitizenV5(
            hid=hid,
            bank=bank,
            age_qtrs=72,
            literacy=round(lit, 2),
            housing_stock=0.0,
            rental_housing_stock=0.0,
            living_with_parent_id=parent.hid if parent.alive else None,
            renting_units=0.0,
            last_net_cents=0,
        )
        self.citizens[hid] = child

        p_cash = self.ledger.get(parent.hid, "deposit")
        precautionary_floor = 750_00
        if p_cash > precautionary_floor:
            gift = int((p_cash - precautionary_floor) * 0.18)
            if gift > 0:
                self._transfer(parent.hid, parent.bank, child.hid, child.bank, gift)
        return child

    def _settle_estate_sfc(self, dec: CitizenV5) -> None:
        orphan_rental = getattr(dec, "rental_housing_stock", 0.0)
        dec.rental_housing_stock = 0.0

        for c in self.citizens.values():
            if c.alive and getattr(c, "living_with_parent_id", None) == dec.hid:
                c.living_with_parent_id = None

        super()._settle_estate_sfc(dec)

        if orphan_rental > 0.0:
            survivors = [c for c in self.citizens.values() if c.alive and c.hid != dec.hid]
            if survivors:
                target_heir_age = max(152, dec.age_qtrs - 112)
                heir = min(survivors, key=lambda x: (not x.is_landlord, abs(x.age_qtrs - target_heir_age)))
                heir.rental_housing_stock = getattr(heir, "rental_housing_stock", 0.0) + orphan_rental
                heir.is_landlord = True

    @staticmethod
    def _quote_build(sellers: List[FirmV5], requested: float) -> List[Tuple[FirmV5, float, int]]:
        """Quote the entire build, in ask order, rounding each seller's receipt once."""
        plan = []
        remaining = requested
        for seller in sellers:
            if remaining <= 1e-9:
                break
            qty = min(remaining, seller.inventory)
            cost = int(round(qty * seller.price_cents))
            if qty > 0 and cost > 0:
                plan.append((seller, qty, cost))
                remaining -= qty
        return plan if remaining <= 1e-9 else []

    def _settle_build(
        self, buyer: CitizenV5, plan: List[Tuple[FirmV5, float, int]], budget: int,
        revenue: Dict[str, int], sold: Dict[str, float],
    ) -> float:
        """No other agent acts between preflight and the last transfer."""
        cost = sum(cents for _, _, cents in plan)
        if not plan or cost > min(budget, self.ledger.get(buyer.hid, "deposit")):
            return 0.0
        if any(seller.inventory < qty for seller, qty, _ in plan):
            return 0.0
        for seller, qty, cents in plan:
            if not self._transfer(buyer.hid, buyer.bank, seller.fid, seller.bank, cents):
                raise RuntimeError("Pre-funded construction transfer failed")
            seller.inventory -= qty
            revenue[seller.fid] += cents
            sold[seller.fid] += qty
        return math.fsum(qty for _, qty, _ in plan)

    def _draw_mortgage(self, buyer: CitizenV5, requested: int) -> int:
        # The reserve rule in the manual policy desk can reduce a requested draw.
        if requested <= 0:
            return 0
        before = self.ledger.get(buyer.hid, "mortgage_liab")
        self._create_mortgage(buyer.bank, buyer.hid, requested)
        return before - self.ledger.get(buyer.hid, "mortgage_liab")

    def _return_mortgage(self, buyer: CitizenV5, drawn: int) -> None:
        if drawn > 0:
            self.ledger.post([
                (buyer.hid, "deposit", -drawn), (buyer.bank, "deposit_liab", +drawn),
                (buyer.bank, "mortgages", -drawn), (buyer.hid, "mortgage_liab", +drawn),
            ])

    def _underwrite_first_home_purchase(
        self, c: CitizenV5, units_wanted: float, total_cost: int, subsistence_buf_cents: int
    ) -> Tuple[bool, int, int]:
        if units_wanted < self.MIN_FIRST_HOME_UNITS or total_cost <= 0:
            return False, 0, 0
        min_down = int(math.ceil(total_cost * self.MIN_DOWN_PAYMENT_PCT))

        avail_liquid = max(0, self.ledger.get(c.hid, "deposit") - subsistence_buf_cents)
        if avail_liquid < min_down:
            return False, 0, 0

        max_cash_down = min(total_cost, int(avail_liquid * 0.85))
        needed_mortgage = total_cost - max_cash_down
        if needed_mortgage <= 0:
            return True, total_cost, 0

        if c.employed_at is None or self._bank_car(c.bank) <= 0.082 or self._mortgage_rate(c.bank) >= 0.135:
            return False, 0, 0

        cur_m = -self.ledger.get(c.hid, "mortgage_liab")
        q_service_rate = self._mortgage_rate(c.bank) / 4.0 + (1.0 / 80.0)
        max_dti_debt = int((max(0, c.last_net_cents) * 0.40) / max(0.015, q_service_rate)) - cur_m
        max_ltv_debt = int(total_cost * (1.0 - self.MIN_DOWN_PAYMENT_PCT)) - cur_m
        allowed_mort = max(0, min(max_dti_debt, max_ltv_debt))

        if needed_mortgage > allowed_mort:
            return False, 0, 0
        return True, total_cost - needed_mortgage, needed_mortgage

    def _desired_home_units(self, c: CitizenV5, fam_eq: float, natural_wage_cents: int) -> float:
        """Saturating target home size/quality including Luxury Housing demand (up to ~3.2u estates)."""
        excess_wealth = max(0, self.ledger.get(c.hid, "deposit") - 2 * natural_wage_cents)
        wealth_mult = excess_wealth / max(100.0, float(self.house_price_cents))
        lux_house_bonus = 1.90 * (1.0 - math.exp(-0.65 * max(0.0, wealth_mult - 0.20)))
        return round(max(1.0, fam_eq + lux_house_bonus), 2)

    def _buy_whole_resale_listing(
        self,
        buyer: CitizenV5,
        listing: Dict[str, Any],
        all_listings: List[Dict[str, Any]],
        max_budget_cents: int,
        p_con: int,
        buy_sec_fn: Any,
    ) -> float:
        """Executes an indivisible whole-house sale (either an extra/inherited house or empty-nester whole-home downsize)."""
        if not listing.get("active", False):
            return 0.0
        sc: CitizenV5 = listing["seller"]
        if not sc.alive or sc.hid == buyer.hid:
            listing["active"] = False
            return 0.0

        whole_u = float(listing["units"])
        kind = listing["kind"]
        if kind == "extra":
            match_idx = next((i for i, h in enumerate(sc.extra_whole_homes) if abs(h - whole_u) < 1e-5), None)
            if match_idx is None:
                listing["active"] = False
                return 0.0
        else:
            if sc.housing_stock < 0.80 or abs(sc.housing_stock - whole_u) > 1e-4:
                listing["active"] = False
                return 0.0

        price = int(round(whole_u * self.house_price_cents))
        if price <= 0 or price > max_budget_cents:
            return 0.0
        if not self._transfer(buyer.hid, buyer.bank, sc.hid, sc.bank, price):
            return 0.0

        listing["active"] = False
        if kind == "extra":
            sc.extra_whole_homes.pop(match_idx)
            return whole_u

        # Primary whole-home downsizing: seller sold their entire large home, pays off mortgage, and moves somewhere cheaper!
        sc.housing_stock = 0.0
        rem_m = -self.ledger.get(sc.hid, "mortgage_liab")
        payoff = min(rem_m, self.ledger.get(sc.hid, "deposit"))
        if payoff > 0:
            self.ledger.post([
                (sc.hid, "deposit", -payoff), (sc.bank, "deposit_liab", +payoff),
                (sc.bank, "mortgages", -payoff), (sc.hid, "mortgage_liab", +payoff),
            ])

        # Try buying a cheaper ~1.0u whole starter resale first, else a 1.0u new build, else hold cash & rent
        cheaper_budget = max(0, self.ledger.get(sc.hid, "deposit") - 300_00)
        bought_smaller = 0.0
        for sub_l in all_listings:
            if not sub_l.get("active", False) or sub_l["kind"] != "extra":
                continue
            sub_sc = sub_l["seller"]
            sub_u = float(sub_l["units"])
            if sub_sc.alive and sub_sc.hid not in (sc.hid, buyer.hid) and 0.85 <= sub_u <= 1.25:
                sub_p = int(round(sub_u * self.house_price_cents))
                sub_idx = next((i for i, h in enumerate(sub_sc.extra_whole_homes) if abs(h - sub_u) < 1e-5), None)
                if sub_idx is not None and 0 < sub_p <= cheaper_budget and self._transfer(sc.hid, sc.bank, sub_sc.hid, sub_sc.bank, sub_p):
                    sub_l["active"] = False
                    sub_sc.extra_whole_homes.pop(sub_idx)
                    bought_smaller = sub_u
                    break
        if bought_smaller == 0.0 and cheaper_budget >= p_con:
            bought_smaller = buy_sec_fn(
                sc, "CONSTRUCTION", 1.0, min(cheaper_budget, int(round(1.05 * p_con))), whole_build=True
            )
        if bought_smaller > 0.0:
            sc.housing_stock += bought_smaller
        return whole_u

    def step_town(self) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        pol = self.announce_next_policy()
        self._pending_policy = None
        self.quarter += 1
        self.policy_rate = pol["announced_fed_rate_pct"] / 100.0
        self.tax_mult = pol["announced_tax_mult"]
        prev_intra = dict(self.intra_frontier)

        p_food_est = min((f.price_cents for f in self.firms.values() if f.sector == "FOOD"), default=44_00)
        p_tex_est = min((f.price_cents for f in self.firms.values() if f.sector == "TEXTILES"), default=115_00)
        p_con_est = min((f.price_cents for f in self.firms.values() if f.sector == "CONSTRUCTION"), default=2_400_00)
        natural_wage_est = int(
            round(1.45 * p_food_est + 1.45 * DEPR_WARDROBE * p_tex_est + 1.20 * DEPR_HOUSING * p_con_est)
        )

        avg_r_loan = 0.5 * (self._loan_rate("BankA") + self._loan_rate("BankB"))
        avg_r_mort = 0.5 * (self._mortgage_rate("BankA") + self._mortgage_rate("BankB"))
        cap_rate_land = max(0.025, avg_r_loan + 0.020 - min(0.035, max(-0.02, self.expected_infl * 0.5)))
        self.land_price_cents = max(
            300_00,
            int(0.65 * self.land_price_cents + 0.35 * round((4.0 * self.last_avg_rent_per_parcel_cents) / cap_rate_land)),
        )
        maint_annual = int(4.0 * DEPR_HOUSING * p_con_est * 0.50)
        net_annual_rent = max(45_00, int(4.0 * self.rent_price_cents - maint_annual))
        cap_rate_house = max(0.048, avg_r_mort + 0.032 - min(0.025, max(-0.02, self.expected_infl * 0.5)))
        yield_val = int(round(net_annual_rent / cap_rate_house))
        target_hp = int(0.42 * (p_con_est * 1.08) + 0.58 * yield_val)
        self.house_price_cents = max(600_00, int(0.78 * self.house_price_cents + 0.22 * target_hp))

        # 1. Quarterly Deposit Interest & Coupon-Bearing Sovereign T-Bills
        gov_outlays_cents, fdic_bailout_cents = 0, 0
        tbill_interest_cents = 0
        r_dep_q = self._deposit_rate() / 4.0
        r_tbill_q = max(0.0025, self.policy_rate * 0.92) / 4.0

        for b in self.banks:
            b_tb = self.ledger.get(b, "tbills")
            if b_tb > 0:
                coup_b = int(round(b_tb * r_tbill_q))
                if coup_b > 0:
                    self._ensure_treasury_tsa(coup_b)
                    self.ledger.post([
                        ("Treasury", "tsa_fed", -coup_b), ("Fed", "tsa_liab", +coup_b),
                        (b, "reserves", +coup_b), ("Fed", "reserve_liab", -coup_b),
                        (b, "bank_equity", -coup_b), ("Shareholders", "bank_equity_asset", +coup_b),
                    ])
                    gov_outlays_cents += coup_b
                    tbill_interest_cents += coup_b

        for c in self.citizens.values():
            c.last_gross_cents = 0
            c.renting_units = 0.0
            if c.alive:
                if r_dep_q > 0:
                    dep_bal = self.ledger.get(c.hid, "deposit")
                    if dep_bal > 0:
                        bank_eq = -self.ledger.get(c.bank, "bank_equity")
                        int_pay = min(int(round(dep_bal * r_dep_q)), max(0, bank_eq - 20_000_00) // 400)
                        if int_pay > 0:
                            self.ledger.post([
                                (c.bank, "bank_equity", +int_pay),
                                ("Shareholders", "bank_equity_asset", -int_pay),
                                (c.bank, "deposit_liab", -int_pay),
                                (c.hid, "deposit", +int_pay),
                            ])
                            c.last_gross_cents += int_pay
                c_tb = self.ledger.get(c.hid, "tbills")
                if c_tb > 0:
                    coup_c = int(round(c_tb * r_tbill_q))
                    if coup_c > 0:
                        self._gov_pay(c.hid, c.bank, coup_c)
                        c.last_gross_cents += coup_c
                        gov_outlays_cents += coup_c
                        tbill_interest_cents += coup_c

        # Commercial banks allocate excess reserves above statutory/liquidity buffers into 0%-risk-weight T-bills
        for b in self.banks:
            dep_liab_b = max(0, -self.ledger.get(b, "deposit_liab"))
            rrr_b = getattr(self, "reserve_req_rate", 0.10)
            res_floor_b = max(120_000_00, int(dep_liab_b * max(0.14, rrr_b * 1.30)))
            have_res_b = self.ledger.get(b, "reserves")
            fed_tb_avail = self.ledger.get("Fed", "tbills")
            if have_res_b > res_floor_b and fed_tb_avail > 50_000_00:
                buy_b_tb = min(fed_tb_avail // 5, (have_res_b - res_floor_b) // 4)
                if buy_b_tb > 100_00:
                    self.ledger.post([
                        (b, "reserves", -buy_b_tb), ("Fed", "reserve_liab", +buy_b_tb),
                        (b, "tbills", +buy_b_tb), ("Fed", "tbills", -buy_b_tb),
                    ])

        # Commercial banks distribute excess equity above an 18.5% Basel CAR buffer as bank dividends to shareholders
        live_landlords_b = [c for c in self.citizens.values() if c.alive and c.is_landlord]
        for b in self.banks:
            risk_assets_b = max(
                1_00,
                self.ledger.get(b, "loans") + int(0.50 * self.ledger.get(b, "mortgages")),
            )
            cur_eq_b = max(0, -self.ledger.get(b, "bank_equity"))
            target_cap_eq = max(180_000_00, int(0.185 * risk_assets_b))
            if cur_eq_b > target_cap_eq:
                b_owners = [c for c in live_landlords_b if c.bank == b]
                if b_owners:
                    div_pool = int((cur_eq_b - target_cap_eq) * 0.35)
                    per_owner = div_pool // len(b_owners)
                    if per_owner > 10_00:
                        for bo in b_owners:
                            self.ledger.post([
                                (b, "bank_equity", +per_owner),
                                ("Shareholders", "bank_equity_asset", -per_owner),
                                (b, "deposit_liab", -per_owner),
                                (bo.hid, "deposit", +per_owner),
                            ])
                            bo.last_gross_cents += per_owner

        # 2. Sector Switching
        sec_rois = {
            s: sum(f.expected_roi for f in self.firms.values() if f.sector == s)
            / max(1, sum(1 for f in self.firms.values() if f.sector == s))
            for s in SECTORS
        }
        best_sec = max(SECTORS, key=lambda s: sec_rois[s])
        best_sec_firms = [x.price_cents for x in self.firms.values() if x.sector == best_sec]
        best_sec_avg_p = (
            int(sum(best_sec_firms) / len(best_sec_firms))
            if best_sec_firms
            else SECTOR_INIT_PRICE_CENTS[best_sec]
        )
        for f in self.firms.values():
            if f.sector != best_sec and sec_rois[best_sec] > sec_rois[f.sector] + 0.06 and self.rng.random() < 0.15:
                if sum(1 for x in self.firms.values() if x.sector == f.sector) > 8:
                    for wid in f.workers:
                        self.citizens[wid].employed_at = None
                        self.citizens[wid].job_tenure_qtrs = 0
                    f.workers.clear()
                    f.switch_sector(best_sec, self.pub_intra_base, self.pub_cross_base, mkt_price_cents=best_sec_avg_p)
                    f.stocked_out_last_q = False

        # 3. Guild Apprenticeship & Self-Funded Retraining (Boosted by Public Education Capacity)
        # First clear stale GOV employment on citizens who retired, fell ill, died, or started apprenticing
        for c in self.citizens.values():
            if str(c.employed_at).startswith("GOV"):
                if not (c.alive and not c.retired and c.apprentice_in is None and c.health >= 0.45 and not c.is_landlord):
                    c.employed_at, c.job_tenure_qtrs = None, 0

        alive_adults = [c for c in self.citizens.values() if c.alive and not c.retired]
        pop_scale = max(0.75, len(alive_adults) / 830.0)
        fisc_scale = max(0.50, min(1.65, (0.50 + 0.50 * self.tax_mult) * getattr(self, "gov_spend_mult", 1.0)))
        cur_edu_cnt = sum(1 for c in alive_adults if c.employed_at in ("GOV_EDU", "GOV"))
        school_quality_pre = min(1.0, max(0.35, cur_edu_cnt / max(10.0, 20.0 * pop_scale)))

        avg_unskilled_w = sum(f.unskilled_wage_cents for f in self.firms.values()) / len(self.firms)
        guild_prod_share: Dict[str, float] = {g: 1.0 for g in GUILDS}
        edu_quits = 0

        for g in ("MEDICAL", "ENG", "TRADES", "WHITE_COLLAR"):
            masters = [c for c in alive_adults if c.guild == g and c.health >= 0.45]
            if not masters:
                continue
            home_s = GUILD_HOME_SECTOR[g]
            avg_gw = sum(f.guild_wage_cents for f in self.firms.values() if f.sector == home_s) / max(
                1, sum(1 for f in self.firms.values() if f.sector == home_s)
            )
            prem = avg_gw / max(1.0, avg_unskilled_w)
            req_q = 8 if g in ("MEDICAL", "ENG") else 4
            teach_frac = min(0.30, max(0.04, 0.12 * (prem - 1.25))) if prem > 1.25 else 0.04
            slots = int(len(masters) * (teach_frac / 0.25) * (0.85 + 0.30 * school_quality_pre))

            apps = [c for c in alive_adults if c.apprentice_in == g]
            if len(apps) < slots and prem >= 1.25:
                eligible: List[CitizenV5] = []
                for c in alive_adults:
                    if c.guild != "UNSKILLED" or c.apprentice_in is not None or c.is_landlord:
                        continue
                    if not (72 <= c.age_qtrs <= 148 and c.literacy >= 0.60 and c.health >= 0.50):
                        continue
                    burn_est = (
                        int(0.65 * natural_wage_est)
                        if getattr(c, "living_with_parent_id", None)
                        else natural_wage_est
                    )
                    runway = self.ledger.get(c.hid, "deposit") / max(100, burn_est)
                    if c.employed_at is None and runway >= 0.45 * req_q:
                        eligible.append(c)
                    elif c.employed_at in self.firms:
                        cur_w = max(100, self._worker_current_wage(c))
                        min_edu_gain = 0.35 + (1.10 / (1.0 + 0.40 * runway))
                        if runway >= 0.65 * req_q and (avg_gw - cur_w) / cur_w >= min_edu_gain:
                            eligible.append(c)

                for r in eligible[: slots - len(apps)]:
                    if r.employed_at in self.firms:
                        old_f = self.firms[r.employed_at]
                        if r.hid in old_f.workers:
                            old_f.workers.remove(r.hid)
                        r.employed_at, r.job_tenure_qtrs = None, 0
                        edu_quits += 1
                    r.apprentice_in, r.apprentice_qtrs = g, 0
                    apps.append(r)

            supervised = apps[:slots]
            for app in supervised:
                app.apprentice_qtrs += 1
                if app.apprentice_qtrs >= req_q:
                    app.guild, app.guild_proficiency = g, 1.0
                    app.apprentice_in, app.apprentice_qtrs = None, 0
            guild_prod_share[g] = max(0.70, 1.0 - (len(supervised) * 0.25) / len(masters))

        # 4. Labor Market: Endogenous Leisure Choice, Functional Public Services (Policing & Education) & Poaching
        voluntary_quits, poached_switches = 0, 0
        leisure_reducers = 0

        for c in alive_adults:
            c.work_hours_frac = 1.0
            if c.is_landlord or c.apprentice_in is not None or c.housing_stock < 0.90:
                continue
            cur_mort = -self.ledger.get(c.hid, "mortgage_liab")
            if cur_mort > int(0.35 * c.housing_stock * self.house_price_cents):
                continue
            fam_eq_l = 1.0 + 0.45 * len(c.dependents_qtrs)
            goods_sat = min(1.0, c.luxury_goods_stock / max(0.5, 3.4 * fam_eq_l))
            house_sat = min(1.0, max(0.0, (c.housing_stock - fam_eq_l) / 1.5))
            runway_q = self.ledger.get(c.hid, "deposit") / max(100.0, float(natural_wage_est))
            if goods_sat > 0.42 and runway_q > 3.5:
                sat_idx = 0.65 * goods_sat + 0.35 * house_sat
                tax_pull = 0.16 * max(0.0, self.tax_mult - 0.85)
                cut = min(0.45, max(0.0, 0.32 * (sat_idx - 0.40) + 0.020 * (runway_q - 3.5) + tax_pull))
                if cut >= 0.05:
                    c.work_hours_frac = round(max(0.55, 1.0 - cut), 2)
                    leisure_reducers += 1

        guild_mkt_wage: Dict[str, float] = {"UNSKILLED": avg_unskilled_w}
        for g in ("MEDICAL", "ENG", "TRADES", "WHITE_COLLAR"):
            hs = GUILD_HOME_SECTOR[g]
            guild_mkt_wage[g] = sum(f.guild_wage_cents for f in self.firms.values() if f.sector == hs) / max(
                1, sum(1 for f in self.firms.values() if f.sector == hs)
            )

        for f in self.firms.values():
            retained: List[str] = []
            for wid in f.workers:
                w = self.citizens[wid]
                if not (
                    w.alive and not w.retired and w.health >= 0.45
                    and w.employed_at == f.fid and w.apprentice_in is None
                ):
                    w.employed_at, w.job_tenure_qtrs = None, 0
                    continue
                cur_w = max(100, self._worker_current_wage(w))
                mkt_w = guild_mkt_wage.get(w.guild, avg_unskilled_w)
                dep_c = self.ledger.get(wid, "deposit")
                quit_hurdle = self._required_quit_gain(dep_c, natural_wage_est) + 0.12
                if (
                    (mkt_w - cur_w) / cur_w >= quit_hurdle
                    and dep_c >= int(2.0 * natural_wage_est)
                    and self.rng.random() < 0.25
                ):
                    w.employed_at, w.job_tenure_qtrs = None, 0
                    voluntary_quits += 1
                else:
                    retained.append(wid)
                    w.job_tenure_qtrs += 1
            f.workers = retained

        # Migrate any legacy generic "GOV" workers evenly into functional GOV_POLICE & GOV_EDU services
        for idx_g, c in enumerate([x for x in alive_adults if x.employed_at == "GOV"]):
            c.employed_at = "GOV_POLICE" if (idx_g % 2 == 0) else "GOV_EDU"

        police_incumbents = [
            c for c in alive_adults
            if c.employed_at == "GOV_POLICE" and c.apprentice_in is None and c.health >= 0.45 and not c.is_landlord
        ]
        edu_incumbents = [
            c for c in alive_adults
            if c.employed_at == "GOV_EDU" and c.apprentice_in is None and c.health >= 0.45 and not c.is_landlord
        ]
        unemp_pool = [
            c for c in alive_adults
            if c.employed_at is None and c.apprentice_in is None and c.health >= 0.45 and not c.is_landlord
        ]
        self.rng.shuffle(unemp_pool)

        target_police = max(6, int(round(16 * pop_scale * fisc_scale)))
        target_edu = max(8, int(round(20 * pop_scale * fisc_scale)))
        while len(police_incumbents) > target_police:
            laid_off_p = police_incumbents.pop()
            laid_off_p.employed_at, laid_off_p.job_tenure_qtrs = None, 0
            unemp_pool.append(laid_off_p)
        while len(edu_incumbents) > target_edu:
            laid_off_e = edu_incumbents.pop()
            laid_off_e.employed_at, laid_off_e.job_tenure_qtrs = None, 0
            unemp_pool.append(laid_off_e)

        while len(police_incumbents) < target_police and unemp_pool:
            hire = unemp_pool.pop()
            hire.employed_at, hire.job_tenure_qtrs = "GOV_POLICE", 0
            police_incumbents.append(hire)
        while len(edu_incumbents) < target_edu and unemp_pool:
            hire = unemp_pool.pop()
            hire.employed_at, hire.job_tenure_qtrs = "GOV_EDU", 0
            edu_incumbents.append(hire)

        for c in police_incumbents:
            w_pol = max(1_00, int(round(avg_unskilled_w * 1.18 * c.work_hours_frac)))
            self._gov_pay(c.hid, c.bank, w_pol)
            c.last_gross_cents += w_pol
            gov_outlays_cents += w_pol
            c.job_tenure_qtrs += 1
        for c in edu_incumbents:
            w_edu = max(1_00, int(round(avg_unskilled_w * 1.15 * c.work_hours_frac)))
            self._gov_pay(c.hid, c.bank, w_edu)
            c.last_gross_cents += w_edu
            gov_outlays_cents += w_edu
            c.job_tenure_qtrs += 1
        school_quality_now = min(1.0, len(edu_incumbents) / max(10.0, 20.0 * pop_scale))

        total_vacancies = 0
        target_guild_map: Dict[str, int] = {}
        target_unsk_map: Dict[str, int] = {}
        n_food_firms = max(1, sum(1 for x in self.firms.values() if x.sector == "FOOD"))
        land_pf_est = self.TOTAL_LAND / n_food_firms
        infra_est = (self.public_infra / 500.0) ** 0.10
        for f in self.firms.values():
            r_loan = self._loan_rate(f.bank)
            k_comp = max(1.0, (f.structures ** 0.4) * (f.machinery ** 0.6))
            p_scale = SECTOR_PROD_SCALE[f.sector]
            sales_cap = 36 if getattr(f, "stocked_out_last_q", False) else (int(f.expected_demand / 1.7) + 4)

            if f.sector == "CONSTRUCTION":
                cost_tr = f.guild_wage_cents * (1.0 + r_loan / 4.0)
                cost_un = f.unskilled_wage_cents * (1.0 + r_loan / 4.0)
                rev_unit = p_scale * f.price_cents * f.tfp() * infra_est * (k_comp ** 0.30)
                g_opt = max(1, min(18, int(((0.385 * rev_unit) / max(1.0, cost_tr)) ** (1.0 / 0.45))))
                u_opt = max(1, min(24, int(((0.315 * rev_unit) / max(1.0, cost_un)) ** (1.0 / 0.55))))
                scale = min(1.0, sales_cap / max(1, g_opt + u_opt))
                tg, tu = max(1, int(round(g_opt * scale))), max(1, int(round(u_opt * scale)))

                tr_w = [wid for wid in f.workers if self.citizens[wid].guild == "TRADES"]
                un_w = [wid for wid in f.workers if self.citizens[wid].guild != "TRADES"]
                while len(tr_w) > tg:
                    lw = self.citizens[tr_w.pop()]
                    lw.employed_at, lw.job_tenure_qtrs = None, 0
                    unemp_pool.append(lw)
                while len(un_w) > tu:
                    lw = self.citizens[un_w.pop()]
                    lw.employed_at, lw.job_tenure_qtrs = None, 0
                    unemp_pool.append(lw)
                f.workers = tr_w + un_w
                f.open_vacancies, f.open_vacancies_unskilled = max(0, tg - len(tr_w)), max(0, tu - len(un_w))
                target_guild_map[f.fid], target_unsk_map[f.fid] = tg, tu
                total_vacancies += f.open_vacancies + f.open_vacancies_unskilled
            else:
                req_g = SECTOR_GUILD[f.sector]
                w_offer = f.unskilled_wage_cents if req_g == "UNSKILLED" else f.guild_wage_cents
                q_cost = w_offer * (1.0 + r_loan / 4.0)
                if f.sector == "FOOD":
                    # Net of 35% Ricardian land rent (0.65 retained * 0.45 labor elasticity)
                    num = 0.2925 * p_scale * f.price_cents * f.tfp() * infra_est * (land_pf_est ** 0.35) * (k_comp ** 0.20)
                    l_opt = int((num / max(1.0, q_cost)) ** (1.0 / 0.55))
                elif f.sector == "MEDICINE":
                    num = 0.75 * p_scale * f.price_cents * (f.tfp() ** 0.25) * (k_comp ** 0.25)
                    l_opt = int((num / max(1.0, q_cost)) ** (1.0 / 0.25))
                else:
                    num = 0.70 * p_scale * f.price_cents * f.tfp() * infra_est * (k_comp ** 0.30)
                    l_opt = int((num / max(1.0, q_cost)) ** (1.0 / 0.30))
                lt = max(1, min(32, l_opt, sales_cap))
                while len(f.workers) > lt:
                    lw = self.citizens[f.workers.pop()]
                    lw.employed_at, lw.job_tenure_qtrs = None, 0
                    unemp_pool.append(lw)
                f.open_vacancies, f.open_vacancies_unskilled = max(0, lt - len(f.workers)), 0
                target_guild_map[f.fid] = lt if req_g != "UNSKILLED" else 0
                target_unsk_map[f.fid] = lt if req_g == "UNSKILLED" else 0
                total_vacancies += f.open_vacancies

        pool_by_guild: Dict[str, List[CitizenV5]] = {g: [] for g in GUILDS}
        for c in unemp_pool:
            pool_by_guild[c.guild].append(c)
        employed_by_guild: Dict[str, List[CitizenV5]] = {g: [] for g in GUILDS}
        for c in alive_adults:
            if c.employed_at in self.firms:
                employed_by_guild[c.guild].append(c)

        vac_by_guild: Dict[str, int] = {g: 0 for g in GUILDS}
        for f in self.firms.values():
            if f.sector == "CONSTRUCTION":
                vac_by_guild["TRADES"] += f.open_vacancies
                vac_by_guild["UNSKILLED"] += f.open_vacancies_unskilled
            else:
                vac_by_guild[SECTOR_GUILD[f.sector]] += f.open_vacancies

        fill_prob_by_guild: Dict[str, float] = {}
        for g in GUILDS:
            theta_g = vac_by_guild[g] / max(1.0, len(pool_by_guild[g]))
            fill_prob_by_guild[g] = 1.0 - math.exp(-1.45 / max(0.15, theta_g))

        def _fill_tier(firm: FirmV5, tier_guild: str, n_open: int, w_offer: int) -> int:
            nonlocal poached_switches
            unfilled = 0
            cands = pool_by_guild[tier_guild]
            v_prob = fill_prob_by_guild[tier_guild]
            for _ in range(n_open):
                if self.ledger.get(firm.fid, "deposit") < (len(firm.workers) + 1) * w_offer:
                    unfilled += 1
                    continue
                hired: CitizenV5 | None = None
                if cands and self.rng.random() < v_prob:
                    hired = cands.pop()
                elif employed_by_guild[tier_guild]:
                    sample_n = min(5, len(employed_by_guild[tier_guild]))
                    for cand in self.rng.sample(employed_by_guild[tier_guild], sample_n):
                        if cand.employed_at is None or cand.employed_at == firm.fid:
                            continue
                        cur_w = max(100, self._worker_current_wage(cand))
                        req_gain = self._required_quit_gain(self.ledger.get(cand.hid, "deposit"), natural_wage_est)
                        if (w_offer - cur_w) / cur_w >= req_gain:
                            old_f = self.firms[cand.employed_at]
                            if cand.hid in old_f.workers:
                                old_f.workers.remove(cand.hid)
                            hired = cand
                            poached_switches += 1
                            break
                if hired is not None:
                    hired.employed_at, hired.job_tenure_qtrs = firm.fid, 0
                    firm.workers.append(hired.hid)
                else:
                    unfilled += 1
            return unfilled

        unfilled_vacancies = 0
        for f in sorted(self.firms.values(), key=lambda x: x.guild_wage_cents + x.unskilled_wage_cents, reverse=True):
            collat_val = int((f.structures * 0.6 + f.machinery * 0.4) * 350_00 + f.land_owned * self.land_price_cents)
            cur_debt = -self.ledger.get(f.fid, "loan_liab")
            need_pay = target_guild_map[f.fid] * f.guild_wage_cents + target_unsk_map[f.fid] * f.unskilled_wage_cents
            cash = self.ledger.get(f.fid, "deposit")
            if need_pay > cash and cur_debt < collat_val and self._bank_car(f.bank) > 0.075:
                self._create_loan(f.bank, f.fid, min(need_pay - cash, collat_val - cur_debt))

            if f.sector == "CONSTRUCTION":
                f.open_vacancies = _fill_tier(f, "TRADES", f.open_vacancies, f.guild_wage_cents)
                f.open_vacancies_unskilled = _fill_tier(f, "UNSKILLED", f.open_vacancies_unskilled, f.unskilled_wage_cents)
                unfilled_vacancies += f.open_vacancies + f.open_vacancies_unskilled
            else:
                req_g = SECTOR_GUILD[f.sector]
                w_off = f.unskilled_wage_cents if req_g == "UNSKILLED" else f.guild_wage_cents
                f.open_vacancies = _fill_tier(f, req_g, f.open_vacancies, w_off)
                unfilled_vacancies += f.open_vacancies

        firm_wages_paid: Dict[str, int] = {fid: 0 for fid in self.firms}
        for f in self.firms.values():
            surviving: List[str] = []
            for wid in f.workers:
                w = self.citizens[wid]
                base_w_pay = (
                    (f.guild_wage_cents if w.guild == "TRADES" else f.unskilled_wage_cents)
                    if f.sector == "CONSTRUCTION"
                    else (f.unskilled_wage_cents if SECTOR_GUILD[f.sector] == "UNSKILLED" else f.guild_wage_cents)
                )
                w_pay = max(1_00, int(round(base_w_pay * w.work_hours_frac)))
                if self._transfer(f.fid, f.bank, wid, w.bank, w_pay):
                    w.last_gross_cents += w_pay
                    firm_wages_paid[f.fid] += w_pay
                    surviving.append(wid)
                else:
                    w.employed_at, w.job_tenure_qtrs = None, 0
            f.workers = surviving

        # 5. Production, Depreciation & Multi-Firm B2G Procurement (Infrastructure, Public Health & Operations)
        firm_rev = {fid: 0 for fid in self.firms}
        units_sold = {fid: 0.0 for fid in self.firms}
        landlords = [c for c in self.citizens.values() if c.alive and (c.is_landlord or c.land_parcels > 0)]
        food_firms = [f for f in self.firms.values() if f.sector == "FOOD"]
        land_per_farm = self.TOTAL_LAND / max(1, len(food_firms))
        total_land_rent_cents = 0

        energy_firms = sorted([f for f in self.firms.values() if f.sector == "ENERGY"], key=lambda x: x.price_cents)
        raw_firms = sorted([f for f in self.firms.values() if f.sector == "RAW_MAT"], key=lambda x: x.price_cents)
        fin_firms = sorted([f for f in self.firms.values() if f.sector == "FINANCE_BIZ"], key=lambda x: x.price_cents)
        infra_mult = (self.public_infra / 500.0) ** 0.10

        for f in sorted(self.firms.values(), key=lambda x: {"RAW_MAT": 0, "ENERGY": 1, "FINANCE_BIZ": 2}.get(x.sector, 3)):
            in_util = 1.0
            if f.sector not in ("RAW_MAT", "ENERGY") and energy_firms:
                ef = energy_firms[0]
                req_e = 0.10 * f.machinery
                qe = min(req_e, ef.inventory, self.ledger.get(f.fid, "deposit") / max(1, ef.price_cents))
                ce = int(round(qe * ef.price_cents))
                if ce > 0 and self._transfer(f.fid, f.bank, ef.fid, ef.bank, ce):
                    ef.inventory -= qe
                    firm_rev[ef.fid] += ce
                    in_util = max(0.40, min(1.0, qe / max(0.01, req_e)))

            if f.sector in ("CONSTRUCTION", "MACHINERY") and raw_firms:
                rf = raw_firms[0]
                qr = min(0.15 * f.machinery, rf.inventory, self.ledger.get(f.fid, "deposit") / max(1, rf.price_cents))
                cr = int(round(qr * rf.price_cents))
                if cr > 0 and self._transfer(f.fid, f.bank, rf.fid, rf.bank, cr):
                    rf.inventory -= qr
                    firm_rev[rf.fid] += cr

            if f.sector != "FINANCE_BIZ" and fin_firms and len(f.workers) >= 2:
                ff = fin_firms[0]
                qf = min(0.35, ff.inventory, (self.ledger.get(f.fid, "deposit") // 8) / max(1, ff.price_cents))
                cf_cost = int(round(qf * ff.price_cents))
                if cf_cost > 0 and self._transfer(f.fid, f.bank, ff.fid, ff.bank, cf_cost):
                    ff.inventory -= qf
                    firm_rev[ff.fid] += cf_cost

            k_comp = max(0.5, (f.structures ** 0.4) * (f.machinery ** 0.6))
            p_scale = SECTOR_PROD_SCALE[f.sector]
            if f.sector == "CONSTRUCTION":
                eff_tr, eff_un = 0.0, 0.0
                for hid in f.workers:
                    w = self.citizens[hid]
                    ten = (0.85 if w.job_tenure_qtrs == 0 else 1.0) * w.work_hours_frac
                    if w.guild == "TRADES":
                        eff_tr += w.health * w.guild_proficiency * guild_prod_share["TRADES"] * ten
                    else:
                        eff_un += w.health * ten
                eff_l = ((max(0.15, eff_tr) ** 0.55) * (max(0.15, eff_un) ** 0.45)) if f.workers else 0.0
            else:
                req_g = SECTOR_GUILD[f.sector]
                teach_scale = guild_prod_share[req_g]
                eff_l = sum(
                    self.citizens[hid].health
                    * self.citizens[hid].work_hours_frac
                    * (0.85 if self.citizens[hid].job_tenure_qtrs == 0 else 1.0)
                    * (
                        self.citizens[hid].guild_proficiency * teach_scale
                        if self.citizens[hid].guild == req_g else 0.55
                    )
                    for hid in f.workers
                )

            if eff_l > 0:
                if f.sector == "FOOD":
                    out = p_scale * f.tfp() * infra_mult * (land_per_farm ** 0.35) * ((eff_l * in_util) ** 0.45) * (k_comp ** 0.20)
                    f.inventory += out
                    rent_due = min(self.ledger.get(f.fid, "deposit") // 2, int(round(0.35 * out * f.price_cents)))
                    if rent_due > 0 and landlords:
                        ll = landlords[hash(f.fid) % len(landlords)]
                        if self._transfer(f.fid, f.bank, ll.hid, ll.bank, rent_due):
                            ll.last_gross_cents += rent_due
                            total_land_rent_cents += rent_due
                elif f.sector == "MEDICINE":
                    out = p_scale * (f.tfp() ** 0.25) * ((eff_l * in_util) ** 0.75) * (k_comp ** 0.25)
                    f.inventory += out
                else:
                    out = p_scale * f.tfp() * infra_mult * ((eff_l * in_util) ** 0.70) * (k_comp ** 0.30)
                    f.inventory += out

            f.structures *= (1.0 - DEPR_STRUCT)
            f.machinery *= (1.0 - DEPR_MACH)

        if total_land_rent_cents > 0:
            self.last_avg_rent_per_parcel_cents = max(8_00, int(total_land_rent_cents / self.TOTAL_LAND))

        def gov_buy_sector(sec: str, want_u: float, max_sec_share: float = 0.35) -> float:
            nonlocal gov_outlays_cents
            sec_firms = sorted(
                [f for f in self.firms.values() if f.sector == sec and f.inventory > 0.05],
                key=lambda x: x.price_cents,
            )
            tot_avail = sum(f.inventory for f in sec_firms)
            capped_want = min(want_u, tot_avail * max_sec_share)
            got_g = 0.0
            for gf in sec_firms:
                if capped_want - got_g <= 1e-4:
                    break
                qg = min(capped_want - got_g, gf.inventory * 0.55)
                cg = int(round(qg * gf.price_cents))
                if cg > 0:
                    self._gov_pay(gf.fid, gf.bank, cg)
                    gf.inventory -= qg
                    firm_rev[gf.fid] += cg
                    units_sold[gf.fid] += qg
                    gov_outlays_cents += cg
                    got_g += qg
            return got_g

        # Multi-firm Public Infrastructure maintenance & expansion (fixes single-firm procurement bottleneck!)
        infra_decay_loss = self.public_infra * DEPR_INFRA
        self.public_infra *= (1.0 - DEPR_INFRA)
        target_infra = 525.0 * pop_scale * fisc_scale
        want_const_gov = max(
            0.25,
            min(4.5 * fisc_scale, (infra_decay_loss + 0.14 * max(-45.0, target_infra - self.public_infra)) / 7.5),
        )
        got_const_gov = gov_buy_sector("CONSTRUCTION", want_const_gov, max_sec_share=0.35)
        self.public_infra += got_const_gov * 7.5

        # Broadened B2G Input-Output demand: Public-Health Medicine (dampens epidemics) & Municipal Energy
        got_pub_med = gov_buy_sector("MEDICINE", 1.8 * pop_scale * fisc_scale, max_sec_share=0.25)
        gov_buy_sector("ENERGY", 3.2 * pop_scale * fisc_scale, max_sec_share=0.20)

        # 6. Pensions, Tax & Mortgage Servicing (Cross-Bank Reserve-Settled REO Foreclosures!)
        tax_rev_cents, foreclosures = 0, 0

        for c in self.citizens.values():
            if not c.alive:
                continue
            if c.retired:
                pen = int(avg_unskilled_w * 0.48)
                self._gov_pay(c.hid, c.bank, pen)
                c.last_gross_cents += pen
                gov_outlays_cents += pen
            elif c.employed_at is None and not c.is_landlord and c.apprentice_in is None:
                ui_ben = int(avg_unskilled_w * 0.34)
                self._gov_pay(c.hid, c.bank, ui_ben)
                c.last_gross_cents += ui_ben
                gov_outlays_cents += ui_ben
            tax_paid = self._collect_tax(c.hid, self.progressive_tax(c.last_gross_cents, self.tax_mult))
            tax_rev_cents += tax_paid
            c.last_net_cents = c.last_gross_cents - tax_paid

            mort_debt = -self.ledger.get(c.hid, "mortgage_liab")
            if mort_debt > 0:
                r_m = self._mortgage_rate(c.bank) / 4.0
                m_int = int(round(mort_debt * r_m))
                m_prin = min(mort_debt, max(1_00, mort_debt // 80))
                house_mkt_val = int(c.housing_stock * self.house_price_cents)
                if self.ledger.get(c.hid, "deposit") >= m_int + m_prin:
                    self.ledger.post([
                        (c.hid, "deposit", -(m_int + m_prin)),
                        (c.bank, "deposit_liab", +(m_int + m_prin)),
                        (c.bank, "mortgages", -m_prin),
                        (c.hid, "mortgage_liab", +m_prin),
                        (c.bank, "bank_equity", -m_int),
                        ("Shareholders", "bank_equity_asset", +m_int),
                    ])
                elif mort_debt > int(1.15 * house_mkt_val) and c.employed_at is None:
                    fdic_bailout_cents += self._on_bank_loss_check(c.bank)
                    bank_eq = -self.ledger.get(c.bank, "bank_equity")
                    actual_wo = min(mort_debt, max(0, bank_eq - 5_000_00))
                    if actual_wo > 0:
                        self.ledger.post([
                            (c.bank, "mortgages", -actual_wo),
                            (c.hid, "mortgage_liab", +actual_wo),
                            (c.bank, "bank_equity", +actual_wo),
                            ("Shareholders", "bank_equity_asset", -actual_wo),
                        ])
                    seized_units = c.housing_stock
                    c.housing_stock = 0.0
                    if landlords and seized_units > 0:
                        reo_buyer = max(landlords, key=lambda x: self.ledger.get(x.hid, "deposit"))
                        reo_price = min(
                            int(seized_units * self.house_price_cents * 0.80),
                            self.ledger.get(reo_buyer.hid, "deposit") // 3,
                        )
                        if reo_price > 0:
                            if reo_buyer.bank == c.bank:
                                self.ledger.post([
                                    (reo_buyer.hid, "deposit", -reo_price),
                                    (c.bank, "deposit_liab", +reo_price),
                                    (c.bank, "bank_equity", -reo_price),
                                    ("Shareholders", "bank_equity_asset", +reo_price),
                                ])
                            else:
                                self._settle_reserves(reo_buyer.bank, reo_price)
                                self.ledger.post([
                                    (reo_buyer.hid, "deposit", -reo_price),
                                    (reo_buyer.bank, "deposit_liab", +reo_price),
                                    (reo_buyer.bank, "reserves", -reo_price),
                                    (c.bank, "reserves", +reo_price),
                                    (c.bank, "bank_equity", -reo_price),
                                    ("Shareholders", "bank_equity_asset", +reo_price),
                                ])
                        reo_buyer.rental_housing_stock += seized_units
                    foreclosures += 1
                    fdic_bailout_cents += self._on_bank_loss_check(c.bank)

        # 7. Whole-Home Resales vs Spare-Room Rentals, Luxury Housing, Saturating Luxury Goods/Services & Fertility
        by_sec = {
            s: sorted([f for f in self.firms.values() if f.sector == s and f.inventory > 0.05], key=lambda x: x.price_cents)
            for s in SECTORS
        }

        def buy_sec(hh: CitizenV5, sec: str, want: float, budget: int, *, whole_build: bool = False) -> float:
            if whole_build:
                plan = self._quote_build(by_sec[sec], want)
                return self._settle_build(hh, plan, budget, firm_rev, units_sold)
            got = 0.0
            for s_firm in by_sec[sec]:
                if want - got <= 1e-4 or budget <= 0:
                    break
                if s_firm.inventory <= 1e-4:
                    continue
                cash = min(budget, self.ledger.get(hh.hid, "deposit"))
                q = min(want - got, s_firm.inventory, cash / max(1, s_firm.price_cents))
                cost = int(round(q * s_firm.price_cents))
                if cost > 0 and self._transfer(hh.hid, hh.bank, s_firm.fid, s_firm.bank, cost):
                    s_firm.inventory -= q
                    firm_rev[s_firm.fid] += cost
                    units_sold[s_firm.fid] += q
                    budget -= cost
                    got += q
            return got

        p_food = by_sec["FOOD"][0].price_cents if by_sec["FOOD"] else 48_00
        p_tex = by_sec["TEXTILES"][0].price_cents if by_sec["TEXTILES"] else 115_00
        p_con = by_sec["CONSTRUCTION"][0].price_cents if by_sec["CONSTRUCTION"] else 2_400_00
        p_lux = by_sec["LUXURY"][0].price_cents if by_sec["LUXURY"] else 170_00
        p_lux_used = max(20_00, int(p_lux * 0.65))
        natural_wage_cents = int(round(1.45 * p_food + 1.45 * DEPR_WARDROBE * p_tex + self.rent_price_cents * 0.85))

        rental_providers: List[List[Any]] = []
        total_rental_supply = 0.0
        for ll in landlords:
            ll.rental_housing_stock = getattr(ll, "rental_housing_stock", 0.0) * (1.0 - DEPR_HOUSING)
            if ll.rental_housing_stock > 0.05:
                rental_providers.append([ll, ll.rental_housing_stock])
                total_rental_supply += ll.rental_housing_stock

        # Depreciate owner-occupied & inherited whole homes once per quarter; separate whole-home sellers vs spare-room hosts
        whole_home_listings: List[Dict[str, Any]] = []
        spare_room_rental_supply = 0.0
        used_lux_sellers: List[List[Any]] = []

        for c in self.citizens.values():
            if not c.alive:
                continue
            # Redeem T-bills automatically if household liquid deposit buffer runs low
            c_tb_pre = self.ledger.get(c.hid, "tbills")
            if c_tb_pre > 0 and self.ledger.get(c.hid, "deposit") < int(0.85 * natural_wage_cents):
                self._redeem_citizen_tbills(c.hid, min(c_tb_pre, int(1.5 * natural_wage_cents)))
            c.housing_stock *= (1.0 - DEPR_HOUSING)
            c.extra_whole_homes = [h * (1.0 - DEPR_HOUSING) for h in c.extra_whole_homes if h * (1.0 - DEPR_HOUSING) >= 0.25]
            c.luxury_goods_stock *= (1.0 - DEPR_LUXURY)
            c.last_luxury_service_u = 0.0

            # List any distinct inherited/trade-up extra whole houses intact for resale
            for eh in list(c.extra_whole_homes):
                if eh >= 0.75:
                    whole_home_listings.append({"seller": c, "kind": "extra", "units": eh, "active": True})

            # Empty-nesters either (A) sell their WHOLE large home to move somewhere cheaper, OR (B) rent out spare rooms/ADUs
            if not c.is_landlord and c.housing_stock >= 1.45:
                fam_eq_pre = 1.0 + 0.45 * len(c.dependents_qtrs)
                des_pre = self._desired_home_units(c, fam_eq_pre, natural_wage_cents)
                spare_u = c.housing_stock - max(1.0, des_pre)
                if len(c.dependents_qtrs) == 0 and spare_u >= 0.35:
                    cur_dep_c = self.ledger.get(c.hid, "deposit")
                    cur_mort_c = -self.ledger.get(c.hid, "mortgage_liab")
                    wants_whole_downsize = (
                        (c.retired or c.employed_at is None)
                        and cur_dep_c < 4 * natural_wage_cents
                        and cur_mort_c < int(0.65 * c.housing_stock * self.house_price_cents)
                    )
                    if wants_whole_downsize:
                        whole_home_listings.append({
                            "seller": c,
                            "kind": "primary_downsize",
                            "units": c.housing_stock,
                            "active": True,
                        })
                    elif spare_u >= 0.40:
                        rentable_wing = min(1.25, round(spare_u, 2))
                        rental_providers.append([c, rentable_wing])
                        total_rental_supply += rentable_wing
                        spare_room_rental_supply += rentable_wing

            # Cash-distressed households (not comfortable retirees!) list part of durable luxury stock on second-hand market
            if c.luxury_goods_stock > 0.35 and self.ledger.get(c.hid, "deposit") < int(0.60 * natural_wage_cents):
                used_lux_sellers.append([c, round(c.luxury_goods_stock * 0.25, 3)])

        coresident_load: Dict[str, float] = {}
        for c in self.citizens.values():
            pid = getattr(c, "living_with_parent_id", None)
            if c.alive and pid:
                coresident_load[pid] = coresident_load.get(pid, 0.0) + 0.65

        rate_disc_global = math.exp(-3.5 * max(0.0, self._deposit_rate() - self.expected_infl))
        luxury_mpc = 0.42 * rate_disc_global
        med_frontier_tfp = 1.0 + self.intra_frontier["MEDICINE"] + self.pub_cross_base["MEDICINE"]

        births, deaths, new_mortgages, first_time_buyers = 0, 0, 0, 0
        financed_first_buyers = 0
        smallest_first_purchase = None
        co_residing_adults, active_tenants = 0, 0
        total_rental_units_leased = 0.0
        resale_units_traded = 0.0
        whole_homes_resold, luxury_home_upgrades = 0, 0
        used_lux_traded_u, total_lux_serv_u = 0.0, 0.0
        pub_health_shield = math.exp(-0.38 * got_pub_med)
        epidem = (0.035 * pub_health_shield) if self.rng.random() < 0.08 else 0.0

        live_hids = [k for k, v in self.citizens.items() if v.alive]
        self.rng.shuffle(live_hids)
        for hid in live_hids:
            c = self.citizens[hid]
            if not c.alive:
                continue
            c.age_qtrs += 1
            age_yrs = c.age_qtrs / 4.0
            fam_eq = 1.0 + 0.45 * len(c.dependents_qtrs)

            c.wardrobe_stock *= (1.0 - DEPR_WARDROBE)

            eaten = buy_sec(c, "FOOD", fam_eq, self.ledger.get(hid, "deposit"))
            c.nutrition = min(1.0, eaten / fam_eq)
            buy_sec(c, "ENERGY", 0.25 * fam_eq, self.ledger.get(hid, "deposit") // 4)
            c.wardrobe_stock += buy_sec(c, "TEXTILES", max(0.0, fam_eq - c.wardrobe_stock), self.ledger.get(hid, "deposit") // 4)

            effective_shelter = c.housing_stock
            if c.housing_stock < 0.20:
                target_first_home = max(self.MIN_FIRST_HOME_UNITS, fam_eq)
                matching_resale = next(
                    (
                        lst for lst in whole_home_listings
                        if lst["active"]
                        and lst["seller"].alive
                        and lst["seller"].hid != hid
                        and lst["units"] >= self.MIN_FIRST_HOME_UNITS
                        and 0.85 * target_first_home <= lst["units"] <= 1.45 * target_first_home
                    ),
                    None,
                )
                if matching_resale is not None:
                    units = matching_resale["units"]
                    total = int(round(units * self.house_price_cents))
                else:
                    units = target_first_home
                    plan = self._quote_build(by_sec["CONSTRUCTION"], units)
                    total = sum(cost for _, _, cost in plan)

                approved, cash_down, requested = self._underwrite_first_home_purchase(
                    c, units, total, subsistence_buf_cents=int(0.8 * natural_wage_cents)
                )
                if approved:
                    drawn = self._draw_mortgage(c, requested)
                    bought_u = 0.0
                    if drawn == requested:
                        budget = cash_down + drawn
                        if matching_resale is not None:
                            # Never use financing for a stale listing to buy a different basket.
                            bought_u = self._buy_whole_resale_listing(
                                c, matching_resale, whole_home_listings, budget, p_con, buy_sec
                            )
                            if bought_u > 0:
                                resale_units_traded += bought_u
                                whole_homes_resold += 1
                        else:
                            bought_u = self._settle_build(c, plan, budget, firm_rev, units_sold)

                    if bought_u > 0:
                        # Normalize floating point dust from summing several sellers.
                        if not math.isclose(bought_u, units, rel_tol=0, abs_tol=1e-8):
                            raise RuntimeError("Incomplete first home")
                        c.housing_stock += units
                        c.living_with_parent_id = None
                        effective_shelter = c.housing_stock
                        first_time_buyers += 1
                        financed_first_buyers += int(drawn > 0)
                        new_mortgages += int(drawn > 0)
                        smallest_first_purchase = min(smallest_first_purchase or units, units)
                    else:
                        self._return_mortgage(c, drawn)
                if c.housing_stock < 0.20:
                    pid = getattr(c, "living_with_parent_id", None)
                    parent = self.citizens.get(pid) if pid else None
                    parent_ok = (
                        parent is not None and parent.alive and parent.housing_stock >= 0.85
                        and len(c.dependents_qtrs) == 0
                        and c.age_qtrs < 104
                        and (
                            parent.housing_stock
                            / (1.0 + 0.45 * len(parent.dependents_qtrs) + coresident_load.get(pid, 0.0))
                            >= 0.55
                        )
                    )
                    if parent_ok:
                        co_residing_adults += 1
                        effective_shelter = 0.80 * fam_eq
                    else:
                        c.living_with_parent_id = None
                        want_rent_u = max(0.75, 0.85 * fam_eq)
                        cur_dep_rent = self.ledger.get(hid, "deposit")
                        rent_budget = min(cur_dep_rent, max(int(c.last_net_cents * 0.58), int(cur_dep_rent * 0.48)))
                        leased_u = 0.0
                        while want_rent_u - leased_u > 1e-3 and rental_providers and rent_budget > 0:
                            ll_c, av_rent_u = rental_providers[0]
                            if not ll_c.alive or ll_c.hid == hid:
                                rental_providers.pop(0)
                                continue
                            q_lease = min(want_rent_u - leased_u, av_rent_u, rent_budget / max(100, self.rent_price_cents))
                            rent_cost = int(round(q_lease * self.rent_price_cents))
                            if rent_cost <= 0 or not self._transfer(hid, c.bank, ll_c.hid, ll_c.bank, rent_cost):
                                break
                            ll_c.last_gross_cents += rent_cost
                            leased_u += q_lease
                            rent_budget -= rent_cost
                            rental_providers[0][1] -= q_lease
                            if rental_providers[0][1] <= 0.02:
                                rental_providers.pop(0)

                        c.renting_units = leased_u
                        total_rental_units_leased += leased_u
                        if leased_u > 0.1:
                            active_tenants += 1
                        effective_shelter = leased_u
            else:
                desired_home_u = self._desired_home_units(c, fam_eq, natural_wage_cents)
                house_gap = max(0.0, desired_home_u - c.housing_stock)
                # Affluent trade-up into Luxury Housing: buy a whole luxury/large home & list old whole starter home!
                traded_up_whole = False
                if house_gap >= 0.65 and not c.is_landlord:
                    lux_listing = next(
                        (
                            lst for lst in whole_home_listings
                            if lst["active"]
                            and lst["seller"].alive
                            and lst["seller"].hid != hid
                            and lst["units"] >= c.housing_stock + 0.55
                            and lst["units"] <= desired_home_u + 0.65
                        ),
                        None,
                    )
                    if lux_listing is not None:
                        lux_cost = int(round(lux_listing["units"] * self.house_price_cents))
                        m_draw_up = 0
                        if c.employed_at is not None and self._bank_car(c.bank) > 0.082:
                            m_draw_up = self._calc_mortgage_draw(hid, lux_listing["units"] - c.housing_stock, self.house_price_cents)
                        avail_up_cash = max(0, self.ledger.get(hid, "deposit") - natural_wage_cents)
                        if avail_up_cash + m_draw_up >= lux_cost:
                            m_draw_up = self._draw_mortgage(c, m_draw_up)
                            got_lux_home = self._buy_whole_resale_listing(
                                c, lux_listing, whole_home_listings, avail_up_cash + m_draw_up, p_con, buy_sec
                            )
                            if got_lux_home > 0.0:
                                new_mortgages += int(m_draw_up > 0)
                                old_whole_home = c.housing_stock
                                c.housing_stock = got_lux_home
                                if old_whole_home >= 0.80:
                                    c.extra_whole_homes.append(old_whole_home)
                                    whole_home_listings.append({
                                        "seller": c, "kind": "extra", "units": old_whole_home, "active": True
                                    })
                                resale_units_traded += got_lux_home
                                whole_homes_resold += 1
                                luxury_home_upgrades += 1
                                traded_up_whole = True
                            else:
                                self._return_mortgage(c, m_draw_up)

                if not traded_up_whole and house_gap > 0.01:
                    if house_gap >= 0.45 and c.employed_at is not None and self._bank_car(c.bank) > 0.082:
                        m_draw = self._calc_mortgage_draw(hid, house_gap, p_con)
                        new_mortgages += int(self._draw_mortgage(c, m_draw) > 0)
                    added_u = buy_sec(c, "CONSTRUCTION", house_gap, int(self.ledger.get(hid, "deposit") * 0.40))
                    if added_u >= 0.45 and c.housing_stock + added_u >= 1.65:
                        luxury_home_upgrades += 1
                    c.housing_stock += added_u
                effective_shelter = c.housing_stock

            shelter_gap = max(0.0, 0.65 - (effective_shelter / fam_eq))
            leisure_bonus = max(0.0, 1.0 - c.work_hours_frac)
            c.illness_severity = max(0.0, c.illness_severity * 0.78 - 0.035)
            ill_prob = max(0.004, 0.018 + epidem + 0.0010 * max(0.0, age_yrs - 50.0) + 0.08 * shelter_gap - 0.012 * leisure_bonus)
            if self.rng.random() < ill_prob:
                c.illness_severity = min(1.0, c.illness_severity + self.rng.uniform(0.20, 0.55))
            c.health = max(0.05, c.health - 0.003 * max(0.0, (age_yrs - 58.0) / 10.0) - 0.11 * c.illness_severity)
            if c.illness_severity < 0.08 and c.nutrition >= 0.85:
                c.health = min(1.0, c.health + 0.035 + 0.025 * leisure_bonus)

            if c.illness_severity > 0.02:
                med_got = buy_sec(c, "MEDICINE", 0.25 + 1.4 * c.illness_severity, int(self.ledger.get(hid, "deposit") * 0.65))
                if med_got > 0:
                    curable_cap = 1.0 - 0.65 * (med_frontier_tfp ** -0.85)
                    potency = 0.36 * (med_frontier_tfp ** 0.60)
                    c.illness_severity = max(0.0, c.illness_severity - min(c.illness_severity * curable_cap, med_got * potency))
                    c.health = min(1.0, c.health + 0.20 * (med_frontier_tfp ** 0.35) * med_got)

            # Saturating Durable Luxury Goods (Accumulation + Depreciation + Resale) & Experiential Luxury Services
            new_dur_lux_u = 0.0
            saving_for_down_payment = (c.housing_stock < 0.20 and c.employed_at is not None)
            save_disc = 0.35 if saving_for_down_payment else 1.0
            cur_dep_lux = self.ledger.get(hid, "deposit")
            lux_floor = int(0.70 * natural_wage_cents)
            if c.nutrition >= 0.85 and cur_dep_lux > lux_floor:
                excess_cash = cur_dep_lux - lux_floor
                disp_ratio = excess_cash / max(100.0, 1.6 * natural_wage_cents)

                # 1. Durable Luxury Goods (saturates at 4.20 * fam_eq; shops discounted second-hand market first)
                sat_goods_max = 4.20 * fam_eq
                target_lux_stock = sat_goods_max * rate_disc_global * save_disc * (1.0 - math.exp(-0.65 * disp_ratio))
                want_dur_u = min(1.30, max(0.0, target_lux_stock - c.luxury_goods_stock))
                dur_bgt = int(excess_cash * 0.36 * rate_disc_global * save_disc)
                got_used_u = 0.0

                if want_dur_u > 0.02 and dur_bgt > 0 and c.luxury_goods_stock < 2.2 * fam_eq:
                    while want_dur_u - got_used_u > 1e-3 and used_lux_sellers and dur_bgt > 0:
                        ul_seller, av_ul = used_lux_sellers[0]
                        if not ul_seller.alive or ul_seller.hid == hid or ul_seller.luxury_goods_stock <= 0.02:
                            used_lux_sellers.pop(0)
                            continue
                        qu = min(want_dur_u - got_used_u, av_ul, ul_seller.luxury_goods_stock, dur_bgt / max(100, p_lux_used))
                        cu = int(round(qu * p_lux_used))
                        if cu <= 0 or not self._transfer(hid, c.bank, ul_seller.hid, ul_seller.bank, cu):
                            break
                        ul_seller.luxury_goods_stock = max(0.0, ul_seller.luxury_goods_stock - qu)
                        c.luxury_goods_stock += qu
                        got_used_u += qu
                        used_lux_traded_u += qu
                        dur_bgt -= cu
                        used_lux_sellers[0][1] -= qu
                        if used_lux_sellers[0][1] <= 0.02:
                            used_lux_sellers.pop(0)

                rem_dur_u = max(0.0, want_dur_u - got_used_u)
                if rem_dur_u > 0.01 and dur_bgt > 0:
                    got_new_dur = buy_sec(c, "LUXURY", rem_dur_u, dur_bgt)
                    c.luxury_goods_stock += got_new_dur
                    new_dur_lux_u = got_used_u + got_new_dur
                else:
                    new_dur_lux_u = got_used_u

                # 2. Experiential Luxury Services (non-storable, saturates at 1.10 * fam_eq across LUXURY & FINANCE_BIZ)
                rem_excess = max(0, self.ledger.get(hid, "deposit") - lux_floor)
                sat_serv_max = 1.10 * fam_eq
                want_serv_u = sat_serv_max * rate_disc_global * save_disc * (1.0 - math.exp(-0.75 * disp_ratio))
                serv_bgt = int(rem_excess * 0.26 * rate_disc_global * save_disc)
                if want_serv_u > 0.01 and serv_bgt > 0:
                    s_hosp = buy_sec(c, "LUXURY", want_serv_u * 0.55, int(serv_bgt * 0.55))
                    s_conc = buy_sec(c, "FINANCE_BIZ", want_serv_u * 0.45, int(serv_bgt * 0.45))
                    c.last_luxury_service_u = s_hosp + s_conc
                    total_lux_serv_u += c.last_luxury_service_u

            gompertz = 0.00006 * math.exp(0.068 * max(0.0, min(55.0, age_yrs - 44.0)))
            p_die = min(0.85, 0.00015 + gompertz + 0.05 * (c.illness_severity ** 2) + 0.10 * max(0.0, 0.55 - c.nutrition))
            if self.rng.random() < p_die:
                self._settle_estate_sfc(c)
                deaths += 1
                continue

            kept_kids: List[int] = []
            for ka in c.dependents_qtrs:
                if ka + 1 >= 72:
                    self._graduate_child(c, school_quality=school_quality_now)
                else:
                    kept_kids.append(ka + 1)
            c.dependents_qtrs = kept_kids

            # Fertility tied to realized luxury spending/comfort (durable luxury flow + luxury services + spacious housing)
            if getattr(c, "living_with_parent_id", None) is None:
                if 80 <= c.age_qtrs <= 172 and len(c.dependents_qtrs) < 3 and c.nutrition >= 0.80:
                    lux_goods_flow = 0.16 * c.luxury_goods_stock + new_dur_lux_u
                    lux_serv_flow = c.last_luxury_service_u
                    lux_house_flow = 0.32 * max(0.0, effective_shelter - 0.90 * fam_eq)
                    lux_per_eq = (lux_goods_flow + lux_serv_flow + lux_house_flow) / fam_eq
                    lux_fert_mult = 0.20 + 1.95 * (1.0 - math.exp(-1.55 * lux_per_eq))
                    p_birth = 0.0255 * lux_fert_mult * c.health
                    if self.rng.random() < p_birth:
                        buy_sec(c, "MEDICINE", 0.35, self.ledger.get(hid, "deposit") // 3)
                        c.dependents_qtrs.append(0)
                        births += 1

        # 7A-Crime. Endogenous Crime (SFC Property Redistribution + Physical Destruction) Checked by Policing
        surviving_citizens = [c for c in self.citizens.values() if c.alive]
        police_eff = sum(
            c.health * c.work_hours_frac for c in surviving_citizens if c.employed_at == "GOV_POLICE"
        )
        police_per_100 = (100.0 * police_eff) / max(50, len(surviving_citizens))
        police_deterrence = math.exp(-0.75 * police_per_100)

        affluent_victims = [
            c for c in surviving_citizens
            if self.ledger.get(c.hid, "deposit") > int(1.25 * natural_wage_cents) or c.luxury_goods_stock > 0.65
        ]
        firm_list_crime = list(self.firms.values())
        crime_incidents = 0
        crime_stolen_cents = 0
        crime_destroyed_cents = 0

        for offender in surviving_citizens:
            if offender.retired or offender.is_landlord or str(offender.employed_at).startswith("GOV"):
                continue
            off_dep = self.ledger.get(offender.hid, "deposit")
            is_deprived = (
                offender.employed_at is None
                or offender.nutrition < 0.85
                or off_dep < int(0.35 * natural_wage_cents)
            )
            if not is_deprived:
                continue
            depriv_score = (
                (0.45 if offender.employed_at is None else 0.06)
                + 0.70 * max(0.0, 0.90 - offender.nutrition)
                + (0.35 if off_dep < int(0.35 * natural_wage_cents) else 0.0)
            )
            p_crime = min(0.42, 0.115 * depriv_score * police_deterrence)
            if self.rng.random() >= p_crime:
                continue

            crime_incidents += 1
            if affluent_victims and self.rng.random() < 0.55:
                vic = self.rng.choice(affluent_victims)
                if vic.alive and vic.hid != offender.hid:
                    vic_dep = self.ledger.get(vic.hid, "deposit")
                    steal_c = min(int(vic_dep * 0.055), int(0.42 * natural_wage_cents))
                    if steal_c > 0 and self._transfer(vic.hid, vic.bank, offender.hid, offender.bank, steal_c):
                        crime_stolen_cents += steal_c
                    if vic.luxury_goods_stock > 0.20:
                        lux_hit = vic.luxury_goods_stock * 0.11
                        lux_fenced = lux_hit * 0.60
                        lux_destroyed = lux_hit - lux_fenced
                        vic.luxury_goods_stock = max(0.0, vic.luxury_goods_stock - lux_hit)
                        offender.luxury_goods_stock += lux_fenced
                        crime_stolen_cents += int(round(lux_fenced * p_lux_used))
                        crime_destroyed_cents += int(round(lux_destroyed * p_lux))
                    if vic.housing_stock > 0.50:
                        h_dmg = min(0.030, vic.housing_stock * 0.012)
                        vic.housing_stock -= h_dmg
                        crime_destroyed_cents += int(round(h_dmg * self.house_price_cents))
            elif firm_list_crime:
                vf = self.rng.choice(firm_list_crime)
                till_steal = min(self.ledger.get(vf.fid, "deposit") // 28, int(0.38 * natural_wage_cents))
                if till_steal > 0 and self._transfer(vf.fid, vf.bank, offender.hid, offender.bank, till_steal):
                    firm_rev[vf.fid] = max(0, firm_rev[vf.fid] - till_steal)
                    crime_stolen_cents += till_steal
                if vf.sector != "ENERGY" and vf.inventory > 0.10:
                    inv_dmg = vf.inventory * 0.035
                    vf.inventory -= inv_dmg
                    crime_destroyed_cents += int(round(inv_dmg * vf.price_cents))
                if vf.structures > 1.0:
                    st_dmg = vf.structures * 0.010
                    vf.structures -= st_dmg
                    crime_destroyed_cents += int(round(st_dmg * 350_00))

        # 7B. Landlord Whole-Home Acquisitions & Vacancy-Driven Market Rent
        # Refresh live landlords & active whole-home listings after Step 7 mortality!
        landlords = [c for c in self.citizens.values() if c.alive and (c.is_landlord or c.land_parcels > 0)]
        active_whole_listings = [
            lst for lst in whole_home_listings if lst["active"] and lst["seller"].alive
        ]

        rental_vacancy_rate = max(0.0, 1.0 - (total_rental_units_leased / max(0.5, total_rental_supply)))
        max_affordable_rent = int(avg_unskilled_w * 0.72)
        if rental_vacancy_rate < 0.07:
            self.rent_price_cents = min(max_affordable_rent, int(self.rent_price_cents * 1.030))
        elif rental_vacancy_rate > 0.14:
            self.rent_price_cents = max(22_00, int(self.rent_price_cents * 0.975))

        net_rental_yield = (4.0 * self.rent_price_cents) / max(100, self.house_price_cents) - 4.0 * DEPR_HOUSING
        if landlords and rental_vacancy_rate < 0.12 and net_rental_yield >= 0.45 * self._deposit_rate():
            for ll in landlords:
                maint_need = ll.rental_housing_stock * (DEPR_HOUSING / (1.0 - DEPR_HOUSING))
                if maint_need > 0.005:
                    maint_bgt = max(0, self.ledger.get(ll.hid, "deposit") - 600_00) // 4
                    if maint_bgt > 0:
                        ll.rental_housing_stock += buy_sec(ll, "CONSTRUCTION", maint_need, maint_bgt)

        if landlords and rental_vacancy_rate < 0.09 and (
            net_rental_yield > self._deposit_rate() + 0.010
            or (rental_vacancy_rate < 0.04 and net_rental_yield > 0.70 * self._deposit_rate())
        ):
            for ll in sorted(landlords, key=lambda x: self.ledger.get(x.hid, "deposit"), reverse=True)[:10]:
                inv_budget = max(0, self.ledger.get(ll.hid, "deposit") - 1_500_00) // 2
                if inv_budget < int(0.85 * self.house_price_cents):
                    continue
                bought_whole_ll = 0.0
                for lst in active_whole_listings:
                    if not lst["active"] or not lst["seller"].alive or lst["seller"].hid == ll.hid:
                        continue
                    needed_cents = int(round(lst["units"] * self.house_price_cents))
                    if needed_cents <= inv_budget:
                        got_w = self._buy_whole_resale_listing(ll, lst, whole_home_listings, inv_budget, p_con, buy_sec)
                        if got_w > 0.0:
                            ll.rental_housing_stock += got_w
                            inv_budget -= int(round(got_w * self.house_price_cents))
                            resale_units_traded += got_w
                            whole_homes_resold += 1
                            bought_whole_ll = got_w
                            break
                if bought_whole_ll == 0.0 and inv_budget >= p_con and rental_vacancy_rate < 0.06 and net_rental_yield > 0.75 * self._deposit_rate():
                    ll.rental_housing_stock += buy_sec(ll, "CONSTRUCTION", 1.0, inv_budget, whole_build=True)

        # Wealthy landlords allocate excess cash into coupon-bearing T-bills when sovereign yield beats deposits/rentals
        r_tbill_ann = max(0.01, self.policy_rate * 0.92)
        if landlords and r_tbill_ann > self._deposit_rate() and r_tbill_ann >= net_rental_yield - 0.015:
            for ll in sorted(landlords, key=lambda x: self.ledger.get(x.hid, "deposit"), reverse=True)[:12]:
                ll_excess = self.ledger.get(ll.hid, "deposit") - 3_200_00
                if ll_excess > 400_00 and self.ledger.get("Fed", "tbills") > 40_000_00:
                    self._buy_citizen_tbills(ll.hid, ll_excess // 5)

        unabsorbed_resale = sum(
            lst["units"] for lst in whole_home_listings if lst["active"] and lst["seller"].alive
        )
        const_avail_end = sum(f.inventory for f in self.firms.values() if f.sector == "CONSTRUCTION")
        avail_for_sale = unabsorbed_resale + const_avail_end
        if (first_time_buyers + luxury_home_upgrades) >= 4 and avail_for_sale < 2.5:
            self.house_price_cents = int(self.house_price_cents * 1.018)
        elif unabsorbed_resale > 8.0 or ((first_time_buyers + luxury_home_upgrades) == 0 and avail_for_sale > 6.0):
            self.house_price_cents = max(600_00, int(self.house_price_cents * 0.985))

        # 8. Pre-Reset ENERGY Pricing + Hybrid Wage Bidding + CapEx/R&D + Absorptive Diffusion
        capex_cents, rd_cents, firm_defaults = 0, 0, 0
        mach_sellers = sorted(
            [f for f in self.firms.values() if f.sector == "MACHINERY" and f.inventory > 0.1],
            key=lambda x: x.price_cents,
        )
        mach_p = mach_sellers[0].price_cents if mach_sellers else 165_00

        for idx_f, f in enumerate(self.firms.values()):
            f.last_rd_intensity = 0.0
            ending_inv_before_reset = f.inventory
            low_inv_thresh = 0.25 if f.sector == "CONSTRUCTION" else 0.60
            f.stocked_out_last_q = ending_inv_before_reset < low_inv_thresh

            if f.sector == "FOOD":
                f.inventory *= 0.75
            elif f.sector == "RAW_MAT":
                f.inventory *= 0.985
            elif f.sector == "ENERGY":
                f.inventory = 0.0

            # Track units_sold including B2B/B2G revenue + Hommes-Zhu / Poledna Rolling AR(1) Demand Learning
            eff_sold = max(units_sold[f.fid], firm_rev[f.fid] / max(1, f.price_cents))
            f.demand_history.append(max(0.5, eff_sold))
            if len(f.demand_history) > 12:
                del f.demand_history[:-12]
            f.expected_demand = max(0.5, sac_ar1_forecast(f.demand_history, f.expected_demand))
            if f.sector == "CONSTRUCTION":
                w_buf_unit = (f.guild_wage_cents + f.unskilled_wage_cents) // 2
            else:
                req_g = SECTOR_GUILD[f.sector]
                w_buf_unit = f.unskilled_wage_cents if req_g == "UNSKILLED" else f.guild_wage_cents
            wage_bill = firm_wages_paid[f.fid]

            debt = -self.ledger.get(f.fid, "loan_liab")
            r_loan = self._loan_rate(f.bank)
            int_due = int(round(debt * (r_loan / 4.0)))
            if int_due > 0:
                if self.ledger.get(f.fid, "deposit") >= int_due:
                    self.ledger.post([
                        (f.fid, "deposit", -int_due), (f.bank, "deposit_liab", +int_due),
                        (f.bank, "bank_equity", -int_due), ("Shareholders", "bank_equity_asset", +int_due),
                    ])
                elif debt > 8_000_00:
                    fdic_bailout_cents += self._on_bank_loss_check(f.bank)
                    wo = min(int(debt * 0.35), max(0, -self.ledger.get(f.bank, "bank_equity") - 5_000_00))
                    if wo > 0:
                        self.ledger.post([
                            (f.bank, "loans", -wo), (f.fid, "loan_liab", +wo),
                            (f.bank, "bank_equity", +wo), ("Shareholders", "bank_equity_asset", -wo),
                        ])
                    firm_defaults += 1
                    fdic_bailout_cents += self._on_bank_loss_check(f.bank)

            profit = firm_rev[f.fid] - wage_bill - int_due
            asset_val = max(3_500_00, int((f.structures + f.machinery) * 350_00 + f.land_owned * self.land_price_cents))
            f.expected_roi = max(-0.50, min(0.85, (profit * 4.0) / asset_val))

            wage_idx = (
                (0.5 * (f.guild_wage_cents / 400_00) + 0.5 * (f.unskilled_wage_cents / 190_00))
                if f.sector == "CONSTRUCTION"
                else (
                    (f.unskilled_wage_cents / 190_00)
                    if SECTOR_GUILD[f.sector] == "UNSKILLED"
                    else (f.guild_wage_cents / 400_00)
                )
            )
            if ending_inv_before_reset < low_inv_thresh:
                max_ceil_p = int(SECTOR_INIT_PRICE_CENTS[f.sector] * max(1.0, wage_idx) * 2.15)
                f.price_cents = min(max_ceil_p, int(f.price_cents * 1.028))
            elif ending_inv_before_reset > f.expected_demand * 0.65:
                min_floor_p = max(1_50, int(SECTOR_INIT_PRICE_CENTS[f.sector] * max(0.85, wage_idx) * 0.62))
                f.price_cents = max(min_floor_p, int(f.price_cents * 0.972))

            if f.sector == "CONSTRUCTION":
                if f.open_vacancies > 0:
                    step_g = 1.018 if pool_by_guild["TRADES"] else 1.006
                    f.guild_wage_cents = int(f.guild_wage_cents * step_g)
                if f.open_vacancies_unskilled > 0:
                    step_u = 1.016 if pool_by_guild["UNSKILLED"] else 1.005
                    f.unskilled_wage_cents = int(f.unskilled_wage_cents * step_u)
            else:
                req_g = SECTOR_GUILD[f.sector]
                if f.open_vacancies > 0:
                    has_pool = bool(pool_by_guild[req_g])
                    if req_g == "UNSKILLED":
                        f.unskilled_wage_cents = int(f.unskilled_wage_cents * (1.016 if has_pool else 1.005))
                    else:
                        f.guild_wage_cents = int(f.guild_wage_cents * (1.018 if has_pool else 1.006))
                elif profit < 0 and ending_inv_before_reset > f.expected_demand:
                    if req_g == "UNSKILLED":
                        f.unskilled_wage_cents = max(110_00, int(f.unskilled_wage_cents * 0.995))
                    else:
                        f.guild_wage_cents = max(200_00, int(f.guild_wage_cents * 0.995))

            hurdle = r_loan + 0.025
            collat_cap = int(asset_val * 0.65)
            can_self_tool = f.sector == "MACHINERY" and len(f.workers) > 0
            if f.expected_roi > hurdle and (mach_sellers or can_self_tool):
                want_inv = int(asset_val * min(0.15, 0.04 + 0.35 * (f.expected_roi - hurdle)))
                buf = max(w_buf_unit * 3, wage_bill)
                internal = max(0, self.ledger.get(f.fid, "deposit") - buf)
                if internal < want_inv and debt < collat_cap and self._bank_car(f.bank) > 0.08:
                    self._create_loan(f.bank, f.fid, min(want_inv - internal, collat_cap - debt))

                avail_inv = min(want_inv, max(0, self.ledger.get(f.fid, "deposit") - buf // 2))
                ms = mach_sellers[0] if mach_sellers else f
                inv_cap = int(ms.inventory * ms.price_cents) if mach_sellers else avail_inv
                cap_spend = min(int(avail_inv * 0.70), inv_cap)
                if cap_spend > 0 and self._transfer(f.fid, f.bank, ms.fid, ms.bank, cap_spend):
                    qk = cap_spend / max(1, ms.price_cents)
                    if ms.inventory >= qk:
                        ms.inventory -= qk
                    f.machinery += qk * 0.75
                    f.structures += qk * 0.25
                    capex_cents += cap_spend

                rd_budget = min(int(avail_inv * 0.30), self.ledger.get(f.fid, "deposit") // 4)
                if rd_budget > 0 and self._transfer(f.fid, f.bank, ms.fid, ms.bank, rd_budget):
                    self._record_within_firm_rd(f, rd_budget, mach_p)
                    rd_cents += rd_budget

            surplus = self.ledger.get(f.fid, "deposit") - max(w_buf_unit * 4, wage_bill * 2)
            if surplus > 250_00 and landlords:
                div = int(surplus * 0.40)
                owner = landlords[idx_f % len(landlords)]
                if self._transfer(f.fid, f.bank, owner.hid, owner.bank, div):
                    owner.last_gross_cents += div

        self._diffuse_rd_absorptive(prev_intra)

        for c in self.citizens.values():
            if not c.alive or c.guild == "UNSKILLED" or c.retired:
                continue
            home_s = GUILD_HOME_SECTOR[c.guild]
            if c.employed_at in self.firms and self.firms[c.employed_at].sector == home_s:
                c.qtrs_out_of_guild = 0
                c.guild_proficiency = min(1.50, c.guild_proficiency * 1.004)
            else:
                c.qtrs_out_of_guild += 1
                if c.qtrs_out_of_guild > 4:
                    sec_rd_excess = self.intra_frontier[home_s] + self.pub_cross_base[home_s]
                    atrophy = min(0.15, 0.022 * sec_rd_excess + 0.65 * self.last_rd_velocity[home_s])
                    c.guild_proficiency = max(0.35, c.guild_proficiency * (1.0 - atrophy))

        self.validate_sfc()

        alive_all = [c for c in self.citizens.values() if c.alive]
        owners_cnt = sum(1 for c in alive_all if c.housing_stock >= 0.20 or c.is_landlord)
        homeownership_pct = round(100.0 * owners_cnt / max(1, len(alive_all)), 1)
        unemp = sum(
            1 for c in alive_all
            if not c.retired and not c.is_landlord and c.apprentice_in is None
            and c.health >= 0.45 and c.employed_at is None
        )
        avg_rel_p = sum(
            f.price_cents / SECTOR_INIT_PRICE_CENTS[f.sector] for f in self.firms.values()
        ) / len(self.firms)
        new_cpi = avg_rel_p * 100.0
        infl_ann = ((new_cpi / max(1e-6, self.price_index)) - 1.0) * 400.0
        self.infl_history.append(max(-0.50, min(1.00, infl_ann / 100.0)))
        if len(self.infl_history) > 12:
            del self.infl_history[:-12]
        self.expected_infl = max(-0.20, min(0.50, sac_ar1_forecast(self.infl_history, self.expected_infl)))
        self.price_index = new_cpi

        state = {
            "quarter": self.quarter,
            "fed_rate_pct": pol["announced_fed_rate_pct"],
            "top_tax_pct": pol["top_bracket_4_pct"],
            "unemployed": unemp,
            "unfilled_vacancies": unfilled_vacancies,
            "land_price_usd": round(self.land_price_cents / 100.0, 1),
            "house_price_usd": round(self.house_price_cents / 100.0, 1),
            "mortgages_total_k": round(
                (self.ledger.get("BankA", "mortgages") + self.ledger.get("BankB", "mortgages")) / 100_000.0, 2
            ),
            "foreclosures": foreclosures + firm_defaults,
            "inflation_ann_pct": round(infl_ann, 2),
            "capex_rd_k": round((capex_cents + rd_cents) / 100_000.0, 2),
            "bank_car_pct": round(50.0 * (self._bank_car("BankA") + self._bank_car("BankB")), 2),
            "med_frontier_tfp": round(1.0 + self.intra_frontier["MEDICINE"] + self.pub_cross_base["MEDICINE"], 4),
            "economy_mean_tfp": round(sum(f.tfp() for f in self.firms.values()) / len(self.firms), 4),
        }
        working_adults = [
            c for c in alive_all
            if not c.retired and not c.is_landlord and c.employed_at is not None
        ]
        avg_hours_pct = (
            round(100.0 * sum(c.work_hours_frac for c in working_adults) / len(working_adults), 1)
            if working_adults else 100.0
        )
        mean_lux_stock = round(
            sum(c.luxury_goods_stock for c in alive_all) / max(1, len(alive_all)), 2
        )
        n_gov_police = sum(1 for c in alive_all if c.employed_at == "GOV_POLICE")
        n_gov_edu = sum(1 for c in alive_all if c.employed_at == "GOV_EDU")
        total_tbills_k = round(-self.ledger.get("Treasury", "tbill_liab") / 100_000.0, 2)
        priv_tbills_cents = (
            self.ledger.get("BankA", "tbills")
            + self.ledger.get("BankB", "tbills")
            + sum(self.ledger.get(c.hid, "tbills") for c in alive_all)
        )
        diag = {
            "homeownership_pct": homeownership_pct,
            "active_tenants": active_tenants,
            "co_residing_young_adults": co_residing_adults,
            "first_time_homebuyers": first_time_buyers,
            "financed_first_homebuyers": financed_first_buyers,
            "min_first_purchase_units": smallest_first_purchase,
            "whole_homes_resold": whole_homes_resold,
            "spare_room_rental_supply_u": round(spare_room_rental_supply, 2),
            "luxury_home_upgrades": luxury_home_upgrades,
            "market_rent_usd": round(self.rent_price_cents / 100.0, 2),
            "rental_vacancy_pct": round(rental_vacancy_rate * 100.0, 1),
            "new_mortgages": new_mortgages,
            "resale_units_traded": round(resale_units_traded, 2),
            "mean_luxury_goods_stock": mean_lux_stock,
            "used_luxury_resold_u": round(used_lux_traded_u, 2),
            "luxury_services_u": round(total_lux_serv_u, 2),
            "avg_work_hours_pct": avg_hours_pct,
            "leisure_reducers": leisure_reducers,
            "public_infra": round(self.public_infra, 2),
            "gov_police": n_gov_police,
            "gov_teachers": n_gov_edu,
            "crime_incidents": crime_incidents,
            "crime_stolen_usd": round(crime_stolen_cents / 100.0, 1),
            "crime_destroyed_usd": round(crime_destroyed_cents / 100.0, 1),
            "tbills_total_k": total_tbills_k,
            "tbills_private_k": round(priv_tbills_cents / 100_000.0, 2),
            "tbill_interest_k": round(tbill_interest_cents / 100_000.0, 2),
            "poached_switches": poached_switches,
            "voluntary_quits": voluntary_quits,
            "edu_quits": edu_quits,
            "rd_active_firms": sum(1 for f in self.firms.values() if f.last_rd_intensity > 0),
            "luxury_mpc_pct": round(luxury_mpc * 100.0, 1),
            "fdic_bailout_k": round(fdic_bailout_cents / 100_000.0, 2),
        }
        self.history.append(state)
        return state, diag

    def validate_sfc(self) -> None:
        super().validate_sfc()
        for c in self.citizens.values():
            if not c.alive:
                assert getattr(c, "rental_housing_stock", 0.0) == 0.0, f"Dead citizen {c.hid} holds rental stock!"
                assert c.housing_stock == 0.0, f"Dead citizen {c.hid} holds owner housing stock!"
                assert len(getattr(c, "extra_whole_homes", ())) == 0, f"Dead citizen {c.hid} holds extra whole homes!"
                assert getattr(c, "luxury_goods_stock", 0.0) == 0.0, f"Dead citizen {c.hid} holds luxury goods stock!"
            else:
                pid = getattr(c, "living_with_parent_id", None)
                if pid is not None:
                    assert self.citizens[pid].alive, f"Citizen {c.hid} co-resides with deceased parent {pid}!"
