import os
from unittest import TestCase
from unittest.mock import patch
from token_harness import adaptive as a


class AdaptiveTest(TestCase):
    def setUp(self):
        env = patch.dict(os.environ, {}, clear=True)
        env.start()
        self.addCleanup(env.stop)
        self.raw = "INFO task waiting for worker on pool 7\n" * 300 + "ERROR E724\n"
        self.event = dict(hook_event_name="PostToolUse", tool_name="Bash",
                          tool_input=dict(command="cat build.log"),
                          tool_response=dict(stdout=self.raw, stderr="", exit_code=0))

    def test_both_clients(self):
        for client in ("codex", "claude"):
            result = a.select(client, self.event, lambda: len)
            self.assertIn("E724", a.dump(result))
            self.assertLess(len(a.dump(result)), len(self.raw))
            self.assertEqual(self.event["tool_response"]["stdout"], self.raw)

    def test_thresholds(self):
        for before, after, accepted in [(500,400,True),(500,401,False),
                                        (400,305,False),(400,304,True)]:
            sizes = iter([before, before+30, 1, after])
            result = a.select("claude", self.event, lambda: lambda text: next(sizes))
            self.assertEqual(bool(result), accepted)

    def test_skip_before_tokenizer(self):
        for change in (dict(agent_id="x"),dict(tool_name="Read"),
                       dict(tool_input=dict(command="token-lens cat build.log")),
                       dict(tool_input=dict(command="cat build.log",run_in_background=True))):
            self.assertIsNone(a.select("codex", self.event | change, self.fail))
        for change in (dict(stdout="tiny"),dict(stdout="好"*30000),dict(exit_code=1),
                       dict(stderr="err"),dict(isImage=True),dict(interrupted=True)):
            event = self.event | dict(tool_response=self.event["tool_response"] | change)
            self.assertIsNone(a.select("claude", event, self.fail))
        for key, value in (("TOKEN_USE_HARNESS_RAW","1"),("DOBI_SAVE_ADAPTIVE","0")):
            with patch.dict(os.environ, {key:value}):
                self.assertIsNone(a.select("codex", self.event, self.fail))

    def test_no_tokenizer(self):
        import io
        with patch("sys.stdin") as inp, patch("sys.stdout",new_callable=io.StringIO) as out:
            inp.buffer.read.return_value = a.dump(self.event).encode()
            a.main(["claude"])
            self.assertEqual(out.getvalue(),"")
