"""Independent decoders for the field-local representations."""

import random
import re
import unittest
from unittest.mock import patch

from test_hook import event
from token_harness import hook


def restore(value):
    if value.startswith("[tuh:literal "):
        aliases = {}
        while value.startswith("[tuh:literal "):
            label, value = value.split("\n", 1)
            alias, definition = (
                label.removeprefix("[tuh:literal ").removesuffix("]").split(" = ", 1)
            )
            assert alias not in aliases
            aliases[alias] = definition
        return re.sub(r"@[A-H]:", lambda m: aliases[m[0]], value)
    if value.startswith("[tuh:replace "):
        label, body = value.split("\n", 1)
        path = label.removeprefix("[tuh:replace @P/ with ").removesuffix("]")
        return body.replace("@P/", path)
    lines = iter(value.split("\n"))
    output = []
    blocks = {}
    for line in lines:
        if m := re.fullmatch(r"\[tuh:lines (\d+)-(\d+) width (\d+) (tab|:|-)\]", line):
            start, end, width = map(int, m.groups()[:3])
            sep = "\t" if m[4] == "tab" else m[4]
            for n in range(start, end + 1):
                output.append(str(n).rjust(width) + sep + next(lines))
        elif m := re.fullmatch(r"\[tuh:excerpt (\d+), (\d+) lines\]", line):
            blocks[m[1]] = [next(lines) for _ in range(int(m[2]))]
            output.extend(blocks[m[1]])
        elif m := re.fullmatch(r"\[tuh:repeat excerpt (\d+)\]", line):
            output.extend(blocks[m[1]])
        else:
            output.append(line)
    return "\n".join(output)


def numbered(start=87, count=95, sep="\t", width=6):
    return "\n".join(
        str(i).rjust(width) + sep + ("" if i % 7 == 0 else "    item = 'α'  ")
        for i in range(start, start + count)
    )


class Compaction(unittest.TestCase):
    def check_roundtrip(self, source, marker):
        result = hook.compact(source)
        self.assertIn(marker, result)
        self.assertEqual(restore(result), source)
        self.assertEqual(hook.compact(result), result)
        self.assertLess(len(result.encode()), len(source.encode()))

    def test_locations_whitespace_and_empty_lines(self):
        for sep in ("\t", ":", "-"):
            for width in (0, 2, 3, 6):
                for ending in ("", "\n", "\n\n"):
                    self.check_roundtrip(
                        numbered(sep=sep, width=width) + ending, "[tuh:lines 87-126 "
                    )

    def test_restart_after_gaps_and_padding_changes(self):
        data = numbered(count=41) + "\n000128\tleave alone\n" + numbered(131, 36, ":")
        result = hook.compact(data)
        self.assertIn("   127\t", result)
        self.assertIn("000128\tleave alone\n[tuh:lines 131-166 width 6 :]", result)
        self.assertEqual(restore(result), data)

    def test_shared_directory_inside_different_messages(self):
        path = "/Application tree/packages/unicode-α/releases/"
        data = "".join(f"{i} {path}job-{i}.py\n" for i in range(40))
        self.check_roundtrip(data, f"[tuh:replace @P/ with {path}]")
        self.assertEqual(hook.compact("@P/existing\n" + data), "@P/existing\n" + data)

    def test_disjoint_exact_copies_with_differences_and_multiple_references(self):
        a = [f"item {i} " + "a" * 65 for i in range(12)]
        b = [*a]
        b[6] += " changed"
        data = "\n".join(a + ["WARNING"] + b + ["final", ""])
        self.check_roundtrip(data, "[tuh:repeat excerpt 2]")
        self.assertIn(" changed", hook.compact(data))
        self.assertIn("WARNING", hook.compact(data))

    def test_no_cross_command_state_or_lookalike_merges(self):
        rng = random.Random(330)
        for _ in range(100):
            template = ["row " + str(i) + "α" * 32 for i in range(14)]
            rows = rng.choices(template, k=100)
            start = rng.randrange(70)
            rows[82:94] = rows[start : start + 12]
            rows[86] += " "
            self.check_roundtrip("\n".join(rows), "[tuh:excerpt ")
        self.assertEqual(hook.compact(numbered(count=10)), numbered(count=10))

    def test_small_gain_and_malformed_numbering(self):
        for text in (
            numbered(count=15) + "x" * 1500,
            numbered() + "x" * 18000,
            "\n".join(f"{i:05d}: data for item" for i in range(90)),
        ):
            self.assertEqual(hook.compact(text), text)
        with patch.object(hook, "MAX_ROWS", 20):
            self.assertEqual(hook.compact(numbered()), numbered())

    def test_guards_and_client_shapes(self):
        text = numbered()
        for prefix in ("[tuh:lines ", "\r", "\x1b", "\x00", "diff --git ", '{"x":"'):
            self.assertEqual(hook.compact(prefix + text), prefix + text)
        for client, response in (
            ("codex", text),
            ("claude", dict(stdout=text, stderr="")),
        ):
            self.assertTrue(hook.handle(client, event(response)))
            self.assertIsNone(
                hook.handle(client, event(response, "cat file # " + hook.RAW))
            )
            self.assertIsNone(hook.handle(client, event(response), ("cat",)))

    def test_repeated_literals_keep_differences_and_diagnostics(self):
        prefix = "2026-01-20 11:22:33.444 worker α  ready on "
        suffix = "  region=west shard=3 attempt=1  "
        text = "".join(f"{prefix}{i}{suffix}\n" for i in range(56))
        text += "WARNING a different row\n"
        for ending in ("", "\n", "  final"):
            self.check_roundtrip(text + ending, "[tuh:literal @A:")
        self.assertIn("[tuh:literal @B:", hook.compact(text))
        self.assertIn("WARNING a different row", hook.compact(text))
        for prefix in ("@A:", "@H:", "@P/", "\0", "diff --git ", "{", "[tuh:"):
            self.assertEqual(hook.compact(prefix + text), prefix + text)
        for client, result in (
            ("codex", text),
            ("claude", dict(stdout=text, stderr="")),
        ):
            self.assertTrue(hook.handle(client, event(result)))
            self.assertIsNone(hook.handle(client, event(result, "cat f # " + hook.RAW)))
            self.assertIsNone(hook.handle(client, event(result), ("cat",)))

    def test_literal_collision_budget_and_cost(self):
        rng = random.Random(305)
        for _ in range(35):
            text = "".join(
                f"job {i} プロジェクト δ 2026-02-02 task=worker-{rng.randrange(100)} value={rng.random()}\n"
                for i in range(65)
            )
            self.check_roundtrip(text, "[tuh:literal ")
        with patch.object(hook, "MAX_WINDOWS", 1):
            self.assertEqual(hook.compact(text), text)
        huge = "".join(
            f"job {n} build=31 branch=main target=test size={n}\n" for n in range(3000)
        )
        self.assertEqual(hook.compact(huge), huge)
