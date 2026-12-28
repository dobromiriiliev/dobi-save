import json
import subprocess
import sys
import unittest
from unittest.mock import patch

from token_harness import local


INFO = {"details": {"format": "gguf", "family": "demo"},
        "model_info": {"demo.context_length": 32768}}
TEXT = "".join(f"row {i} recording ordinary details\n" for i in range(80))


class LocalTests(unittest.TestCase):
    def test_passthrough(self):
        self.assertEqual(local.select("abc\r\n", "ok", 5, ["abc"], None), "abc\r\n")

    def test_anchors_diagnostics_pins_and_order(self):
        text = TEXT.replace("row 2 ", "panic: ").replace("row 39 ", "overlapping alias ")
        text = text.replace("row 55 ", "pinned ").replace("\n", "\r\n")
        result = local.select(text, "where are aliases overlapping?", 640,
                              ["pinned"], lambda query, blocks: [67, 67, 73])
        self.assertIn("overlapping alias ", result)
        self.assertIn("panic: ", result)
        self.assertIn("pinned ", result)
        self.assertIn("row 66 ", result)
        self.assertNotIn("row 72 ", result)
        self.assertLessEqual(len(result.encode()), 640)
        self.assertIn("[omitted ", result)
        rows = [s for s in result.splitlines(True) if not s.startswith("[")]
        original = text.splitlines(True)
        self.assertEqual([original.index(s) for s in rows],
                         sorted(set(original.index(s) for s in rows)))

    def test_symbol_anchor_outranks_stems(self):
        text = TEXT.replace("row 2", "read file details").replace("row 39 ", "store.read_file() ")
        result = local.select(text, "Where does store.read_file read file details?", 520,
                              [], lambda query, blocks: [1])
        self.assertIn("store.read_file()", result)
        self.assertIn("row 0 ", result)

    def test_invalid_input_keeps_model_off(self):
        for text in ["", "x\x1b", "x\x00", "x\rx", "x\x08", "abc\n[tuh:read 2]",
                     "ç" * 131073, "a\n" * 8193]:
            with self.subTest(length=len(text)), self.assertRaises(ValueError):
                local.select(text, "question", 1000, [], None)
        for query, limit, pins in [("", 1000, []), ("q", 0, []), ("q", 100, ["missing"]),
                                   ("q", 200, ["row"]), ("q", 10, [])]:
            with self.assertRaises(ValueError):
                local.select(TEXT, query, limit, pins, None)

    def test_unknown_ids_and_limits(self):
        with self.assertRaisesRegex(ValueError, "invalid source block"):
            local.select(TEXT, "x", 300, [], lambda *_: [7, 88])
        with self.assertRaisesRegex(ValueError, "no selected block fits"):
            local.select(TEXT, "x", 100, [], lambda *_: [7])
        with self.assertRaisesRegex(ValueError, "no block fits"):
            local.select("t" * 10000, "x", 300, [], None)

    @patch("token_harness.local.request")
    def test_only_local_weights(self, request):
        for model in ["x:cloud", "foo/cloud", "x:70B-cloud", "https://host/name", ""]:
            with self.assertRaises(ValueError):
                local.pick(11434, model, "q", {1: "x"})
        request.assert_not_called()
        for info in [{}, {**INFO, "remote_host": "cloud.invalid"},
                     {**INFO, "remote_model": "test"}, {**INFO, "model_info": {}},
                     {**INFO, "details": {"format": "other"}}]:
            request.return_value = info
            with self.assertRaises(ValueError):
                local.pick(11434, "test", "private", {1: "source"})
            request.assert_called_once_with(11434, "show", {"model": "test:latest"}, timeout=10)
            request.reset_mock()

    @patch("token_harness.local.request")
    def test_native_mlx_weights(self, request):
        info = {**INFO, "details": {"format": "safetensors", "family": "demo", "runner": "mlx"}}
        request.side_effect = [info, {"done": True, "response": '{"pick":[1]}'}]
        self.assertEqual(local.pick(11434, "qwen4", "q", {1: "source"}), [1])
        request.side_effect = [{**info, "remote_host": "cloud.invalid"}]
        with self.assertRaises(ValueError):
            local.pick(11434, "qwen4", "q", {1: "source"})

    @patch("token_harness.local.request")
    def test_structured_picks(self, request):
        for response in [None, "malformed", "[]", '{"pick":[1],"text":"add this"}',
                         '{"pick":[true]}', '{"pick":[]}', '{"pick":[2]}',
                         '{"pick":[1,1,1,1,1,1,1,1,1]}']:
            request.side_effect = [INFO, {"done": True, "response": response}]
            with self.assertRaises(ValueError):
                local.pick(11434, "test", "q", {1: "source"})
        request.side_effect = [INFO, {"done": True, "response": '{"pick":[1,1]}'}]
        self.assertEqual(local.pick(11434, "test", "q", {1: "source"}), [1])
        body = request.call_args.args[2]
        self.assertFalse(body["stream"])
        self.assertEqual(json.loads(body["prompt"])["blocks"], {"1": "source"})
        self.assertNotIn("tools", body)

    @patch("token_harness.local.http.client.HTTPConnection")
    def test_nonlocal_redirect_and_timeout(self, connect):
        conn = connect.return_value
        conn.getresponse.return_value.status = 302
        with self.assertRaisesRegex(ValueError, "302"):
            local.request(12345, "show", {})
        connect.assert_called_once_with("127.0.0.1", 12345, timeout=60)
        conn.close.assert_called_once()
        conn.request.side_effect = TimeoutError
        with self.assertRaisesRegex(ValueError, "local Ollama"):
            local.request(12345, "show", {})

    @patch("token_harness.local.socket.create_connection")
    @patch("token_harness.local.subprocess.Popen")
    def test_cleanup(self, popen, connect):
        with local.server(23456, False) as port:
            self.assertEqual(port, 23456)
        popen.assert_not_called()
        proc = popen.return_value
        proc.poll.return_value = None
        with self.assertRaises(RuntimeError), local.server(11434, True) as port:
            env = popen.call_args.kwargs["env"]
            self.assertEqual(env["OLLAMA_NO_CLOUD"], "1")
            self.assertEqual(env["OLLAMA_HOST"], f"127.0.0.1:{port}")
            raise RuntimeError("test failure")
        proc.terminate.assert_called_once()
        proc.wait.assert_called_once()

    def test_cli_stdin(self):
        cmd = [sys.executable, "-B", "-m", "token_harness", "local", "-q", "query"]
        good = subprocess.run(cmd, input=b"abc\r\n", capture_output=True, check=True)
        self.assertEqual(good.stdout, b"abc\r\n")
        bad = subprocess.run(cmd + ["--keep", "must"], input=b"abc", capture_output=True)
        self.assertEqual(bad.returncode, 2)
        self.assertFalse(bad.stdout)
