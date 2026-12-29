from unittest import TestCase
from unittest.mock import patch
from token_harness import hook, adaptive_hook, offline
from test_hook import event
from test_session import BODY


class AdaptiveHooks(TestCase):
    def choose(self, client, text, cmd="cat file", **extra):
        e = event(dict(stdout=text, stderr="", exit_code=0), cmd) | extra
        return adaptive_hook.adaptive_result(e, client, [], hook.handle, hook.OFF, lambda: len)

    def test_both_clients(self):
        raw = "загрузка 完了\n" * 40
        for client in ("codex", "claude"):
            out = self.choose(client, raw)
            self.assertIn("line x40", str(out))
            self.assertLess(len(adaptive_hook.dump(out)), len(raw))
            for cmd in ("lens-read a", "/bin/read-excerpts a", "cat f | token-lens",
                        "cat f # token-use-harness:raw"):
                self.assertIsNone(self.choose(client, raw, cmd))
            self.assertIsNone(self.choose(client, raw, agent_id="test"))
            self.assertIsNone(self.choose(client, "世界\n" * 23))
            self.assertIsNone(self.choose(client, '{"data":"' + 'a'*800 + '"}'))
        self.assertIsNone(self.choose("codex", raw, tool_use_id="exec-123"))

    def test_both_histories(self):
        for client in ("claude", "codex"):
            with patch.object(hook, "transcript", return_value="local"), \
                 patch.object(hook, "history", return_value=[(1,1,BODY)]):
                self.assertIn("same as", str(self.choose(client, BODY)))

    def test_cache(self):
        try:
            count = offline.offline_count()
        except (ValueError, OSError):
            self.skipTest("No local ranks")
        for text, n in [("   1",3),("Русский 中文 École 98.77\n",10),("  chat.py:324",5)]:
            self.assertEqual(count(text),n)
