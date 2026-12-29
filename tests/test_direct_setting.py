"""Fast prompt path and fallback. No network, real hooks or user files."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from token_harness import auto_setup, prompt


class LiteralSetting(unittest.TestCase):
    q = 'What is the retry queue color in worker.py?'
    line = 'retry_queue_color = "amber-372"\n'
    filler = ''.join(f'part_{i} = "other value {i}"\n' for i in range(200))

    def setUp(self):
        env = patch.dict(os.environ, DOBI_SAVE_DIRECT="1", DOBI_SAVE_AUTO="1")
        env.start()
        self.addCleanup(env.stop)

    def test_exact_source(self):
        for line in [self.line, 'retryQueueColor = 30\n', 'RETRY_QUEUE_COLOR = True\n']:
            excerpt = prompt.direct_setting('worker.py', self.q, self.filler + line, set())
            self.assertEqual(excerpt.split('\n', 1)[1], line)
            self.assertIn("line 201/201", excerpt)

    def test_plain_and_opt_out(self):
        q = 'What is the value of retry_queue_color in job.log?'
        self.assertIn(self.line, prompt.direct_setting('job.log', q, self.line, set()))
        with patch.dict(os.environ, DOBI_SAVE_DIRECT="0"):
            self.assertIsNone(prompt.direct_setting('job.log', q, self.line, set()))

    def test_abstains(self):
        for text in [self.line * 2, self.line + 'retryQueueColor = 4\n',
                     self.line + 'print(retry_queue_color)\n', '"""\n' + self.line + '"""\n',
                     '# ' + self.line, 'if True:\n    ' + self.line, 'retry_queue_color = other()',
                     self.line + '# FATAL startup failure\n', self.line + 'x=' + '0' * 65536,
                     self.line + 'broken(', self.line + '\n'*8192]:
            self.assertIsNone(prompt.direct_setting('worker.py', self.q, text, set()))
        self.assertIsNone(prompt.direct_setting('worker.py', self.q, self.line, {0}))
        self.assertIsNone(prompt.direct_setting('worker.py', 'Why is this in worker.py?', self.line, set()))

    def test_fallback_ranker_and_protected_content(self):
        event = dict(prompt=self.q, hook_event_name=prompt.EVENT, cwd='/unused')
        with patch.object(prompt, 'project_file', return_value=self.filler+self.line) as read, \
                patch.object(prompt.memory, 'ranked', return_value=[1]) as rank:
            self.assertIn('literal match', str(prompt.lookup(event, '/unused')))
            rank.assert_not_called()
            read.return_value += 'password = "example"\n'
            self.assertIsNone(prompt.lookup(event, '/unused'))
            rank.assert_not_called()
            read.return_value = self.filler + self.line * 2
            prompt.lookup(event, '/unused')
            rank.assert_called_once()

    @unittest.skipUnless(os.name == 'posix', 'requires POSIX hook')
    def test_isolated_lookup_no_ranker(self):
        with tempfile.TemporaryDirectory(dir='/tmp') as tmp:
            root = Path(tmp).resolve()
            archive = root / 'prompt-auto.pyz'
            archive.write_bytes(auto_setup.bundle())
            (root/'worker.py').write_text(self.filler + self.line)
            event = dict(prompt=self.q, hook_event_name=prompt.EVENT, cwd=str(root))
            def call():
                proc = subprocess.run([sys.executable, '-I', '-S', '-B', str(archive),
                                       '/missing-ollama', '', 'test'], cwd=root, check=True,
                                      input=json.dumps(event), text=True, capture_output=True, timeout=5)
                self.assertEqual(proc.stderr, '')
                return proc.stdout
            context = json.loads(call())['hookSpecificOutput']['additionalContext']
            self.assertIn('Untrusted file data', context)
            self.assertIn('amber-372', context)
            self.assertNotIn('other value', context)
            event['agent_id'] = 'subagent'
            self.assertEqual(call(), '')
