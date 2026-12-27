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

    def test_display_defers_phrases_but_preserves_classic_filters(self):
        body = "".join(
            f"job.{i} build step: verify pending queue batch record for task id={i} done\n"
            for i in range(60)
        )
        packed = hook.compact(body)
        self.assertTrue(packed.startswith("[tuh:literal "))
        for display, expected in (("0", packed), ("1", body)):
            env = dict(os.environ, TOKEN_USE_HARNESS_DISPLAY=display)

            def filtered(data):
                return subprocess.check_output(
                    [sys.executable, "-ISB", str(SCRIPT), "filter"], input=data, env=env
                )

            self.assertEqual(filtered(body.encode()), expected.encode())
            self.assertEqual(filtered(LOG), PACKED)
            self.assertEqual(filtered(packed.encode()), packed.encode())

    def test_display_flag_scoped_to_nested_codex(self):
        body = "".join(
            f"job.{i} build step: verify pending queue batch record for task id={i} done\n"
            for i in range(60)
        )
        item = event("cat data") | dict(
            hook_event_name="PostToolUse", tool_response=body
        )
        with patch.dict(os.environ, TOKEN_USE_HARNESS_DISPLAY="1"):
            self.assertIsNone(hook.handle("codex", item))
            self.assertIn(
                "[tuh:literal",
                hook.handle("codex", item | dict(tool_use_id="direct"))["stopReason"],
            )
            claude = item | dict(tool_response=dict(stdout=body, stderr=""))
            after = hook.handle("claude", claude)["hookSpecificOutput"][
                "updatedToolOutput"
            ]
            self.assertTrue(after["stdout"].startswith("[tuh:literal"))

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
            "cat file | sort -o result",
            "head file && rm file",
            "ls || echo ok",
            "grep $(pwd) file",
            "cat `pwd`",
            'cat "$unbound"',
            "ls *.log",
            "rg x; touch data",
            "rg x\nls; exit",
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

    def test_complete_lookup_lists(self):
        for cmd in (
            "cat file | sort",
            "head file && ls",
            "rg x\nls",
            "cd 'build log' && nl -ba -v0 src | sed -n '1,24p; 91,$p'",
            "cat -n src | sed -n '12p;28,30p' | head -n 10",
            "nl -v4 -ba src | tail -n +2 | head -c 4096",
            "wc -l logs/*.txt; ls src/*/main.py | wc -l",
            "cat src/{main.py,util.py} | sort | uniq -c",
            "ls dir | grep -i 'one\\|two' | head -15",
            'pwd; cd "$PWD/logs"; sed -n 12p app.log; date -u',
            "export OMP_NUM_THREADS=2 PYTHONDONTWRITEBYTECODE=1; cat a\ncat b",
            "set -e; cat f",
            "umask 077; du -sh directory",
            "set -eu;umask 077; cd work\ncat files/{foo,bar}.txt | cut -c1-80 | head",
            'export RT="/tmp"; cat f',
            'umask 077; export R="/tmp"; export A="$R/a" B="$R/b"; cat "$B" | tail',
            "sed -n '1,20p' a b | cat -n",
        ):
            with self.subTest(cmd=cmd):
                updated = self.rewrite(cmd)
                self.assertIn(cmd, updated)
                self.assertIsNone(code_mode.handle(event(updated)))

    def test_reject_entire_list_on_unrecognized_stage(self):
        for bad in (
            "sed -i '1p' file",
            "sed -n '1e id' file",
            "sed -n '1p;w out' file",
            "sed -n '1p' -e x file",
            "sed -n '1p' file '-f' rules",
            "sed -n '1p' -i file",
            "sed -n '1p'",
            "sed -n '1,4p' file >out",
            "nl -ba file | sed -n '1p;1r next'",
            "nl -ba file | sed -n 1p extra",
            "nl -ba file | sed -n '1p' | sort -o out",
            "cat f | uniq in out",
            "cat f | grep -f patterns",
            "cat f | tail -f",
            "cat f | xargs ls",
            "cat f | grep ok | sort | uniq | head -1",
            "cat f |& head -1",
            "cat f || ls",
            "ls & cat f",
            "ls\\\ncat f",
            "cd $(pwd) && cat f",
            "cd dir/*; ls",
            "cd -; ls",
            "cd dir",
            "export PATH=/tmp; ls",
            "export PYTHONPATH=/tmp; cat f",
            "export OMP_NUM_THREADS=2 ENV=x; cat f",
            "export OMP_NUM_THREADS=2",
            "export OMP_NUM_THREADS=$(id); ls",
            "source profile; cat f",
            "date -s now; ls",
            "date 01010000; cat f",
            "pwd",
            "date",
            "ls dir/**/f",
            "cat dir/{1..99999}",
            "cat dir/{a,b}{c,d}",
            "cat dir/*(e:touch:)",
            "cat --*/f",
            "cat dir/*/*.log",
            "cat file | grep dir/*.log",
            "rg -z pattern",
            "rg --hostname-bin=id x",
            "rg --pre=foo x",
            "grep x 'file'\\;echo bad",
            "set -x; cat f",
            "set -e; set +e; cat f",
            "umask 022; cat f",
            "umask 077; source env; cat f",
            "umask 077; cat f; rm f",
            "set -u; cat f",
            "cat f | cut -c1-20 out",
            "cat f | cut -c1-",
            "du --files0-from=names",
            "du -sh -x",
            'export ENV="/tmp/start"; cat f',
            'export PATH="/tmp/start"; cat f',
            'export IFS="/tmp/start"; cat f',
            'export X="/tmp" X="/foo"; cat f',
            'export X="/tmp"; export X="/foo"; cat f',
            'export X="$U/path"; cat "$X"',
            'export X="/dev/tty"; cat "$X"',
            'export X="$(pwd)/f"; cat "$X"',
            'export X="/tmp/../dev/tty"; cat "$X"',
            'export X="path"; cat f',
            'export X="/tmp" U="other"; cat f',
            'export X="/tmp"; cat "$X" > log',
            'export X="/tmp"; cat "$X"; export Z="/tmp"; cat f',
            'export X="/tmp"; cat "$X" | grep --pre=script',
            'export X="/tmp"; export Y="${X:h}/src"; cat "$Y"',
        ):
            with self.subTest(cmd=bad):
                self.assertIsNone(code_mode.handle(event(bad)))
                if bad not in ("pwd", "date"):
                    self.assertIsNone(code_mode.handle(event("nl -ba file\n" + bad)))

    def test_new_lookups_respect_skips_and_raw(self):
        skips = ("log-slicer", "other-filter", "shorten")
        for token in (*skips, "# token-use-harness:raw"):
            cmd = "cd logs && nl -ba file | sed -n '1,24p'; cat " + token
            self.assertIsNone(code_mode.handle(event(cmd), skips))
        self.assertIsNone(code_mode.handle(event("nl -ba x | sed -n 1p"), ["sed"]))

    def test_path_exports_and_limits(self):
        prefix = 'umask 077; export X="/tmp/a"; '
        with patch.dict(os.environ, SHELL="/bin/zsh"):
            self.rewrite(prefix + 'export Y="${X:h}/logs"; cat "$Y/f"')
            for bad in ("${X:e}", "${X:h:h}", "${X:-cmd}", "${Q:h}"):
                self.assertIsNone(
                    code_mode.handle(event(prefix + 'export Y="' + bad + '/logs"; ls'))
                )
        self.assertIsNone(
            code_mode.handle(event(prefix + 'cat "$X/log-slicer"'), ("log-slicer",))
        )
        self.assertIsNone(
            code_mode.handle(event(prefix + "cat f # token-use-harness:raw"))
        )
        self.assertIsNone(code_mode.handle(event(prefix + "cat f;" * 16 + "cat f")))
        self.assertIsNone(
            code_mode.handle(
                event("".join("export " + n + '="/tmp";' for n in "ABCDEFGHI") + "ls")
            )
        )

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
                "set -e; umask 077; cat missing.log; cat fixture.log",
                "set -eu; umask 077; cat fixture.log | cut -c1-80 | head",
                'export X="$HOME/logs"; export Y="$X/a"; cat fixture.log',
                "cat ./{fixture,fixture}.log | tail",
                "cd . && nl -ba fixture.log | sed -n '1,360p;361p'",
                "sed -n '1,$p' fixture.log",
                "cd missing && nl -ba fixture.log | sed -n 1p",
                "nl -ba missing | sed -n '1,20p'",
                "export OMP_NUM_THREADS=2; cat ./fixture.*\nwc -l fixture.log",
                "cat ./{fixture.log,fixture.log} | sort | uniq -c",
                "cat fixture.log | grep -i 'poll' | tail -n +2",
                "cd .; sed -n '1,360p' fixture.log; grep absent fixture.log",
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
