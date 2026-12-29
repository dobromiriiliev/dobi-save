"""Verified offline index, in isolated temporary profiles only."""

import argparse
import hashlib
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from token_harness import installer, offline


class IndexManagement(unittest.TestCase):
    def test_reinstall_retains_ownership_until_verified_removal(self):
        blob = b"managed"
        digest = hashlib.sha256(blob).hexdigest()
        with tempfile.TemporaryDirectory() as tmp, patch.multiple(
            offline, INDEX_SIZE=len(blob), INDEX_SHA=digest
        ):
            folder = Path(tmp)
            path = folder / offline.INDEX_NAME
            for owned, recovered in ((True, blob), (True, b"changed"), (False, blob)):
                with self.subTest(owned=owned, recovered=recovered):
                    path.write_bytes(blob)
                    state = {"rank_index": digest} if owned else {}
                    original = state.copy()
                    with patch.object(Path, "open", side_effect=PermissionError):
                        self.assertEqual(installer.plan_rank_index(folder, state, True), [])
                    self.assertEqual(state, original)
                    path.write_bytes(recovered)
                    installer.apply(installer.plan_rank_index(folder, state, False))
                    if owned and recovered == blob:
                        self.assertFalse(path.exists())
                    else:
                        self.assertEqual(path.read_bytes(), recovered)

    def test_unverified_cache_and_unmanaged_files(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, TIKTOKEN_CACHE_DIR=tmp):
            folder = Path(tmp)
            path = folder / offline.INDEX_NAME
            state = {}
            self.assertEqual(installer.plan_rank_index(folder, state, True), [])
            path.write_bytes(b"unmanaged")
            self.assertEqual(installer.plan_rank_index(folder, state, True), [])
            self.assertEqual(installer.plan_rank_index(folder, state, False), [])
            self.assertEqual(path.read_bytes(), b"unmanaged")
            self.assertEqual(state, {})


@unittest.skipUnless(sys.byteorder == "little", "native little-endian index")
class FastOffline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.raw = offline._verified_vocab()
        except (ValueError, OSError):
            raise unittest.SkipTest("No verified local vocabulary")
        cls.blob = offline.build_rank_index()

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.path = self.folder / offline.INDEX_NAME
        file = patch.object(offline, "__file__", str(self.folder / "hook.py"))
        file.start()
        self.addCleanup(file.stop)

    def test_all_ranks_and_counts(self):
        original = offline._lookup(self.raw)
        baseline = offline.offline_count()
        self.path.write_bytes(self.blob)
        self.assertEqual(hashlib.sha256(self.blob).hexdigest(), offline.INDEX_SHA)
        with patch("binascii.a2b_base64", side_effect=AssertionError("decoded fallback")):
            indexed = offline._lookup(self.raw)
        for key, rank in original.__self__.items():
            self.assertEqual(indexed(key), rank)
        self.assertEqual(indexed(b"x" * 257, -1), -1)
        count = offline.offline_count()
        for text in ("", "🌊 Завършено 你好 café\n" * 120,
                     " ".join(f"ΔaA{i:04d}_xyz{i * 319:x}" for i in range(2600))):
            self.assertEqual(count(text), baseline(text))

    def test_corrupt_index_falls_back_but_original_cache_is_mandatory(self):
        self.path.write_bytes(b"\xff" + self.blob[1:])
        self.assertIsNone(offline.read_rank_index(self.path))
        self.assertEqual(offline.offline_count()("   1"), 3)
        self.path.write_bytes(self.blob)
        with patch.dict(os.environ, TIKTOKEN_CACHE_DIR=str(self.folder)):
            with self.assertRaisesRegex(ValueError, "Missing o200k_base"):
                offline.offline_count()

    def test_adaptive_plan_manages_companion_in_profile(self):
        parser = argparse.ArgumentParser()
        installer.add_commands(parser.add_subparsers(dest="cmd"))
        profile = self.folder / "profile"
        path = profile / installer.FOLDER / offline.INDEX_NAME
        with patch.dict(os.environ, CLAUDE_CONFIG_DIR=str(profile)):
            for args, expected in ((["install", "claude", "--adaptive"], True),
                                   (["install", "claude", "--no-adaptive"], False),
                                   (["install", "claude", "--adaptive"], True),
                                   (["uninstall", "claude"], False)):
                changes, ok = installer.plan("claude", parser.parse_args(args))
                self.assertTrue(ok)
                installer.apply(changes)
                self.assertEqual(path.is_file(), expected)

    def test_install_refresh_remove_and_preserve_edits(self):
        state = {}
        with patch.object(offline, "build_rank_index", return_value=self.blob):
            installer.apply(installer.plan_rank_index(self.folder, state, True))
            self.assertEqual(self.path.read_bytes(), self.blob)
            self.assertEqual(installer.plan_rank_index(self.folder, state, True), [])
            installer.apply(installer.plan_rank_index(self.folder, state, False))
            self.assertFalse(self.path.exists())
            installer.apply(installer.plan_rank_index(self.folder, state, True))
            self.path.write_bytes(b"user edit")
            installer.apply(installer.plan_rank_index(self.folder, state, False))
            self.assertEqual(self.path.read_bytes(), b"user edit")
