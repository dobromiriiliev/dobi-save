"""Privacy boundaries around repeated selector blocks and note enumeration."""

import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from token_harness import memory, prompt


class SpeedAudit(unittest.TestCase):
    def test_same_source_uses_current_exclusions_on_every_lookup(self):
        # Each copy spans one block. A newly excluded row must be absent
        # from both the shortlist and the final excerpt, even after a hit.
        block = "heliotrope = 7\r\n" + "counter = 10\r\n" * 5
        event = dict(hook_event_name=prompt.EVENT, cwd=".",
                     prompt="Where is heliotrope in worker.py?")
        with patch.dict(os.environ, DOBI_SAVE_AUTO="1"), \
                patch.object(prompt, "project_file", return_value=block * 60), \
                patch.object(prompt.memory, "ranked", return_value=[1]) as rank, \
                patch.object(prompt, "exclusions") as exclusions:
            exclusions.return_value = set()
            first = prompt.lookup(event, "unused")
            self.assertIn("heliotrope", first["hookSpecificOutput"]["additionalContext"])
            exclusions.return_value = set(range(0, 360, 6))
            self.assertIsNone(prompt.lookup(event, "unused"))
            rank.assert_called_once()
            event["prompt"] = "Where is counter in worker.py?"
            second = prompt.lookup(event, "unused")
            self.assertNotIn("heliotrope", second["hookSpecificOutput"]["additionalContext"])
            self.assertEqual(rank.call_count, 2)
            self.assertNotIn("heliotrope", "".join(rank.call_args.args[4].values()))

    @unittest.skipUnless(os.name == "posix", "requires POSIX links")
    def test_swapped_record_cannot_be_read_via_link(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = memory.directory(root / "notes", True, True)
            note = dict(text="alpha beta", kind="fact", at=100, until=600)
            path = folder / (memory.digest(note) + ".json")
            target = root / "outside"
            memory.write(target, note)
            path.touch()
            listed = memory.files(folder)
            path.unlink()
            with patch.object(memory, "files", return_value=listed), \
                    patch.object(memory.time, "time", return_value=500):
                for link in (path.symlink_to, path.hardlink_to):
                    link(target)
                    self.assertEqual(list(memory.records(folder, memory.note_valid)), [])
                    path.unlink()
                memory.write(path, note)
                self.assertEqual(list(memory.records(folder, memory.note_valid)), [(path.stem, note)])
