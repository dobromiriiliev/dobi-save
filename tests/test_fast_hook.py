"""Parity at the transcript decoder and adaptive Codex reply boundaries."""

import json
import os
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from token_harness import adaptive_hook, hook


class FastHistory(TestCase):
    def test_decoder_preserves_encoding_and_reset(self):
        def output(body, encoding="utf-8"):
            record = dict(type="response_item", payload=dict(
                type="function_call_output", call_id="prev",
                output="cmd\nProcess exited with code 0\nOutput:\n" + body,
            ))
            return json.dumps(record, ensure_ascii=False).encode(encoding, "surrogatepass")

        lines = [output("Български\ud800"), output("漢字", "utf-8-sig"),
                 output("older", "utf-16-le"), b'{"type":"compacted"}', b'invalid']
        with patch.object(hook, "recent_records", return_value=lines):
            self.assertEqual(list(hook.history("codex", Path("session"), None)),
                             [(1, 1, "Български\ud800"), (2, 1, "漢字"), (3, 1, "older")])

    def test_malformed_utf8_still_fails(self):
        with patch.object(hook, "recent_records", return_value=[b'{"x":"\xff"}']):
            with self.assertRaises(UnicodeDecodeError):
                list(hook.history("codex", Path("session"), None))


class FastAdaptive(TestCase):
    def select(self, variants, load, client="codex", render=hook.handle):
        event = dict(hook_event_name="PostToolUse", tool_name="Bash",
                     tool_input=dict(command="cat log"),
                     tool_response=dict(stdout="r" * 16000, stderr="", exit_code=0))
        with patch.dict(os.environ, {}, clear=True), \
                patch.object(adaptive_hook, "alternatives", return_value=variants):
            return adaptive_hook.adaptive_result(event, client, (), render, hook.OFF, load)

    def test_skip_load_only_for_oversized_default_codex_replies(self):
        large = "x" * 7001
        self.assertIsNone(self.select([large, large + "y"], self.fail))
        self.assertIn("short", self.select([large, "short"], lambda: len)["stopReason"])
        self.assertIn(large, adaptive_hook.dump(self.select([large], lambda: len, "claude")))

        def custom(client, event, skips, *, reuse, transform):
            return {"size": len(transform(event["tool_response"]["stdout"]))}

        self.assertEqual(self.select([large], lambda: len, render=custom), {"size": 7001})

    def test_limit_includes_wrapper_and_multibyte_text(self):
        size = len('{"stdout":"","stderr":"","exit_code":0}'.encode())
        exact = "é" + "x" * (7000 - size - 2)
        reply = self.select([exact], lambda: len)
        self.assertEqual(len(reply["stopReason"].encode()), 7000)
        self.assertIsNone(self.select([exact + "x"], lambda: len))
