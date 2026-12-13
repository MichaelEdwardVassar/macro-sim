import unittest

from clean_sfc_v5_0 import ClosedMacroEconomyV50
from clean_sfc_v5_3 import MacroEconomyV53
from manual_policy_sim_v53 import ControllableMacroEconomyV53


class BalanceSheets(unittest.TestCase):
    def test_reserves_are_financed_separately_from_capital(self):
        for cls in (ClosedMacroEconomyV50, MacroEconomyV53, ControllableMacroEconomyV53):
            with self.subTest(engine=cls.__name__):
                sim = cls()
                get = sim.ledger.get
                equity = 0
                for bank in sim.banks:
                    capital = -get(bank, "bank_equity")
                    equity += capital
                    self.assertEqual(get(bank, "fed_borrowing"), -700_000_00)
                    self.assertEqual(get(bank, "reserves"), 700_000_00 + capital)
                    self.assertEqual(get(bank, "loans") + get(bank, "mortgages"), -get(bank, "deposit_liab"))
                self.assertEqual(get("Fed", "discount_loans"), 2 * 700_000_00)
                self.assertEqual(get("Fed", "tbills"), equity)
                self.assertEqual(get("Treasury", "tbill_liab"), -equity)
                self.assertEqual(get("Treasury", "tsa_fed"), 0)
                sim.validate_sfc()

    def test_bank_misallocation_passes_global_and_bilateral_sums(self):
        sim = MacroEconomyV53()
        sim.ledger.post([("BankA", "reserves", 1), ("BankB", "reserves", -1)])
        self.assertEqual(sum(sim.ledger.balances.values()), 0)
        with self.assertRaisesRegex(AssertionError, "BankA balance sheet off by 1 cent"):
            sim.validate_sfc()

    def test_fed_misallocation_is_detected(self):
        sim = MacroEconomyV53()
        sim.ledger.post([("Fed", "tbills", -1), ("Shareholders", "tbills", 1)])
        with self.assertRaisesRegex(AssertionError, "Fed balance sheet"):
            sim.validate_sfc()

    def test_new_advances_and_manual_policy(self):
        sim = ControllableMacroEconomyV53()
        sim._settle_reserves("BankA", 3_000_000_00)
        self.assertGreater(sim.ledger.get("Fed", "discount_loans"), 1_400_000_00)
        sim.validate_sfc()
        for rate in (0.5, 16.0, 0.5):
            sim.set_manual_policy(fed_rate_pct=rate, reserve_req_pct=40.0)
            sim.step_town()
            sim.validate_sfc()
