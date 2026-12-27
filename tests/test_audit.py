import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from scripts.build_zipapp import build
from token_harness.audit import audit
from token_harness.demo import BLOCK, FAILURE
from token_harness.hook import MAX_EVENT


class Batch(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.one = Path(tmp.name) / "one"
        self.two = Path(tmp.name) / "two"
        self.one.write_bytes((BLOCK * 120 + FAILURE).encode())
        self.two.write_bytes("λ".encode())

    def test_parallel_and_serial_match(self):
        paths = [self.one, self.two]
        result = audit(paths)
        self.assertEqual(result, audit(paths, 2))
        self.assertEqual(
            (result["before"], result["after"], result["saved"]), (5186, 94, 5092)
        )
        self.assertEqual(self.one.read_bytes(), (BLOCK * 120 + FAILURE).encode())
        self.assertEqual(result["files"][1], dict(index=2, before=2, after=2))
        self.assertNotIn("worker", json.dumps(result))

    def test_invalid_and_duplicate_inputs(self):
        for paths in ([], [self.one, self.one], [self.one.parent]):
            with self.assertRaises(ValueError):
                audit(paths)
        for content in (b"\xff", b"\x00", b"!" * (MAX_EVENT + 1)):
            self.two.write_bytes(content)
            with self.assertRaises(ValueError):
                audit([self.two])
        for jobs in (0, 9):
            with self.assertRaises(ValueError):
                audit([self.one], jobs)

    def test_packaged_parallel_workers(self):
        app = self.one.parent / "test.pyz"
        build(app)
        result = subprocess.run(
            [
                sys.executable,
                "-I",
                str(app),
                "audit",
                "--jobs",
                "2",
                str(self.one),
                str(self.two),
                "--json",
            ],
            capture_output=True,
            check=True,
            cwd=app.parent,
            timeout=20,
        )
        self.assertEqual(json.loads(result.stdout), audit([self.one, self.two]))
        self.assertEqual(result.stderr, b"")
