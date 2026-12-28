import os
import tempfile
from contextlib import nullcontext
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from token_harness import chat
from token_harness.__main__ import main


class ChatTests(TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.config = Path(root.name)
        env = patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": root.name,
                        "ANTHROPIC_API_KEY": "unused", "OPENAI_API_KEY": "unused"})
        env.start()
        self.addCleanup(env.stop)
        clients = patch.object(chat, "executable", side_effect=lambda name: name)
        clients.start()
        self.addCleanup(clients.stop)

    def test_claude_env_is_process_local(self):
        cmd, env = chat.client_args("claude", 4567, "qwen4:latest", "query")
        self.assertEqual(env["ANTHROPIC_BASE_URL"], "http://127.0.0.1:4567")
        self.assertEqual(env["ANTHROPIC_AUTH_TOKEN"], "ollama")
        self.assertEqual(env["ANTHROPIC_API_KEY"], "")
        self.assertNotIn("OPENAI_API_KEY", env)
        self.assertEqual(os.environ["ANTHROPIC_API_KEY"], "unused")
        self.assertIn("--no-session-persistence", cmd)
        self.assertEqual(cmd[-2:], ["--", "query"])

    def test_claude_override(self):
        settings = self.config / "settings.json"
        settings.write_text('{"env":{"ANTHROPIC_BASE_URL":"https://example.invalid"}}')
        with self.assertRaises(ValueError):
            chat.client_args("claude", 4567, "qwen4:latest", None)

    def test_codex_cli_options(self):
        cmd, env = chat.client_args("codex", 6543, "qwen4:latest", None)
        self.assertIn('model_provider="dobi_local"', cmd)
        self.assertIn('http://127.0.0.1:6543/v1', " ".join(cmd))
        self.assertNotIn("exec", cmd)
        self.assertNotIn("OPENAI_API_KEY", env)
        cmd, _ = chat.client_args("codex", 6543, "deepseek-r1:8b", "--version")
        self.assertIn("--ephemeral", cmd)
        self.assertEqual(cmd[-2:], ["--", "--version"])

    @patch("token_harness.chat.subprocess.run")
    @patch("token_harness.chat.local_info")
    @patch("token_harness.chat.server")
    def test_client_checks(self, serve, info, run):
        serve.return_value = nullcontext(4567)
        run.return_value.returncode = 0
        info.return_value = ("qwen4:latest", 65536, ["tools"])
        self.assertEqual(main(["chat", "codex", "-q", "test"]), 0)
        serve.assert_called_once_with(11434, True, context=65536)
        info.assert_called_once_with(4567, "qwen4:latest")
        with patch("sys.stderr"):
            for size, tools in [(4096, ["tools"]), (65536, [])]:
                info.return_value = ("qwen4:latest", size, tools)
                with self.assertRaises(SystemExit):
                    main(["chat", "claude"])
        run.assert_called_once()
