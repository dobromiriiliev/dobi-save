import json
from pathlib import Path
import subprocess
import sys
import unittest

import token_harness as h

ROOT = Path(__file__).resolve().parents[1]


def sample():
    return list(h.read_runs((ROOT / "examples/runs.jsonl").read_text().splitlines()))


class Usage(unittest.TestCase):
    def test_openai(self):
        row = h.openai(
            "a",
            dict(
                input_tokens=100,
                output_tokens=42,
                total_tokens=142,
                input_tokens_details=dict(cached_tokens=70, cache_write_tokens=20),
                output_tokens_details=dict(reasoning_tokens=37),
            ),
        )
        self.assertEqual(row, dict(id="a", fresh=10, writes=20, reads=70, output=42))

    def test_no_separate_writes(self):
        row = h.openai(
            "a",
            dict(
                input_tokens=91,
                output_tokens=16,
                input_tokens_details=dict(cached_tokens=70),
            ),
        )
        self.assertEqual((row["fresh"], row["writes"]), (21, 0))

    def test_anthropic(self):
        row = h.anthropic(
            "b",
            dict(
                input_tokens=10,
                cache_read_input_tokens=70,
                cache_creation_input_tokens=20,
                output_tokens=42,
            ),
        )
        self.assertEqual(row, dict(id="b", fresh=10, writes=20, reads=70, output=42))

    def test_missing_and_inconsistent(self):
        with self.assertRaises(ValueError):
            h.anthropic("b", dict(input_tokens=12, output_tokens=10))
        for reads, total in [(11, 12), (2, 13), (True, 12)]:
            with self.assertRaises(ValueError):
                h.openai(
                    "a",
                    dict(
                        input_tokens=10,
                        output_tokens=2,
                        total_tokens=total,
                        input_tokens_details=dict(cached_tokens=reads),
                    ),
                )


class Pairs(unittest.TestCase):
    def test_whole_run_and_deltas(self):
        r = h.compare(sample())
        self.assertTrue(r["accepted"])
        self.assertEqual([v["delta"] for v in r["details"]], [-400, 100])
        self.assertEqual(r["totals"]["baseline"]["calls"], 3)
        self.assertEqual(r["totals"]["candidate"]["processed"], 3600)
        self.assertAlmostEqual(r["reduction_pct"]["excluding_reads"], 100 * 300 / 1700)
        self.assertAlmostEqual(r["reduction_pct"]["processed"], 100 * 2100 / 5700)

    def test_metric_and_threshold(self):
        self.assertFalse(h.compare(sample(), min_reduction=20)["accepted"])
        self.assertTrue(
            h.compare(sample(), metric="processed", min_reduction=20)["accepted"]
        )
        self.assertFalse(h.compare(sample(), min_pairs=3)["accepted"])
        for val in [float("nan"), True, 101, -1]:
            with self.assertRaises(ValueError):
                h.compare(sample(), min_reduction=val)

    def test_ids_and_schema(self):
        for bad in [[], sample()[:-1], sample() + sample()[:1], [{}]]:
            with self.assertRaises(ValueError):
                h.compare(bad)
        rows = sample()
        rows[1]["requests"][0]["id"] = "a2"
        with self.assertRaises(ValueError):
            h.compare(rows)
        with self.assertRaises(ValueError):
            list(h.read_runs(['{"case":"x","case":"y"}']))

    def test_missing_usage(self):
        rows = sample()
        rows[0]["requests"] = []
        with self.assertRaises(ValueError):
            h.compare(rows)
        rows[0]["no_calls"] = True
        self.assertEqual(h.compare(rows)["totals"]["baseline"]["calls"], 1)

    def test_no_baseline(self):
        rows = sample()[:2]
        rows[0].update(requests=[], no_calls=True)
        result = h.compare(rows)
        self.assertFalse(result["accepted"])
        self.assertIsNone(result["reduction_pct"]["processed"])

    def test_strict_types(self):
        for value in [True, -1, 1.2, "2", None]:
            rows = sample()
            rows[0]["requests"][0]["fresh"] = value
            with self.assertRaises(ValueError):
                h.compare(rows)
        for key, value in [
            ("passed", 1),
            ("text", "hi"),
            ("trial", True),
            ("case", "secret/path"),
        ]:
            rows = sample()
            rows[1][key] = value
            with self.assertRaises(ValueError):
                h.compare(rows)

    def test_failures_count(self):
        for i in (0, 1):
            rows = sample()
            rows[i]["passed"] = False
            result = h.compare(rows)
            self.assertFalse(result["accepted"])
            self.assertEqual(result["totals"]["candidate"]["processed"], 3600)

    def test_alternate_and_grade(self):
        calls = []

        def solve(x):
            calls.append(x)
            return x + 1, [
                h.request(f"e{len(calls)}", fresh=20, writes=0, reads=0, output=2)
            ]

        records = list(
            h.run_pairs({"math": 7}, solve, solve, lambda x, a: a == x + 1, trials=2)
        )
        self.assertEqual(
            [v["arm"] for v in records],
            ["baseline", "candidate", "candidate", "baseline"],
        )
        self.assertTrue(h.compare(records)["accepted"])
        self.assertNotIn("answer", records[0])

    def test_bad_grader(self):
        with self.assertRaises(ValueError):
            list(
                h.run_pairs(
                    {"a": 1}, lambda x: (x, []), lambda x: (x, []), lambda x, a: 1
                )
            )


class Selection(unittest.TestCase):
    def test_coalesce(self):
        out = h.excerpt("a\nb\nc\nd\ne\nf", ["C", "d"])
        self.assertEqual(out, "[omitted 1-1]\n2: b\n3: c\n4: d\n5: e\n[omitted 6-6]\n")

    def test_bytes(self):
        self.assertEqual(h.excerpt("π", ["Π"], limit_bytes=6), "1: π\n")
        with self.assertRaises(ValueError):
            h.excerpt("π", ["π"], limit_bytes=5)

    def test_no_match_and_bad_terms(self):
        for term in (["no"], [""], [], "foo"):
            with self.assertRaises(ValueError):
                h.excerpt("foo", term)
        with self.assertRaises(ValueError):
            h.probe("foo", ["foo"], ["absent"])

    def test_context_lost(self):
        text = (ROOT / "examples/queue.log").read_text()
        args = (text, ["P7"], ["Destination offline", "Moved to quarantine"])
        self.assertTrue(h.probe(*args)["passed"])
        self.assertEqual(h.probe(*args, radius=0)["missing_positions"], [1, 2])
        self.assertEqual(
            h.probe(*args, measure=lambda s: len(s.splitlines()))["source"], 13
        )

    def test_cli_status(self):
        for args, code in [
            ([], 0),
            (["--min-pairs", "3"], 1),
            (["--min-pairs", "0"], 2),
        ]:
            p = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "token_harness",
                    "compare",
                    "examples/runs.jsonl",
                    "--json",
                    *args,
                ],
                cwd=ROOT,
                capture_output=True,
                text=True,
            )
            self.assertEqual(p.returncode, code, p.stderr)
            if code != 2:
                self.assertEqual(json.loads(p.stdout)["accepted"], code == 0)


if __name__ == "__main__":
    unittest.main()
