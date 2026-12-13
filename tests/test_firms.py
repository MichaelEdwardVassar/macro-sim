import unittest
from collections import defaultdict
from unittest.mock import patch

from clean_sfc_v5_3 import MacroEconomyV53


class FirmTests(unittest.TestCase):
    def setUp(self):
        self.s = MacroEconomyV53()
        self.buyer = self.s.firms["F0"]
        self.sellers = [f for f in self.s.firms.values() if f.sector == "ENERGY"][:3]
        self.rev = defaultdict(int)

    def test_exhausted_supplier_and_budget_shared_across_asks(self):
        for f, price, stock in zip(self.sellers, (50, 100, 200), (0, 0.5, 2.0)):
            f.inventory, f.price_cents = stock, price
        before = self.s.ledger.get(self.buyer.fid, "deposit")
        qty, paid = self.s._buy_inputs(self.buyer, self.sellers, 2.0, 150, self.rev)
        self.assertEqual((qty, paid), (1.0, 150))
        self.assertEqual(before - self.s.ledger.get(self.buyer.fid, "deposit"), 150)
        self.assertEqual(list(self.rev.values()), [50, 100])
        self.assertEqual([f.inventory for f in self.sellers], [0, 0, 1.5])
        self.s.validate_sfc()

    def test_shortages_are_monotone(self):
        use = self.s._energy_utilization
        self.assertEqual([use(q, 1) for q in (0, 0.01, 0.6, 1, 2)], [0.4, 0.4, 0.6, 1, 1])
        self.assertEqual(use(0, 0), 1.0)
        for suppliers, budget in (([], 10_00), (self.sellers, 0)):
            self.assertEqual(self.s._buy_inputs(self.buyer, suppliers, 1, budget, self.rev), (0, 0))

    def test_no_free_self_investment_and_supplier_receives_both_payments(self):
        buyer, supplier = [f for f in self.s.firms.values() if f.sector == "MACHINERY"][:2]
        buyer.expected_roi = 0.65
        fees = defaultdict(int)
        equipment = buyer.machinery + buyer.structures
        self.assertEqual(self.s._invest(buyer, [buyer], 5000_00, 0, self.rev, fees), (0, 0))
        self.assertEqual(buyer.machinery + buyer.structures, equipment)
        self.assertEqual(buyer.last_rd_intensity, 0.0)
        self.assertFalse(self.rev or fees)
        before = self.s.ledger.get(supplier.fid, "deposit")
        stock = supplier.inventory
        capex, rd = self.s._invest(buyer, [buyer, supplier], 5000_00, 0, self.rev, fees)
        self.assertGreater(min(capex, rd), 0)
        self.assertEqual(self.s.ledger.get(supplier.fid, "deposit") - before, capex + rd)
        self.assertEqual(self.rev[supplier.fid], capex)
        self.assertEqual(fees[supplier.fid], rd)
        self.assertAlmostEqual(buyer.machinery + buyer.structures - equipment, stock - supplier.inventory)
        self.s.validate_sfc()

    def test_quarterly_returns_against_transfers_including_late_sales(self):
        # Reconstruct earnings independently from actual cash movements in Q1.
        sim = self.s
        sim._pending_policy = dict(announced_fed_rate_pct=0.5, announced_tax_mult=1.0, top_bracket_4_pct=38.0)
        profit = defaultdict(int)
        assets = {}
        transfer, invest, post = sim._transfer, sim._invest, sim.ledger.post

        def observe_transfer(payer, pb, payee, rb, cents):
            paid = transfer(payer, pb, payee, rb, cents)
            if paid:
                if payer in sim.firms and not assets:  # exclude investment outlays and dividends
                    profit[payer] -= cents
                if payee in sim.firms:
                    profit[payee] += cents
            return paid

        def observe_post(legs):
            # Government purchases and interest bypass the transfer helper.
            if any(account in ("tsa_fed", "bank_equity") for _, account, _ in legs):
                for entity, account, amount in legs:
                    if account == "deposit" and entity in sim.firms:
                        profit[entity] += amount
            return post(legs)

        def observe_invest(f, sellers, asset_val, *args):
            assets[f.fid] = asset_val
            return invest(f, sellers, asset_val, *args)

        with patch.object(sim, "_transfer", observe_transfer), patch.object(sim, "_invest", observe_invest), \
                patch.object(sim.ledger, "post", observe_post):
            state, _ = sim.step_town()
        self.assertGreater(state["capex_rd_k"], 0)
        self.assertEqual(len(assets), len(sim.firms))
        for fid, firm in sim.firms.items():
            expected = max(-0.5, min(0.85, profit[fid] * 4 / assets[fid]))
            self.assertAlmostEqual(firm.expected_roi, expected, msg=fid)
