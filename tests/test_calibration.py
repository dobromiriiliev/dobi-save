import json
import os
import unittest
from contextlib import nullcontext
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from token_harness import calibrate, desktop_entry, hook


class Calibration(unittest.TestCase):
    def test_cost_requires_exact_extraction(self):
        answer = dict(a_read_id=124, b_read_id=81, dictionary_size=3, results_back=5,
                      part=2, first_line=202, last_line=234)
        with patch.object(calibrate.local, "request") as request:
            request.return_value = dict(done=True, prompt_eval_count=210, response=json.dumps(answer))
            self.assertEqual(calibrate.measure(1010, "demo", 1), (210, True))
            self.assertIn("[read81 dict3]", request.call_args.args[2]["prompt"])
            request.return_value["response"] = json.dumps(dict(answer, last_line=235))
            self.assertEqual(calibrate.measure(1010, "demo", 1), (210, False))
            request.return_value["response"] = '{"a":1,"a":2}'
            with self.assertRaises(ValueError):
                calibrate.measure(1010, "demo", 1)
            request.return_value.update(prompt_eval_count=-1, response=json.dumps(answer))
            with self.assertRaises(ValueError):
                calibrate.measure(1010, "demo", 1)

    def test_choice_and_failure(self):
        with patch.object(calibrate.local, "server", return_value=nullcontext(1020)), \
                patch.object(calibrate.local, "local_info", return_value=("demo", 4096, [])), \
                patch.object(calibrate, "reuse_trial", return_value=False), \
                patch.object(calibrate, "measure") as probe:
            for trials, winner in (([(128, True), (94, False), (101, True)], 2),
                                   ([(128, True), (126, True), (124, False)], 0),
                                   ([(128, True), (94, True), (101, True)], 1),
                                   (ValueError("bad local model"), 0)):
                probe.side_effect = trials
                self.assertEqual(calibrate.train("ollama", "demo"), winner)

    def test_profile_is_data_only_in_both_adapters(self):
        with TemporaryDirectory() as folder, patch.dict(os.environ, DOBI_SAVE_AUTO="1"):
            root = Path(folder)
            with patch.object(hook, "__file__", str(root / "hook.py")):
                settings = root / "prompt-auto.json"
                for value in [0, 1, 2, 3, 10, 11, 12, 13, True, [], "11", None]:
                    settings.write_text(json.dumps(dict(version=1, labels=value)))
                    expected = value if type(value) is int and value in (1, 2, 11, 12) else 0
                    self.assertEqual(hook.label_style(), expected)
                    self.assertEqual(desktop_entry.label_style(root), expected)
                    with patch.dict(os.environ, DOBI_SAVE_AUTO="0"):
                        self.assertEqual(hook.label_style(), 0)
                        self.assertEqual(desktop_entry.label_style(root), 0)
                settings.write_text("not JSON")
                self.assertEqual(hook.label_style(), 0)
                self.assertEqual(desktop_entry.label_style(root), 0)

    def test_back_reference_fields(self):
        rows = [f"result of work item {j}" for j in range(280)]
        old = "\n".join(rows)
        piece = "\n".join(rows[201:234])
        for style in (0, 1, 2, 11, 12):
            with patch.object(hook, "label_style", return_value=style):
                label = hook.replace_visible(piece, [(5, 2, old)])
                self.assertEqual(label, calibrate.BACK[style % 10].format(n=5, d=2, a=202, b=234))
                self.assertEqual(hook.compact(label), label)
                self.assertEqual(hook.compact("[read12]\n" + old), "[read12]\n" + old)

    def test_pair_requires_both_answers_and_real_savings(self):
        with patch.object(calibrate, "_trial") as trial:
            for first, second, ok in [
                ((320, True), (316, True), True), ((320, True), (317, True), False),
                ((320, False), (213, True), False), ((320, True), (210, False), False),
            ]:
                trial.side_effect = [first, second]
                self.assertIs(calibrate.reuse_trial(1020, "demo", 1), ok)
                self.assertIn("[r17:1-12]", trial.call_args.args[2])
                self.assertEqual(trial.call_args.args[-1]["final_port"], 8294)

    def test_failed_pair_preserves_old_label_choice(self):
        with patch.object(calibrate.local, "server", return_value=nullcontext(1020)), \
                patch.object(calibrate.local, "local_info", return_value=("demo", 4096, [])), \
                patch.object(calibrate, "reuse_trial") as pair, \
                patch.object(calibrate, "measure") as probe:
            for style in (1, 2):
                for outcome, expected in [(True, style+10), (False, style), (ValueError(), style)]:
                    probe.side_effect = [(128, True), (90, style == 1), (90, style == 2)]
                    pair.side_effect = [outcome]
                    self.assertEqual(calibrate.train("ollama", "demo"), expected)
                    pair.assert_called_with(1020, "demo", style)

    def test_numbered_output(self):
        for sep, label in [("\t", "tab"), ("-", "-"), (":", ":")]:
            raw = "\n".join(f"{n:6}{sep}queue {n ** 2}" for n in range(301, 381))
            with patch.object(hook, "label_style", return_value=1):
                prior = hook.compact(raw)
            for style in (11, 12):
                with patch.object(hook, "label_style", return_value=style):
                    view = hook.compact(raw)
                    self.assertIn(f"[tuh:L301-340 w6 {label}]", view)
                    self.assertEqual(view.replace("[tuh:L", "[tuh:lines ").replace(" w6 ", " width 6 "), prior)
                    self.assertEqual(hook.compact(view), view)
