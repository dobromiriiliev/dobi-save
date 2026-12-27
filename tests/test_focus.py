import unittest

from token_harness.focus import focus


class FocusTests(unittest.TestCase):
    def setUp(self):
        self.noise = "Off topic background. " * 20 + "\n\n"

    def test_exact_positions_and_byte_limit(self):
        hit = "Café transport.\r\n\r\n"
        notes = self.noise + hit + self.noise + "keep me"
        expected = "[omitted 1-2]\n" + hit + "[omitted 5-6]\nkeep me"
        size = len(expected.encode())
        self.assertEqual(
            focus(notes, "CAFÉ", keep=["keep me"], limit_bytes=size), expected
        )
        with self.assertRaises(ValueError):
            focus(notes, "café", keep=["keep me"], limit_bytes=size - 1)

    def test_preserve_alerts_constraints_numbers_and_fenced_content(self):
        pin = 'WARNING failed\n\nNever replace this\n\n"value"\n\nλ_id = 12\n\n~~~\na\n\nb\n~~~\n\n'
        text = self.noise + pin + "evidence"
        result = focus(text, "evidence", limit_bytes=128)
        self.assertIn(pin + "evidence", result)
        with self.assertRaisesRegex(ValueError, "protected"):
            focus(text, "evidence", limit_bytes=30)

    def test_repeated_and_partial_matches(self):
        notes = "queue mentioned" + "\n\n"
        text = notes + "queue depth\n\n" * 4 + self.noise
        result = focus(text, "queue depth", limit_bytes=43)
        self.assertEqual(result.count("queue depth"), 1)
        self.assertNotIn("mentioned", result)
        self.assertIn("[omitted", result)
        self.assertEqual(focus(text, "depth"), text)

    def test_no_silent_empty_evidence(self):
        for text, query, options in [
            ("a", "x", {}),
            ("a", "a", {"keep": ["x"]}),
            ("a", "a", {"limit_bytes": 0}),
            ("a", "", {}),
            ("a\0", "a", {}),
            ("a\n\nb", "a", {"keep": ["a\n\nb"]}),
            ("a\n\n" * 8193, "a", {}),
            ("a" * 2097153, "x", {}),
        ]:
            with self.assertRaises(ValueError):
                focus(text, query, **options)
