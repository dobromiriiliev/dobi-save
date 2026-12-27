import argparse
import io
import json
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from token_harness.budget import add_commands, budget


def trial(case="one", group="all", **arms):
    return [
        dict(
            case=case,
            group=group,
            trial=1,
            arm=arm,
            passed=True,
            requests=[dict(id=f"{case}_{arm}", fresh=n, writes=0, reads=0, output=0)],
        )
        for arm, n in arms.items()
    ]


class BudgetTests(unittest.TestCase):
    def test_multiple_groups_and_arms(self):
        rows = trial(baseline=10, low=6, medium=7)
        rows += trial("two", "hard", baseline=16, medium=11, low=5)
        rows[-1]["passed"] = False
        result = budget(reversed(rows), min_pairs=1)
        self.assertTrue(result["accepted"])
        self.assertEqual(result["groups"]["all"]["recommendation"], "low")
        self.assertEqual(result["groups"]["hard"]["recommendation"], "medium")
        self.assertFalse(budget(rows)["accepted"])

    def test_default_guards_cache_tradeoff_and_explicit_weights(self):
        rows = trial(high=100, low=30)
        rows[1]["requests"][0].update(reads=120, output=10, writes=5)

        def compare(weights=None):
            return budget(rows, baseline="high", weights=weights, min_pairs=1)

        self.assertFalse(compare()["accepted"])
        self.assertFalse(compare([1, 1, 1, 1])["accepted"])
        weighted = compare([10, 12, 1, 40])
        self.assertTrue(weighted["accepted"])
        self.assertEqual(weighted["groups"]["all"]["arms"]["low"]["units"], 880)

    def test_failures_in_cost_per_pass_and_paired_reversals(self):
        rows = trial(baseline=12, low=1, fail=1) + trial(
            "two", baseline=19, low=8, fail=3
        )
        for i in (0, 2, 4, 5):
            rows[i]["passed"] = False
        result = budget(rows)
        self.assertFalse(result["accepted"])
        arms = result["groups"]["all"]["arms"]
        self.assertEqual(arms["low"]["units_per_pass"], 9)
        self.assertEqual(arms["low"]["lost_passes"], 1)
        self.assertEqual(arms["low"]["gained_passes"], 1)
        self.assertIsNone(arms["fail"]["units_per_pass"])

    def test_holdout_no_retuning_or_case_overlap(self):
        rows = trial(baseline=9, low=6, medium=8)
        other = trial("two", baseline=9, low=10, medium=1)
        result = budget(rows, min_pairs=1, holdout=other)
        self.assertEqual(result["groups"]["all"]["calibration_choice"], "low")
        self.assertIsNone(result["groups"]["all"]["recommendation"])
        with self.assertRaisesRegex(ValueError, "disjoint"):
            budget(
                rows,
                holdout=[dict(r, trial=2, requests=[], no_calls=True) for r in rows],
            )
        with self.assertRaisesRegex(ValueError, "missing"):
            budget(rows, min_pairs=1, holdout=other[::2])

    def test_retry_retrieval_and_prefix(self):
        rows = trial(baseline=100, low=5)
        calls = rows[1]["requests"]
        calls[0]["modules"] = ["static", "x", "tail"]
        for n, (kind, modules) in enumerate(
            [
                ("retry", ["static", "y", "tail"]),
                ("retrieval", ["static", "y", "tail", "new"]),
            ]
        ):
            calls.append(dict(calls[0], id=str(n), kind=kind, modules=modules))
        result = budget(rows, min_pairs=1)
        s = result["groups"]["all"]["arms"]["low"]
        self.assertEqual(
            (s["units"], s["retry_units"], s["retrieval_units"]), (15, 5, 5)
        )
        self.assertEqual(s["untagged_calls"], 1)
        self.assertEqual(
            s["prefix"],
            dict(
                transitions=2,
                prefix_breaks=1,
                shared_modules=4,
                unchanged_after_break=1,
            ),
        )
        self.assertNotIn("static", json.dumps(result))

    def test_ties_zero_baseline_and_explicit_no_calls(self):
        rows = trial(baseline=10, medium=4, low=4)
        group = budget(rows, min_pairs=1)["groups"]["all"]
        self.assertEqual(group["recommendation"], "low")
        rows[0].update(no_calls=True, requests=[])
        self.assertFalse(budget(rows, min_pairs=1)["accepted"])
        rows[1].update(no_calls=True, requests=[])
        self.assertFalse(budget(rows, min_pairs=1)["accepted"])
        rows[0].update(no_calls=False, requests=trial(baseline=1)[0]["requests"])
        self.assertTrue(budget(rows, min_pairs=1)["accepted"])

    def test_invalid_inputs(self):
        rows = trial(baseline=8, low=3)
        for weights in ([0] * 4, [1, 0, 0], [1, -1, 0, 0], [True, 0, 0, 0]):
            with self.assertRaises(ValueError):
                budget(rows, weights=weights)
        for invalid in (
            [],
            rows[:1],
            rows + rows,
            rows + trial("two", baseline=3),
            rows + trial("one", "other", low=1),
            [rows[0], dict(rows[1], requests=rows[0]["requests"])],
            [rows[0], dict(rows[1], requests=[])],
            [rows[0], dict(rows[1], passed=1)],
        ):
            with self.assertRaises(ValueError):
                budget(invalid)
        for fields in (
            dict(writes=True),
            dict(kind="unknown"),
            dict(modules="text"),
            dict(modules=["secret info"]),
            dict(prompt="private"),
        ):
            bad = dict(rows[1]["requests"][0], **fields)
            with self.assertRaises(ValueError):
                budget([rows[0], dict(rows[1], requests=[bad])])

    def test_cli_sample(self):
        parser = argparse.ArgumentParser()
        add_commands(parser.add_subparsers())
        path = Path(__file__).resolve().parents[1] / "examples" / "runs.jsonl"
        args = parser.parse_args(["budget", str(path), "--json"])
        with redirect_stdout(io.StringIO()) as output:
            self.assertEqual(args.handler(args), 0)
        summary = json.loads(output.getvalue())["groups"]["all"]["arms"]
        self.assertEqual(summary["candidate"]["units"], 1400)
        args.min_pairs = 3
        args.json = False
        with redirect_stdout(io.StringIO()) as output:
            self.assertEqual(args.handler(args), 1)
        self.assertIn("too few pairs", output.getvalue())
