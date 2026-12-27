import argparse
import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from token_harness.retrieve import add_commands, retrieve


class RetrieveTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def write(self, name, text):
        path = self.root / name
        path.write_bytes(text.encode())
        return path

    def test_cross_file_caller_and_flow(self):
        costs = self.write(
            "costs.py",
            "def total(items):\n    subtotal = sum(items)\n    return subtotal\n"
            + "unrelated = 1000\n" * 100,
        )
        checkout = self.write(
            "checkout.py",
            "from costs import total\ndef checkout(cart):\n"
            "    lines = prepare(cart)\n    due = total(lines)\n    return due\n",
        )
        limit = 512 + 8 * len(str(self.root).encode())
        result = retrieve("total", [checkout, costs, checkout], limit_bytes=limit)
        self.assertTrue(
            result.startswith(f"[{costs}:1-1 definition]\ndef total(items):")
        )
        self.assertEqual(result.count("due = total(lines)"), 1)
        self.assertIn(f"[{checkout}:4-4 call]", result)
        self.assertIn("def checkout(cart):", result)
        self.assertIn("lines = prepare(cart)", result)
        self.assertIn("return due", result)
        self.assertIn("return subtotal", result)
        self.assertNotIn("unrelated", result)
        self.assertLessEqual(len(result.encode()), limit)

    def test_latest_binding_and_multi_hop_callee(self):
        path = self.write(
            "flow.py",
            "def setup():\n    return 42\n"
            "def run():\n    data = 0\n    data = setup()\n"
            "    value = data\n    emit(value)\n",
        )
        result = retrieve("emit", [path])
        self.assertIn("    value = data", result)
        self.assertIn("    data = setup()", result)
        self.assertIn("def setup():", result)
        self.assertNotIn("data = 0", result)

    def test_ambiguous_callees(self):
        path = self.write(
            "ambiguous.py",
            "class A:\n    def read(self): pass\n"
            "class B:\n    def read(self): pass\n"
            "emit(client.read())\n",
        )
        self.assertNotIn("def read", retrieve("emit", [path]))

    def test_utf8_budget_includes_headers_and_separators(self):
        code = "price = (\r\n    '€'\r\n)"
        path = self.write("cost.py", "# first\r\n" + code)
        expected = f"[{path}:2-4 binding]\n{code}\n"
        limit = len(expected.encode())
        self.assertEqual(retrieve("price", [path], limit_bytes=limit), expected)
        with self.assertRaisesRegex(ValueError, "no complete match"):
            retrieve("price", [path], limit_bytes=limit - 1)

    def test_only_complete_matches_and_no_execution(self):
        marker = self.root / "executed"
        self.write("hidden.py", "def target(): pass\n")
        code = f"import hidden\nopen({str(marker)!r}, 'w')\n# target\nlabel = 'target'\ntarget2 = 1\n"
        path = self.write("main.py", code)
        self.assertIn("import hidden", retrieve("hidden", [path]))
        self.assertFalse(marker.exists())
        with self.assertRaisesRegex(ValueError, "no identifier match"):
            retrieve("target", [path])

    def test_exception_and_match_headers_have_their_own_location(self):
        path = self.write(
            "cases.py",
            "try:\n    pass\nexcept LookupError:\n    pass\n"
            "match event:\n    case Event():\n        pass\n",
        )
        self.assertIn(":3-3 use]\nexcept LookupError:", retrieve("LookupError", [path]))
        self.assertIn(":6-6 use]\n    case Event():", retrieve("Event", [path]))

    def test_invalid_inputs(self):
        path = self.write("bad.py", "def bad(")
        link = self.root / "alias.py"
        link.symlink_to(path)
        for candidate in (link, self.root):
            with self.assertRaisesRegex(ValueError, "regular"):
                retrieve("bad", [candidate])
        with self.assertRaisesRegex(ValueError, "cannot parse"):
            retrieve("bad", [path])
        with self.assertRaisesRegex(ValueError, "positive"):
            retrieve("bad", [path], limit_bytes=0)
        with self.assertRaisesRegex(ValueError, "identifier"):
            retrieve("bad()", [path])

    def test_cli(self):
        path = self.write("run.py", "def ping(): return 3\n")
        parser = argparse.ArgumentParser()
        add_commands(parser.add_subparsers())
        args = parser.parse_args(
            ["retrieve", "ping", str(path), "--limit-bytes", "200"]
        )
        with redirect_stdout(io.TextIOWrapper(io.BytesIO())) as output:
            self.assertEqual(args.handler(args), 0)
            self.assertEqual(
                output.buffer.getvalue().decode(), retrieve("ping", [path])
            )


if __name__ == "__main__":
    unittest.main()
