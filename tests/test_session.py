import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from test_code_mode import event as nested
from test_hook import event
from token_harness import code_mode, hook

SESSION = "00000000-0000-4000-8000-000000000010"
BODY = "".join(f"entry {i} {i * i} {i * i * i}\n" for i in range(80))
CHANGED = BODY.replace("entry 40 ", "WARNING new line 40 ")
SAME = "[tuh:same as 1 result back, part 1 lines 1-80]\n"


def script(*parts, call="old"):
    content = [
        {"type": "input_text", "text": s} for s in ("Script completed\nOutput:", *parts)
    ]
    return dict(
        type="response_item",
        payload=dict(type="custom_tool_call_output", call_id=call, output=content),
    )


def result(body, **extra):
    block = dict(type="tool_result", content=body, tool_use_id="old") | extra
    return dict(type="user", sessionId=SESSION, message=dict(content=[block]))


class Session(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        root = patch.object(hook, "profile_root", return_value=self.root)
        root.start()
        self.addCleanup(root.stop)
        self.codex = hook.rollout_path(f"rollout-2026-05-06T01-02-03-{SESSION}.jsonl")
        self.claude = self.root / "projects" / "example" / (SESSION + ".jsonl")
        for p in (self.codex, self.claude):
            p.parent.mkdir(parents=True)

    def meta(self, path):
        return dict(
            session_id=SESSION, transcript_path=str(path), tool_use_id="current"
        )

    def write(self, path, *records):
        path.write_bytes(b"".join(json.dumps(r).encode() + b"\n" for r in records))

    def test_code_mode_only_visible_parts_after_completed_script(self):
        hidden = dict(
            type="event_msg", payload=dict(type="exec_command_end", stdout=BODY)
        )
        self.write(
            self.codex, hidden, script("not the output"), script(BODY, call="current")
        )
        meta = self.meta(self.codex)
        self.assertEqual(hook.session_compact(BODY, "codex", meta), BODY)
        self.write(self.codex, script("another field", BODY), script("small"), hidden)
        text = hook.session_compact(CHANGED, "codex", meta)
        self.assertEqual(
            text,
            "[tuh:same as 2 results back, part 2 lines 1-40]\nWARNING new line 40 1600 64000\n[tuh:same as 2 results back, part 2 lines 42-80]\n",
        )
        self.assertEqual(hook.session_compact(text, "codex", meta), text)

    def test_codex_direct_safeguards(self):
        out = "Wall time: 0.0\nProcess exited with code 0\nOutput:\n" + BODY
        self.write(
            self.codex,
            dict(
                type="response_item",
                payload=dict(type="function_call_output", call_id="old", output=out),
            ),
        )
        e = event(BODY) | self.meta(self.codex)
        self.assertTrue(hook.handle("codex", e)["stopReason"].endswith(SAME))
        self.assertIsNone(hook.handle("codex", e, reuse=False))
        self.assertIsNone(hook.handle("codex", e, ["cat"]))
        self.assertIsNone(
            hook.handle("codex", dict(e, tool_input={"command": "cat a # " + hook.RAW}))
        )
        self.assertIsNone(hook.handle("codex", dict(e, tool_use_id="exec-123")))
        for fields in (dict(exit_code=1), dict(exit_code=0, stderr="failure")):
            self.assertIsNone(
                hook.handle("codex", dict(e, tool_response=dict(output=BODY, **fields)))
            )

    def test_claude_prior_notice_does_not_disappear(self):
        self.write(self.claude, result(CHANGED))
        before = self.claude.read_bytes()
        e = event(dict(stdout=CHANGED, stderr="", extra=4)) | self.meta(self.claude)
        out = hook.handle("claude", e)["hookSpecificOutput"]["updatedToolOutput"]
        self.assertIn("WARNING new line 40", out["stdout"])
        self.assertEqual(out["stdout"].count("[tuh:same as"), 2)
        self.assertEqual(out["extra"], 4)
        self.assertEqual(self.claude.read_bytes(), before)
        for r in (
            result(CHANGED, is_error=True),
            dict(result(CHANGED), sessionId="other"),
            dict(result(CHANGED), isSidechain=True),
            result(CHANGED, tool_use_id="current"),
        ):
            self.write(self.claude, r)
            self.assertIsNone(hook.handle("claude", e))

    def test_reset_limits_malformed_missing_and_wrong_profile(self):
        for name, path, record, reset in (
            ("codex", self.codex, script(BODY), dict(type="compacted")),
            (
                "claude",
                self.claude,
                result(BODY),
                dict(type="system", subtype="compact_boundary"),
            ),
        ):

            def read(**extra):
                return hook.session_compact(BODY, name, dict(self.meta(path), **extra))

            self.assertEqual(read(), BODY)
            self.write(path, record, reset)
            self.assertEqual(read(), BODY)
            self.write(path, record)
            self.assertEqual(read(), SAME)
            for fields in (
                dict(session_id="bad"),
                dict(tool_use_id=None),
                dict(agent_id="agent"),
                dict(transcript_path=str(self.root / path.name)),
            ):
                self.assertEqual(read(**fields), BODY)
            for suffix in (b"partial", b"bad json\n"):
                self.write(path, record)
                with path.open("ab") as f:
                    f.write(suffix)
                self.assertEqual(read(), BODY)
            self.write(path, record)
            with patch.object(hook, "SESSION_LIMIT", 200):
                self.assertEqual(read(), BODY)
        self.write(self.codex, script(BODY), *([script("small")] * 32))
        self.assertEqual(
            hook.session_compact(BODY, "codex", self.meta(self.codex)), BODY
        )

    @unittest.skipUnless(os.name == "posix", "POSIX links")
    def test_no_linked_history(self):
        other = self.root / "other.jsonl"
        self.write(other, script(BODY))
        self.codex.symlink_to(other)
        self.assertEqual(
            hook.session_compact(BODY, "codex", self.meta(self.codex)), BODY
        )
        self.codex.unlink()
        os.link(other, self.codex)
        self.assertEqual(
            hook.session_compact(BODY, "codex", self.meta(self.codex)), BODY
        )

    def test_chunks_and_input_guards(self):
        self.write(
            self.codex,
            script(BODY),
            dict(type="event_msg", payload={"data": "x" * 400000}),
        )
        meta = self.meta(self.codex)
        self.assertEqual(hook.session_compact(BODY, "codex", meta), SAME)
        for text in (
            "{\n" + BODY,
            "diff --git a b\n" + BODY,
            BODY + "\0",
            BODY + "\x1b[0m",
            BODY + "[tuh:marked]",
            BODY[:378],
        ):
            self.assertEqual(
                hook.session_compact(text, "codex", meta), hook.compact(text)
            )

    @unittest.skipUnless(os.name == "posix" and shutil.which("bash"), "Bash pipeline")
    def test_installed_adapter_pipe(self):
        self.write(self.codex, script(BODY))
        folder = self.root / "token-use-harness"
        folder.mkdir()
        for mod in (code_mode, hook):
            shutil.copy(mod.__file__, folder)
        (self.root / "data").write_text(BODY)
        e = nested("cat data") | dict(
            self.meta(self.codex), tool_use_id=nested("")["tool_use_id"]
        )
        for options, display, expected in (
            ([], "0", SAME),
            (["--no-session-reuse"], "0", BODY),
            ([], "1", BODY),
        ):
            pre = subprocess.run(
                [
                    sys.executable,
                    "-ISB",
                    str(folder / "code_mode.py"),
                    "pre",
                    "test",
                    *options,
                ],
                input=json.dumps(e),
                capture_output=True,
                check=True,
                text=True,
                env=dict(
                    os.environ, SHELL="/bin/bash", TOKEN_USE_HARNESS_DISPLAY=display
                ),
            )
            command = json.loads(pre.stdout)["hookSpecificOutput"]["updatedInput"][
                "command"
            ]
            out = subprocess.check_output(
                ["bash", "-c", command], cwd=self.root, text=True
            )
            self.assertEqual(out, expected)
