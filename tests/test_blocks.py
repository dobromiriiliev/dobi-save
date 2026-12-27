import random
import unittest
from unittest.mock import patch

from token_harness import hook
from token_harness.demo import BLOCK, FAILURE, examples
from test_hook import event


class RabinKarp(unittest.TestCase):
    def test_exact_demo(self):
        text = BLOCK * 120 + FAILURE
        self.assertEqual(
            hook.compact(text), "[tuh:block 3 lines x120]\n" + BLOCK + FAILURE
        )
        self.assertEqual(hook.compact(hook.compact(text)), hook.compact(text))

    def test_changed_middle_line_splits_a_run(self):
        changed = BLOCK.replace("no worker available", "WARNING distinct event")
        text = BLOCK * 65 + changed + BLOCK * 60 + FAILURE
        result = hook.compact(text)
        self.assertIn("WARNING distinct event", result)
        self.assertTrue(result.endswith(FAILURE))
        self.assertEqual(result.count("WARNING distinct event"), 1)
        self.assertEqual(result.count("[tuh:block"), 2)

    def test_hash_collisions_alone_never_count_as_matches(self):
        rows = ["same", "a" * 90, "same", "b" * 90] + [str(i) for i in range(30)]
        with patch.object(hook, "MASK", 0):
            self.assertEqual(list(hook.repeated_blocks(rows)), [])
            self.assertEqual(list(hook.repeated_blocks(rows * 3)), [(0, len(rows), 3)])

    def test_lookalikes_spaces_and_unicode(self):
        a, b = "é🎆file " * 24, "e\u0301🎆file " * 24
        self.assertFalse(list(hook.repeated_blocks(["heading", a, "heading", b])))
        self.assertFalse(
            list(hook.repeated_blocks(["heading", a, "heading", a.rstrip()]))
        )
        self.assertEqual(
            list(hook.repeated_blocks(["head", "head", a] * 5)), [(0, 3, 5)]
        )

    def test_period_and_row_caps(self):
        block = [f"row {i:03d}" for i in range(hook.MAX_PERIOD)]
        self.assertEqual(list(hook.repeated_blocks(block * 2)), [(0, len(block), 2)])
        self.assertFalse(list(hook.repeated_blocks((block + ["longer"]) * 3)))
        self.assertFalse(
            list(hook.repeated_blocks(block * (hook.MAX_ROWS // len(block) + 1)))
        )

    def test_randomized_round_trip(self):
        rng = random.Random(402)
        for _ in range(250):
            block = [f"name {rng.randrange(5)} " * 3 for _ in range(rng.randint(2, 55))]
            rows = ["start"] + block * rng.randint(2, 20) + ["end"]
            rows[rng.randrange(len(rows))] += " changed"
            cursor, rebuilt = 0, []
            for index, width, copies in hook.repeated_blocks(rows):
                self.assertGreaterEqual(index, cursor)
                rebuilt.extend(rows[cursor:index])
                rebuilt.extend(rows[index : index + width] * copies)
                cursor = index + copies * width
            self.assertEqual(rebuilt + rows[cursor:], rows)

    def test_only_useful_savings(self):
        for name, text in examples():
            if name == "Distinct messages":
                self.assertEqual(hook.compact(text), text)
            else:
                self.assertLess(len(hook.compact(text)), len(text))
        small = BLOCK * 3
        self.assertEqual(hook.compact(small), small)

    def test_exclusions_support_paths_and_pipelines_without_partial_matches(self):
        log = BLOCK * 140
        for client, response in [
            ("codex", log),
            ("claude", dict(stdout=log, stderr="")),
        ]:
            for cmd in ("cat /bin/my-filter", "cat log | my-filter", "cat 'my-filter'"):
                self.assertIsNone(
                    hook.handle(client, event(response, cmd), ["my-filter"])
                )
            self.assertTrue(
                hook.handle(
                    client, event(response, "cat my-filter-test"), ["my-filter"]
                )
            )
