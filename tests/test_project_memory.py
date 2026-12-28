import contextlib
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from token_harness import local, memory, prompt
from token_harness.__main__ import main


class FocusTests(unittest.TestCase):
    def test_context_dedup_and_pins(self):
        rows = [f"unused task item {i} in test queue\n" for i in range(150)]
        rows[1] = "def dispatch_job():\n"
        rows[6] = "    return continuation\n"
        rows[18] = "model selected line\n"
        rows[30] = "redundant extra\n"
        rows[36:42] = rows[18:24]
        rows[42] = "retries\n"
        rows[-2] = "ERROR preserve this\n"
        rows[-1] = "custom pin\n"
        def choose(query, blocks):
            return [19, 31, 37, 43]
        args = ("".join(rows), "dispatch_job retries", 1800, ["custom pin"], choose)
        compact = local.select(*args, source=True, focused=True)
        self.assertLess(len(compact), len(local.select(*args, source=True)))
        self.assertNotIn("redundant extra", compact)
        self.assertEqual(compact.count("model selected line"), 1)
        for i in (1, 6, 42, -2, -1):
            self.assertIn(rows[i], compact)
        with self.assertRaises(ValueError):
            local.select(*args[:-1], lambda *_: [1, 9000], focused=True)


@unittest.skipUnless(os.name == "posix", "requires POSIX paths")
class MemoryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.addCleanup(os.chdir, Path.cwd())
        self.a, self.b = self.home/"first", self.home/"second"
        self.a.mkdir()
        self.b.mkdir()
        os.chdir(self.a)
        for p in (patch.object(Path, "home", return_value=self.home),
                  patch.dict(os.environ, {"DOBI_SAVE_MEMORY":"1", "DOBI_SAVE_AUTO":"1"})):
            p.start()
            self.addCleanup(p.stop)
        self.account = "sample@example.test"
        self.mount = self.home/"Library"/"CloudStorage"/("GoogleDrive-"+self.account)/"My Drive"
        self.mount.mkdir(parents=True)
        self.remote = self.mount/"Dobi Save"/"Memory v1"/"testing"
        self.params = ["a.txt", "private source", "private query", "model", {1:"private source",7:"other"}]
        self.model = Mock(return_value=[1])
        self.text = "The frozen benchmark includes both client profiles."

    def cli(self, *args):
        with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(main(["memory", *args]), 0)
        return out.getvalue().strip()

    def connect(self):
        return self.cli("connect", "--account", self.account, "--project", "testing")

    def rank(self, *params):
        return memory.ranked(*(params or self.params), self.model)

    def lookup(self):
        return prompt.lookup(dict(cwd=str(Path.cwd()), hook_event_name=prompt.EVENT,
                                  prompt="What does project memory say about the frozen benchmark?"), "/unused")

    def test_project_and_inputs(self):
        self.rank()
        self.assertEqual(self.rank(), [1])
        self.assertEqual(self.model.call_count, 1)
        record, = memory.files(memory.project()/"ranks")
        self.assertEqual(set(memory.read(record)), {"key", "at", "ids"})
        self.assertNotIn("private", record.read_text())
        for i, val in enumerate(["b.txt", "changed", "query", "other", {1:"different"}]):
            args = self.params.copy()
            args[i] = val
            self.rank(*args)
        self.assertEqual(self.model.call_count, 6)
        os.chdir(self.b)
        self.rank()
        self.assertEqual(self.model.call_count, 7)
        os.environ["DOBI_SAVE_MEMORY"] = "0"
        self.rank()
        self.assertEqual(self.model.call_count, 8)

    def test_stale_corrupt_and_foreign_id(self):
        self.rank()
        path, = memory.files(memory.project()/"ranks")
        row = memory.read(path)
        memory.write(path, dict(row, ids=[13]))
        self.rank()
        path.write_bytes(b"{")
        self.rank()
        with patch.object(memory.time, "time", return_value=row["at"]+memory.RANK_TTL):
            self.rank()
        self.assertEqual(self.model.call_count, 4)
        self.cli("clear-cache")
        self.assertFalse(path.exists())

    def test_sync_review_expiry_and_offline(self):
        self.connect()
        key = self.cli("add","workflow",self.text,"--share")
        self.cli("add","fact","Keep local notes in this directory")
        self.assertEqual(json.loads(self.cli("sync"))["sent"], 1)
        self.assertEqual(json.loads(self.cli("sync"))["sent"], 0)
        self.assertEqual(len(memory.files(self.remote/"notes")), 1)
        os.chdir(self.b)
        self.connect()
        self.assertEqual(json.loads(self.cli("sync"))["pending_review"], 1)
        self.assertEqual(json.loads(self.cli("find")), {})
        self.assertIsNone(self.lookup())
        pending = json.loads(self.cli("review"))[key]
        self.assertEqual(pending["text"], self.text)
        self.cli("approve",key)
        self.mount.rename(self.mount.with_name("offline"))
        self.assertTrue(json.loads(self.cli("status"))["offline"])
        self.assertIn(self.text,self.lookup()["hookSpecificOutput"]["additionalContext"])
        self.assertFalse(memory.notes("frozen",auto=True))
        with patch.dict(os.environ, {"DOBI_SAVE_MEMORY":"0"}):
            self.assertIsNone(self.lookup())
        with patch.object(memory.time,"time",return_value=pending["until"]):
            self.assertIsNone(self.lookup())
        self.cli("forget",key)
        self.assertIsNone(self.lookup())
        self.cli("disconnect")
        self.assertFalse(json.loads(self.cli("status"))["connected"])

    def test_rankings_require_flag_and_recheck_local_inputs(self):
        self.connect()
        self.rank()
        self.cli("sync")
        self.assertEqual(memory.files(self.remote/"ranks"), [])
        self.assertEqual(json.loads(self.cli("sync","--rankings"))["ranks_exported"], 1)
        os.chdir(self.b)
        self.connect()
        self.assertEqual(json.loads(self.cli("sync","--rankings"))["ranks_imported"], 1)
        self.rank()
        self.assertEqual(self.model.call_count,1)
        self.params[1] = "new"
        self.rank()
        self.assertEqual(self.model.call_count,2)

    def test_no_account_fallback_or_link_following(self):
        with self.assertRaises(SystemExit):
            self.cli("connect","--account","different@example.test","--project","testing")
        (self.mount/"Dobi Save").symlink_to(self.b,target_is_directory=True)
        with self.assertRaises(SystemExit):
            self.connect()
        self.assertFalse(list(self.b.iterdir()))
        (self.mount/"Dobi Save").unlink()
        self.connect()
        self.cli("disconnect")
        with self.assertRaises(SystemExit):
            self.cli("connect","--account",self.account,"--project","other")

    def test_matching_phrase_wins_ties(self):
        with patch.object(memory.time, "time", return_value=123456):
            key = self.cli("add","fact","Replay benchmark covers many commands.")
        with patch.object(memory.time, "time", return_value=123457):
            for end in ("range", "samples", "sessions"):
                self.cli("add","workflow","Benchmark counts replay "+end)
            hits = memory.notes("What does project memory say about the replay benchmark?", auto=True)
            self.assertEqual(len(hits), 2)
            self.assertEqual(hits[0][0], key)
            self.assertEqual(memory.notes("What about the benchmark?", auto=True), [])

    def test_untrusted_records(self):
        self.connect()
        for text in ["api_key value", "my account is x@example.net", "password line", "a\nb", "x"*501]:
            with self.assertRaises(SystemExit):
                self.cli("add","fact",text,"--share")
        key = self.cli("add","result",self.text,"--share")
        self.cli("sync")
        folder = self.remote/"notes"
        (folder/("a"*64+".json")).symlink_to(folder/(key+".json"))
        (folder/("b"*64+".json")).write_bytes(b"1"*8193)
        (folder/("c"*64+".json")).write_bytes(b"{}")
        os.chdir(self.b)
        self.connect()
        self.assertEqual(json.loads(self.cli("sync"))["pending_review"],1)
        p = memory.project()/"review"/(key+".json")
        memory.write(p,dict(memory.read(p),text="tampered"))
        with self.assertRaises(SystemExit):
            self.cli("approve",key)
        self.assertIsNone(self.lookup())
