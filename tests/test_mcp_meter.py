import argparse
import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from token_harness import mcp_meter


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


class MeterTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "snapshot.json"
        self.tools = [
            dict(name="read_file", description="Read file.", inputSchema={}),
            dict(name="write", description="приватно", inputSchema={"type": "object"}),
            dict(
                name="send",
                description="ПРИВАТНО.",
                inputSchema={"properties": {"secret": {"enum": ["confidential"]}}},
                _meta={"example": "private"},
            ),
        ]
        self.path.write_text(
            json.dumps({"result": {"tools": self.tools, "nextCursor": "private"}}),
            encoding="utf-8",
        )

    def invoke(self, *options):
        parser = argparse.ArgumentParser()
        mcp_meter.add_commands(parser.add_subparsers())
        args = parser.parse_args(["mcp-meter", str(self.path), *options])
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(args.handler(args), 0)
        return output.getvalue()

    @patch.object(mcp_meter, "offline_count", side_effect=ValueError)
    def test_fallback_keeps_whole_definitions_private(self, _):
        original = self.path.read_bytes()
        text = self.invoke("--keep", "send", "--keep", "read_file", "--json")
        plain = self.invoke()
        for secret in ("приватно", "read file", "confidential", "private", "secret"):
            self.assertNotIn(secret, (text + plain).casefold())
        self.assertIn("Partial inventory", plain)
        self.assertIn("0 deferred", plain)
        self.assertEqual(original, self.path.read_bytes())
        report = json.loads(text)
        self.assertEqual(report["unit"], "UTF-8 bytes only")
        self.assertEqual(report["deferred"], 1)
        self.assertEqual(report["before"], len(compact(self.tools).encode()))
        self.assertEqual(report["after"], len(compact(self.tools[::2]).encode()))
        self.assertEqual(
            report["estimated_savings"], report["before"] - report["after"]
        )
        self.assertEqual(report["flagged_tools"], 3)
        self.assertEqual(report["largest"][0]["name"], "send")
        self.assertEqual(report["largest"][0]["flags"], ["duplicate_description"])
        self.assertIn("restates_name", plain)

    @patch.object(mcp_meter, "offline_count")
    def test_token_arrays_counted_independently_and_top_only_limits_output(
        self, counter
    ):
        counter.return_value.side_effect = [98, 23, 20, 30, 40]
        report = mcp_meter.measure(self.path, ["write"], top=1)
        self.assertEqual(
            counter.return_value.call_args_list[0].args, (compact(self.tools),)
        )
        self.assertEqual(
            counter.return_value.call_args_list[1].args, (compact(self.tools[1:2]),)
        )
        self.assertEqual(report["unit"], "o200k_base tokens")
        self.assertEqual(report["estimated_savings"], 75)
        self.assertEqual(len(report["largest"]), 1)
        self.assertFalse(report["largest"][0]["kept"])

    @patch.object(mcp_meter, "offline_count")
    def test_partial_token_count_falls_back_for_every_size(self, counter):
        counter.return_value.side_effect = [123, 123, 5, ValueError("private")]
        report = mcp_meter.measure(self.path)
        self.assertEqual(report["unit"], "UTF-8 bytes only")
        self.assertEqual(
            report["largest"][0]["size"], len(compact(self.tools[2]).encode())
        )
        self.assertEqual(report["estimated_savings"], 0)

    def test_invalid_input_and_unknown_selection(self):
        for args in [(["unknown"], 1), ([], 0), ([], 4097)]:
            with self.assertRaises(ValueError):
                mcp_meter.measure(self.path, *args)
        for raw in [
            b'{"tools":[],"tools":[]}',
            b"private",
            b"\xff",
            b"[]",
            b"{}",
            b"a" * (mcp_meter.MAX_BYTES + 1),
            json.dumps({"tools": self.tools * 2}).encode(),
            b'{"tools":[{"name":"private"}]}',
            b'{"tools":[{"name":"private","inputSchema":{"default":NaN}}]}',
        ]:
            self.path.write_bytes(raw)
            with self.assertRaises(ValueError) as ctx:
                mcp_meter.measure(self.path)
            self.assertNotIn("private", str(ctx.exception))

    def test_export_requires_selection_preserves_metadata_and_refuses_overwrite(self):
        path = self.path.with_name("selected.json")
        options = ("--keep", "send", "--export", str(path))
        with self.assertRaises(ValueError):
            self.invoke(*options)  # Partial inventory
        self.path.write_text(compact(dict(tools=self.tools)), encoding="utf-8")
        with self.assertRaises(ValueError):
            self.invoke("--export", str(path))
        output = self.invoke(*options)
        self.assertNotIn("confidential", output)
        self.assertEqual(json.loads(path.read_bytes()), {"tools": self.tools[-1:]})
        if os.name == "posix":
            self.assertEqual(path.stat().st_mode & 0o077, 0)
        with self.assertRaises(FileExistsError):
            self.invoke(*options)

    def test_empty_direct_page(self):
        self.path.write_bytes(b'{"tools":[]}')
        report = mcp_meter.measure(self.path)
        self.assertFalse(report["more_pages"])
        self.assertEqual(report["largest"], [])
        self.assertEqual(report["estimated_savings"], 0)
