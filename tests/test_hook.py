import json
from pathlib import Path
import subprocess
import sys
import unittest

from token_harness.hook import MAX_EVENT, compact, handle

LINE = "worker waiting for the next item\n"
LOG = LINE * 300 + "failed item 17"
SCRIPT = Path(__file__).resolve().parents[1] / "token_harness" / "hook.py"


def event(response, cmd="cat fixture.log"):
    return dict(
        hook_event_name="PostToolUse",
        tool_name="Bash",
        tool_input=dict(command=cmd),
        tool_response=response,
    )


class Filter(unittest.TestCase):
    def test_order_counts_and_final_newline(self):
        s = "begin\n" + "[INFO] waiting\n" * 400 + "error on 8\n" + LINE * 250 + "end\n"
        self.assertEqual(
            compact(s),
            "begin\n[tuh:line x400] [INFO] waiting\nerror on 8\n[tuh:line x250] "
            + LINE
            + "end\n",
        )

    def test_trailing_blank_lines_do_not_overcount_the_final_newline(self):
        self.assertEqual(compact("begin\n" + "\n" * 5000), "begin\n[tuh:line x5000] \n")

    def test_codex_unknown_structured_status_passes_through(self):
        self.assertIsNone(handle("codex", event(dict(output=LOG), "make test")))

    def test_path_results_reconstruct_in_order(self):
        prefix = "libraries/example/very-long-directory/"
        rows = [f"file_{n}.txt:{n}:found" for n in range(150)]
        result = compact(
            "\n".join(prefix + row for row in rows) + "\nWARNING"
        ).splitlines()
        self.assertEqual(
            result, [f"[tuh:prefix for next 150 lines] {prefix}", *rows, "WARNING"]
        )

    def test_progress_keeps_percentages(self):
        result = compact("\n".join("." * 100 + f" [{i}%]" for i in range(100)))
        self.assertIn("[tuh:100 dots] [65%]", result)
        self.assertEqual(len(result.splitlines()), 100)

    def test_passthrough_when_unsuitable(self):
        for s in (
            "ok",
            LINE * 100,
            "\n".join(f"distinct line {x}" for x in range(900)),
            '{"x":\n' + LOG,
            '[\n "foo"\n' + LOG,
            "diff --git a b\n" + LOG,
            "header\n@@ code\n" + LOG,
            "\x00" + LOG,
            LOG + "\x1b",
            LOG + "\r",
            "[tuh:line x4] data\n" + LOG,
        ):
            self.assertEqual(compact(s), s)

    def test_small_gain_is_not_worth_a_rewrite(self):
        noisy = LINE * 10 + "\n".join(f"unique row {i}" for i in range(350))
        self.assertEqual(compact(noisy), noisy)

    def test_codex_bare_output_preserves_evidence(self):
        result = handle("codex", event(LOG))
        self.assertIs(result["continue"], False)
        self.assertIn("exit status unavailable", result["stopReason"])
        self.assertIn("x300", result["stopReason"])
        self.assertTrue(result["stopReason"].endswith("failed item 17"))
        self.assertNotIn("decision", result)

    def test_bare_codex_builds_pipelines_and_compound_commands_pass(self):
        for cmd in (
            "pytest",
            "make test",
            "cat file; exit 1",
            "cat file | sorter",
            "cat file\nrun-test",
            "ls $(run-test)",
            "rg test && test",
        ):
            self.assertIsNone(handle("codex", event(LOG, cmd)))

    def test_codex_keeps_structured_metadata(self):
        result = handle(
            "codex", event(dict(output=LOG, exit_code=2, duration_ms=5), "pytest")
        )
        self.assertEqual(
            json.loads(result["stopReason"]),
            dict(output=compact(LOG), exit_code=2, duration_ms=5),
        )

    def test_large_codex_replacements_are_skipped(self):
        self.assertIsNone(handle("codex", event(LOG * 3 + "y" * 8000)))

    def test_claude_output_shape_is_unchanged(self):
        obj = dict(stdout=LOG, stderr="E1", interrupted=False, isImage=False, more=13)
        result = handle("claude", event(obj, "pytest"))
        self.assertEqual(
            result,
            {
                "hookSpecificOutput": {
                    "hookEventName": "PostToolUse",
                    "updatedToolOutput": {**obj, "stdout": compact(LOG)},
                }
            },
        )
        self.assertEqual(obj["stdout"], LOG)

    def test_ignore_malformed_unknown_background_raw_or_failed(self):
        for data in (
            [],
            None,
            {},
            event(None),
            event(LOG, "cat log # token-use-harness:raw"),
            dict(event(LOG), tool_name="Read"),
            dict(event(LOG), hook_event_name="PreToolUse"),
            dict(
                event(LOG), tool_input=dict(command="cat log", run_in_background=True)
            ),
            event(dict(stdout=LOG, stderr="", isImage=True)),
            event(dict(stdout=LOG, stderr="", interrupted=True)),
        ):
            for client in ("claude", "codex"):
                self.assertIsNone(handle(client, data))
        self.assertIsNone(handle("claude", event(LOG)))
        self.assertIsNone(handle("claude", event(dict(stdout=LOG))))
        self.assertIsNone(handle("unknown", event(LOG)))

    def test_bad_or_too_large_stdin_is_a_quiet_noop(self):
        for data in (
            b"garbage",
            b"\xff",
            json.dumps(event(LOG + "x" * MAX_EVENT)).encode(),
        ):
            result = subprocess.run(
                [sys.executable, "-I", "-S", str(SCRIPT), "codex"],
                input=data,
                capture_output=True,
                check=True,
            )
            self.assertEqual((result.stdout, result.stderr), (b"", b""))
