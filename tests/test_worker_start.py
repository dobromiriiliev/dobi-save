"""Check worker isolation without touching installed profiles."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest

from token_harness.native_client import build_client


@unittest.skipUnless(sys.platform == 'darwin' and os.path.isfile('/usr/bin/cc'),
                     "native spawn is macOS-only")
class NativeStart(unittest.TestCase):
    def test_peer_is_detached_and_does_not_inherit_parent_data(self):
        with tempfile.TemporaryDirectory(dir='/tmp') as folder:
            root = Path(folder).resolve()
            client = root / 'hook-client'
            client.write_bytes(build_client())
            client.chmod(0o700)
            hook = root / 'probe.py'
            hook.write_text('''import json, os, sys
from pathlib import Path
if "--worker" in sys.argv:
    fd = int(sys.argv[2])
    try:
        leak = os.path.samestat(os.fstat(fd), os.stat(__file__))
    except OSError:
        leak = False
    path = Path(__file__).with_name("result")
    tmp = path.with_suffix(".part")
    tmp.write_text(json.dumps([leak, "EXTRA_VALUE" in os.environ,
                               os.getsid(0) == os.getpid(), sys.stdin.read(),
                               os.getenv("TIKTOKEN_CACHE_DIR"), sys.argv[3:]]))
    tmp.replace(path)
else:
    print(sys.stdin.read())
''')
            sock = str(root / 'test.sock')
            with hook.open() as f:
                p = subprocess.run([client, sock, sys.executable, '-I', '-S', '-B',
                                    hook, 'claude', str(f.fileno())],
                                   pass_fds=(f.fileno(),), env={'EXTRA_VALUE': 'test',
                                   'TIKTOKEN_CACHE_DIR': str(root)},
                                   input='only the foreground hook', text=True,
                                   capture_output=True, timeout=5, check=True)
            self.assertEqual(p.stdout, 'only the foreground hook\n')
            result = root / 'result'
            for _ in range(100):
                if result.is_file():
                    break
                time.sleep(.02)
            self.assertEqual(json.loads(result.read_bytes()),
                             [False, False, True, '', str(root), ['--worker', sock]])
