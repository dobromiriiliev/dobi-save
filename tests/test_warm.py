"""Local IPC on throwaway profiles only. No tool is executed."""
import argparse
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

from token_harness import installer


@unittest.skipUnless(sys.platform in ("darwin", "linux") and os.path.isfile("/usr/bin/cc"),
                     "requires Unix system compiler")
class Worker(unittest.TestCase):
    def test_worker(self):
        parser = argparse.ArgumentParser()
        installer.add_commands(parser.add_subparsers(dest="cmd"))
        with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
            for client, (key, _, config) in installer.CLIENTS.items():
                profile = Path(tmp).resolve() / client
                env = {key: str(profile)}
                with patch.dict(os.environ, env, clear=True):
                    args = parser.parse_args(["install", client, "--hooks-only", "--adaptive",
                                              "--fast-hooks", "--skip-command", "skip-me"])
                    changes, ok = installer.plan(client, args)
                    self.assertTrue(ok)
                    installer.apply(changes)
                    self.assertEqual(installer.plan(client, args)[0], [])
                    hooks = json.loads((profile/config).read_text())["hooks"]
                    argv = shlex.split(hooks["PostToolUse"][0]["hooks"][0]["command"])
                    sock = Path(argv[1])
                    event = dict(hook_event_name="PostToolUse", tool_name="Bash",
                                 tool_input={"command": "cat test"},
                                 tool_response=dict(stdout="a repeated sample line\n"*300, stderr=""))
                    def call(cmd, raw=False):
                        result = subprocess.run(cmd, input=json.dumps(event).encode(),
                                                capture_output=True, timeout=5,
                                                env={"TOKEN_USE_HARNESS_RAW":"1"} if raw else {})
                        self.assertEqual(result.returncode, 0)
                        self.assertFalse(result.stderr)
                        return result.stdout
                    cold = call(argv)
                    for _ in range(100):
                        if sock.is_socket():
                            break
                        time.sleep(.02)
                    self.assertTrue(sock.is_socket())
                    self.assertEqual(sock.stat().st_mode & 0o077, 0)
                    self.assertEqual(cold, call(argv[2:]))
                    self.assertEqual(cold, call(argv))
                    self.assertEqual(call(argv, True), b"")
                    event["tool_input"]["command"] = "skip-me"
                    self.assertEqual(call(argv), b"")
                    event["tool_input"]["command"] = "cat test"
                    event["tool_use_id"] = "exec-1"
                    if client == "codex":
                        self.assertEqual(call(argv), b"")
                    args = parser.parse_args(["uninstall", client])
                    installer.apply(installer.plan(client, args)[0])
                    self.assertFalse(Path(argv[0]).exists())
