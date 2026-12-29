"""Regression checks for fresh, isolated Bash hook processes."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from test_hook import LOG, SCRIPT, event
from token_harness.offline import offline_count


class HookStartup(unittest.TestCase):
    def test_no_optional_imports_on_bypass(self):
        # Match the single-file installer layout and interpreter isolation.
        # Check imports instead of depending on a machine-specific time limit.
        plain = SCRIPT.read_bytes()
        adaptive = plain[:plain.index(b"def main():")] + b"\n".join(
            SCRIPT.with_name(name).read_bytes()
            for name in ("offline.py", "adaptive_hook.py")
        )
        probe = b"""
optional = {"pathlib", "tempfile", "unicodedata", "hashlib", "base64"}
print(sorted(optional.intersection(sys.modules) - initial))
"""
        with tempfile.TemporaryDirectory() as tmp:
            script = Path(tmp) / "hook.py"
            for source in (plain, adaptive):
                script.write_bytes(
                    b"import sys\ninitial = set(sys.modules)\n" + source + probe
                )
                for client in ("claude", "codex"):
                    for cmd, text in (
                        ("cat f", "ok"),
                        ("cat f # token-use-harness:raw", LOG),
                        ("cat f", "завършено " * 8),
                    ):
                        data = event(dict(stdout=text, stderr="", exit_code=0), cmd)
                        result = subprocess.run(
                            [sys.executable, "-I", "-S", "-B", str(script), client],
                            input=json.dumps(data).encode(),
                            capture_output=True,
                            check=True,
                        )
                        self.assertEqual(result.stderr, b"")
                        self.assertEqual(result.stdout.splitlines(), [b"[]"])

    def test_correct_size_corrupt_ranks_rejected_before_decode(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "fb374d419588a4632f3f557e76b4b70aebbca790"
            with path.open("wb") as stream:
                stream.truncate(3613922)
            with patch.dict(os.environ, TIKTOKEN_CACHE_DIR=tmp):
                with self.assertRaisesRegex(ValueError, "Unexpected o200k_base ranks"):
                    offline_count()
