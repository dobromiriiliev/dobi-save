import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from token_harness import code_mode, hook

NESTED = "exec-a5e80a89-eb2a-48d6-baa6-8ba764b43bd1"
SCRIPT = Path(code_mode.__file__)
LOG = b"queue poll\nno worker available\nretry in 1s\n" * 120 + b"ERROR offline\n"
PACKED = b"[tuh:block 3 lines x120]\n" + LOG[:43] + b"ERROR offline\n"


def event(cmd):
    return dict(
        hook_event_name="PreToolUse",
        tool_name="Bash",
        tool_input={"command": cmd},
        tool_use_id=NESTED,
    )


@unittest.skipUnless(os.name == "posix", "POSIX adapter")
class CodeMode(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "fixture.log").write_bytes(LOG)
        shell = patch.dict(os.environ, SHELL="/bin/bash")
        shell.start()
        self.addCleanup(shell.stop)

    def rewrite(self, cmd):
        item = code_mode.handle(event(cmd))["hookSpecificOutput"]
        self.assertEqual(item["permissionDecision"], "allow")
        self.assertEqual(item["hookEventName"], "PreToolUse")
        return item["updatedInput"]["command"]

    def test_only_nested_shell_lookups(self):
        base = event("cat fixture.log")
        for e in (
            None,
            [],
            {},
            dict(base, tool_name="Read"),
            dict(base, hook_event_name="PostToolUse"),
            dict(base, tool_use_id="call_local"),
            dict(base, tool_use_id="exec-future-format"),
            dict(base, tool_input=dict(command="cat fixture.log", tty=True)),
            dict(
                base, tool_input=dict(command="cat fixture.log", description="elevated")
            ),
            dict(
                base, tool_input=dict(command="cat fixture.log", run_in_background=True)
            ),
        ):
            self.assertIsNone(code_mode.handle(e), e)
        with patch.dict(os.environ, SHELL="/bin/fish"):
            self.assertIsNone(code_mode.handle(base))

    def test_preserve_raw_and_skip_commands(self):
        for cmd in (
            "cat log # token-use-harness:raw",
            "cat 'token-use-harness:raw'",
            "ls /usr/bin/log-slicer",
            "grep 'log-slicer' log",
        ):
            self.assertIsNone(code_mode.handle(event(cmd), ["log-slicer"]))
        rewrite = self.rewrite("cat fixture.log")
        self.assertIsNone(code_mode.handle(event(rewrite)))
        after = dict(
            event(rewrite), hook_event_name="PostToolUse", tool_response=LOG.decode()
        )
        self.assertIsNone(hook.handle("codex", after))

    def test_decline_unknown_shell_syntax(self):
        for cmd in (
            "",
            "cat",
            "cat -",
            "cat /dev/stdin",
            "rg --pre=tool pattern",
            "tail -F app.log",
            "tail -fn 10 file",
            "cat file > out",
            "cat file | sort",
            "head file && ls",
            "ls || echo ok",
            "grep $(pwd) file",
            "cat `pwd`",
            'cat "$unbound"',
            "ls *.log",
            "rg x; touch data",
            "rg x\nls",
            "cat 'x'ls",
            "cat path)",
            "ls; ls;",
            "ls; " * 16 + "ls",
            "cat x | head -12x",
            'IFS="$HOME/x"; ls',
            'PATH="$HOME/x"; ls',
            "ls \ud800",
            "ls " + "x" * 8200,
        ):
            self.assertIsNone(code_mode.handle(event(cmd)), cmd)

    def test_standalone_filter_roundtrip(self):
        for data, expected in [
            (LOG, PACKED),
            (PACKED, PACKED),
            (b"", b""),
            (LOG + b"\xff", LOG + b"\xff"),
            (LOG + b"\0", LOG + b"\0"),
            (LOG * 410, LOG * 410),
        ]:
            proc = subprocess.run(
                [sys.executable, "-I", "-S", "-B", str(SCRIPT), "filter"],
                input=data,
                capture_output=True,
                check=True,
                timeout=8,
            )
            self.assertEqual(proc.stdout, expected)
            self.assertEqual(proc.stderr, b"")

    def test_fallback_stream_is_byte_exact(self):
        with patch("select.select", return_value=([], [], [])):
            import io

            dst = io.BytesIO()
            code_mode.filter_stdout(io.BytesIO(LOG), dst)
            self.assertEqual(dst.getvalue(), LOG)

    def test_shell_result_and_exit_code(self):
        for shell in ("bash", "zsh"):
            if not shutil.which(shell):
                continue
            for command in (
                "cat fixture.log",
                "cat fixture.log missing.log",
                "grep absent fixture.log",
                "cat missing.log | head -n 10",
                "cat fixture.log | tail -500",
                'D="$HOME/logs"; grep -E \'one|two\' "$D/log"; cat fixture.log',
            ):
                for opts in ([], ["-o", "pipefail"]):
                    with self.subTest(shell=shell, cmd=command, opts=opts):

                        def run(s):
                            return subprocess.run(
                                [shell, *opts, "-c", s],
                                cwd=self.root,
                                env=dict(os.environ, HOME=str(self.root)),
                                capture_output=True,
                                timeout=5,
                            )

                        original = run(command)
                        got = run(self.rewrite(command))
                        self.assertEqual(got.returncode, original.returncode)
                        self.assertEqual(got.stderr, original.stderr)
                        self.assertEqual(
                            got.stdout, hook.compact(original.stdout.decode()).encode()
                        )

    def test_invalid_input_is_a_quiet_noop(self):
        for value in (
            b"broken",
            b"\xff",
            json.dumps(event("cat file")).encode() + b" " * code_mode.LIMIT,
        ):
            proc = subprocess.run(
                [sys.executable, "-I", "-S", "-B", str(SCRIPT), "pre", "test"],
                input=value,
                capture_output=True,
                check=True,
                timeout=5,
            )
            self.assertEqual((proc.stdout, proc.stderr), (b"", b""))
