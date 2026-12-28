import io
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from token_harness import local
from token_harness.__main__ import main


class IntegratedLookup(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.source = self.root / "sample.py"
        self.source.write_text("line of ordinary content\n" * 250)
        self.argv = ["local", str(self.source), "--auto", "-q", "Where is it?"]

    def test_policy(self):
        self.assertEqual(local.client_model("trace.LOG", "what failed"), "deepseek-r1:8b")
        self.assertEqual(local.client_model("main.js", "How is it invoked?"), "qwen4:latest")
        self.assertEqual(local.client_model("main.js", "where is the handler?"), "granite3.3:8b")

    def test_denied_loopback(self):
        def denied(*_):
            raise PermissionError("restricted")
        text = "data\n" * 170 + "reconnect to cedar\n" + "data\n" * 500
        out = local.select(text, "reconnect", 340, [], denied, restricted_fallback=True)
        self.assertIn("text match, Ollama blocked", out)
        self.assertIn("reconnect to cedar", out)
        self.assertLessEqual(len(out.encode()), 340)
        for term, fallback in [("reconnect", False), ("absent", True)]:
            with self.assertRaises(PermissionError):
                local.select(text, term, 340, [], denied, restricted_fallback=fallback)

    @patch("token_harness.local.request")
    def test_ids_constrained_before_selection(self, request):
        request.side_effect = [
            {"details": {"format": "gguf", "family": "demo"},
             "model_info": {"demo.context_length": 16384}},
            {"done": True, "response": '{"pick":[133]}'},
        ]
        blocks = {133: "item", 19: "another"}
        self.assertEqual(local.pick(123, "example", "item", blocks), [133])
        schema = request.call_args.args[2]["format"]
        self.assertEqual(schema["properties"]["pick"]["items"]["enum"], [133, 19])

    @patch("token_harness.local.pick", return_value=[1])
    @patch("token_harness.local.server")
    @patch("sys.stdout")
    def test_one_pass_and_override(self, out, serve, pick):
        out.buffer = io.BytesIO()
        port = serve.return_value.__enter__.return_value = 12345
        self.assertEqual(main(self.argv), 0)
        serve.assert_called_once_with(11434, True)
        self.assertEqual(pick.call_args.args[:2], (port, "granite3.3:8b"))
        self.assertEqual(pick.call_count, 1)
        self.assertTrue(out.buffer.getvalue().startswith(b"[tuh:local excerpt via granite3.3:8b,"))
        self.assertLessEqual(len(out.buffer.getvalue()), 4096)
        self.assertEqual(main(self.argv + ["--model", "qwen4"]), 0)
        self.assertEqual(pick.call_count, 2)
        self.assertEqual(pick.call_args.args[:2], (port, "qwen4"))

    @patch("token_harness.local.server")
    @patch("sys.stdout")
    @patch("sys.stderr")
    def test_refusal_precedes_inference_and_passthrough(self, err, out, serve):
        out.buffer = io.BytesIO()
        for bad in ["API_KEY=NOT_A_REAL_VALUE", "a\n[omitted 2-5]\nb",
                    "[tuh:read 2]", "-----BEGIN PRIVATE KEY-----"]:
            self.source.write_text(bad)
            with self.assertRaises(SystemExit):
                main(self.argv)
        self.source.write_text("source")
        for arg in [["--keep", "API_KEY=not_a_credential"], ["-q", "password=not_a_credential"]]:
            with self.assertRaises(SystemExit):
                main(self.argv + arg)
        self.assertEqual(out.buffer.getvalue(), b"")
        serve.assert_not_called()

    def test_file_controls(self):
        for name in [".env", ".env.test", "sample.key", "trace.jsonl", "credentials.json"]:
            path = self.root / name
            path.write_text("sample")
            with self.assertRaises(ValueError):
                local.client_text(path)
        link = self.root / "alias.py"
        link.symlink_to(self.source)
        for path in ["-", link, self.root]:
            with self.assertRaises(ValueError):
                local.client_text(path)
