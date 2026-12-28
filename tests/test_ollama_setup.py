from contextlib import nullcontext, redirect_stderr, redirect_stdout
from io import StringIO
import os
from pathlib import Path
import re
import shlex
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from token_harness.__main__ import main
from token_harness import ollama_setup as setup


class OllamaSetup(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.codex = self.root / "Codex user"
        self.claude = self.root / "Claude's directory"
        self.guide = self.codex / "AGENTS.md"
        self.instructions = self.claude / "CLAUDE.md"
        env = patch.dict(os.environ, CODEX_HOME=str(self.codex),
                         CLAUDE_CONFIG_DIR=str(self.claude))
        env.start()
        self.addCleanup(env.stop)
        serve = patch.object(setup.local, "server", return_value=nullcontext(4567))
        self.serve = serve.start()
        self.addCleanup(serve.stop)
        info = patch.object(setup.local, "local_info")
        self.info = info.start()
        self.addCleanup(info.stop)

    def cli(self, *opts, status=0):
        output = StringIO()
        with redirect_stdout(output), redirect_stderr(output):
            try:
                code = main(list(opts))
            except SystemExit as exc:
                code = exc.code
        self.assertEqual(code, status, output.getvalue())
        return output.getvalue()

    def snapshot(self):
        return {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}

    def test_preview_missing_model_and_no_defaults(self):
        self.cli("ollama", "setup", "--dry-run")
        self.cli("ollama", "status", status=1)
        self.cli("ollama", "remove")
        self.serve.assert_not_called()
        self.info.side_effect = ValueError("missing")
        out = self.cli("ollama", "setup", "--model", "tiny", status=2)
        self.assertIn("ollama pull tiny:latest", out)
        self.assertEqual(self.snapshot(), {})

    def test_auto_single_and_rollback(self):
        self.codex.mkdir()
        self.guide.write_bytes(b"Keep these rules")
        original = self.snapshot()
        self.cli("ollama", "setup")
        self.assertEqual({c.args[1] for c in self.info.call_args_list}, set(setup.AUTO))
        self.cli("ollama", "setup", "both", "--model", "demo:8b")
        after = self.snapshot()
        self.assertIn("No changes", self.cli("ollama", "setup", "--model", "demo:8b"))
        self.cli("ollama", "status")
        self.cli("ollama", "remove", "--dry-run")
        self.assertEqual(self.snapshot(), after)
        for guide in (self.guide, self.instructions):
            self.assertEqual(guide.read_bytes().count(setup.START), 1)
            self.assertIn("--model demo:8b", guide.read_text())
        self.cli("ollama", "remove")
        self.assertEqual(self.snapshot(), original)

    def test_helper_is_standalone_and_guarded(self):
        self.cli("ollama", "setup", "claude", "--model", "example")
        command = re.search(r"run `(.+?) 'FILE'", self.instructions.read_text()).group(1)
        args = shlex.split(command)
        self.assertEqual(args[-2:], ["--model", "example:latest"])
        self.assertFalse(self.guide.exists())
        for name, code in [("ok.txt", 0), (".env", 2), ("trace.jsonl", 2)]:
            file = self.root / name
            file.write_bytes(b"single line")
            result = subprocess.run([*args, str(file), "-q", "context"],
                                    cwd=self.root, capture_output=True, timeout=10)
            self.assertEqual(result.returncode, code, result.stderr)
            self.assertEqual(result.stdout, b"" if code else b"single line")

    def test_preserve_hooks_and_user_additions(self):
        self.cli("install", "--no-code-mode")
        original = self.snapshot()
        self.cli("ollama", "setup")
        with self.instructions.open("ab") as f:
            f.write(b"Additional rules\n")
        self.cli("ollama", "remove")
        original[self.instructions] += b"Additional rules\n"
        self.assertEqual(self.snapshot(), original)
        self.cli("status")

    def test_conflicts_fail_before_writes(self):
        self.claude.mkdir()
        self.instructions.write_bytes(setup.START)
        self.cli("ollama", "setup", status=2)
        self.serve.assert_not_called()
        self.assertFalse(self.guide.exists())
        self.instructions.unlink()
        self.cli("ollama", "setup")
        self.instructions.write_bytes(self.instructions.read_bytes().replace(b"focused", b"changed"))
        before = self.snapshot()
        self.cli("ollama", "remove", status=2)
        self.assertEqual(self.snapshot(), before)

    def test_helper_tamper_and_invalid_tag(self):
        for tag in ("rq:cloud", "../foo", "-bad", "bad;command", "ftp://test", ""):
            self.cli("ollama", "setup", "--model", tag, status=2)
        self.serve.assert_not_called()
        self.cli("ollama", "setup", "codex")
        (self.codex / setup.FOLDER / "local.py").write_bytes(b"manual change")
        before = self.snapshot()
        for action in ("setup", "remove", "status"):
            self.cli("ollama", action, "codex", status=2)
        self.assertEqual(self.snapshot(), before)

    def test_instruction_precedence(self):
        self.cli("ollama", "setup", "codex")
        override = self.codex / "AGENTS.override.md"
        override.write_bytes(b"own guidance\n")
        self.cli("ollama", "status", "codex", status=2)
        self.cli("ollama", "setup", "codex")
        self.assertFalse(self.guide.exists())
        self.assertIn(setup.START, override.read_bytes())
        self.cli("ollama", "remove", "codex")
        self.assertEqual(override.read_bytes(), b"own guidance\n")
