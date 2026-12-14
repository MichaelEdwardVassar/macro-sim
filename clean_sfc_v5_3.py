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
    """Costly bank failure resolution (shareholder wipeout, bail-in, FDIC fund & assessment surcharge) & SFC invariants."""

    FDIC_INSURANCE_CAP_CENTS = 12_000_00

    def _resolve_bank_if_failed(self, bank: str) -> int:
        risk_assets = max(
            1_00,
            self.ledger.get(bank, "loans") + int(0.50 * self.ledger.get(bank, "mortgages")),
        )
        bank_eq = -self.ledger.get(bank, "bank_equity")
        min_solvency_eq = int(0.030 * risk_assets)
        if bank_eq >= min_solvency_eq and bank_eq > 0:
            return 0

        # Bank has breached statutory solvency (CAR < 3.0% or negative equity) -> Bank Failure!
        if bank not in self._failed_banks_this_q:
            self._failed_banks_this_q.add(bank)
            self.bank_failures_total[bank] = self.bank_failures_total.get(bank, 0) + 1
            self.last_bank_failures += 1
        self.bank_receivership_qtrs[bank] = 8
        # Receivership marks underwater legacy bond/mortgage portfolio yields partway toward current market rates
        cur_tb_y = max(0.01, self.policy_rate * 0.90)
        self.bank_bond_yield[bank] = 0.45 * self.bank_bond_yield.get(bank, cur_tb_y) + 0.55 * cur_tb_y
        self.bank_mort_yield[bank] = 0.45 * self.bank_mort_yield.get(bank, self.policy_rate + 0.02) + 0.55 * self._mortgage_rate(bank)

        target_eq = max(25_000_00, int(0.085 * risk_assets))
        need_recap = max(0, target_eq - bank_eq)
        if need_recap <= 0:
            return 0

        # Tier 1: Shareholder Wipeout & Holding-Company Insider Clawback (covers up to 20% of recapitalization gap)
        tier1_rem = int(need_recap * 0.20)
        live_lls = [c for c in self.citizens.values() if c.alive and c.is_landlord]
        ordered_lls = sorted(
            live_lls,
            key=lambda c: (c.bank != bank, -self.ledger.get(c.hid, "deposit")),
        )
        for ll in ordered_lls:
            if tier1_rem <= 0 or need_recap <= 0:
                break
            ll_dep = self.ledger.get(ll.hid, "deposit")
            levy_cap = int(max(0, ll_dep - 5_000_00) * 0.15)
            levy = min(need_recap, tier1_rem, levy_cap)
            if levy > 0:
                if ll.bank == bank:
                    self.ledger.post([
                        (ll.hid, "deposit", -levy),
                        (bank, "deposit_liab", +levy),
                        (bank, "bank_equity", -levy),
                        ("Shareholders", "bank_equity_asset", +levy),
                    ])
                else:
                    self._settle_reserves(ll.bank, levy)
                    self.ledger.post([
                        (ll.hid, "deposit", -levy),
                        (ll.bank, "deposit_liab", +levy),
                        (ll.bank, "reserves", -levy),
                        (bank, "reserves", +levy),
                        (bank, "bank_equity", -levy),
                        ("Shareholders", "bank_equity_asset", +levy),
                    ])
                self.last_shareholder_levy_cents += levy
                need_recap -= levy
                tier1_rem -= levy

        # Tier 2: Uninsured-Depositor Bail-In Haircut (<= 18% on deposits above $12,000 insurance cap, up to 35% of remaining gap)
        if need_recap > 0:
            tier2_cap = int(need_recap * 0.35)
            cap_ins = self.FDIC_INSURANCE_CAP_CENTS
            uninsured: List[Tuple[str, int]] = []
            for c in self.citizens.values():
                if c.alive and c.bank == bank:
                    ex = self.ledger.get(c.hid, "deposit") - cap_ins
                    if ex > 0:
                        uninsured.append((c.hid, ex))
            for f in self.firms.values():
                if f.bank == bank:
                    ex_f = self.ledger.get(f.fid, "deposit") - cap_ins
                    if ex_f > 0:
                        uninsured.append((f.fid, ex_f))
            tot_unins = sum(ex for _, ex in uninsured)
            if tot_unins > 0 and tier2_cap > 0:
                h_rate = min(0.18, tier2_cap / float(tot_unins))
                for ent_id, ex in uninsured:
                    if need_recap <= 0 or tier2_cap <= 0:
                        break
                    hc = min(need_recap, tier2_cap, ex, int(round(ex * h_rate)))
                    if hc > 0:
                        self.ledger.post([
                            (ent_id, "deposit", -hc),
                            (bank, "deposit_liab", +hc),
                            (bank, "bank_equity", -hc),
                            ("Shareholders", "bank_equity_asset", +hc),
                        ])
                        self.last_bail_in_cents += hc
                        need_recap -= hc
                        tier2_cap -= hc

        fdic_and_bridge = 0
        # Tier 3: Draw down industry-funded FDIC Deposit Insurance Fund
        if need_recap > 0:
            fdic_bal = max(0, self.ledger.get("FDIC", "tsa_fed"))
            use_fund = min(need_recap, fdic_bal)
            if use_fund > 0:
                self.ledger.post([
                    ("FDIC", "tsa_fed", -use_fund), ("Fed", "tsa_liab", +use_fund),
                    (bank, "reserves", +use_fund), ("Fed", "reserve_liab", -use_fund),
                    (bank, "bank_equity", -use_fund), ("Shareholders", "bank_equity_asset", +use_fund),
                ])
                need_recap -= use_fund
                fdic_and_bridge += use_fund

        # Tier 4: Costly Treasury emergency bridge credit (recorded in fdic_deficit_cents & repaid via surcharge assessments)
        if need_recap > 0:
            bridge = need_recap
            self._ensure_treasury_tsa(bridge)
            self.ledger.post([
                ("Treasury", "tsa_fed", -bridge), ("Fed", "tsa_liab", +bridge),
                (bank, "reserves", +bridge), ("Fed", "reserve_liab", -bridge),
                (bank, "bank_equity", -bridge), ("Shareholders", "bank_equity_asset", +bridge),
            ])
            self.fdic_deficit_cents += bridge
            fdic_and_bridge += bridge

        return fdic_and_bridge

    def _on_bank_loss_check(self, bank: str) -> int:
        return self._resolve_bank_if_failed(bank)

    def _write_off_bank_claim(
        self,
        bank: str,
        borrower: str,
        asset_acct: str,
        liab_acct: str,
        wo_cents: int,
    ) -> int:
        if wo_cents <= 0:
            return 0
        self.ledger.post([
            (bank, asset_acct, -wo_cents),
            (borrower, liab_acct, +wo_cents),
            (bank, "bank_equity", +wo_cents),
            ("Shareholders", "bank_equity_asset", -wo_cents),
        ])
        self.bank_q_losses_cents[bank] = self.bank_q_losses_cents.get(bank, 0) + wo_cents
        return self._resolve_bank_if_failed(bank)

    def _calc_mortgage_draw(self, hid: str, house_gap: float, p_con: int) -> int:
        c = self.citizens[hid]
        cur_m = -self.ledger.get(hid, "mortgage_liab")
        ltv_cap = (
            0.70
            if (self._bank_car(c.bank) < 0.095 or self.bank_receivership_qtrs.get(c.bank, 0) > 0)
            else 0.80
        )
        max_ltv = int(ltv_cap * (c.housing_stock + house_gap) * self.house_price_cents) - cur_m
        q_service_rate = self._mortgage_rate(c.bank) / 4.0 + (1.0 / 80.0)
        max_dti_debt = int((max(0, c.last_net_cents) * 0.40) / max(0.015, q_service_rate)) - cur_m
        avail_const_inv = sum(f.inventory for f in self.firms.values() if f.sector == "CONSTRUCTION")
        executable_spend = int(min(house_gap, avail_const_inv * 0.25) * p_con)
        draw = min(max_ltv, max_dti_debt, int(executable_spend * ltv_cap))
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
                self._write_off_bank_claim(dec.bank, dec.hid, acct_asset, acct_liab, debt)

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
        dec.listed_dom_qtrs = 0
        dec.listed_ask_unit_cents = 0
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

        for (ent, acct), val in bal.items():
            if acct in ("deposit", "tbills"):
                assert val >= 0, f"Entity {ent} holds negative {acct}={val}!"
            elif acct in ("loan_liab", "mortgage_liab"):
                assert val <= 0, f"Entity {ent} holds positive liability {acct}={val}!"
            if val != 0 and len(ent) > 1 and ent[0] == "F" and ent[1:].isdigit():
                assert ent in self.firms, f"Liquidated firm {ent} still holds {acct}={val}!"

        alive = [c for c in self.citizens.values() if c.alive]
        for c in self.citizens.values():
            if not c.alive:
                for acct in ("deposit", "loan_liab", "mortgage_liab", "tbills"):
                    assert self.ledger.get(c.hid, acct) == 0, f"Dead citizen {c.hid} holds {acct}!"
                assert c.land_parcels == 0.0, f"Dead citizen {c.hid} holds land parcels={c.land_parcels}!"
            elif c.employed_at is not None and not str(c.employed_at).startswith("GOV"):
                assert c.employed_at in self.firms, f"Citizen {c.hid} employed at liquidated firm {c.employed_at}!"
        if alive:
            land_sum = sum(c.land_parcels for c in alive) + sum(f.land_owned for f in self.firms.values())
            assert abs(land_sum - self.cultivated_land) < 1e-4, (
                f"Land leak: {land_sum} != cultivated_land {self.cultivated_land}"
            )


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
        bank = self._choose_bank_logit(beta_rate=40.0, use_mortgage=False)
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

    def _underwrite_first_home_purchase(
        self, c: CitizenV5, units_wanted: float, unit_price_cents: int, subsistence_buf_cents: int
    ) -> Tuple[bool, int, int]:
        buy_units = max(self.MIN_FIRST_HOME_UNITS, units_wanted)
        total_cost = int(round(buy_units * unit_price_cents))
        min_down = int(math.ceil(total_cost * self.MIN_DOWN_PAYMENT_PCT))

        avail_liquid = max(0, self.ledger.get(c.hid, "deposit") - subsistence_buf_cents)
        if avail_liquid < min_down:
            return False, 0, 0

        max_cash_down = min(total_cost, int(avail_liquid * 0.85))
        needed_mortgage = total_cost - max_cash_down
        if needed_mortgage <= 0:
            return True, total_cost, 0

        min_mort_car = 0.092 if self.bank_receivership_qtrs.get(c.bank, 0) > 0 else 0.082
        if c.employed_at is None or self._bank_car(c.bank) <= min_mort_car:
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

    def _logit_order_firms(
        self,
        cands: List[FirmV5],
        beta: float = 6.5,
        k_sample: int = 5,
        include_tail: bool = False,
    ) -> List[FirmV5]:
        """Imperfect-information Plackett-Luce / Gumbel-Max logit supplier ordering."""
        stocked = [f for f in cands if f.inventory > 1e-4]
        if len(stocked) <= 1:
            return stocked
        if not include_tail and len(stocked) > k_sample:
            pool = self.rng.sample(stocked, k_sample)
            tail: List[FirmV5] = []
        elif len(stocked) > k_sample:
            pool = self.rng.sample(stocked, k_sample)
            picked_ids = {f.fid for f in pool}
            tail = [f for f in stocked if f.fid not in picked_ids]
        else:
            pool = stocked
            tail = []
        p_min = max(100, min(f.price_cents for f in pool))
        scored = []
        for f in pool:
            u_rand = max(1e-9, min(1.0 - 1e-9, self.rng.random()))
            gumbel = -math.log(-math.log(u_rand))
            v = 0.25 * math.log(0.5 + min(12.0, f.inventory)) - beta * ((f.price_cents - p_min) / p_min)
            scored.append((v + gumbel, f))
        scored.sort(key=lambda item: item[0], reverse=True)
        ordered = [f for _, f in scored]
        if tail:
            ordered.extend(tail)
        return ordered

    def _buy_whole_resale_listing(
        self,
        buyer: CitizenV5,
        listing: Dict[str, Any],
        all_listings: List[Dict[str, Any]],
        max_budget_cents: int,
        p_con: int,
        buy_sec_fn: Any,
        cleared_trades: List[Tuple[float, int]] | None = None,
    ) -> float:
        """Executes an indivisible whole-house sale at the seller's individual order-book ask price."""
        if not listing.get("active", False):
            return 0.0
        sc: CitizenV5 = listing["seller"]
        if not sc.alive or sc.hid == buyer.hid:
            listing["active"] = False
            return 0.0

        whole_u = float(listing["units"])
        kind = listing["kind"]
        match_idx: int | None = None
        if kind == "extra":
            match_idx = next((i for i, h in enumerate(sc.extra_whole_homes) if abs(h - whole_u) < 1e-5), None)
            if match_idx is None:
                listing["active"] = False
                return 0.0
        elif kind == "btl_deleverage":
            if getattr(sc, "rental_housing_stock", 0.0) < whole_u - 1e-4:
                listing["active"] = False
                return 0.0
        else:
            if sc.housing_stock < 0.80 or abs(sc.housing_stock - whole_u) > 1e-4:
                listing["active"] = False
                return 0.0

        unit_ask = int(listing.get("unit_ask_cents", self.house_price_cents))
        price = int(round(whole_u * unit_ask))
        if price <= 0 or price > max_budget_cents:
            return 0.0
        if not self._transfer(buyer.hid, buyer.bank, sc.hid, sc.bank, price):
            return 0.0

        listing["active"] = False
        sc.listed_dom_qtrs = 0
        sc.listed_ask_unit_cents = 0
        if cleared_trades is not None:
            cleared_trades.append((whole_u, unit_ask))

        if kind == "extra":
            assert match_idx is not None
            sc.extra_whole_homes.pop(match_idx)
            return whole_u

        if kind == "btl_deleverage":
            sc.rental_housing_stock = max(0.0, sc.rental_housing_stock - whole_u)
            rem_m_btl = -self.ledger.get(sc.hid, "mortgage_liab")
            payoff_btl = min(rem_m_btl, max(0, self.ledger.get(sc.hid, "deposit") - 400_00))
            if payoff_btl > 0:
                self.ledger.post([
                    (sc.hid, "deposit", -payoff_btl), (sc.bank, "deposit_liab", +payoff_btl),
                    (sc.bank, "mortgages", -payoff_btl), (sc.hid, "mortgage_liab", +payoff_btl),
                ])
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
            if not sub_l.get("active", False) or sub_l["kind"] not in ("extra", "btl_deleverage"):
                continue
            sub_sc = sub_l["seller"]
            sub_u = float(sub_l["units"])
            if sub_sc.alive and sub_sc.hid not in (sc.hid, buyer.hid) and 0.85 <= sub_u <= 1.25:
                sub_unit_ask = int(sub_l.get("unit_ask_cents", self.house_price_cents))
                sub_p = int(round(sub_u * sub_unit_ask))
                if sub_l["kind"] == "extra":
                    sub_idx = next((i for i, h in enumerate(sub_sc.extra_whole_homes) if abs(h - sub_u) < 1e-5), None)
                    if sub_idx is None:
                        continue
                    if 0 < sub_p <= cheaper_budget and self._transfer(sc.hid, sc.bank, sub_sc.hid, sub_sc.bank, sub_p):
                        sub_l["active"] = False
                        sub_sc.listed_dom_qtrs = 0
                        sub_sc.listed_ask_unit_cents = 0
                        sub_sc.extra_whole_homes.pop(sub_idx)
                        if cleared_trades is not None:
                            cleared_trades.append((sub_u, sub_unit_ask))
                        bought_smaller = sub_u
                        break
                else:
                    if getattr(sub_sc, "rental_housing_stock", 0.0) >= sub_u - 1e-4 and 0 < sub_p <= cheaper_budget:
                        if self._transfer(sc.hid, sc.bank, sub_sc.hid, sub_sc.bank, sub_p):
                            sub_l["active"] = False
                            sub_sc.listed_dom_qtrs = 0
                            sub_sc.listed_ask_unit_cents = 0
                            sub_sc.rental_housing_stock = max(0.0, sub_sc.rental_housing_stock - sub_u)
                            rem_sub_m = -self.ledger.get(sub_sc.hid, "mortgage_liab")
                            pay_sub = min(rem_sub_m, max(0, self.ledger.get(sub_sc.hid, "deposit") - 400_00))
                            if pay_sub > 0:
                                self.ledger.post([
                                    (sub_sc.hid, "deposit", -pay_sub), (sub_sc.bank, "deposit_liab", +pay_sub),
                                    (sub_sc.bank, "mortgages", -pay_sub), (sub_sc.hid, "mortgage_liab", +pay_sub),
                                ])
                            if cleared_trades is not None:
                                cleared_trades.append((sub_u, sub_unit_ask))
                            bought_smaller = sub_u
                            break
        if bought_smaller == 0.0 and cheaper_budget >= p_con:
            got_new = buy_sec_fn(sc, "CONSTRUCTION", 1.0, min(cheaper_budget, int(round(1.08 * p_con))), True)
            if got_new >= 0.85:
                bought_smaller = got_new
                if cleared_trades is not None:
                    cleared_trades.append((got_new, p_con))
            elif got_new > 0.0:
                sc.housing_stock += got_new
                if cleared_trades is not None:
                    cleared_trades.append((got_new, p_con))
        if bought_smaller > 0.0:
            sc.housing_stock += bought_smaller
        return whole_u

    def _spawn_entrant_firm(
        self,
        entry_sec: str,
        mach_sellers: List[FirmV5],
        firm_rev: Dict[str, int] | None = None,
        units_sold: Dict[str, float] | None = None,
    ) -> Tuple[FirmV5 | None, int]:
        """Spawns an entrepreneur/VC-capitalized entrant firm with zero ex-nihilo money creation."""
        vc_cands = sorted(
            [
                c for c in self.citizens.values()
                if c.alive and (self.ledger.get(c.hid, "deposit") + self.ledger.get(c.hid, "tbills")) > 2_000_00
            ],
            key=lambda x: self.ledger.get(x.hid, "deposit") + self.ledger.get(x.hid, "tbills"),
            reverse=True,
        )[:4]
        if not vc_cands:
            return None, 0

        new_fid = f"F{self.next_fid_seq}"
        self.next_fid_seq += 1
        new_bank = self._choose_bank_logit(beta_rate=45.0, use_mortgage=False)

        raised_equity = 0
        target_eq = 4_600_00
        for inv in vc_cands:
            if raised_equity >= target_eq:
                break
            inv_tb = self.ledger.get(inv.hid, "tbills")
            inv_dep = self.ledger.get(inv.hid, "deposit")
            if inv_dep < 2_200_00 and inv_tb > 0:
                self._redeem_citizen_tbills(inv.hid, min(inv_tb, 2_000_00))
                inv_dep = self.ledger.get(inv.hid, "deposit")
            avail_vc = max(0, inv_dep - 1_500_00) // 4
            contrib = min(target_eq - raised_equity, avail_vc)
            if contrib >= 150_00 and self._transfer(inv.hid, inv.bank, new_fid, new_bank, contrib):
                raised_equity += contrib

        if raised_equity < 600_00:
            # Refund any tiny partial VC transfer if startup threshold not met
            if raised_equity > 0:
                self._transfer(new_fid, new_bank, vc_cands[0].hid, vc_cands[0].bank, raised_equity)
            self.ledger.balances.pop((new_fid, "deposit"), None)
            return None, 0

        sec_peers = [x for x in self.firms.values() if x.sector == entry_sec]
        ent_p = (
            max(1, int(sum(x.price_cents for x in sec_peers) / len(sec_peers) * 0.98))
            if sec_peers else SECTOR_INIT_PRICE_CENTS[entry_sec]
        )
        ent_gw = max(1, int(sum(x.guild_wage_cents for x in sec_peers) / len(sec_peers))) if sec_peers else 400_00
        ent_uw = max(1, int(sum(x.unskilled_wage_cents for x in sec_peers) / len(sec_peers))) if sec_peers else 190_00
        init_inv = 6.0 if entry_sec == "FOOD" else (0.35 if entry_sec == "CONSTRUCTION" else 1.8)

        min_seed_car = 0.092 if self.bank_receivership_qtrs.get(new_bank, 0) > 0 else 0.082
        seed_loan = min(raised_equity, 3_200_00) if self._bank_car(new_bank) > min_seed_car else 0
        if seed_loan > 0:
            self._create_loan(new_bank, new_fid, seed_loan)

        entrant = FirmV5(
            fid=new_fid,
            sector=entry_sec,
            bank=new_bank,
            structures=7.5,
            machinery=6.5,
            inventory=init_inv,
            price_cents=ent_p,
            unskilled_wage_cents=ent_uw,
            guild_wage_cents=ent_gw,
            expected_demand=max(2.0, init_inv * 2.2),
            expected_roi=0.10,
            age_qtrs=0,
            illiquid_streak=0,
        )
        ext_pool = max((self.general_pool_contrib[k] for k in SECTORS if k != entry_sec), default=0.0)
        entrant.intra_know[entry_sec] = max(self.pub_intra_base[entry_sec], 0.72 * self.intra_frontier[entry_sec])
        entrant.cross_know[entry_sec] = max(self.pub_cross_base[entry_sec], 0.72 * ext_pool)

        # Purchase real B2B equipment from MACHINERY suppliers with startup capital
        startup_capex = 0
        ordered_ms = self._logit_order_firms(mach_sellers, beta=6.5, k_sample=4)
        if ordered_ms:
            ms = ordered_ms[0]
            equip_bgt = min(self.ledger.get(new_fid, "deposit") // 3, int(ms.inventory * ms.price_cents), 2_200_00)
            if equip_bgt > 100_00 and self._transfer(new_fid, new_bank, ms.fid, ms.bank, equip_bgt):
                qk = equip_bgt / max(1, ms.price_cents)
                ms.inventory = max(0.0, ms.inventory - qk)
                entrant.machinery += qk * 0.75
                entrant.structures += qk * 0.25
                startup_capex += equip_bgt
                if firm_rev is not None and ms.fid in firm_rev:
                    firm_rev[ms.fid] += equip_bgt
                if units_sold is not None and ms.fid in units_sold:
                    units_sold[ms.fid] += qk

        self.firms[new_fid] = entrant
        return entrant, startup_capex

    def step_town(self) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        prev_policy_rate = self.policy_rate
        prev_tax_mult = self.tax_mult
        pol = self.announce_next_policy()
        self._pending_policy = None
        self.quarter += 1
        self.policy_rate = pol["announced_fed_rate_pct"] / 100.0
        self.tax_mult = pol["announced_tax_mult"]
        prev_intra = dict(self.intra_frontier)

        self.policy_rate_history.append(self.policy_rate)
        if len(self.policy_rate_history) > 8:
            del self.policy_rate_history[:-8]
        self.tax_mult_history.append(self.tax_mult)
        if len(self.tax_mult_history) > 8:
            del self.tax_mult_history[:-8]

        p_food_est = min((f.price_cents for f in self.firms.values() if f.sector == "FOOD"), default=44_00)
        p_tex_est = min((f.price_cents for f in self.firms.values() if f.sector == "TEXTILES"), default=115_00)
        p_con_est = min((f.price_cents for f in self.firms.values() if f.sector == "CONSTRUCTION"), default=2_400_00)
        natural_wage_est = int(
            round(1.45 * p_food_est + 1.45 * DEPR_WARDROBE * p_tex_est + 1.20 * DEPR_HOUSING * p_con_est)
        )

        # HANK Forward Guidance & 8-Quarter Policy-Regime Volatility Expectations
        ann_rate_jump = self.policy_rate - prev_policy_rate
        ann_tax_jump = self.tax_mult - prev_tax_mult
        pr_h = self.policy_rate_history
        tm_h = self.tax_mult_history
        rate_vol = (
            sum(abs(pr_h[i] - pr_h[i - 1]) for i in range(1, len(pr_h))) / max(1, len(pr_h) - 1)
            if len(pr_h) > 1 else 0.0
        )
        tax_vol = (
            sum(abs(tm_h[i] - tm_h[i - 1]) for i in range(1, len(tm_h))) / max(1, len(tm_h) - 1)
            if len(tm_h) > 1 else 0.0
        )
        policy_vol = rate_vol + 0.12 * tax_vol

        fg_pol = self._forward_guidance_policy
        self._forward_guidance_policy = None
        if fg_pol is not None:
            exp_next_rate = max(0.005, min(0.25, fg_pol["announced_fed_rate_pct"] / 100.0))
            exp_next_tax_mult = max(0.50, min(1.75, fg_pol["announced_tax_mult"]))
        else:
            exp_next_rate = max(
                0.005,
                min(0.16, self.policy_rate + 0.12 * (0.045 - self.policy_rate) + 0.25 * (self.expected_infl - 0.02)),
            )
            pub_debt_ratio = (-self.ledger.get("Treasury", "tbill_liab")) / max(100_000_00, 1000 * natural_wage_est)
            exp_next_tax_mult = max(0.65, min(1.45, self.tax_mult + 0.04 * max(0.0, pub_debt_ratio - 1.8)))
        self._failed_banks_this_q.clear()
        self.last_bank_failures = 0
        self.last_bail_in_cents = 0
        self.last_shareholder_levy_cents = 0
        self.last_fdic_assessments_cents = 0
        for b in self.banks:
            self.bank_q_losses_cents[b] = 0
            if self.bank_receivership_qtrs.get(b, 0) > 0:
                self.bank_receivership_qtrs[b] -= 1

        fwd_rate_delta = exp_next_rate - self.policy_rate
        fwd_tax_delta = exp_next_tax_mult - self.tax_mult
        exp_hp_growth_q = sac_ar1_forecast(self.house_price_growth_history, 0.0, window=8)

        avg_r_loan = 0.5 * (self._loan_rate("BankA") + self._loan_rate("BankB"))
        cap_rate_land = max(0.015, avg_r_loan + 0.020 - 0.5 * self.expected_infl)
        self.land_price_cents = max(
            1,
            int(round(0.65 * self.land_price_cents + 0.35 * ((4.0 * self.last_avg_rent_per_parcel_cents) / cap_rate_land))),
        )
        # Note: `self.house_price_cents` is NO LONGER set by an administered formula here;
        # it emerges purely from cleared order-book transactions and DOM markdowns at the end of Step 7B.
        cleared_housing_trades: List[Tuple[float, int]] = []
        bank_switches = 0

        # 1. Quarterly Deposit Interest, Maturity-Transformed Bank Bond Coupons & Risk-Based FDIC Assessments
        gov_outlays_cents, fdic_bailout_cents = 0, 0
        tbill_interest_cents = 0
        r_tbill_spot_ann = max(0.01, self.policy_rate * 0.90)
        r_tbill_q = r_tbill_spot_ann / 4.0

        for b in self.banks:
            # Multi-year sovereign bond portfolio (~2.8yr duration: 9%/qtr rollover); mortgages reprice 10%/qtr
            self.bank_bond_yield[b] = 0.91 * self.bank_bond_yield.get(b, r_tbill_spot_ann) + 0.09 * r_tbill_spot_ann
            self.bank_mort_yield[b] = 0.90 * self.bank_mort_yield.get(b, self._mortgage_rate(b)) + 0.10 * self._mortgage_rate(b)
            b_tb = self.ledger.get(b, "tbills")
            if b_tb > 0:
                coup_b = int(round(b_tb * (self.bank_bond_yield[b] / 4.0)))
                if coup_b > 0:
                    self._ensure_treasury_tsa(coup_b)
                    self.ledger.post([
                        ("Treasury", "tsa_fed", -coup_b), ("Fed", "tsa_liab", +coup_b),
                        (b, "reserves", +coup_b), ("Fed", "reserve_liab", -coup_b),
                        (b, "bank_equity", -coup_b), ("Shareholders", "bank_equity_asset", +coup_b),
                    ])
                    gov_outlays_cents += coup_b
                    tbill_interest_cents += coup_b

            # Risk-based quarterly FDIC deposit-insurance assessment paid by each commercial bank into ("FDIC", "tsa_fed")
            dep_liab_assess = max(0, -self.ledger.get(b, "deposit_liab"))
            assess_q = int(round(dep_liab_assess * self._fdic_assessment_rate_q(b)))
            cur_eq_assess = -self.ledger.get(b, "bank_equity")
            if assess_q > 0 and cur_eq_assess > assess_q:
                self._settle_reserves(b, assess_q)
                self.ledger.post([
                    (b, "reserves", -assess_q), ("Fed", "reserve_liab", +assess_q),
                    ("FDIC", "tsa_fed", +assess_q), ("Fed", "tsa_liab", -assess_q),
                    (b, "bank_equity", +assess_q), ("Shareholders", "bank_equity_asset", -assess_q),
                ])
                self.last_fdic_assessments_cents += assess_q

        # Reimburse Treasury dollar-for-dollar for any past emergency FDIC bridge deficit
        if self.fdic_deficit_cents > 0:
            fdic_cash_now = max(0, self.ledger.get("FDIC", "tsa_fed"))
            repay_tr = min(self.fdic_deficit_cents, fdic_cash_now)
            if repay_tr > 0:
                self.ledger.post([
                    ("FDIC", "tsa_fed", -repay_tr),
                    ("Treasury", "tsa_fed", +repay_tr),
                ])
                self.fdic_deficit_cents -= repay_tr

        r_dep_by_bank = {b: self._deposit_rate(b) / 4.0 for b in self.banks}
        for c in self.citizens.values():
            c.last_gross_cents = 0
            c.renting_units = 0.0
            if c.alive:
                r_dep_q = r_dep_by_bank.get(c.bank, 0.0)
                if r_dep_q > 0:
                    dep_bal = self.ledger.get(c.hid, "deposit")
                    if dep_bal > 0:
                        int_pay = int(round(dep_bal * r_dep_q))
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

        # Commercial corporate money-market deposit interest on firm cash balances
        for f_dep_ent in self.firms.values():
            r_f_dep_q = r_dep_by_bank.get(f_dep_ent.bank, 0.0) * 0.85
            if r_f_dep_q > 0:
                f_bal = self.ledger.get(f_dep_ent.fid, "deposit")
                if f_bal > 0:
                    f_int_pay = int(round(f_bal * r_f_dep_q))
                    if f_int_pay > 0:
                        self.ledger.post([
                            (f_dep_ent.bank, "bank_equity", +f_int_pay),
                            ("Shareholders", "bank_equity_asset", -f_int_pay),
                            (f_dep_ent.bank, "deposit_liab", -f_int_pay),
                            (f_dep_ent.fid, "deposit", +f_int_pay),
                        ])

        for b in self.banks:
            fdic_bailout_cents += self._resolve_bank_if_failed(b)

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
                    old_tb = max(0, self.ledger.get(b, "tbills"))
                    self.ledger.post([
                        (b, "reserves", -buy_b_tb), ("Fed", "reserve_liab", +buy_b_tb),
                        (b, "tbills", +buy_b_tb), ("Fed", "tbills", -buy_b_tb),
                    ])
                    new_tot_tb = old_tb + buy_b_tb
                    self.bank_bond_yield[b] = (
                        (old_tb * self.bank_bond_yield[b] + buy_b_tb * r_tbill_spot_ann) / max(1, new_tot_tb)
                    )

        # Commercial banks distribute excess equity above an 11.2% + loss-buffer Basel CAR target as bank dividends
        # (strictly banned while in FDIC receivership or while system-wide FDIC deficit remains unpaid!)
        live_landlords_b = [c for c in self.citizens.values() if c.alive and c.is_landlord]
        for b in self.banks:
            if self.bank_receivership_qtrs.get(b, 0) > 0 or self.fdic_deficit_cents > 0:
                continue
            risk_assets_b = max(
                1_00,
                self.ledger.get(b, "loans") + int(0.50 * self.ledger.get(b, "mortgages")),
            )
            cur_eq_b = max(0, -self.ledger.get(b, "bank_equity"))
            loss_buf_ratio = min(0.035, 2.5 * self.bank_loss_ema.get(b, 0.0025))
            target_cap_eq = max(6_000_00, int((0.095 + loss_buf_ratio) * risk_assets_b))
            if cur_eq_b > target_cap_eq and live_landlords_b:
                b_owners = [c for c in live_landlords_b if c.bank == b] or live_landlords_b
                div_pool = int((cur_eq_b - target_cap_eq) * 0.45)
                per_owner = div_pool // len(b_owners)
                if per_owner > 10_00:
                    for bo in b_owners:
                        if bo.bank == b:
                            self.ledger.post([
                                (b, "bank_equity", +per_owner),
                                ("Shareholders", "bank_equity_asset", -per_owner),
                                (b, "deposit_liab", -per_owner),
                                (bo.hid, "deposit", +per_owner),
                            ])
                        else:
                            self._settle_reserves(b, per_owner)
                            self.ledger.post([
                                (b, "bank_equity", +per_owner),
                                ("Shareholders", "bank_equity_asset", -per_owner),
                                (b, "reserves", -per_owner),
                                (bo.bank, "reserves", +per_owner),
                                (bo.bank, "deposit_liab", -per_owner),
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
                if sum(1 for x in self.firms.values() if x.sector == f.sector) > 10:
                    if f.land_owned > 0.0 and best_sec != "FOOD":
                        # Sell or transfer farm-owned parcels so cultivated land is strictly conserved
                        if live_landlords_b:
                            ll_b = max(live_landlords_b, key=lambda x: self.ledger.get(x.hid, "deposit"))
                            sale_p = min(
                                int(round(f.land_owned * self.land_price_cents * 0.85)),
                                max(0, self.ledger.get(ll_b.hid, "deposit") - 1_000_00) // 3,
                            )
                            if sale_p > 0:
                                self._transfer(ll_b.hid, ll_b.bank, f.fid, f.bank, sale_p)
                            ll_b.land_parcels += f.land_owned
                            f.land_owned = 0.0
                        else:
                            peer_food = next((x for x in self.firms.values() if x.sector == "FOOD" and x.fid != f.fid), None)
                            if peer_food is not None:
                                peer_food.land_owned += f.land_owned
                                f.land_owned = 0.0
                            else:
                                continue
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
            unemp_in_g = sum(1 for m in masters if m.employed_at is None and m.apprentice_in is None)
            emp_rate_g = max(0.25, 1.0 - (unemp_in_g / max(1, len(masters))))
            prem = (avg_gw * emp_rate_g) / max(1.0, avg_unskilled_w)
            req_q = 8 if g in ("MEDICAL", "ENG") else 4
            teach_frac = min(0.26, max(0.03, 0.11 * (prem - 1.25))) if prem > 1.25 else 0.03
            slots = int(len(masters) * (teach_frac / 0.25) * (0.85 + 0.30 * school_quality_pre) * emp_rate_g)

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

        # 4. Labor Market: Wage-Sensitive CES Leisure Choice, Functional Public Services & Poaching
        voluntary_quits, poached_switches = 0, 0
        leisure_reducers = 0

        guild_mkt_wage: Dict[str, float] = {"UNSKILLED": avg_unskilled_w}
        for g in ("MEDICAL", "ENG", "TRADES", "WHITE_COLLAR"):
            hs = GUILD_HOME_SECTOR[g]
            guild_mkt_wage[g] = sum(f.guild_wage_cents for f in self.firms.values() if f.sector == hs) / max(
                1, sum(1 for f in self.firms.values() if f.sector == hs)
            )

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
            if goods_sat > 0.40 and runway_q > 3.2:
                w_full = int(
                    self._worker_current_wage(c)
                    if c.employed_at in self.firms
                    else guild_mkt_wage.get(c.guild, avg_unskilled_w)
                )
                w_full = max(100_00, w_full)
                net_full = w_full - self.progressive_tax(w_full, self.tax_mult)
                net_half = (w_full // 2) - self.progressive_tax(w_full // 2, self.tax_mult)
                marg_net_w = max(50_00, 2 * (net_full - net_half))
                real_net_w_ratio = marg_net_w / max(100.0, float(natural_wage_est))
                sat_idx = 0.65 * goods_sat + 0.35 * house_sat
                income_pull = 0.36 * max(0.0, sat_idx - 0.38) + 0.018 * max(0.0, runway_q - 3.2)
                # Unclamped CES substitution effect (sigma_L = 1.45): higher real after-tax wage pulls hours toward full-time
                wage_sub_mult = max(1e-4, real_net_w_ratio) ** -0.45
                leisure_demand = max(0.0, income_pull * wage_sub_mult)
                if leisure_demand >= 0.05:
                    c.work_hours_frac = round(1.0 / (1.0 + leisure_demand), 2)
                    leisure_reducers += 1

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
            w_pol = max(1, int(round(avg_unskilled_w * 1.18 * c.work_hours_frac)))
            self._gov_pay(c.hid, c.bank, w_pol)
            c.last_gross_cents += w_pol
            gov_outlays_cents += w_pol
            c.job_tenure_qtrs += 1
        for c in edu_incumbents:
            w_edu = max(1, int(round(avg_unskilled_w * 1.15 * c.work_hours_frac)))
            self._gov_pay(c.hid, c.bank, w_edu)
            c.last_gross_cents += w_edu
            gov_outlays_cents += w_edu
            c.job_tenure_qtrs += 1
        school_quality_now = min(1.0, len(edu_incumbents) / max(10.0, 20.0 * pop_scale))

        total_vacancies = 0
        target_guild_map: Dict[str, int] = {}
        target_unsk_map: Dict[str, int] = {}
        n_food_firms = max(1, sum(1 for x in self.firms.values() if x.sector == "FOOD"))
        tot_ll_land_est = sum(c.land_parcels for c in self.citizens.values() if c.alive and c.land_parcels > 0)
        leased_pf_est = tot_ll_land_est / n_food_firms
        avg_soil_est = self.average_soil_quality()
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
                    farm_p_est = f.land_owned + leased_pf_est
                    eff_land_est = max(0.25, farm_p_est * avg_soil_est)
                    leased_sh_est = leased_pf_est / max(1e-6, farm_p_est)
                    retain_est = 1.0 - 0.30 * leased_sh_est
                    num = 0.43 * retain_est * p_scale * f.price_cents * f.tfp() * infra_est * (eff_land_est ** 0.30) * (k_comp ** 0.27)
                    l_opt = int((num / max(1.0, q_cost)) ** (1.0 / 0.57))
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
                elif tier_guild == "UNSKILLED":
                    # Long-unemployed guild workers (>=2q out of guild) accept unskilled fallback jobs over UI
                    for alt_g in ("TRADES", "WHITE_COLLAR", "ENG", "MEDICAL"):
                        alt_pool = pool_by_guild[alt_g]
                        idx_alt = next((i for i, x in enumerate(alt_pool) if x.qtrs_out_of_guild >= 2), None)
                        if idx_alt is not None and self.rng.random() < 0.55:
                            hired = alt_pool.pop(idx_alt)
                            break
                if hired is None and employed_by_guild[tier_guild]:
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

        p_mach_est = min((f.price_cents for f in self.firms.values() if f.sector == "MACHINERY"), default=175_00)
        p_struct_est = max(1, int(round(p_con_est / 6.5)))
        unfilled_vacancies = 0
        for f in sorted(self.firms.values(), key=lambda x: x.guild_wage_cents + x.unskilled_wage_cents, reverse=True):
            cur_debt = -self.ledger.get(f.fid, "loan_liab")
            if cur_debt == 0 and self.rng.random() < 0.25:
                chosen_b = self._choose_bank_logit(beta_rate=45.0, use_mortgage=False)
                if chosen_b != f.bank:
                    f.bank = self._switch_entity_bank(f.fid, f.bank, chosen_b)
                    bank_switches += 1
            collat_val = int(round(f.structures * p_struct_est + f.machinery * p_mach_est + f.land_owned * self.land_price_cents))
            ltv_lim_wc = (
                0.42
                if (self._bank_car(f.bank) < 0.095 or self.bank_receivership_qtrs.get(f.bank, 0) > 0)
                else 0.65
            )
            max_wc_debt = int(collat_val * ltv_lim_wc)
            min_wc_car = 0.092 if self.bank_receivership_qtrs.get(f.bank, 0) > 0 else 0.082
            is_zombie_borrower = (f.illiquid_streak >= 1) or (f.age_qtrs >= 6 and f.expected_roi < -0.10)
            need_pay = target_guild_map[f.fid] * f.guild_wage_cents + target_unsk_map[f.fid] * f.unskilled_wage_cents
            cash = self.ledger.get(f.fid, "deposit")
            if (not is_zombie_borrower) and need_pay > cash and cur_debt < max_wc_debt and self._bank_car(f.bank) > min_wc_car:
                self._create_loan(f.bank, f.fid, min(need_pay - cash, max_wc_debt - cur_debt))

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
                w_pay = max(1, int(round(base_w_pay * w.work_hours_frac)))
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
        firm_b2b_cost = {fid: 0 for fid in self.firms}
        firm_out_units = {fid: 0.0 for fid in self.firms}
        landlords = [c for c in self.citizens.values() if c.alive and (c.is_landlord or c.land_parcels > 0)]
        food_firms = [f for f in self.firms.values() if f.sector == "FOOD"]
        tot_ll_land = sum(c.land_parcels for c in landlords)
        leased_per_farm = tot_ll_land / max(1, len(food_firms))
        avg_soil_q = self.average_soil_quality()
        total_land_rent_cents = 0

        energy_firms = [f for f in self.firms.values() if f.sector == "ENERGY"]
        raw_firms = [f for f in self.firms.values() if f.sector == "RAW_MAT"]
        fin_firms = [f for f in self.firms.values() if f.sector == "FINANCE_BIZ"]
        infra_mult = (self.public_infra / 500.0) ** 0.10

        for f in sorted(self.firms.values(), key=lambda x: {"RAW_MAT": 0, "ENERGY": 1, "FINANCE_BIZ": 2}.get(x.sector, 3)):
            in_util = 1.0
            if f.sector not in ("RAW_MAT", "ENERGY") and energy_firms:
                req_e = 0.10 * f.machinery
                got_e = 0.0
                for ef in self._logit_order_firms(energy_firms, beta=6.5, k_sample=4):
                    if req_e - got_e <= 1e-4:
                        break
                    qe = min(req_e - got_e, ef.inventory, self.ledger.get(f.fid, "deposit") / max(1, ef.price_cents))
                    ce = int(round(qe * ef.price_cents))
                    if ce > 0 and self._transfer(f.fid, f.bank, ef.fid, ef.bank, ce):
                        ef.inventory -= qe
                        firm_rev[ef.fid] += ce
                        units_sold[ef.fid] += qe
                        firm_b2b_cost[f.fid] += ce
                        got_e += qe
                in_util = max(0.40, min(1.0, got_e / max(0.01, req_e)))

            if f.sector in ("CONSTRUCTION", "MACHINERY") and raw_firms:
                req_r = 0.15 * f.machinery
                got_r = 0.0
                for rf in self._logit_order_firms(raw_firms, beta=6.5, k_sample=4):
                    if req_r - got_r <= 1e-4:
                        break
                    qr = min(req_r - got_r, rf.inventory, self.ledger.get(f.fid, "deposit") / max(1, rf.price_cents))
                    cr = int(round(qr * rf.price_cents))
                    if cr > 0 and self._transfer(f.fid, f.bank, rf.fid, rf.bank, cr):
                        rf.inventory -= qr
                        firm_rev[rf.fid] += cr
                        units_sold[rf.fid] += qr
                        firm_b2b_cost[f.fid] += cr
                        got_r += qr

            if f.sector != "FINANCE_BIZ" and fin_firms and len(f.workers) >= 2:
                fin_ord = self._logit_order_firms(fin_firms, beta=6.0, k_sample=4)
                if fin_ord:
                    ff = fin_ord[0]
                    qf = min(0.35, ff.inventory, (self.ledger.get(f.fid, "deposit") // 8) / max(1, ff.price_cents))
                    cf_cost = int(round(qf * ff.price_cents))
                    if cf_cost > 0 and self._transfer(f.fid, f.bank, ff.fid, ff.bank, cf_cost):
                        ff.inventory -= qf
                        firm_rev[ff.fid] += cf_cost
                        units_sold[ff.fid] += qf
                        firm_b2b_cost[f.fid] += cf_cost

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
                    farm_parcels = f.land_owned + leased_per_farm
                    eff_farm_land = max(0.25, farm_parcels * avg_soil_q)
                    out = p_scale * f.tfp() * infra_mult * (eff_farm_land ** 0.30) * ((eff_l * in_util) ** 0.43) * (k_comp ** 0.27)
                    f.inventory += out
                    firm_out_units[f.fid] = out
                    leased_frac = leased_per_farm / max(1e-6, farm_parcels)
                    rent_due = min(
                        self.ledger.get(f.fid, "deposit") // 2,
                        int(round(0.30 * leased_frac * out * f.price_cents)),
                    )
                    if rent_due > 0 and landlords:
                        ll = landlords[(int(f.fid[1:]) * 2654435761) % len(landlords)]
                        if self._transfer(f.fid, f.bank, ll.hid, ll.bank, rent_due):
                            ll.last_gross_cents += rent_due
                            total_land_rent_cents += rent_due
                            firm_b2b_cost[f.fid] += rent_due
                elif f.sector == "MEDICINE":
                    out = p_scale * (f.tfp() ** 0.25) * ((eff_l * in_util) ** 0.75) * (k_comp ** 0.25)
                    f.inventory += out
                    firm_out_units[f.fid] = out
                else:
                    out = p_scale * f.tfp() * infra_mult * ((eff_l * in_util) ** 0.70) * (k_comp ** 0.30)
                    f.inventory += out
                    firm_out_units[f.fid] = out

            f.structures *= (1.0 - DEPR_STRUCT)
            f.machinery *= (1.0 - DEPR_MACH)

        if total_land_rent_cents > 0 and tot_ll_land > 1e-4:
            self.last_avg_rent_per_parcel_cents = max(1, int(round(total_land_rent_cents / tot_ll_land)))

        def gov_buy_sector(sec: str, want_u: float, max_sec_share: float = 0.35) -> float:
            nonlocal gov_outlays_cents
            sec_cands = [f for f in self.firms.values() if f.sector == sec and f.inventory > 0.05]
            sec_firms = self._logit_order_firms(sec_cands, beta=6.0, k_sample=8, include_tail=True)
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

        # 6. Pensions, Tax & Mortgage Servicing (Owner-Occupier & Leveraged BTL REO Foreclosures!)
        tax_rev_cents, foreclosures, btl_foreclosures = 0, 0, 0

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
                is_btl_borrower = c.is_landlord or getattr(c, "rental_housing_stock", 0.0) > 0.25
                base_m_yield = self.bank_mort_yield.get(c.bank, self._mortgage_rate(c.bank))
                r_m = (base_m_yield + (0.004 if is_btl_borrower else 0.0)) / 4.0
                m_int = int(round(mort_debt * r_m))
                m_prin = min(mort_debt, max(1_00, mort_debt // (120 if is_btl_borrower else 80)))
                tot_collat_u = c.housing_stock + getattr(c, "rental_housing_stock", 0.0)
                house_mkt_val = int(tot_collat_u * self.house_price_cents)

                # Redeem sovereign T-bills before missing a mortgage payment
                c_dep_m = self.ledger.get(c.hid, "deposit")
                c_tb_m = self.ledger.get(c.hid, "tbills")
                if c_dep_m < m_int + m_prin and c_tb_m > 0:
                    self._redeem_citizen_tbills(c.hid, min(c_tb_m, (m_int + m_prin) - c_dep_m + 200_00))
                    c_dep_m = self.ledger.get(c.hid, "deposit")

                if c_dep_m >= m_int + m_prin:
                    self.ledger.post([
                        (c.hid, "deposit", -(m_int + m_prin)),
                        (c.bank, "deposit_liab", +(m_int + m_prin)),
                        (c.bank, "mortgages", -m_prin),
                        (c.hid, "mortgage_liab", +m_prin),
                        (c.bank, "bank_equity", -m_int),
                        ("Shareholders", "bank_equity_asset", +m_int),
                    ])
                else:
                    # Apply available cash toward interest before testing default
                    if c_dep_m > 0 and m_int > 0:
                        part_int = min(c_dep_m, m_int)
                        self.ledger.post([
                            (c.hid, "deposit", -part_int),
                            (c.bank, "deposit_liab", +part_int),
                            (c.bank, "bank_equity", -part_int),
                            ("Shareholders", "bank_equity_asset", +part_int),
                        ])
                        c_dep_m -= part_int

                    owner_default = (not is_btl_borrower) and (mort_debt > int(1.12 * house_mkt_val)) and (c.employed_at is None)
                    btl_default = is_btl_borrower and (
                        mort_debt > int(0.95 * house_mkt_val)
                        or (c_dep_m == 0 and mort_debt > int(0.68 * house_mkt_val))
                    )
                    if owner_default or btl_default:
                        if is_btl_borrower and getattr(c, "rental_housing_stock", 0.0) > 0.10:
                            seized_units = c.rental_housing_stock
                            c.rental_housing_stock = 0.0
                            btl_foreclosures += 1
                        else:
                            seized_units = c.housing_stock
                            c.housing_stock = 0.0
                        c.listed_dom_qtrs = 0
                        c.listed_ask_unit_cents = 0

                        reo_cands = [x for x in landlords if x.hid != c.hid and x.alive]
                        if reo_cands and seized_units > 0.05:
                            reo_buyer = max(reo_cands, key=lambda x: self.ledger.get(x.hid, "deposit"))
                            reo_price = min(
                                int(seized_units * self.house_price_cents * 0.78),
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
                                reo_unit_p = max(1, int(round(reo_price / seized_units)))
                                cleared_housing_trades.append((seized_units, reo_unit_p))
                            reo_buyer.rental_housing_stock += seized_units

                        rem_m_wo = -self.ledger.get(c.hid, "mortgage_liab")
                        # For BTL landlords who still retain their primary residence, only write off debt above 65% of remaining house
                        keep_debt = int(0.65 * c.housing_stock * self.house_price_cents) if c.housing_stock >= 0.50 else 0
                        target_wo = max(0, rem_m_wo - keep_debt)
                        if target_wo > 0:
                            fdic_bailout_cents += self._write_off_bank_claim(
                                c.bank, c.hid, "mortgages", "mortgage_liab", target_wo
                            )
                        foreclosures += 1

        # 7. Order-Book Housing Ask Prices & DOM Markdowns, Rent-vs.-Buy Check & Stone-Geary / CES Allocation
        sec_pool = {
            s: [f for f in self.firms.values() if f.sector == s and f.inventory > 0.05]
            for s in SECTORS
        }

        def _sec_mkt_price(sec: str) -> int:
            pool_s = sec_pool[sec]
            if not pool_s:
                all_s = [f for f in self.firms.values() if f.sector == sec]
                if all_s:
                    return max(1, int(round(sum(f.price_cents for f in all_s) / len(all_s))))
                return SECTOR_INIT_PRICE_CENTS[sec]
            tot_w = sum(0.5 + min(10.0, f.inventory) for f in pool_s)
            return max(1, int(round(sum(f.price_cents * (0.5 + min(10.0, f.inventory)) for f in pool_s) / tot_w)))

        def buy_sec(hh: CitizenV5, sec: str, want: float, budget: int, include_tail: bool = False) -> float:
            if want <= 1e-4 or budget <= 0:
                return 0.0
            got = 0.0
            ordered = self._logit_order_firms(
                sec_pool[sec],
                beta=6.5,
                k_sample=7 if include_tail else 4,
                include_tail=include_tail,
            )
            for s_firm in ordered:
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

        p_food = _sec_mkt_price("FOOD")
        p_energy = _sec_mkt_price("ENERGY")
        p_tex = _sec_mkt_price("TEXTILES")
        p_con = _sec_mkt_price("CONSTRUCTION")
        p_lux = _sec_mkt_price("LUXURY")
        p_fin = _sec_mkt_price("FINANCE_BIZ")
        p_lux_used = max(1, int(round(p_lux * 0.65)))
        natural_wage_cents = int(round(1.45 * p_food + 1.45 * DEPR_WARDROBE * p_tex + self.rent_price_cents * 0.85))

        rental_providers: List[List[Any]] = []
        total_rental_supply = 0.0
        for ll in landlords:
            ll.rental_housing_stock = getattr(ll, "rental_housing_stock", 0.0) * (1.0 - DEPR_HOUSING)
            if ll.rental_housing_stock > 0.05:
                rental_providers.append([ll, ll.rental_housing_stock])
                total_rental_supply += ll.rental_housing_stock

        # Build decentralized whole-home order book with persistent individual ask prices & quarters-on-market markdowns
        whole_home_listings: List[Dict[str, Any]] = []
        spare_room_rental_supply = 0.0
        used_lux_sellers: List[List[Any]] = []
        btl_fire_sale_listings = 0

        for c in self.citizens.values():
            if not c.alive:
                continue
            c_tb_pre = self.ledger.get(c.hid, "tbills")
            if c_tb_pre > 0 and self.ledger.get(c.hid, "deposit") < int(0.85 * natural_wage_cents):
                self._redeem_citizen_tbills(c.hid, min(c_tb_pre, int(1.5 * natural_wage_cents)))
            c.housing_stock *= (1.0 - DEPR_HOUSING)
            c.extra_whole_homes = [h * (1.0 - DEPR_HOUSING) for h in c.extra_whole_homes if h * (1.0 - DEPR_HOUSING) >= 0.25]
            c.luxury_goods_stock *= (1.0 - DEPR_LUXURY)
            c.last_luxury_service_u = 0.0

            has_active_listing = False
            cur_dep_c = self.ledger.get(c.hid, "deposit")
            cur_mort_c = -self.ledger.get(c.hid, "mortgage_liab")

            # A. Leveraged BTL landlords under ICR squeeze or negative leverage carry actively deleverage via fire-sale listing
            if c.is_landlord and c.rental_housing_stock >= 1.15 and cur_mort_c > int(0.35 * self.house_price_cents):
                btl_r_now = self._mortgage_rate(c.bank) + 0.004
                q_btl_serv = int(round(cur_mort_c * (btl_r_now / 4.0 + 1.0 / 120.0)))
                est_q_rent = int(round(c.rental_housing_stock * self.rent_price_cents * 0.88))
                est_net_yield = (4.0 * self.rent_price_cents * 0.88) / max(100, self.house_price_cents) - 4.0 * DEPR_HOUSING
                neg_carry_squeeze = btl_r_now > max(0.085, est_net_yield + 0.035)
                is_squeezed = (
                    neg_carry_squeeze
                    or (q_btl_serv > int(est_q_rent * 1.05) and cur_dep_c < 3 * q_btl_serv)
                    or cur_mort_c > int(0.78 * (c.housing_stock + c.rental_housing_stock) * self.house_price_cents)
                )
                if is_squeezed:
                    has_active_listing = True
                    if c.listed_dom_qtrs <= 0 or c.listed_ask_unit_cents <= 0:
                        c.listed_dom_qtrs = 1
                        c.listed_ask_unit_cents = max(1, int(round(self.house_price_cents * self.rng.uniform(0.87, 0.94))))
                    else:
                        c.listed_dom_qtrs += 1
                        c.listed_ask_unit_cents = max(1, int(round(c.listed_ask_unit_cents * 0.935)))
                    whole_home_listings.append({
                        "seller": c,
                        "kind": "btl_deleverage",
                        "units": 1.0,
                        "unit_ask_cents": c.listed_ask_unit_cents,
                        "dom_qtrs": c.listed_dom_qtrs,
                        "active": True,
                    })
                    btl_fire_sale_listings += 1

            # B. Distinct inherited / trade-up extra whole houses listed intact with persistent DOM markdowns
            valid_extras = [eh for eh in c.extra_whole_homes if eh >= 0.75]
            if valid_extras and not has_active_listing:
                has_active_listing = True
                if c.listed_dom_qtrs <= 0 or c.listed_ask_unit_cents <= 0:
                    c.listed_dom_qtrs = 1
                    c.listed_ask_unit_cents = max(1, int(round(self.house_price_cents * self.rng.uniform(0.98, 1.06))))
                else:
                    c.listed_dom_qtrs += 1
                    md = 0.940 if cur_dep_c < natural_wage_cents else 0.968
                    c.listed_ask_unit_cents = max(1, int(round(c.listed_ask_unit_cents * md)))
                for eh in valid_extras:
                    whole_home_listings.append({
                        "seller": c,
                        "kind": "extra",
                        "units": eh,
                        "unit_ask_cents": c.listed_ask_unit_cents,
                        "dom_qtrs": c.listed_dom_qtrs,
                        "active": True,
                    })

            # C. Empty-nesters either (1) list their WHOLE large home for downsizing, OR (2) rent out spare rooms/ADUs
            if not c.is_landlord and c.housing_stock >= 1.45:
                fam_eq_pre = 1.0 + 0.45 * len(c.dependents_qtrs)
                des_pre = self._desired_home_units(c, fam_eq_pre, natural_wage_cents)
                spare_u = c.housing_stock - max(1.0, des_pre)
                if len(c.dependents_qtrs) == 0 and spare_u >= 0.35:
                    wants_whole_downsize = (
                        (c.retired or c.employed_at is None)
                        and cur_dep_c < 4 * natural_wage_cents
                        and cur_mort_c < int(0.65 * c.housing_stock * self.house_price_cents)
                    )
                    if wants_whole_downsize and not has_active_listing:
                        has_active_listing = True
                        if c.listed_dom_qtrs <= 0 or c.listed_ask_unit_cents <= 0:
                            c.listed_dom_qtrs = 1
                            c.listed_ask_unit_cents = max(1, int(round(self.house_price_cents * self.rng.uniform(0.98, 1.07))))
                        else:
                            c.listed_dom_qtrs += 1
                            md_d = 0.945 if cur_dep_c < natural_wage_cents else 0.968
                            c.listed_ask_unit_cents = max(1, int(round(c.listed_ask_unit_cents * md_d)))
                        whole_home_listings.append({
                            "seller": c,
                            "kind": "primary_downsize",
                            "units": c.housing_stock,
                            "unit_ask_cents": c.listed_ask_unit_cents,
                            "dom_qtrs": c.listed_dom_qtrs,
                            "active": True,
                        })
                    elif spare_u >= 0.40:
                        rentable_wing = min(1.25, round(spare_u, 2))
                        rental_providers.append([c, rentable_wing])
                        total_rental_supply += rentable_wing
                        spare_room_rental_supply += rentable_wing

            if not has_active_listing:
                c.listed_dom_qtrs = 0
                c.listed_ask_unit_cents = 0

            if c.luxury_goods_stock > 0.35 and cur_dep_c < int(0.60 * natural_wage_cents):
                used_lux_sellers.append([c, round(c.luxury_goods_stock * 0.25, 3)])

        # Order resale listings by imperfect-information noisy ask price so cheaper/marked-down homes clear first
        whole_home_listings.sort(key=lambda lst: lst["unit_ask_cents"] * self.rng.uniform(0.97, 1.03))

        coresident_load: Dict[str, float] = {}
        for c in self.citizens.values():
            pid = getattr(c, "living_with_parent_id", None)
            if c.alive and pid:
                coresident_load[pid] = coresident_load.get(pid, 0.0) + 0.65

        med_frontier_tfp = 1.0 + self.intra_frontier["MEDICINE"] + self.pub_cross_base["MEDICINE"]
        ces_cons_shares: List[float] = []

        births, deaths, new_mortgages, first_time_buyers = 0, 0, 0, 0
        rent_vs_buy_deferrals = 0
        co_residing_adults, active_tenants = 0, 0
        total_rental_units_leased = 0.0
        resale_units_traded = 0.0
        whole_homes_resold, luxury_home_upgrades = 0, 0
        used_lux_traded_u, total_lux_serv_u = 0.0, 0.0
        pub_health_shield = math.exp(-0.38 * got_pub_med)
        epidem = (0.035 * pub_health_shield) if self.rng.random() < 0.08 else 0.0

        # Precompute normalized relative prices for simultaneous Stone-Geary / CES allocation (sigma = 1.55 -> 1 - sigma = -0.55)
        rp_food = max(1e-6, p_food / float(SECTOR_INIT_PRICE_CENTS["FOOD"]))
        rp_energy = max(1e-6, p_energy / float(SECTOR_INIT_PRICE_CENTS["ENERGY"]))
        rp_tex = max(1e-6, p_tex / float(SECTOR_INIT_PRICE_CENTS["TEXTILES"]))
        rp_lux = max(1e-6, p_lux / float(SECTOR_INIT_PRICE_CENTS["LUXURY"]))
        rp_lux_used = max(1e-6, p_lux_used / float(SECTOR_INIT_PRICE_CENTS["LUXURY"]))
        rp_fin = max(1e-6, p_fin / float(SECTOR_INIT_PRICE_CENTS["FINANCE_BIZ"]))
        fwd_real_r = (0.55 * self._deposit_rate() + 0.45 * max(0.0, exp_next_rate - 0.015)) - self.expected_infl
        rp_save = math.exp(-3.2 * fwd_real_r)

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

            # Single-Pass Stone-Geary Subsistence + Simultaneous CES Supernumerary Allocation (sigma = 1.55)
            sub_food_u = 0.78 * fam_eq
            sub_en_u = 0.17 * fam_eq
            sub_tex_u = max(0.0, 0.75 * fam_eq - c.wardrobe_stock)
            sub_goods_cost = int(round(sub_food_u * p_food + sub_en_u * p_energy + sub_tex_u * p_tex))
            est_shelter_sub = 0 if c.housing_stock >= 0.20 else int(round(0.80 * fam_eq * self.rent_price_cents))
            min_prec_floor = int(0.70 * natural_wage_cents)

            cur_dep_init = self.ledger.get(hid, "deposit")
            # Supernumerary spendable flow = quarterly disposable income above subsistence + 16% quarterly wealth effect above buffer
            flow_super = max(0, c.last_net_cents - sub_goods_cost - est_shelter_sub)
            wealth_super = int(0.16 * max(0, cur_dep_init - sub_goods_cost - est_shelter_sub - int(1.65 * natural_wage_cents)))
            max_liquid_avail = max(0, cur_dep_init - sub_goods_cost - est_shelter_sub - min_prec_floor)
            pre_super_cash = min(max_liquid_avail, flow_super + wealth_super)
            ces_extra_food_bgt, ces_extra_en_bgt, ces_extra_tex_bgt = 0, 0, 0
            ces_lu_bgt, ces_ln_bgt, ces_sl_bgt, ces_sf_bgt = 0, 0, 0, 0
            sat_goods_max = 4.20 * fam_eq

            if pre_super_cash > 15_00:
                disp_ratio = (pre_super_cash + max(0, cur_dep_init - min_prec_floor) * 0.25) / max(100.0, 1.4 * natural_wage_cents)
                dur_gap_frac = max(0.0, 1.0 - (c.luxury_goods_stock / sat_goods_max))

                w_food_ex = 0.22
                w_energy_ex = 0.10
                w_tex_ex = 0.24 * max(0.0, 1.25 - ((c.wardrobe_stock + sub_tex_u) / fam_eq))
                used_pref = max(0.12, 1.0 - 0.28 * min(2.5, disp_ratio))
                w_lux_used = (0.48 * dur_gap_frac * used_pref) if used_lux_sellers else 0.0
                w_lux_new = 0.72 * dur_gap_frac * (0.55 + 0.45 * min(1.5, disp_ratio))
                w_serv_lux = 0.40 * (1.0 - math.exp(-0.85 * disp_ratio))
                w_serv_fin = 0.33 * (1.0 - math.exp(-0.85 * disp_ratio))

                runway_now = cur_dep_init / max(100.0, float(natural_wage_cents))
                prec_motive = 0.75 / (1.0 + 0.45 * runway_now)
                if c.housing_stock < 0.20 and c.employed_at is not None:
                    target_dp = 0.22 * max(1.0, fam_eq) * self.house_price_cents
                    dp_progress = min(1.2, cur_dep_init / max(100.0, target_dp))
                    dp_motive = 1.25 * max(0.0, 1.08 - 0.78 * dp_progress)
                else:
                    dp_motive = 0.0
                hank_fwd_motive = (
                    8.0 * policy_vol
                    + 2.0 * max(0.0, fwd_tax_delta)
                    + 1.2 * max(0.0, ann_tax_jump)
                    + 4.0 * max(0.0, fwd_rate_delta)
                )
                w_save = max(0.30, 0.42 + prec_motive + dp_motive + hank_fwd_motive)

                t_food = w_food_ex * (rp_food ** -0.55)
                t_en = w_energy_ex * (rp_energy ** -0.55)
                t_tex = w_tex_ex * (rp_tex ** -0.55)
                t_lu = w_lux_used * (rp_lux_used ** -0.55)
                t_ln = w_lux_new * (rp_lux ** -0.55)
                t_sl = w_serv_lux * (rp_lux ** -0.55)
                t_sf = w_serv_fin * (rp_fin ** -0.55)
                t_sv = w_save * (rp_save ** -0.55)
                tot_ces = max(1e-9, t_food + t_en + t_tex + t_lu + t_ln + t_sl + t_sf + t_sv)
                ces_cons_shares.append(1.0 - (t_sv / tot_ces))

                ces_extra_food_bgt = int(pre_super_cash * (t_food / tot_ces))
                ces_extra_en_bgt = int(pre_super_cash * (t_en / tot_ces))
                ces_extra_tex_bgt = int(pre_super_cash * (t_tex / tot_ces))
                ces_lu_bgt = int(pre_super_cash * (t_lu / tot_ces))
                ces_ln_bgt = int(pre_super_cash * (t_ln / tot_ces))
                ces_sl_bgt = int(pre_super_cash * (t_sl / tot_ces))
                ces_sf_bgt = int(pre_super_cash * (t_sf / tot_ces))

            # Execute unified (subsistence + CES above-subsistence) FOOD, ENERGY, and TEXTILES in one pass each
            want_food_tot = sub_food_u + min(0.26 * fam_eq, ces_extra_food_bgt / max(100, p_food))
            bgt_food_tot = min(cur_dep_init, int(round(sub_food_u * p_food * 1.25)) + ces_extra_food_bgt)
            if cur_dep_init <= int(round(sub_food_u * p_food * 1.25)):
                bgt_food_tot = cur_dep_init
            eaten = buy_sec(c, "FOOD", want_food_tot, bgt_food_tot)
            c.nutrition = min(1.0, eaten / (0.94 * fam_eq))

            want_en_tot = sub_en_u + min(0.10 * fam_eq, ces_extra_en_bgt / max(100, p_energy))
            bgt_en_tot = min(self.ledger.get(hid, "deposit") // 3, int(round(sub_en_u * p_energy * 1.25)) + ces_extra_en_bgt)
            buy_sec(c, "ENERGY", want_en_tot, bgt_en_tot)

            want_tex_tot = sub_tex_u + min(max(0.0, 1.15 * fam_eq - (c.wardrobe_stock + sub_tex_u)), ces_extra_tex_bgt / max(100, p_tex))
            if want_tex_tot > 0.01:
                bgt_tex_tot = min(self.ledger.get(hid, "deposit") // 3, int(round(sub_tex_u * p_tex * 1.25)) + ces_extra_tex_bgt)
                c.wardrobe_stock += buy_sec(c, "TEXTILES", want_tex_tot, bgt_tex_tot)

            # Tier 1: Housing Tenure Ladder with Rent-vs.-Buy User-Cost Check & Forward-Guidance Rate-Lock
            effective_shelter = c.housing_stock
            if c.housing_stock < 0.20:
                if self.ledger.get(hid, "loan_liab") == 0 and self.ledger.get(hid, "mortgage_liab") == 0 and self.rng.random() < 0.30:
                    chosen_mb = self._choose_bank_logit(beta_rate=45.0, use_mortgage=True)
                    if chosen_mb != c.bank:
                        c.bank = self._switch_entity_bank(hid, c.bank, chosen_mb)
                        bank_switches += 1

                target_first_home = max(self.MIN_FIRST_HOME_UNITS, fam_eq)
                matching_resale = next(
                    (
                        lst for lst in whole_home_listings
                        if lst["active"]
                        and lst["seller"].alive
                        and lst["seller"].hid != hid
                        and 0.85 * target_first_home <= lst["units"] <= 1.45 * target_first_home
                    ),
                    None,
                )
                total_const_avail = sum(f.inventory for f in sec_pool["CONSTRUCTION"])
                buy_units_plan = matching_resale["units"] if matching_resale is not None else target_first_home
                acq_unit_p = int(matching_resale["unit_ask_cents"]) if matching_resale is not None else p_con
                can_supply_lump = (matching_resale is not None) or (total_const_avail >= target_first_home)

                # Rent-vs.-Buy User-Cost Arbitrage + HANK Forward-Guidance Front-Running
                # Compare net financial user cost + net owner maintenance against market rent * ownership security premium
                spot_m_r = self._mortgage_rate(c.bank)
                lock_m_r = max(0.01, spot_m_r - 0.30 * max(0.0, min(0.04, ann_rate_jump)))
                fwd_lock_urgency = 0.65 * fwd_rate_delta
                q_user_cost_unit = acq_unit_p * max(
                    0.004,
                    (lock_m_r - fwd_lock_urgency) / 4.0 + 0.55 * DEPR_HOUSING - 0.45 * exp_hp_growth_q,
                )
                wealth_cush = self.ledger.get(hid, "deposit") / max(100.0, float(acq_unit_p))
                own_sec_mult = 1.36 + min(0.28, 0.10 * max(0.0, wealth_cush - 0.45))
                rent_vs_buy_ok = q_user_cost_unit <= self.rent_price_cents * own_sec_mult

                approved, cash_down, mort_draw = (False, 0, 0)
                if can_supply_lump:
                    approved, cash_down, mort_draw = self._underwrite_first_home_purchase(
                        c, buy_units_plan, acq_unit_p, subsistence_buf_cents=int(0.8 * natural_wage_cents)
                    )
                    if approved and not rent_vs_buy_ok:
                        approved = False
                        rent_vs_buy_deferrals += 1

                if approved:
                    actual_mort_draw = 0
                    if mort_draw > 0:
                        actual_mort_draw = self._create_mortgage(c.bank, hid, mort_draw)
                        if actual_mort_draw > 0:
                            new_mortgages += 1
                    purchase_budget = cash_down + actual_mort_draw
                    bought_u = 0.0

                    if actual_mort_draw >= mort_draw:
                        if matching_resale is not None:
                            bought_u = self._buy_whole_resale_listing(
                                c, matching_resale, whole_home_listings, purchase_budget, p_con, buy_sec, cleared_housing_trades
                            )
                            if bought_u > 0.0:
                                resale_units_traded += bought_u
                                whole_homes_resold += 1

                        if bought_u == 0.0 and total_const_avail >= target_first_home and purchase_budget > 0:
                            bought_u = buy_sec(c, "CONSTRUCTION", target_first_home, purchase_budget, include_tail=True)
                            if bought_u > 0.0:
                                cleared_housing_trades.append((bought_u, p_con))

                    if bought_u > 0.0:
                        c.housing_stock += bought_u
                        c.living_with_parent_id = None
                        effective_shelter = c.housing_stock
                        first_time_buyers += 1
                    elif actual_mort_draw > 0:
                        self.ledger.post([
                            (c.hid, "deposit", -actual_mort_draw), (c.bank, "deposit_liab", +actual_mort_draw),
                            (c.bank, "mortgages", -actual_mort_draw), (c.hid, "mortgage_liab", +actual_mort_draw),
                        ])
                        new_mortgages -= 1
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
                        lux_unit_ask = int(lux_listing["unit_ask_cents"])
                        lux_cost = int(round(lux_listing["units"] * lux_unit_ask))
                        m_draw_up = 0
                        if c.employed_at is not None and self._bank_car(c.bank) > 0.082:
                            m_draw_up = self._calc_mortgage_draw(hid, lux_listing["units"] - c.housing_stock, lux_unit_ask)
                        avail_up_cash = max(0, self.ledger.get(hid, "deposit") - natural_wage_cents)
                        if avail_up_cash + m_draw_up >= lux_cost:
                            actual_m_draw_up = 0
                            if m_draw_up > 0:
                                actual_m_draw_up = self._create_mortgage(c.bank, hid, m_draw_up)
                                if actual_m_draw_up > 0:
                                    new_mortgages += 1
                            got_lux_home = (
                                self._buy_whole_resale_listing(
                                    c, lux_listing, whole_home_listings, avail_up_cash + actual_m_draw_up, p_con, buy_sec, cleared_housing_trades
                                )
                                if avail_up_cash + actual_m_draw_up >= lux_cost
                                else 0.0
                            )
                            if got_lux_home > 0.0:
                                old_whole_home = c.housing_stock
                                c.housing_stock = got_lux_home
                                if old_whole_home >= 0.80:
                                    c.extra_whole_homes.append(old_whole_home)
                                    c.listed_dom_qtrs = 1
                                    c.listed_ask_unit_cents = max(1, int(round(self.house_price_cents * 1.02)))
                                    whole_home_listings.append({
                                        "seller": c,
                                        "kind": "extra",
                                        "units": old_whole_home,
                                        "unit_ask_cents": c.listed_ask_unit_cents,
                                        "dom_qtrs": 1,
                                        "active": True,
                                    })
                                resale_units_traded += got_lux_home
                                whole_homes_resold += 1
                                luxury_home_upgrades += 1
                                traded_up_whole = True
                            elif actual_m_draw_up > 0:
                                self.ledger.post([
                                    (c.hid, "deposit", -actual_m_draw_up), (c.bank, "deposit_liab", +actual_m_draw_up),
                                    (c.bank, "mortgages", -actual_m_draw_up), (c.hid, "mortgage_liab", +actual_m_draw_up),
                                ])
                                new_mortgages -= 1

                if not traded_up_whole and house_gap > 0.01:
                    if house_gap >= 0.45 and c.employed_at is not None and self._bank_car(c.bank) > 0.082:
                        m_draw = self._calc_mortgage_draw(hid, house_gap, p_con)
                        if m_draw > 0 and self._create_mortgage(c.bank, hid, m_draw) > 0:
                            new_mortgages += 1
                    added_u = buy_sec(c, "CONSTRUCTION", house_gap, int(self.ledger.get(hid, "deposit") * 0.40), include_tail=(house_gap >= 0.5))
                    if added_u >= 0.90:
                        cleared_housing_trades.append((added_u, p_con))
                    if added_u >= 0.45 and c.housing_stock + added_u >= 1.65:
                        luxury_home_upgrades += 1
                    c.housing_stock += added_u
                effective_shelter = c.housing_stock

            # Acute Health Shock & Medical Necessity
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

            # Tier 2: Execute CES-Allocated Durable Luxury (Used vs. New) & Services vs. Savings
            new_dur_lux_u = 0.0
            cur_dep_sup = self.ledger.get(hid, "deposit")
            rem_cap = max(0, cur_dep_sup - min_prec_floor)
            if c.nutrition >= 0.80 and rem_cap > 0 and (ces_lu_bgt + ces_ln_bgt + ces_sl_bgt + ces_sf_bgt) > 0:
                tot_lux_plan = max(1, ces_lu_bgt + ces_ln_bgt + ces_sl_bgt + ces_sf_bgt)
                scale_rem = min(1.0, rem_cap / float(tot_lux_plan))
                b_lu = int(ces_lu_bgt * scale_rem)
                max_dur_add = min(1.30, max(0.0, sat_goods_max - c.luxury_goods_stock))
                got_used_u = 0.0
                if b_lu > 0 and max_dur_add > 0.01 and used_lux_sellers:
                    while max_dur_add - got_used_u > 1e-3 and used_lux_sellers and b_lu > 0:
                        ul_seller, av_ul = used_lux_sellers[0]
                        if not ul_seller.alive or ul_seller.hid == hid or ul_seller.luxury_goods_stock <= 0.02:
                            used_lux_sellers.pop(0)
                            continue
                        qu = min(max_dur_add - got_used_u, av_ul, ul_seller.luxury_goods_stock, b_lu / max(100, p_lux_used))
                        cu = int(round(qu * p_lux_used))
                        if cu <= 0 or not self._transfer(hid, c.bank, ul_seller.hid, ul_seller.bank, cu):
                            break
                        ul_seller.luxury_goods_stock = max(0.0, ul_seller.luxury_goods_stock - qu)
                        c.luxury_goods_stock += qu
                        got_used_u += qu
                        used_lux_traded_u += qu
                        b_lu -= cu
                        used_lux_sellers[0][1] -= qu
                        if used_lux_sellers[0][1] <= 0.02:
                            used_lux_sellers.pop(0)

                spill_lu = int(b_lu * 0.55 * min(1.0, (rp_lux / max(0.1, rp_lux_used)) ** -0.55))
                b_ln = int(ces_ln_bgt * scale_rem) + spill_lu
                rem_dur_cap = max(0.0, max_dur_add - got_used_u)
                if b_ln > 0 and rem_dur_cap > 0.01:
                    got_new_dur = buy_sec(c, "LUXURY", rem_dur_cap, b_ln)
                    c.luxury_goods_stock += got_new_dur
                    new_dur_lux_u = got_used_u + got_new_dur
                else:
                    new_dur_lux_u = got_used_u

                b_sl = int(ces_sl_bgt * scale_rem)
                b_sf = int(ces_sf_bgt * scale_rem)
                s_hosp = buy_sec(c, "LUXURY", 0.72 * fam_eq, b_sl) if b_sl > 0 else 0.0
                s_conc = buy_sec(c, "FINANCE_BIZ", 0.65 * fam_eq, b_sf) if b_sf > 0 else 0.0
                c.last_luxury_service_u = s_hosp + s_conc
                total_lux_serv_u += c.last_luxury_service_u

            # Unclamped constant-exponential Gompertz-Makeham base mortality hazard across all adult ages >= 18
            gompertz_h = 0.000045 * math.exp(0.086 * (age_yrs - 18.0))
            hazard_q = (
                0.00010
                + gompertz_h
                + 0.05 * (c.illness_severity ** 2)
                + 0.12 * max(0.0, 0.60 - c.nutrition)
            )
            p_die = 1.0 - math.exp(-hazard_q)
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
                    p_birth = 0.0175 * lux_fert_mult * c.health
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

        # 7B. Leveraged Landlord Buy-To-Let (BTL) Acquisitions, Vacancy-Driven Rent & Order-Book Price Discovery
        landlords = [c for c in self.citizens.values() if c.alive and (c.is_landlord or c.land_parcels > 0)]
        active_whole_listings = [
            lst for lst in whole_home_listings if lst["active"] and lst["seller"].alive
        ]

        rental_vacancy_rate = max(0.0, 1.0 - (total_rental_units_leased / max(0.5, total_rental_supply)))
        if rental_vacancy_rate < 0.07:
            self.rent_price_cents = max(1, int(round(self.rent_price_cents * 1.030)) + 1)
        elif rental_vacancy_rate > 0.14:
            self.rent_price_cents = max(1, int(round(self.rent_price_cents * 0.975)))

        net_rental_yield = (4.0 * self.rent_price_cents) / max(100, self.house_price_cents) - 4.0 * DEPR_HOUSING
        exp_hp_gain_ann = 4.0 * exp_hp_growth_q
        expected_btl_return = net_rental_yield + 0.60 * exp_hp_gain_ann
        btl_mortgages_new = 0

        if landlords and rental_vacancy_rate < 0.12 and net_rental_yield >= 0.45 * self._deposit_rate():
            for ll in landlords:
                maint_need = ll.rental_housing_stock * (DEPR_HOUSING / (1.0 - DEPR_HOUSING))
                if maint_need > 0.005:
                    maint_bgt = max(0, self.ledger.get(ll.hid, "deposit") - 600_00) // 4
                    if maint_bgt > 0:
                        ll.rental_housing_stock += buy_sec(ll, "CONSTRUCTION", maint_need, maint_bgt)

        if landlords and rental_vacancy_rate < 0.10 and net_rental_yield > 0.004 and (
            expected_btl_return > self._deposit_rate() + 0.010
            or (rental_vacancy_rate < 0.04 and net_rental_yield > 0.70 * self._deposit_rate())
        ):
            for ll in sorted(landlords, key=lambda x: self.ledger.get(x.hid, "deposit"), reverse=True)[:10]:
                if self.ledger.get(ll.hid, "loan_liab") == 0 and self.ledger.get(ll.hid, "mortgage_liab") == 0 and self.rng.random() < 0.30:
                    chosen_btl_b = self._choose_bank_logit(beta_rate=45.0, use_mortgage=True)
                    if chosen_btl_b != ll.bank:
                        ll.bank = self._switch_entity_bank(ll.hid, ll.bank, chosen_btl_b)
                        bank_switches += 1

                ll_cash_eq = max(0, self.ledger.get(ll.hid, "deposit") - 1_400_00) // 2
                if ll_cash_eq < int(0.30 * self.house_price_cents):
                    continue

                btl_rate = self._mortgage_rate(ll.bank) + 0.004
                min_btl_car = 0.095 if self.bank_receivership_qtrs.get(ll.bank, 0) > 0 else 0.085
                can_leverage_btl = (
                    self._bank_car(ll.bank) > min_btl_car
                    and expected_btl_return > (btl_rate - 0.40 * fwd_rate_delta) * 0.82
                )

                bought_whole_ll = 0.0
                for lst in active_whole_listings:
                    if not lst["active"] or not lst["seller"].alive or lst["seller"].hid == ll.hid:
                        continue
                    acq_u = float(lst["units"])
                    acq_cost = int(round(acq_u * int(lst["unit_ask_cents"])))
                    btl_draw = 0
                    if can_leverage_btl:
                        cur_m_ll = -self.ledger.get(ll.hid, "mortgage_liab")
                        post_collat = int((ll.housing_stock + ll.rental_housing_stock + acq_u) * self.house_price_cents)
                        max_ltv_btl = max(0, int(0.70 * post_collat) - cur_m_ll)
                        exp_ann_rent = 4.0 * (ll.rental_housing_stock + acq_u) * self.rent_price_cents * max(0.70, 1.0 - rental_vacancy_rate)
                        max_icr_btl = max(0, int(exp_ann_rent / max(0.02, 1.25 * btl_rate)) - cur_m_ll)
                        btl_draw = min(int(0.70 * acq_cost), max_ltv_btl, max_icr_btl)
                    if ll_cash_eq + btl_draw >= acq_cost:
                        actual_btl_draw = 0
                        if btl_draw > 50_00:
                            actual_btl_draw = self._create_mortgage(ll.bank, ll.hid, btl_draw)
                            if actual_btl_draw > 0:
                                new_mortgages += 1
                                btl_mortgages_new += 1
                        got_w = (
                            self._buy_whole_resale_listing(
                                ll, lst, whole_home_listings, ll_cash_eq + actual_btl_draw, p_con, buy_sec, cleared_housing_trades
                            )
                            if ll_cash_eq + actual_btl_draw >= acq_cost
                            else 0.0
                        )
                        if got_w > 0.0:
                            ll.rental_housing_stock += got_w
                            resale_units_traded += got_w
                            whole_homes_resold += 1
                            bought_whole_ll = got_w
                            break
                        elif actual_btl_draw > 0:
                            self.ledger.post([
                                (ll.hid, "deposit", -actual_btl_draw), (ll.bank, "deposit_liab", +actual_btl_draw),
                                (ll.bank, "mortgages", -actual_btl_draw), (ll.hid, "mortgage_liab", +actual_btl_draw),
                            ])
                            new_mortgages -= 1
                            btl_mortgages_new -= 1

                if bought_whole_ll == 0.0 and rental_vacancy_rate < 0.06 and expected_btl_return > 0.75 * self._deposit_rate():
                    btl_draw_new = 0
                    if can_leverage_btl:
                        cur_m_ll2 = -self.ledger.get(ll.hid, "mortgage_liab")
                        post_collat2 = int((ll.housing_stock + ll.rental_housing_stock + 1.0) * self.house_price_cents)
                        max_ltv_btl2 = max(0, int(0.70 * post_collat2) - cur_m_ll2)
                        exp_ann_rent2 = 4.0 * (ll.rental_housing_stock + 1.0) * self.rent_price_cents * max(0.70, 1.0 - rental_vacancy_rate)
                        max_icr_btl2 = max(0, int(exp_ann_rent2 / max(0.02, 1.25 * btl_rate)) - cur_m_ll2)
                        btl_draw_new = min(int(0.70 * p_con), max_ltv_btl2, max_icr_btl2)
                    if ll_cash_eq + btl_draw_new >= p_con and sum(f.inventory for f in sec_pool["CONSTRUCTION"]) >= 1.0:
                        actual_btl_draw_new = 0
                        if btl_draw_new > 50_00:
                            actual_btl_draw_new = self._create_mortgage(ll.bank, ll.hid, btl_draw_new)
                            if actual_btl_draw_new > 0:
                                new_mortgages += 1
                                btl_mortgages_new += 1
                        got_nb = (
                            buy_sec(ll, "CONSTRUCTION", 1.0, ll_cash_eq + actual_btl_draw_new, include_tail=True)
                            if ll_cash_eq + actual_btl_draw_new >= p_con
                            else 0.0
                        )
                        if got_nb > 0.0:
                            ll.rental_housing_stock += got_nb
                            cleared_housing_trades.append((got_nb, p_con))
                        elif actual_btl_draw_new > 0:
                            self.ledger.post([
                                (ll.hid, "deposit", -actual_btl_draw_new), (ll.bank, "deposit_liab", +actual_btl_draw_new),
                                (ll.bank, "mortgages", -actual_btl_draw_new), (ll.hid, "mortgage_liab", +actual_btl_draw_new),
                            ])
                            new_mortgages -= 1
                            btl_mortgages_new -= 1

        # Disintermediation / Deposit Flight: Citizens & landlords shift excess deposits into sovereign T-bills
        # whenever T-bill yield beats bank deposit rates (forcing duration-mismatched banks to sell underwater bonds!)
        r_tbill_ann = max(0.01, self.policy_rate * 0.90)
        tb_spread_over_dep = r_tbill_ann - self._deposit_rate()
        if tb_spread_over_dep > 0.012:
            shift_share = min(0.45, 0.14 + 4.5 * max(0.0, tb_spread_over_dep - 0.012))
            savers_tb = sorted(
                [c for c in self.citizens.values() if c.alive and self.ledger.get(c.hid, "deposit") > int(2.2 * natural_wage_cents)],
                key=lambda x: self.ledger.get(x.hid, "deposit"),
                reverse=True,
            )[:90]
            for sv in savers_tb:
                sv_ex = self.ledger.get(sv.hid, "deposit") - int(2.2 * natural_wage_cents)
                if sv_ex > 250_00:
                    self._buy_citizen_tbills(sv.hid, int(sv_ex * shift_share))
        # Statutory reserve-requirement compliance check (forces reserve-deficient banks to sell bonds at MTM or borrow at Fed window)
        rrr_chk = getattr(self, "reserve_req_rate", 0.10)
        for b_chk in self.banks:
            req_res_b = int(round(max(0, -self.ledger.get(b_chk, "deposit_liab")) * rrr_chk))
            if self.ledger.get(b_chk, "reserves") < req_res_b:
                self._settle_reserves(b_chk, req_res_b)
            fdic_bailout_cents += self._resolve_bank_if_failed(b_chk)

        # Emergent Order-Book House-Price Index Discovery (VWAP of cleared trades + unsold DOM ask pressure)
        prev_hp_cents = self.house_price_cents
        unsold_active = [lst for lst in whole_home_listings if lst["active"] and lst["seller"].alive]
        avg_dom_qtrs = (
            round(sum(lst.get("dom_qtrs", 1) for lst in unsold_active) / len(unsold_active), 2)
            if unsold_active else 0.0
        )
        traded_house_vol = sum(u for u, _ in cleared_housing_trades)
        if traded_house_vol >= 0.25:
            vwap_hp = sum(u * p for u, p in cleared_housing_trades) / traded_house_vol
            alpha_hp = min(0.68, 0.20 + 0.10 * traded_house_vol)
            if len(unsold_active) >= 6:
                best_unsold_ask = min(int(lst["unit_ask_cents"]) for lst in unsold_active)
                vwap_hp = 0.80 * vwap_hp + 0.20 * min(vwap_hp, best_unsold_ask)
            new_hp_cents = int(round((1.0 - alpha_hp) * prev_hp_cents + alpha_hp * vwap_hp))
        elif unsold_active:
            best_unsold_ask = min(int(lst["unit_ask_cents"]) for lst in unsold_active)
            new_hp_cents = int(round(0.84 * prev_hp_cents + 0.16 * min(prev_hp_cents, best_unsold_ask)))
        else:
            tight_drift = 1.012 if rental_vacancy_rate < 0.06 else 0.996
            new_hp_cents = int(round(prev_hp_cents * tight_drift))
        self.house_price_cents = max(1, new_hp_cents)
        hp_growth_q = (self.house_price_cents / max(1, prev_hp_cents)) - 1.0
        self.house_price_growth_history.append(hp_growth_q)
        if len(self.house_price_growth_history) > 8:
            del self.house_price_growth_history[:-8]

        # 8A. Capital Formation (CapEx into MACHINERY + CONSTRUCTION), Marginal Land Expansion & Decoupled R&D
        # Executed BEFORE Step 8B profit/ROI accounting so MACHINERY, CONSTRUCTION & FINANCE_BIZ record 100% of current-quarter sales!
        capex_cents, rd_cents, firm_defaults = 0, 0, 0
        firm_liquidations, firm_entrants = 0, 0
        cleared_parcels_q = 0.0

        p_mach = _sec_mkt_price("MACHINERY")
        p_con_cap = _sec_mkt_price("CONSTRUCTION")
        p_fin_rd = _sec_mkt_price("FINANCE_BIZ")
        p_struct_u = max(1, int(round(p_con_cap / 6.5)))
        avg_eng_w = sum(x.guild_wage_cents for x in self.firms.values() if x.sector == "MACHINERY") / max(
            1, sum(1 for x in self.firms.values() if x.sector == "MACHINERY")
        )
        rd_deflator_cents = max(1, int(round(0.50 * (avg_eng_w / 2.2) + 0.50 * p_fin_rd)))

        mach_sellers = [x for x in self.firms.values() if x.sector == "MACHINERY" and x.inventory > 0.05]
        con_sellers = [x for x in self.firms.values() if x.sector == "CONSTRUCTION" and x.inventory > 0.02]
        fin_service_firms = [
            x for x in self.firms.values() if x.sector == "FINANCE_BIZ" and len(x.workers) > 0
        ] or [x for x in self.firms.values() if x.sector == "FINANCE_BIZ"]
        researcher_pool = [
            c for c in self.citizens.values()
            if c.alive and not c.retired and c.guild in ("ENG", "MEDICAL", "WHITE_COLLAR", "TRADES")
        ]

        def _buy_b2b_capex_pool(
            buyer_id: str,
            buyer_bank: str,
            cands: List[FirmV5],
            budget_cents: int,
        ) -> Tuple[float, int]:
            if budget_cents <= 0 or not cands:
                return 0.0, 0
            rem_b = budget_cents
            tot_q = 0.0
            tot_c = 0
            for sf in self._logit_order_firms(cands, beta=6.5, k_sample=4):
                if rem_b <= 0:
                    break
                if sf.fid == buyer_id or sf.inventory <= 1e-4:
                    continue
                avail_c = min(rem_b, self.ledger.get(buyer_id, "deposit"))
                qk = min(sf.inventory, avail_c / max(1, sf.price_cents))
                cost_k = int(round(qk * sf.price_cents))
                if cost_k > 0 and self._transfer(buyer_id, buyer_bank, sf.fid, sf.bank, cost_k):
                    sf.inventory = max(0.0, sf.inventory - qk)
                    firm_rev[sf.fid] = firm_rev.get(sf.fid, 0) + cost_k
                    units_sold[sf.fid] = units_sold.get(sf.fid, 0.0) + qk
                    rem_b -= cost_k
                    tot_q += qk
                    tot_c += cost_k
            return tot_q, tot_c

        for f in list(self.firms.values()):
            f.last_rd_intensity = 0.0
            wage_bill_8a = firm_wages_paid.get(f.fid, 0)
            if f.sector == "CONSTRUCTION":
                w_buf_8a = (f.guild_wage_cents + f.unskilled_wage_cents) // 2
            else:
                req_g_8a = SECTOR_GUILD[f.sector]
                w_buf_8a = f.unskilled_wage_cents if req_g_8a == "UNSKILLED" else f.guild_wage_cents

            asset_val_8a = max(
                1_00,
                int(round(f.structures * p_struct_u + f.machinery * p_mach + f.land_owned * self.land_price_cents)),
            )
            r_loan_8a = self._loan_rate(f.bank)
            fwd_r_loan = r_loan_8a + 0.45 * fwd_rate_delta
            front_run_capex_bonus = 0.020 if (fwd_rate_delta > 0.015 and r_loan_8a < 0.075) else 0.0
            hurdle = max(
                0.02,
                fwd_r_loan + 0.025 + 0.35 * policy_vol + 0.03 * max(0.0, fwd_tax_delta) - front_run_capex_bonus,
            )

            # 8A-1. Physical CapEx (Farms buy tractors/harvesters from MACHINERY + irrigation/barns from CONSTRUCTION)
            if f.expected_roi > hurdle and f.illiquid_streak == 0:
                want_inv = int(asset_val_8a * min(0.16, 0.04 + 0.35 * (f.expected_roi - hurdle)))
                buf_8a = max(w_buf_8a * 3, wage_bill_8a)
                internal_8a = max(0, self.ledger.get(f.fid, "deposit") - buf_8a)
                ltv_cap_8a = (
                    0.42
                    if (self._bank_car(f.bank) < 0.095 or self.bank_receivership_qtrs.get(f.bank, 0) > 0)
                    else 0.65
                )
                min_car_8a = 0.092 if self.bank_receivership_qtrs.get(f.bank, 0) > 0 else 0.082
                collat_cap_8a = int(asset_val_8a * ltv_cap_8a)
                debt_8a = -self.ledger.get(f.fid, "loan_liab")
                if internal_8a < want_inv and debt_8a < collat_cap_8a and self._bank_car(f.bank) > min_car_8a:
                    self._create_loan(f.bank, f.fid, min(want_inv - internal_8a, collat_cap_8a - debt_8a))

                avail_inv = min(want_inv, max(0, self.ledger.get(f.fid, "deposit") - buf_8a // 2))
                cap_bgt = int(avail_inv * 0.72)
                if cap_bgt > 0:
                    mach_share = 0.55 if f.sector == "FOOD" else 0.75
                    bgt_m = int(cap_bgt * mach_share)
                    bgt_c = cap_bgt - bgt_m

                    qm, spent_m = _buy_b2b_capex_pool(f.fid, f.bank, mach_sellers, bgt_m)
                    if qm > 0.0:
                        f.machinery += qm
                        capex_cents += spent_m
                    elif f.sector == "MACHINERY" and f.inventory > 0.25 and bgt_m > 0:
                        # Self-tooling from own unsold machine inventory when peer MACHINERY firms are stocked out
                        q_self = min(f.inventory * 0.35, bgt_m / max(1, f.price_cents))
                        f.inventory -= q_self
                        f.machinery += q_self

                    qc, spent_c = _buy_b2b_capex_pool(f.fid, f.bank, con_sellers, bgt_c)
                    if qc > 0.0:
                        f.structures += qc * 6.5
                        capex_cents += spent_c

            # 8A-2. Decoupled R&D (50% Skilled Researcher Labor + 50% FINANCE_BIZ Technical/Research Services)
            # Completely independent of MACHINERY physical inventory!
            low_inv_8a = 0.25 if f.sector == "CONSTRUCTION" else 0.60
            if f.illiquid_streak == 0 and (f.expected_roi > hurdle * 0.70 or f.inventory < low_inv_8a):
                roi_drive = min(0.065, 0.015 + 0.16 * max(0.0, f.expected_roi - hurdle * 0.70))
                want_rd = int(asset_val_8a * roi_drive)
                rd_buf = max(w_buf_8a * 2, wage_bill_8a)
                rd_budget = min(want_rd, max(0, self.ledger.get(f.fid, "deposit") - rd_buf) // 3)
                if rd_budget >= 20_00:
                    peer_fin = [x for x in fin_service_firms if x.fid != f.fid]
                    if peer_fin:
                        rd_labor_bgt = rd_budget // 2
                        rd_serv_bgt = rd_budget - rd_labor_bgt
                    else:
                        rd_labor_bgt = rd_budget
                        rd_serv_bgt = 0

                    rd_spent_f = 0
                    own_skilled = [
                        self.citizens[wid] for wid in f.workers
                        if self.citizens[wid].alive and self.citizens[wid].guild != "UNSKILLED"
                    ]
                    if own_skilled:
                        rd_team = own_skilled[: min(3, len(own_skilled))]
                    elif researcher_pool:
                        rd_team = self.rng.sample(researcher_pool, min(2, len(researcher_pool)))
                    else:
                        rd_team = [self.citizens[wid] for wid in f.workers[:2] if self.citizens[wid].alive]

                    if rd_team and rd_labor_bgt > 0:
                        per_res = rd_labor_bgt // len(rd_team)
                        if per_res > 0:
                            for res_c in rd_team:
                                if self._transfer(f.fid, f.bank, res_c.hid, res_c.bank, per_res):
                                    res_c.last_gross_cents += per_res
                                    rd_spent_f += per_res

                    if peer_fin and rd_serv_bgt > 0:
                        p_min_fin = max(1, min(x.price_cents for x in peer_fin))
                        best_fin = max(
                            peer_fin,
                            key=lambda x: -5.0 * ((x.price_cents - p_min_fin) / p_min_fin)
                            - math.log(-math.log(max(1e-9, min(1.0 - 1e-9, self.rng.random())))),
                        )
                        if self._transfer(f.fid, f.bank, best_fin.fid, best_fin.bank, rd_serv_bgt):
                            firm_rev[best_fin.fid] = firm_rev.get(best_fin.fid, 0) + rd_serv_bgt
                            units_sold[best_fin.fid] = units_sold.get(best_fin.fid, 0.0) + (
                                rd_serv_bgt / max(1, best_fin.price_cents)
                            )
                            rd_spent_f += rd_serv_bgt

                    if rd_spent_f > 0:
                        self._record_within_firm_rd(f, rd_spent_f, rd_deflator_cents)
                        rd_cents += rd_spent_f

        # 8A-3. Expansion of Cultivated Land onto Progressively More Marginal Parcels (or Rewilding if Unprofitable)
        q_marg_now = self.marginal_soil_quality()
        avg_sq_now = self.average_soil_quality()
        marg_parcel_val = int(round(self.land_price_cents * (q_marg_now / max(0.10, avg_sq_now))))
        clear_con_u = 0.25 / max(0.20, q_marg_now)
        clear_mach_u = 1.25 / max(0.20, q_marg_now)
        clear_cost_cents = max(1_00, int(round(clear_con_u * p_con_cap + clear_mach_u * p_mach)))

        def _develop_marginal_land(payer_id: str, payer_bank: str, max_bgt: int, max_dp: float) -> float:
            nonlocal capex_cents, cleared_parcels_q
            rem_cap_dp = max(0.0, min(max_dp, 12.0 - cleared_parcels_q))
            if rem_cap_dp <= 0.02 or max_bgt < int(0.05 * clear_cost_cents):
                return 0.0
            spend_plan = min(max_bgt, int(round(rem_cap_dp * clear_cost_cents)))
            if spend_plan <= 0:
                return 0.0
            _, sp_con = _buy_b2b_capex_pool(payer_id, payer_bank, con_sellers, int(spend_plan * 0.60))
            _, sp_mac = _buy_b2b_capex_pool(payer_id, payer_bank, mach_sellers, spend_plan - int(spend_plan * 0.60))
            tot_clear_spent = sp_con + sp_mac
            if tot_clear_spent <= 0:
                return 0.0
            dp_added = round(tot_clear_spent / float(clear_cost_cents), 4)
            if dp_added <= 0.0:
                return 0.0
            capex_cents += tot_clear_spent
            cleared_parcels_q += dp_added
            return dp_added

        if marg_parcel_val > int(1.05 * clear_cost_cents):
            # Profitable farms invest directly in clearing marginal acreage (reducing their leased-land rent share)
            for ff_ag in sorted(
                [x for x in self.firms.values() if x.sector == "FOOD" and x.illiquid_streak == 0],
                key=lambda x: self.ledger.get(x.fid, "deposit"),
                reverse=True,
            )[:8]:
                if cleared_parcels_q >= 12.0:
                    break
                wb_ag = max(ff_ag.unskilled_wage_cents * 3, firm_wages_paid.get(ff_ag.fid, 0) * 2)
                ag_surplus = max(0, self.ledger.get(ff_ag.fid, "deposit") - wb_ag) // 3
                dp_f = _develop_marginal_land(ff_ag.fid, ff_ag.bank, ag_surplus, max_dp=2.0)
                if dp_f > 0.0:
                    ff_ag.land_owned += dp_f
                    self.cultivated_land += dp_f

            # Liquid landlords also clear marginal parcels for agricultural leasing when land value exceeds clearing cost
            if marg_parcel_val > int(1.08 * clear_cost_cents) and cleared_parcels_q < 12.0:
                for ll_ag in sorted(landlords, key=lambda x: self.ledger.get(x.hid, "deposit"), reverse=True)[:6]:
                    if cleared_parcels_q >= 12.0:
                        break
                    ll_surp = max(0, self.ledger.get(ll_ag.hid, "deposit") - 2_800_00) // 4
                    dp_l = _develop_marginal_land(ll_ag.hid, ll_ag.bank, ll_surp, max_dp=2.0)
                    if dp_l > 0.0:
                        ll_ag.land_parcels += dp_l
                        self.cultivated_land += dp_l
        elif marg_parcel_val < int(0.55 * clear_cost_cents) and self.cultivated_land > self.TOTAL_LAND + 0.10:
            # Sub-marginal cultivated upland gradually rewilds back toward the 1,000 prime valley parcels
            excess_marg = self.cultivated_land - self.TOTAL_LAND
            target_abandon = min(excess_marg, 0.005 * excess_marg)
            if target_abandon > 1e-4 and self.cultivated_land > 0:
                frac_drop = target_abandon / self.cultivated_land
                actual_removed = 0.0
                for c_h in self.citizens.values():
                    if c_h.alive and c_h.land_parcels > 0.0:
                        rm_c = c_h.land_parcels * frac_drop
                        c_h.land_parcels -= rm_c
                        actual_removed += rm_c
                for f_h in self.firms.values():
                    if f_h.land_owned > 0.0:
                        rm_f = f_h.land_owned * frac_drop
                        f_h.land_owned -= rm_f
                        actual_removed += rm_f
                self.cultivated_land -= actual_removed

        # 8B. Full-Revenue Demand Learning, Debt Service / Bankruptcy, Exact All-Sector ROI & Unclamped Pricing
        mach_sellers = [f for f in self.firms.values() if f.sector == "MACHINERY" and f.inventory > 0.05]
        for idx_f, f in enumerate(list(self.firms.values())):
            if f.fid not in self.firms:
                continue
            f.age_qtrs += 1
            ending_inv_before_reset = f.inventory
            low_inv_thresh = 0.25 if f.sector == "CONSTRUCTION" else 0.60
            f.stocked_out_last_q = ending_inv_before_reset < low_inv_thresh

            if f.sector == "FOOD":
                f.inventory *= 0.75
            elif f.sector == "RAW_MAT":
                f.inventory *= 0.985
            elif f.sector == "ENERGY":
                f.inventory = 0.0

            # 8-Quarter Hommes-Zhu / Poledna Rolling Sample Autocorrelation AR(1) Demand Learning (includes Step 8A CapEx/R&D!)
            eff_sold = max(units_sold.get(f.fid, 0.0), firm_rev.get(f.fid, 0) / max(1, f.price_cents))
            f.demand_history.append(max(0.5, eff_sold))
            if len(f.demand_history) > 8:
                del f.demand_history[:-8]
            f.expected_demand = max(0.5, sac_ar1_forecast(f.demand_history, f.expected_demand, window=8))
            if f.sector == "CONSTRUCTION":
                w_buf_unit = (f.guild_wage_cents + f.unskilled_wage_cents) // 2
            else:
                req_g = SECTOR_GUILD[f.sector]
                w_buf_unit = f.unskilled_wage_cents if req_g == "UNSKILLED" else f.guild_wage_cents
            wage_bill = firm_wages_paid.get(f.fid, 0)

            debt = -self.ledger.get(f.fid, "loan_liab")
            r_loan = self._loan_rate(f.bank)
            int_due = int(round(debt * (r_loan / 4.0)))
            if int_due > 0:
                f_dep_now = self.ledger.get(f.fid, "deposit")
                if f_dep_now >= int_due:
                    f.illiquid_streak = 0
                    self.ledger.post([
                        (f.fid, "deposit", -int_due), (f.bank, "deposit_liab", +int_due),
                        (f.bank, "bank_equity", -int_due), ("Shareholders", "bank_equity_asset", +int_due),
                    ])
                    # Healthy cash-rich firms amortize excess bank debt
                    post_int_cash = self.ledger.get(f.fid, "deposit")
                    safe_buf = max(w_buf_unit * 4, wage_bill * 2)
                    if post_int_cash > safe_buf + 500_00 and debt > 0:
                        amort = min(debt, (post_int_cash - safe_buf) // 6)
                        if amort > 0:
                            self.ledger.post([
                                (f.fid, "deposit", -amort), (f.bank, "deposit_liab", +amort),
                                (f.bank, "loans", -amort), (f.fid, "loan_liab", +amort),
                            ])
                            debt -= amort
                else:
                    f.illiquid_streak += 1
                    if f_dep_now > 0:
                        self.ledger.post([
                            (f.fid, "deposit", -f_dep_now), (f.bank, "deposit_liab", +f_dep_now),
                            (f.bank, "bank_equity", -f_dep_now), ("Shareholders", "bank_equity_asset", +f_dep_now),
                        ])
                    liq_asset_val = int(
                        f.structures * p_struct_u * 0.75
                        + f.machinery * p_mach * 0.70
                        + f.inventory * f.price_cents * 0.55
                        + f.land_owned * self.land_price_cents
                    )
                    sec_count_now = sum(1 for x in self.firms.values() if x.sector == f.sector)
                    is_bankrupt = (
                        f.age_qtrs >= 3
                        and sec_count_now > 4
                        and firm_liquidations < 6
                        and (
                            debt > max(6_500_00, int(1.08 * liq_asset_val))
                            or (f.illiquid_streak >= 2 and debt > 4_200_00)
                            or (len(f.workers) == 0 and f.illiquid_streak >= 2 and debt > 2_500_00)
                        )
                    )
                    if is_bankrupt:
                        # 1. Release all employees cleanly
                        for wid in list(f.workers):
                            w_emp = self.citizens.get(wid)
                            if w_emp is not None and w_emp.employed_at == f.fid:
                                w_emp.employed_at, w_emp.job_tenure_qtrs = None, 0
                        f.workers.clear()
                        for c_chk in self.citizens.values():
                            if c_chk.employed_at == f.fid:
                                c_chk.employed_at, c_chk.job_tenure_qtrs = None, 0

                        # 2. Apply any residual firm cash to loan principal
                        rem_f_cash = self.ledger.get(f.fid, "deposit")
                        rem_f_debt = -self.ledger.get(f.fid, "loan_liab")
                        if rem_f_cash > 0 and rem_f_debt > 0:
                            pay_f = min(rem_f_cash, rem_f_debt)
                            self.ledger.post([
                                (f.fid, "deposit", -pay_f), (f.bank, "deposit_liab", +pay_f),
                                (f.bank, "loans", -pay_f), (f.fid, "loan_liab", +pay_f),
                            ])
                            rem_f_cash -= pay_f
                            rem_f_debt -= pay_f
                        if rem_f_cash > 0 and landlords:
                            self._transfer(f.fid, f.bank, landlords[0].hid, landlords[0].bank, rem_f_cash)

                        # 3. Auction salvageable capital, inventory & any farm-owned land to recover bank debt
                        peer_buyers = [
                            p for p in self.firms.values()
                            if p.fid != f.fid and self.ledger.get(p.fid, "deposit") > 2_500_00
                        ]
                        if peer_buyers and rem_f_debt > 0:
                            buyer_f = max(
                                peer_buyers,
                                key=lambda p: (p.sector == f.sector, self.ledger.get(p.fid, "deposit")),
                            )
                            avail_bf = max(0, self.ledger.get(buyer_f.fid, "deposit") - 1_800_00) // 3
                            land_salv = int(f.land_owned * self.land_price_cents * 0.80) if buyer_f.sector == "FOOD" else 0
                            salvage_v = int(f.structures * 0.65 * p_struct_u * 0.65 + f.machinery * 0.50 * p_mach * 0.65) + land_salv
                            liq_p = min(rem_f_debt, avail_bf, salvage_v)
                            if liq_p > 0:
                                if buyer_f.bank == f.bank:
                                    self.ledger.post([
                                        (buyer_f.fid, "deposit", -liq_p),
                                        (f.bank, "deposit_liab", +liq_p),
                                        (f.bank, "loans", -liq_p),
                                        (f.fid, "loan_liab", +liq_p),
                                    ])
                                else:
                                    self._settle_reserves(buyer_f.bank, liq_p)
                                    self.ledger.post([
                                        (buyer_f.fid, "deposit", -liq_p),
                                        (buyer_f.bank, "deposit_liab", +liq_p),
                                        (buyer_f.bank, "reserves", -liq_p),
                                        (f.bank, "reserves", +liq_p),
                                        (f.bank, "loans", -liq_p),
                                        (f.fid, "loan_liab", +liq_p),
                                    ])
                                buyer_f.structures += f.structures * 0.65
                                buyer_f.machinery += f.machinery * 0.50
                                if buyer_f.sector == f.sector:
                                    buyer_f.inventory += f.inventory * 0.50
                                if buyer_f.sector == "FOOD" and f.land_owned > 0.0:
                                    buyer_f.land_owned += f.land_owned
                                    f.land_owned = 0.0
                                rem_f_debt -= liq_p

                        # Conserve any remaining farm-owned cultivated parcels via foreclosure sale/transfer to landlords
                        if f.land_owned > 0.0:
                            if landlords:
                                ll_land_buyer = max(landlords, key=lambda x: self.ledger.get(x.hid, "deposit"))
                                rem_f_debt = -self.ledger.get(f.fid, "loan_liab")
                                ll_pay = min(
                                    rem_f_debt,
                                    int(round(f.land_owned * self.land_price_cents * 0.80)),
                                    max(0, self.ledger.get(ll_land_buyer.hid, "deposit") - 1_200_00) // 3,
                                )
                                if ll_pay > 0:
                                    if ll_land_buyer.bank == f.bank:
                                        self.ledger.post([
                                            (ll_land_buyer.hid, "deposit", -ll_pay),
                                            (f.bank, "deposit_liab", +ll_pay),
                                            (f.bank, "loans", -ll_pay),
                                            (f.fid, "loan_liab", +ll_pay),
                                        ])
                                    else:
                                        self._settle_reserves(ll_land_buyer.bank, ll_pay)
                                        self.ledger.post([
                                            (ll_land_buyer.hid, "deposit", -ll_pay),
                                            (ll_land_buyer.bank, "deposit_liab", +ll_pay),
                                            (ll_land_buyer.bank, "reserves", -ll_pay),
                                            (f.bank, "reserves", +ll_pay),
                                            (f.bank, "loans", -ll_pay),
                                            (f.fid, "loan_liab", +ll_pay),
                                        ])
                                ll_land_buyer.land_parcels += f.land_owned
                                f.land_owned = 0.0
                            else:
                                fallback_food = next(
                                    (x for x in self.firms.values() if x.fid != f.fid and x.sector == "FOOD"),
                                    None,
                                )
                                if fallback_food is not None:
                                    fallback_food.land_owned += f.land_owned
                                    f.land_owned = 0.0
                                else:
                                    any_alive = next((c for c in self.citizens.values() if c.alive), None)
                                    if any_alive is not None:
                                        any_alive.land_parcels += f.land_owned
                                        any_alive.is_landlord = True
                                        f.land_owned = 0.0

                        # 4. Write off unpaid residual loan directly against bank equity -> triggers bank failure if CAR < 3.0%!
                        rem_f_debt = -self.ledger.get(f.fid, "loan_liab")
                        if rem_f_debt > 0:
                            fdic_bailout_cents += self._write_off_bank_claim(
                                f.bank, f.fid, "loans", "loan_liab", rem_f_debt
                            )

                        # 5. Remove liquidated firm cleanly and spawn a private-equity-backed entrant
                        self.ledger.balances.pop((f.fid, "deposit"), None)
                        self.ledger.balances.pop((f.fid, "loan_liab"), None)
                        old_sec = f.sector
                        if f in mach_sellers:
                            mach_sellers.remove(f)
                        del self.firms[f.fid]
                        firm_defaults += 1
                        firm_liquidations += 1

                        min_sec_floor = 12 if old_sec == "FOOD" else (8 if old_sec in ("CONSTRUCTION", "ENERGY", "MACHINERY") else 6)
                        rem_in_old = sum(1 for x in self.firms.values() if x.sector == old_sec)
                        need_floor_entry = rem_in_old < min_sec_floor
                        if need_floor_entry:
                            entry_sec = old_sec
                        else:
                            cand_secs = list(SECTORS)
                            max_roi = max(sec_rois[s] for s in cand_secs)
                            # Exact shift-invariant softmax with zero exponent clamp (6*(roi - max_roi) <= 0)
                            sec_weights = [math.exp(6.0 * (sec_rois[s] - max_roi)) for s in cand_secs]
                            tot_sw = sum(sec_weights)
                            draw_u = self.rng.random() * tot_sw
                            acc_sw = 0.0
                            entry_sec = cand_secs[0]
                            for s_cand, sw in zip(cand_secs, sec_weights):
                                acc_sw += sw
                                if draw_u <= acc_sw:
                                    entry_sec = s_cand
                                    break

                        # Venture investors only replace above-floor firms when expected sector ROI clears risk-free T-bill yield
                        vc_hurdle = max(0.05, r_tbill_ann + 0.025)
                        if need_floor_entry or sec_rois[entry_sec] >= vc_hurdle:
                            spawned, ent_capex = self._spawn_entrant_firm(
                                entry_sec, mach_sellers, firm_rev=firm_rev, units_sold=units_sold
                            )
                            if spawned is not None:
                                firm_entrants += 1
                                capex_cents += ent_capex
                        continue

            # Exact All-Sector Operating Profit & Unclamped Expected ROI:
            # Includes 100% of Step 8A CapEx/R&D revenues, and subtracts wages, B2B inputs, leased land rent, interest & depreciation!
            depr_cents = int(round(f.structures * DEPR_STRUCT * p_struct_u + f.machinery * DEPR_MACH * p_mach))
            b2b_cost = firm_b2b_cost.get(f.fid, 0)
            profit = firm_rev.get(f.fid, 0) - wage_bill - b2b_cost - int_due - depr_cents
            asset_val = max(
                1_00,
                int(round(f.structures * p_struct_u + f.machinery * p_mach + f.land_owned * self.land_price_cents)),
            )
            f.expected_roi = (profit * 4.0) / float(asset_val)

            # Unclamped Cost- & Inventory-Driven Goods Pricing (no artificial dollar floors or ceilings!)
            out_q = firm_out_units.get(f.fid, 0.0)
            unit_cost_cents = (
                (wage_bill + b2b_cost + int_due + depr_cents) / max(0.25, out_q)
                if out_q > 0.05
                else float(f.price_cents) * 0.92
            )
            if ending_inv_before_reset < low_inv_thresh:
                f.price_cents = max(1, int(round(f.price_cents * 1.028)) + 1)
            elif ending_inv_before_reset > f.expected_demand * 0.65:
                if f.price_cents > int(unit_cost_cents * 1.03):
                    f.price_cents = max(1, int(round(f.price_cents * 0.972)))
                elif ending_inv_before_reset > f.expected_demand * 1.65 or f.illiquid_streak >= 1:
                    f.price_cents = max(1, int(round(f.price_cents * 0.985)))

            # Unclamped Labor Wage Adjustment
            if f.sector == "CONSTRUCTION":
                if f.open_vacancies > 0:
                    step_g = 1.018 if pool_by_guild["TRADES"] else 1.006
                    f.guild_wage_cents = max(1, int(round(f.guild_wage_cents * step_g)) + 1)
                elif profit < 0 and ending_inv_before_reset > f.expected_demand:
                    f.guild_wage_cents = max(1, int(round(f.guild_wage_cents * 0.995)))
                if f.open_vacancies_unskilled > 0:
                    step_u = 1.016 if pool_by_guild["UNSKILLED"] else 1.005
                    f.unskilled_wage_cents = max(1, int(round(f.unskilled_wage_cents * step_u)) + 1)
                elif profit < 0 and ending_inv_before_reset > f.expected_demand:
                    f.unskilled_wage_cents = max(1, int(round(f.unskilled_wage_cents * 0.995)))
            else:
                req_g = SECTOR_GUILD[f.sector]
                if f.open_vacancies > 0:
                    has_pool = bool(pool_by_guild[req_g])
                    if req_g == "UNSKILLED":
                        f.unskilled_wage_cents = max(1, int(round(f.unskilled_wage_cents * (1.016 if has_pool else 1.005))) + 1)
                    else:
                        f.guild_wage_cents = max(1, int(round(f.guild_wage_cents * (1.018 if has_pool else 1.006))) + 1)
                elif profit < 0 and ending_inv_before_reset > f.expected_demand:
                    if req_g == "UNSKILLED":
                        f.unskilled_wage_cents = max(1, int(round(f.unskilled_wage_cents * 0.995)))
                    else:
                        f.guild_wage_cents = max(1, int(round(f.guild_wage_cents * 0.995)))

            surplus = self.ledger.get(f.fid, "deposit") - max(w_buf_unit * 4, wage_bill * 2)
            if f.illiquid_streak == 0 and profit > 0 and surplus > 250_00 and landlords:
                div = int(surplus * 0.40)
                owner = landlords[idx_f % len(landlords)]
                if self._transfer(f.fid, f.bank, owner.hid, owner.bank, div):
                    owner.last_gross_cents += div

        # Check bank solvency after Step 8B debt write-offs and deposit flows
        for b in self.banks:
            fdic_bailout_cents += self._resolve_bank_if_failed(b)
            tot_credit_b = max(1_00, self.ledger.get(b, "loans") + self.ledger.get(b, "mortgages"))
            q_loss_rate = min(0.025, self.bank_q_losses_cents.get(b, 0) / float(tot_credit_b))
            self.bank_loss_ema[b] = 0.80 * self.bank_loss_ema.get(b, 0.0025) + 0.20 * q_loss_rate

        # Spontaneous VC startup entry during high-ROI expansions (shrinks in Volcker crunches, expands with pop/booms)
        post_sec_rois = {
            s: sum(f.expected_roi for f in self.firms.values() if f.sector == s)
            / max(1, sum(1 for f in self.firms.values() if f.sector == s))
            for s in SECTORS
        }
        best_post_sec = max(SECTORS, key=lambda s: post_sec_rois[s])
        max_firms_cap = max(180, int(round(186 * pop_scale)))
        if len(self.firms) < max_firms_cap and post_sec_rois[best_post_sec] > max(avg_r_loan + 0.08, r_tbill_ann + 0.08) and self.rng.random() < 0.35:
            sp_ent, sp_capex = self._spawn_entrant_firm(best_post_sec, mach_sellers)
            if sp_ent is not None:
                firm_entrants += 1
                capex_cents += sp_capex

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
        ) / max(1, len(self.firms))
        new_cpi = avg_rel_p * 100.0
        infl_ann = ((new_cpi / max(1e-6, self.price_index)) - 1.0) * 400.0
        self.infl_history.append(infl_ann / 100.0)
        if len(self.infl_history) > 8:
            del self.infl_history[:-8]
        self.expected_infl = sac_ar1_forecast(self.infl_history, self.expected_infl, window=8)
        self.price_index = new_cpi
        luxury_mpc = (sum(ces_cons_shares) / len(ces_cons_shares)) if ces_cons_shares else 0.35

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
            "economy_mean_tfp": round(sum(f.tfp() for f in self.firms.values()) / max(1, len(self.firms)), 4),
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
            "rent_vs_buy_deferrals": rent_vs_buy_deferrals,
            "whole_homes_resold": whole_homes_resold,
            "unsold_home_listings": len(unsold_active),
            "avg_listing_dom_qtrs": avg_dom_qtrs,
            "btl_mortgages_new": btl_mortgages_new,
            "btl_fire_sale_listings": btl_fire_sale_listings,
            "btl_foreclosures": btl_foreclosures,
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
            "active_firms": len(self.firms),
            "firm_liquidations": firm_liquidations,
            "firm_entrants": firm_entrants,
            "bank_switches": bank_switches,
            "fwd_rate_exp_pct": round(exp_next_rate * 100.0, 2),
            "poached_switches": poached_switches,
            "voluntary_quits": voluntary_quits,
            "edu_quits": edu_quits,
            "rd_active_firms": sum(1 for f in self.firms.values() if f.last_rd_intensity > 0),
            "luxury_mpc_pct": round(luxury_mpc * 100.0, 1),
            "fdic_bailout_k": round(fdic_bailout_cents / 100_000.0, 2),
            "bank_failures": self.last_bank_failures,
            "bank_failures_cum": sum(self.bank_failures_total.values()),
            "bail_in_haircut_k": round(self.last_bail_in_cents / 100_000.0, 2),
            "shareholder_levy_k": round(self.last_shareholder_levy_cents / 100_000.0, 2),
            "fdic_assessments_k": round(self.last_fdic_assessments_cents / 100_000.0, 2),
            "fdic_fund_k": round(self.ledger.get("FDIC", "tsa_fed") / 100_000.0, 2),
            "fdic_deficit_k": round(self.fdic_deficit_cents / 100_000.0, 2),
            "cultivated_land_parcels": round(self.cultivated_land, 2),
            "marginal_soil_quality": round(self.marginal_soil_quality(), 4),
            "average_soil_quality": round(self.average_soil_quality(), 4),
            "land_cleared_parcels_q": round(cleared_parcels_q, 3),
            "farm_owned_land_parcels": round(sum(f.land_owned for f in self.firms.values()), 2),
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
