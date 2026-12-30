import re
import subprocess
import sys
import unittest
from pathlib import Path


class DistributionTests(unittest.TestCase):
    def test_cli_version_and_aliases(self):
        root = Path(__file__).resolve().parents[1]
        metadata = (root / "pyproject.toml").read_text(encoding="utf-8")
        version = re.search(r'^version = "([^"]+)"', metadata, re.M).group(1)
        for command in ("dobi-save", "token-use-harness"):
            self.assertIn(f'\n{command} = "token_harness.__main__:main"', metadata)
        output = subprocess.check_output(
            [sys.executable, "-B", "-m", "token_harness", "--version"],
            text=True,
            cwd=root,
        )
        self.assertEqual(output.strip(), f"Dobi Save {version} basic")
