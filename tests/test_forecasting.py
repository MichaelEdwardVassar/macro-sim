"""CPU checks. Run once per SFC_FORECAST_SCHEMA value."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock
import unittest

import build_dataset_v51 as data
import eval_v51_benchmarks as bench
import eval_v51_rollout_80q as roll
import train_24b_grpo as train


class ForecastTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.episodes = data._simulate_world_worker((0, 31, 1, 8, True, 0.35, 0.0))
        cls.episode = json.loads(cls.episodes[0])
        cls.state = cls.episode["true_states_4q"][0]
        cls.pol = cls.episode["policies_4q"][1]
        cls.zeros = dict.fromkeys(data.TARGETS, 0.0)

    def test_truth_beats_same_sign_tweak_and_flat_guess(self):
        truth = dict(self.zeros, d_unemployed=2, d_vacancies=13, d_mean_tfp=-0.0012)
        wrong = dict(truth, d_unemployed=0.1538)
        self.assertIs(train.score_single_delta, bench.score_single_delta)
        self.assertEqual(train.score_single_delta(truth, True, truth), 1.0)
        ex = bench.EvalExample(0, [], [], {}, truth, False, [])
        for pred in (wrong, self.zeros, dict(truth, d_mean_tfp=0.0), dict(truth, d_land_price_pct=0.0001)):
            reward = train.score_single_delta(pred, True, truth)
            self.assertLess(reward, 1.0)
            result = bench.score_predictions([ex], [pred])
            self.assertEqual(result["rlvr_reward"], round(reward, 4))
        self.assertEqual(bench.score_predictions([ex, ex], [truth, None])["sign_acc_pct"], 50.0)
        self.assertEqual(train.score_single_delta(self.zeros, True, self.zeros), 1.0)
        with self.assertRaises(ValueError):
            bench.score_predictions([ex], [])

    def test_invalid_predictions_are_never_rewarded(self):
        self.assertIs(train.parse_pred_v51, bench.extract_pred_json)
        bad = [dict(self.zeros, d_mean_tfp=v) for v in (True, "0", None, float("nan"), float("inf"), 10**400)]
        bad += [dict(self.zeros, extra=1), {"d_unemployed": 0}]
        for pred in bad:
            text = json.dumps(pred)
            self.assertIsNone(bench.extract_pred_json(text)[0])
            self.assertEqual(train.score_single_delta(pred, True, self.zeros), 0)
            self.assertEqual(train.sfc_v51_1step_reward([text], [self.zeros]), [0.0])

    def test_price_error_correction_uses_noisy_anchor_once(self):
        last = dict(self.state, house_price_usd=1000, land_price_usd=1000)
        for price in (900, 1100):
            noisy = dict(last, house_price_usd=price, land_price_usd=price, _true_unperturbed=last)
            delta = data.compute_deltas_v51(noisy, last, damping=0.8)
            result = data.integrate_step_v51(noisy, self.pol, delta)
            for k in ("house_price_usd", "land_price_usd"):
                self.assertAlmostEqual(result[k], 1000 + 0.2 * (price - 1000), places=1)

    def test_signed_mean_tfp_and_capital_without_artificial_ceiling(self):
        prev = dict(self.state, bank_car_pct=78.91, economy_mean_tfp=1.02)
        curr = dict(prev, economy_mean_tfp=1.01)
        delta = data.compute_deltas_v51(prev, curr)
        self.assertEqual(delta["d_mean_tfp"], -0.01)
        nxt, _, violations, _ = roll.integrate_predicted_state(prev, self.pol, delta)
        self.assertEqual(nxt["bank_car_pct"], 78.91)
        self.assertEqual(nxt["economy_mean_tfp"], 1.01)
        self.assertFalse(violations["tfp_decay_violation"])
        self.assertEqual(nxt, data.integrate_step_v51(prev, self.pol, delta))

    def test_report_before_feedback(self):
        delta = dict(self.zeros, d_unemployed=-self.state["unemployed"] - 1)
        nxt, _, violations, _ = roll.integrate_predicted_state(self.state, self.pol, delta)
        self.assertTrue(violations["negative_stock_violation"])
        self.assertEqual(nxt["unemployed"], 0)
        self.assertEqual(nxt, data.integrate_step_v51(self.state, self.pol, delta))

    def test_schema_and_episodes_round_trip(self):
        self.assertEqual(len(self.episodes), 3)
        self.assertEqual(json.loads(self.episodes[-1])["true_states_4q"][-1]["quarter"], 24)
        self.assertEqual(len(data.TARGETS), 15 if data.SCHEMA == "housing" else 11)
        self.assertEqual(set(bench.TARGET_TO_STATE_KEY.values()), set(roll.LEVEL_SCALES_V51))
        self.assertEqual(set(train.LEVEL_ANCHOR_SCALES), set(roll.LEVEL_SCALES_V51))
        self.assertEqual("foreclosures" in self.state, data.SCHEMA == "v51")
        for target in data.HOUSING_TARGETS.values():
            self.assertEqual(target.level in self.state, data.SCHEMA == "housing")
        for line in self.rows:
            obj = json.loads(line)
            self.assertNotIn("_true_unperturbed", line)
            self.assertEqual(train.parse_pred_v51(obj["completion_sft"]), (obj["ground_truth"], True))
            self.assertNotIn("crime_incidents", line)
            self.assertEqual(obj["forecast_format"], data.FORMAT)
        for line in self.episodes:
            ep = json.loads(line)
            prev = ep["init_window_4q"][-1]
            for pol, curr in zip(ep["policies_4q"], ep["true_states_4q"]):
                delta = data.compute_deltas_v51(prev, curr, damping=1.0)
                nxt = data.integrate_step_v51(prev, pol, delta)
                self.assertEqual(nxt, roll.integrate_predicted_state(prev, pol, delta)[0])
                for target in data.TARGETS.values():
                    k = target.level
                    tol = prev[k] * 0.000051 + 0.051 if target.percent_change else 1e-6
                    self.assertAlmostEqual(nxt[k], curr[k], delta=tol)
                prev = nxt

    def test_training_loader_rejects_unversioned_and_mixed_rows(self):
        load = Mock()
        rows = load.return_value
        for formats in ([], [data.FORMAT, "old"]):
            rows.column_names = ["forecast_format"] if formats else []
            rows.unique.return_value = formats
            with self.assertRaisesRegex(ValueError, "regenerate"):
                train._load_rows(load, "train.jsonl")
        rows.unique.return_value = [data.FORMAT]
        self.assertIs(train._load_rows(load, "train.jsonl"), rows)
        with self.assertRaises(ValueError):
            train.sfc_v51_1step_reward([], [self.zeros])

    def test_schema_mismatch_requires_regeneration(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "old.jsonl"
            row = json.loads(self.rows[0])
            del row["forecast_format"]
            path.write_text(json.dumps(row))
            with self.assertRaisesRegex(ValueError, "regenerate"):
                bench.load_jsonl_examples(path)
