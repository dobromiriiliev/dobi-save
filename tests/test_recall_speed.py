"""Parity and skipped work for local recall, with synthetic inputs only."""

import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from token_harness import memory, retrieve


@unittest.skipUnless(os.name == "posix", "requires POSIX paths")
class RecallTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.folder = memory.directory(self.root / "notes", True, True)
        for p in (patch.object(memory, "project", return_value=self.root),
                  patch.dict(os.environ, {"DOBI_SAVE_MEMORY": "1"}),
                  patch.object(memory.time, "time", return_value=500)):
            p.start()
            self.addCleanup(p.stop)

    def save(self, text, at=100, until=600):
        obj = dict(text=text, kind="fact", at=at, until=until)
        key = memory.digest(obj)
        memory.write(self.folder / (key + ".json"), obj)
        return key, obj

    def test_impossible_threshold_skips_io(self):
        with patch.object(memory, "project") as project:
            for query in ("single SINGLE", "the project", "кой", "  "):
                self.assertEqual(memory.notes(query, auto=True), [])
            self.assertEqual(memory.notes("the project"), [])
            project.assert_not_called()

    def test_phrase_order_ignored_words_duplicates_and_kind(self):
        separated = self.save("alpha and beta and gamma", at=400)
        repeated = self.save("gamma alpha beta alpha beta", at=300)
        both = self.save("alpha beta gamma")
        self.assertEqual(memory.notes("alpha beta gamma", auto=True), [both, repeated])
        self.assertEqual(memory.notes("alpha and beta"), [separated, repeated, both])
        self.assertEqual(memory.notes("gamma fact", auto=True), [separated, both])
        self.assertEqual(memory.notes("beta beta"), [separated, repeated, both])

    def test_blank_and_normal_queries_recheck_eligibility(self):
        first = self.save("alpha beta one")
        second = self.save("alpha beta two")
        self.save("alpha beta expired", until=500)
        self.save("alpha beta password")
        ordered = sorted([first, second], reverse=True)
        for query in ("", "alpha beta"):
            self.assertEqual(memory.notes(query, auto=True), ordered)
        (self.folder / (first[0] + ".json")).unlink()
        self.assertEqual(memory.notes("alpha beta", auto=True), [second])
        self.assertEqual(memory.notes(""), [second])

    def test_limit_counts_even_non_records(self):
        with patch.object(os, "listdir", return_value=["ignored"] * 1025):
            with self.assertRaisesRegex(ValueError, "Too many"):
                memory.files(self.folder)


class SourceTests(unittest.TestCase):
    def test_exact_fit_and_all_direct_hits_skip_graph(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "flow.py"
            path.write_text("def run():\n    return 1\n")
            expected = f"[{path}:1-1 definition]\ndef run():\n"
            with patch.object(retrieve, "_graph") as graph:
                self.assertEqual(retrieve.retrieve("run", [path], limit_bytes=len(expected.encode())),
                                 expected)
                path.write_text("run()\nrun()\n")
                self.assertEqual(retrieve.retrieve("run", [path]),
                                 f"[{path}:1-1 call]\nrun()\n[{path}:2-2 call]\nrun()\n")
                graph.assert_not_called()
