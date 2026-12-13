import os
from pathlib import Path
import subprocess
import sys
import unittest

from paired_policy_v53 import PolicyExperiment, paired_rows


class PolicyTests(unittest.TestCase):
    def test_replay_does_not_require_a_python_hash_seed(self):
        code = """
import hashlib
from clean_sfc_v5_3 import MacroEconomyV53
sim = MacroEconomyV53(137, 997)
for _ in range(3):
    state, diag = sim.step_town()
    print(state, diag, hashlib.sha256(repr(sorted(sim.ledger.balances.items())).encode()).hexdigest())
"""
        def run(seed):
            return subprocess.check_output(
                [sys.executable, "-c", code], cwd=Path(__file__).resolve().parents[1],
                env=dict(os.environ, PYTHONHASHSEED=seed),
            )
        self.assertEqual(run("0"), run("1"))

    def test_equal_rate_controls_have_identical_paths(self):
        rows = list(paired_rows(1, warmup=2, warmup_rate=4.5, quarters=3, low=4.5, high=4.5))
        self.assertEqual(len(rows), 6)
        self.assertEqual([dict(r, arm="high") for r in rows[:3]], rows[3:])
        self.assertEqual({r["top_tax_pct"] for r in rows}, {38.0})
        self.assertEqual({r["quarter"] for r in rows}, {3, 4, 5})

    def test_entry_and_servicing_channels_are_separate(self):
        sim = PolicyExperiment()
        sim.policy_rate = 0.16
        rate = sim._mortgage_rate("BankA")
        self.assertEqual(sim._servicing_rate("BankA"), rate)
        sim.service_policy_pct = 0.5
        self.assertAlmostEqual(sim._servicing_rate("BankA"), rate - 0.155)
        self.assertEqual(sim._mortgage_rate("BankA"), rate)
        self.assertEqual(sim.FIRST_HOME_RATE_CUTOFF, 0.135)
        self.assertEqual(sim.UPGRADE_RATE_CUTOFF, 0.115)
        state, d = sim.step_town()
        self.assertEqual(state["foreclosures"], d["home_foreclosures"] + d["firm_defaults"])

    def test_rate_only_design_from_initialization(self):
        rows = list(paired_rows(3, warmup=0, quarters=1, channels=True))
        self.assertEqual([r["fed_rate_pct"] for r in rows], [0.5, 16.0, 16.0, 16.0])
        self.assertEqual([r["quarter"] for r in rows], [1] * 4)
        self.assertEqual([r["top_tax_pct"] for r in rows], [38.0] * 4)
