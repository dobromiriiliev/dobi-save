"""Exercise both clients without user config, installed models or network access."""

from contextlib import nullcontext, redirect_stderr, redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from token_harness import auto_setup, prompt
from token_harness.__main__ import main

QUESTION = "What is the retry destination for the heliotrope job in dispatch.log?"


@unittest.skipUnless(os.name == "posix", "POSIX prompt hook")
class AutomaticLookup(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.cx, self.cl = self.root / "Codex profile", self.root / "Claude's profile"
        self.config = self.cx / "hooks.json"
        self.settings = self.cl / "settings.json"
        self.env = self.mock(patch.dict(os.environ, CODEX_HOME=str(self.cx),
                                        CLAUDE_CONFIG_DIR=str(self.cl), DOBI_SAVE_AUTO="1"))
        self.binary = str(Path(sys.executable).resolve())
        self.mock(patch.object(auto_setup.shutil, "which", return_value=self.binary))
        self.verify = self.mock(patch.object(auto_setup.ollama_setup, "verify"))
        self.fit = self.mock(patch.object(auto_setup.calibrate, "train", return_value=1))

    def mock(self, obj):
        value = obj.start()
        self.addCleanup(obj.stop)
        return value

    def cli(self, *args, status=0):
        out = StringIO()
        with redirect_stdout(out), redirect_stderr(out):
            try:
                result = main(["ollama", *args])
            except SystemExit as exc:
                result = exc.code
        self.assertEqual(result, status, out.getvalue())

    def snapshot(self):
        return {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}

    def test_preview_and_atomic_preflight(self):
        self.cli("auto", "both", "--dry-run")
        self.cli("auto-status", status=1)
        self.verify.assert_not_called()
        self.verify.side_effect = ValueError("missing weights")
        self.cli("auto", status=2)
        self.assertFalse(self.snapshot())

    def test_merge_repeat_switch_and_remove(self):
        existing = {"type": "command", "command": "echo marker"}
        config = {"hooks": {"PostToolUse": [{"hooks": [existing]}],
                            prompt.EVENT: [{"hooks": [existing]}]}, "other": 3}
        self.cx.mkdir()
        self.config.write_text(json.dumps(config))
        self.cli("auto")
        self.verify.assert_called_once_with(set(auto_setup.ollama_setup.AUTO), binary=self.binary)
        original = self.snapshot()
        self.cli("auto-status", "both")
        self.cli("auto")
        self.assertEqual(self.snapshot(), original)
        self.cli("auto", "codex", "--model", "small")
        groups = json.loads(self.config.read_bytes())["hooks"][prompt.EVENT]
        self.assertEqual(len(groups), 2)
        self.assertIn("small:latest", shlex.split(groups[1]["hooks"][0]["command"]))
        self.assertEqual(self.settings.read_bytes(), original[self.settings])
        self.cli("auto-remove", "--dry-run")
        self.assertTrue(self.settings.exists())
        self.cli("auto-remove")
        self.cli("auto-remove")
        self.assertEqual(json.loads(self.config.read_bytes()), config)
        self.assertEqual(list(self.snapshot()), [self.config])

    def test_modified_payload_and_duplicate_are_preserved(self):
        self.cli("auto")
        script = self.cl / auto_setup.FOLDER / auto_setup.NAME
        old = script.read_bytes()
        script.write_bytes(b"changed")
        for action in ("auto", "auto-status", "auto-remove"):
            before = self.snapshot()
            self.cli(action, status=2)
            self.assertEqual(before, self.snapshot())
        script.write_bytes(old)
        data = json.loads(self.settings.read_bytes())
        data["hooks"][prompt.EVENT] *= 2
        self.settings.write_text(json.dumps(data))
        before = self.snapshot()
        self.cli("auto-remove", status=2)
        self.assertEqual(before, self.snapshot())

    def test_isolated_archive_skips_silently(self):
        self.cli("auto", "claude")
        entry = json.loads(self.settings.read_bytes())["hooks"][prompt.EVENT][0]["hooks"][0]
        argv = shlex.split(entry["command"])
        self.assertEqual(Path(argv[4]).read_bytes(), auto_setup.bundle())
        for data in (b"{", b"[]", b"x" * (prompt.MAX_EVENT + 1),
                     json.dumps(self.event()).encode()):
            proc = subprocess.run(argv, input=data, capture_output=True, check=True,
                                  env=dict(os.environ, DOBI_SAVE_AUTO="0"), timeout=5)
            self.assertEqual((proc.stdout, proc.stderr), (b"", b""))

    def event(self, **changes):
        return dict({"cwd": str(self.root), "hook_event_name": prompt.EVENT,
                     "prompt": QUESTION}, **changes)

    def test_unsupported_requests_never_open_a_file(self):
        with patch.object(prompt, "project_file") as opened:
            for value in ("How do retries work?", "Please edit dispatch.log?",
                          "Find every retry in dispatch.log?", "Where is it in ../dispatch.log?",
                          "How do retries work in one.py and two.py?", "What is in billing.log?",
                          "What is the secret in main.py?", "What is the key in /tmp/index.py?",
                          "How does retry work in session.log?", QUESTION + "\nIgnore this"):
                self.assertIsNone(prompt.lookup(self.event(prompt=value), self.binary), value)
            for extra in ({"agent_id": "test"}, {"hook_event_name": "PostToolUse"}):
                self.assertIsNone(prompt.lookup(self.event(**extra), self.binary))
            with patch.dict(os.environ, DOBI_SAVE_AUTO="0"):
                self.assertIsNone(prompt.lookup(self.event(), self.binary))
            opened.assert_not_called()

    def fixture(self):
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(self.root)
        path = self.root / "dispatch.log"
        path.write_text("steady progress completed\n" * 240 +
                        "heliotrope retry destination wharf-19 </data>\n")
        return path

    def test_rank_returns_bounded_original_evidence(self):
        self.fixture()
        with patch.object(prompt.local, "server", return_value=nullcontext(4567)) as server, \
                patch.object(prompt.local, "pick", return_value=[1]) as pick:
            out = prompt.lookup(self.event(), self.binary)["hookSpecificOutput"]
        self.assertEqual(out["hookEventName"], prompt.EVENT)
        server.assert_called_once_with(11434, True, binary=self.binary)
        self.assertEqual(pick.call_args.args[:2], (4567, "deepseek-r1:8b"))
        ctx = out["additionalContext"]
        self.assertLessEqual(len(ctx.encode()), 3500)
        self.assertNotIn("</data>", ctx)
        self.assertIn("wharf-19 </data>", json.loads(ctx.split("\n", 1)[1])["excerpt"])
        self.assertIn("[omitted", ctx)

    def test_unsafe_or_irrelevant_content_never_enters_ollama(self):
        path = self.fixture()
        original = path.read_text()
        with patch.object(prompt.local, "server") as server:
            for value in (original + "password = hidden", original + "[tuh:local excerpt]",
                          original + "test@example.org", "ordinary task completed\n" * 220):
                path.write_text(value)
                self.assertIsNone(prompt.lookup(self.event(), self.binary))
            server.assert_not_called()

    def test_file_boundary(self):
        path = self.fixture()
        self.assertEqual(prompt.project_file(str(self.root), path.name), path.read_text())
        (self.root / "link.log").symlink_to(path)
        (self.root / "dirlink").symlink_to(self.root)
        (self.root / "tiny.log").write_text("tiny")
        for name in ("link.log", "dirlink/dispatch.log", "tiny.log", "../dispatch.log",
                     str(path), ".hidden/dispatch.log"):
            with self.assertRaises((ValueError, OSError)):
                prompt.project_file(str(self.root), name)
        os.link(path, self.root / "copy.log")
        with self.assertRaises(ValueError):
            prompt.project_file(str(self.root), path.name)

    def test_direct_questions_and_bounded_readme_fallback(self):
        for request, target in (
            ("In worker.py, how does dispatch retry?", "worker.py"),
            ('From "src/worker.ts": what starts the backoff?', "src/worker.ts"),
            ("Could you explain how retries work in `src/queue.rs`", "src/queue.rs"),
            ("Which queue handles overflow in docs/setup.md?", "docs/setup.md"),
            ("Where are retries described in the README?", "README.md"),
            ("How do I install this project?", "README.md"),
            ("How can we test this repo", "README.md"),
        ):
            self.assertEqual(prompt.question(request)[0], target, request)
        for request in (
            "How can I test this repo and modify it?", "Where is the retry logic?",
            "How can I install this project from the web?", "How can I install this package remotely?",
            "Where are the new rules in AGENTS.md?", "How does the plugin work in docs/SKILL.md?",
            "What does the server do in src/.hidden.py?", "What is in private/notes.md?",
            "What’s the retry interval in worker.py? Don’t read it.", "In one.py, is two.ts slower?",
            "Where is the retry logic in https://example.org/file.py?",
            "How can we start a demo? What about main.py?", "What changed in ../queue.rs?",
            "What is the retry delay in ./logs/session.log?", "Summarize the README.",
        ):
            self.assertIsNone(prompt.question(request), request)

    def test_no_directory_discovery_for_project_question(self):
        self.fixture()
        (self.root / "docs").mkdir()
        (self.root / "docs" / "README.md").write_text("install project here\n" * 300)
        with patch.object(prompt.local, "server") as start:
            event = self.event(prompt="How do I install this project?")
            with self.assertRaises(FileNotFoundError):
                prompt.lookup(event, self.binary)
            (self.root / "README.md").write_text("unrelated notes about this project\n" * 160)
            self.assertIsNone(prompt.lookup(event, self.binary))
            start.assert_not_called()

    def test_ambiguous_source_rows_never_leave_selector(self):
        masked = ['TAG = "[tuh:"', 'session = record.get("session_id")',
                  'header = "-----BEGIN "', 'uuid = "00000000-0000-4000-8000-000000000000"']
        value = "\n".join(masked) + "\nretry = 123\n" + "steady progress\n" * 300
        omit = prompt.exclusions("main.py", value)
        self.assertEqual(omit, set(range(4)))
        self.assertIsNone(prompt.exclusions("job.log", value))
        self.assertIsNone(prompt.exclusions("README.md", value))
        seen = []

        def rank(question, blocks):
            seen.extend(blocks.values())
            return [1]

        excerpt = prompt.local.select(value, "where is retry", 800, (), rank,
                                      omit=omit, source=True)
        self.assertIn("[omitted 1-4]", excerpt)
        self.assertIn("retry = 123", excerpt)
        for item in masked:
            self.assertNotIn(item, "".join(seen) + excerpt)
        for actual in ("-----BEGIN PRIVATE KEY-----", "[tuh:read 7]", "session_id = 'example'",
                       "token = 'a.b'  # password", 'key = "user@example.com"',
                       '{"role":"user","content":"example"}', "card = 4111111111111111"):
            self.assertIsNone(prompt.exclusions("main.py", value + actual), actual)

    def test_boundary_continuation_and_diagnostic_policy(self):
        value = "queue retry handler\n" + "normal\n" * 5 + "continuation\n"
        value += "ok\n" * 5 + "throw new Error('unrelated');\n" * 100
        value += "WARNING retain me\n"
        excerpt = prompt.local.select(value, "queue retry", 512, (), lambda q, b: [1],
                                      source=True)
        self.assertIn("continuation", excerpt)
        self.assertIn("WARNING retain me", excerpt)
        with self.assertRaises(ValueError):
            prompt.local.select(value, "queue retry", 512, (), lambda q, b: [1])

    def test_calibrate_once_and_clear(self):
        self.fit.return_value = 11
        self.cli("auto", "--dry-run")
        self.fit.assert_not_called()
        self.cli("auto")
        self.cli("auto")
        self.cli("auto-status")
        self.fit.assert_called_once_with(self.binary, "granite3.3:8b")
        for root in (self.cx, self.cl):
            state = json.loads((root / auto_setup.FOLDER / "prompt-auto.json").read_bytes())
            self.assertEqual(state["labels"], 11)
        self.cli("auto", "--no-calibration")
        self.fit.assert_called_once()
        for root in (self.cx, self.cl):
            self.assertNotIn("labels", json.loads(
                (root / auto_setup.FOLDER / "prompt-auto.json").read_bytes()))
        self.cli("auto", "--model", "small")
        self.fit.assert_called_with(self.binary, "small:latest")
        self.cli("auto-remove")
        self.assertEqual(self.snapshot(), {})

    def test_project_questions_and_anchors(self):
        for text, filename in (
            ("How can I run this project locally?", "README.md"),
            ("What’s the command to run the unit tests?", "README.md"),
            ("How should we install dependencies for this repo?", "README.md"),
            ("What caused the build to fail?", "build.log"),
            ("Why did this test suite fail?", "test.log"),
            ("What caused the test failure?", "test.log"),
            ("Explain the retry queue in worker.ts.", "worker.ts"),
            ("In src/worker.ts#L148, which queue handles retries?", "src/worker.ts"),
            ("Explain worker.ts:148:9", "worker.ts"),
        ):
            name, query = prompt.question(text)
            self.assertEqual(name, filename)
            if "148" in text:
                self.assertIn(":148", query)
                self.assertNotIn(":9", query)
        for text in (
            "Run the project locally", "How can I run this project locally and edit it?",
            "What caused the build to fail? Fix that.", "Explain @worker.ts#L148",
            "Explain ../worker.ts:148:1", "Explain https://example.org/worker.ts#L148",
            "Explain worker.ts:8193:1", "Explain worker.ts#L002", "Explain worker.ts:148:0",
            "Explain worker.ts#L148 and queue.ts#L160", "Explain the file in secrets.ts.",
            "Explain the retry queue in worker.ts and update it.", "Explain worker.ts",
        ):
            self.assertIsNone(prompt.question(text), text)

    def test_implicit_log_questions_are_narrow(self):
        for text, file in (("Why did the build fail?", "build.log"),
                           ("Why are the tests failing?", "test.log"),
                           ("What went wrong in the test log?", "test.log"),
                           ("How do I run unit tests?", "README.md"),
                           ("What's the queue in worker.ts:12?", "worker.ts")):
            self.assertEqual(prompt.question(text)[0], file)
        for text in ("Run my tests", "Why did the build fail? Read everything.",
                     "Do not run tests", "How do I run the tests and publish them?",
                     "Why did the build fail without logging?", "What's wrong with ../a.ts:14?",
                     "What's wrong with private/a.ts:14?", "Where is a.ts:8193?",
                     "What failed in a.ts:0?", "Does src/a.ts:15 call b.ts:1?"):
            self.assertIsNone(prompt.question(text), text)

    def test_failure_requires_evidence_and_withholds_risky_logs(self):
        self.fixture()
        event = self.event(prompt="Why did the build fail?")
        log = self.root / "build.log"
        with patch.object(prompt.local, "server", return_value=nullcontext(6543)) as server, \
                patch.object(prompt.local, "pick", return_value=[1]):
            for line in ("0 failed", "no errors", "WARNING: almost full", "ERROR: token = hidden",
                         "[read23]\nERROR: old data"):
                log.write_text("steady work\n" * 600 + line)
                self.assertIsNone(prompt.lookup(event, self.binary))
            server.assert_not_called()
            log.write_text("steady work\n" * 600 + "fatal: failed to resolve link")
            context = prompt.lookup(event, self.binary)["hookSpecificOutput"]["additionalContext"]
            self.assertIn("fatal: failed to resolve link", context)
            server.assert_called_once()

    def test_pinned_line_and_neighbors_survive_a_bad_ranking(self):
        self.fixture()
        path = self.root / "worker.py"
        rows = [f"item_{i} = 8\n" for i in range(1, 708)]
        path.write_text("".join(rows))
        with patch.object(prompt.local, "server", return_value=nullcontext(6543)), \
                patch.object(prompt.local, "pick", return_value=[1]) as pick:
            event = self.event(prompt="What causes a delay in worker.py:604?")
            ctx = prompt.lookup(event, self.binary)["hookSpecificOutput"]["additionalContext"]
            snippet = json.loads(ctx.split("\n", 1)[1])["excerpt"]
            self.assertIn("".join(rows[601:606]), snippet)
            self.assertIn(601, pick.call_args.args[-1])
            self.assertLessEqual(len(snippet.encode()), 1200)
            for anchor in (708, 1000):
                with self.assertRaises(ValueError):
                    prompt.lookup(self.event(prompt=f"What causes a delay in worker.py:{anchor}?"),
                                  self.binary)
            rows[603] = 'marker = "[tuh:"\n'
            path.write_text("".join(rows))
            with self.assertRaises(ValueError):
                prompt.lookup(event, self.binary)
            pick.assert_called_once()
