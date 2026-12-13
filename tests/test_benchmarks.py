import json
from dataclasses import replace
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import eval_v51_benchmarks as bench
import eval_v51_rollout_80q as roll
from build_dataset_v51 import _simulate_world_worker


class BenchmarkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, _ = _simulate_world_worker((0, 19, 1, 8, False, 0.0, 0.0))

    def test_sample_covers_all_world_blocks(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "worlds.jsonl"
            path.write_text((self.rows[0] + "\n") * 2400)
            sample = bench.load_jsonl_examples(path, max_rows=600)
            self.assertEqual(len(sample), 600)
            self.assertEqual({ex.idx // 60 for ex in sample}, set(range(40)))
            self.assertEqual(set(Counter(ex.idx // 60 for ex in sample).values()), {15})
            self.assertEqual([ex.idx // 4 for ex in sample], list(range(600)))
            self.assertEqual({ex.idx % 4 for ex in sample}, set(range(4)))
            self.assertEqual([e.idx for e in bench.load_jsonl_examples(path, 600)], [e.idx for e in sample])
            self.assertEqual(len(bench.load_jsonl_examples(path, 2400)), 2400)
            with self.assertRaises(ValueError):
                bench.load_jsonl_examples(path, max_rows=0)

    def test_sparse_mc_predictions_follow_file_indices_and_input_order(self):
        # A dense replay is the reference for a sparse, reordered selection.
        raw, _ = _simulate_world_worker((0, 1001, 40, 4, False, 0.0, 0.15))
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "eval.jsonl"
            path.write_text("\n".join(raw))
            examples = bench.load_jsonl_examples(path)
        _, full = bench._mc_1step_world_worker((1001 * 131, 1001 * 977, 4, None, 1, True))
        selected = [examples[3], examples[1]]
        self.assertEqual(bench.compute_heldout_mc_ceiling(selected, 1), [full[3], full[1]])
        self.assertEqual(bench.compute_heldout_mc_ceiling(selected, 0), [])
        wrong = replace(examples[1], idx=0)
        with self.assertRaisesRegex(ValueError, "MC replay mismatch"):
            bench.compute_heldout_mc_ceiling([wrong], 1)

    def test_dollar_baseline_keeps_every_non_price_target(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "train.jsonl"
            path.write_text("\n".join(self.rows))
            data = bench.load_jsonl_examples(path)
        model = bench.MultiTargetRidgeForecaster()
        model.fit(data)
        alternative = bench.DollarPriceRidge(model, data)
        base = model.predict_all(data)
        other = alternative.predict_all(data)
        for a, b in zip(base, other):
            for key in a.keys() - {"d_land_price_pct", "d_house_price_pct"}:
                self.assertEqual(a[key], b[key])
        self.assertNotEqual(base, other)
        self.assertEqual(model.predict_all(data), base)
        self.assertNotIn("NaN", json.dumps(other, allow_nan=False))

    def test_short_rollout_omits_future_buckets(self):
        worlds = roll.generate_80q_eval_worlds(1, 0, horizon=3, warmup_qtrs=4, mc_runs=0)
        recs = roll.rollout_tabular_forecaster(worlds, None, 3)
        report = roll.summarize_80q_rollout(worlds, recs)
        self.assertEqual(len(report["buckets"]), 1)
        self.assertEqual(next(iter(report["buckets"].values()))["valid_json_pct"], 100.0)
