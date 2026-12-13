"""Exercise actual transfers, reserve caps and first-buyer counters on the CPU."""
import unittest
from collections import defaultdict
from unittest.mock import patch

from clean_sfc_v5_3 import MacroEconomyV53
from manual_policy_sim_v53 import ControllableMacroEconomyV53


class WholeHomes(unittest.TestCase):
    def setUp(self):
        self.sim = MacroEconomyV53()
        self.buyer = self.sim.citizens["H0"]  # $350 on deposit, no mortgage
        self.buyer.employed_at = "GOV_EDU"
        self.buyer.last_net_cents = 500_00
        self.sim.policy_rate = 0.01
        self.sellers = [f for f in self.sim.firms.values() if f.sector == "CONSTRUCTION"][:2]
        for f, p, q in zip(self.sellers, (100_00, 200_00), (0.25, 0.90)):
            f.inventory, f.price_cents = q, p
        self.rev, self.sold = defaultdict(int), defaultdict(float)

    def test_multi_seller_build_and_cross_bank_payment(self):
        s, c = self.sim, self.buyer
        plan = s._quote_build(self.sellers, 1.0)
        self.assertEqual([(q, cents) for _, q, cents in plan], [(0.25, 25_00), (0.75, 150_00)])
        self.assertEqual(s._underwrite_first_home_purchase(c, 1.0, 175_00, 0), (True, 175_00, 0))
        before = s.ledger.get(c.hid, "deposit")
        self.assertEqual(s._settle_build(c, plan, 175_00, self.rev, self.sold), 1.0)
        self.assertEqual(before - s.ledger.get(c.hid, "deposit"), 175_00)
        self.assertEqual(list(self.rev.values()), [25_00, 150_00])
        self.assertEqual(list(self.sold.values()), [0.25, 0.75])
        self.assertAlmostEqual(self.sellers[1].inventory, 0.15)
        s.validate_sfc()

    def test_short_stock_stale_quote_or_one_cent_short_never_part_fills(self):
        s = self.sim
        self.assertEqual(s._quote_build(self.sellers, 1.2), [])
        plan = s._quote_build(self.sellers, 1.0)
        before = dict(s.ledger.balances)
        for budget, inventory in [(174_99, 0.90), (175_00, 0.74)]:
            self.sellers[1].inventory = inventory
            self.assertEqual(s._settle_build(self.buyer, plan, budget, self.rev, self.sold), 0)
            self.assertEqual([f.inventory for f in self.sellers], [0.25, inventory])
            self.assertEqual(s.ledger.balances, before)
            self.assertFalse(self.rev or self.sold)

    def test_minimum_down_payment_and_income_apply_to_full_quote(self):
        s, c = self.sim, self.buyer
        check = s._underwrite_first_home_purchase
        self.assertFalse(check(c, 0.99, 990_00, 0)[0])
        self.assertTrue(check(c, 1.0, 1000_00, 0)[0])
        self.assertFalse(check(c, 1.0, 1750_00, 0)[0])
        c.last_net_cents = 1
        self.assertFalse(check(c, 1.0, 1000_00, 0)[0])
        self.assertTrue(check(c, 1.0, 175_00, 0)[0])

    def test_reserve_limited_draw_and_stale_resale_restore_existing_balances(self):
        s = ControllableMacroEconomyV53()
        buyer, seller = s.citizens["H0"], s.citizens["H1"]
        s.quarter = 1
        s._create_mortgage(buyer.bank, buyer.hid, 200_00)
        before = dict(s.ledger.balances)
        with patch.object(s, "_max_reserve_compliant_credit", return_value=25_00):
            drawn = s._draw_mortgage(buyer, 100_00)
        self.assertEqual(drawn, 25_00)
        s._return_mortgage(buyer, drawn)
        self.assertEqual(s.ledger.balances, before)
        stale = dict(active=True, seller=seller, units=1.0, kind="extra")
        drawn = s._draw_mortgage(buyer, 2500_00)
        self.assertEqual(s._buy_whole_resale_listing(buyer, stale, [stale], drawn, 0, None), 0)
        s._return_mortgage(buyer, drawn)
        self.assertEqual(s.ledger.balances, before)
        s.validate_sfc()

    def test_short_entry_credit_is_reversed_during_the_actual_quarter(self):
        s = MacroEconomyV53(137, 997)
        create, reverse = s._create_mortgage, s._return_mortgage
        pending = {}
        cancelled = []

        def balances(c):
            return (s.ledger.get(c.hid, "deposit"), s.ledger.get(c.hid, "mortgage_liab"),
                    s.ledger.get(c.bank, "deposit_liab"), s.ledger.get(c.bank, "mortgages"),
                    c.housing_stock)

        def cap_credit(bank, hid, requested):
            c = s.citizens[hid]
            if c.housing_stock < 0.2:
                pending[hid] = (balances(c), requested - 1)
                requested -= 1
            create(bank, hid, requested)

        def observe_return(c, drawn):
            reverse(c, drawn)
            if c.hid in pending:
                before, expected = pending.pop(c.hid)
                self.assertEqual(drawn, expected)
                self.assertEqual(balances(c), before)
                cancelled.append(c.hid)

        with patch.object(s, "_create_mortgage", cap_credit), patch.object(s, "_return_mortgage", observe_return):
            for _ in range(10):
                s._pending_policy = dict(announced_fed_rate_pct=0.5, announced_tax_mult=1.0, top_bracket_4_pct=38.0)
                _, d = s.step_town()
                self.assertEqual(d["financed_first_homebuyers"], 0)
                self.assertFalse(pending)
        self.assertTrue(cancelled)

    def test_first_home_counter_is_for_completed_homes_only(self):
        s = MacroEconomyV53(137, 997)
        buyers = 0
        for _ in range(10):
            s._pending_policy = dict(announced_fed_rate_pct=0.5, announced_tax_mult=1.0, top_bracket_4_pct=38.0)
            _, d = s.step_town()
            self.assertLessEqual(d["financed_first_homebuyers"], d["first_time_homebuyers"])
            if d["first_time_homebuyers"]:
                self.assertGreaterEqual(d["min_first_purchase_units"], 1.0)
                buyers += d["first_time_homebuyers"]
            else:
                self.assertIsNone(d["min_first_purchase_units"])
        self.assertGreater(buyers, 0)
