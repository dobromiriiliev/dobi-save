"""Selector reuse must preserve wire blocks, exclusions and per-position anchors."""

import os
import unittest
from unittest.mock import patch

from token_harness import local, prompt


class SelectorReuse(unittest.TestCase):
    def test_repeated_blocks_are_analyzed_once_and_keep_their_ids(self):
        body = 'x = "λ"\r\n' * 6
        query = "which λ value"
        with patch.object(local, "terms", wraps=local.terms) as scan, \
                patch.object(local.json, "dumps", wraps=local.json.dumps) as dump:
            def rank(q, blocks):
                self.assertEqual(list(blocks), [13, 1, 7, 19, 25, 31, 37, 43])
                self.assertEqual(set(blocks.values()), {body})
                return [1, 7]

            out = local.select(body * 8, query, 256, (), rank, focused=True, anchor=16)
            self.assertEqual(scan.call_count, 2)  # query plus one distinct block
            dump.assert_called_once_with(body, ensure_ascii=False)
        self.assertIn("[omitted 1-12]", out)
        self.assertIn(body, out)

    def test_oversize_miss_abstains_before_ranking(self):
        text = "heliotrope = 9\n" + "x = 1\n" * 8192
        def rank(*args):
            self.fail("oversize input must never rank")
        self.assertIsNone(local.select(text, "heliotrope", 128, (), rank,
                                       omit={0}, require_terms={"helio"}))
        with self.assertRaisesRegex(ValueError, "8,192"):
            local.select(text, "heliotrope", 128, (), rank, require_terms={"helio"})

    def test_no_visible_match_never_ranks(self):
        rows = ['item = record.get("session_id")  # heliotrope\n'] + ["worker = 8\n"] * 500
        event = dict(hook_event_name=prompt.EVENT, prompt="Where is heliotrope in worker.py?", cwd=".")
        with patch.dict(os.environ, DOBI_SAVE_AUTO="1"), patch.object(prompt.memory, "ranked") as rank, \
                patch.object(prompt, "project_file", return_value="".join(rows)):
            self.assertIsNone(prompt.lookup(event, "ollama"))
            rank.assert_not_called()

    def test_eligibility_uses_every_visible_block_even_outside_shortlist(self):
        body = "retry routine\n" * 6
        text = body * 110 + "heliotrope work\n" * 6
        with patch.object(local, "terms", wraps=local.terms) as scan:
            def rank(q, blocks):
                self.assertNotIn(661, blocks)
                return [1]

            out = local.select(text, "retry heliotrope", 256, (), rank,
                               focused=True, require_terms={"helio"})
            self.assertIn(body, out)
            self.assertNotIn(text, [call.args[0] for call in scan.call_args_list])

    def test_small_tail_still_fits_after_multibyte_and_oversized_blocks(self):
        text = "λ\n" * 6 + "z" * 100 + "\n" * 6 + "b"
        with patch.object(local, "MAX_PROMPT", 61):
            def rank(q, blocks):
                self.assertEqual(blocks, {1: "λ\n" * 6, 13: "b"})
                return [13]
            self.assertIn("b", local.select(text, "zzz", 90, (), rank))
