import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from token_harness import launcher


class Launch(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        env = patch.dict(os.environ, CODEX_HOME=str(self.home))
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop("TUH_CODEX_HOST", None)

    def test_adaptive_bridge_ranks_directory(self):
        folder = self.home / "token-use-harness"
        folder.mkdir()
        (folder / "state.json").write_text('{"adaptive":true}')
        with patch.dict(os.environ, {"PRIVATE_KEY": "never-forward"}, clear=True):
            default = str(Path(tempfile.gettempdir()) / "data-gym-cache")
            self.assertEqual(launcher.display_env(folder), {
                "DOBI_SAVE_DISPLAY": "adaptive", "TIKTOKEN_CACHE_DIR": default})
            os.environ["TIKTOKEN_CACHE_DIR"] = str(self.home)
            self.assertEqual(launcher.display_env(folder)["TIKTOKEN_CACHE_DIR"], str(self.home))
            os.environ["TOKEN_USE_HARNESS_RAW"] = "1"
            self.assertEqual(launcher.display_env(folder), {"DOBI_SAVE_DISPLAY": "raw"})

    def test_session_rank_opt_out_in_isolated_bridge(self):
        flag = "DOBI_SAVE_SESSION_RANKS"
        env = {flag: "off", "TIKTOKEN_CACHE_DIR": str(self.home), "PRIVATE_KEY": "secret"}
        with patch.dict(os.environ, env, clear=True):
            self.assertEqual(launcher.display_env(), {})
            os.environ["DOBI_SAVE_DISPLAY"] = "adaptive"
            expected = {"DOBI_SAVE_DISPLAY": "adaptive", "TIKTOKEN_CACHE_DIR": str(self.home)}
            self.assertEqual(launcher.display_env(), {**expected, flag: "off"})
            os.environ[flag] = "unknown"
            self.assertEqual(launcher.display_env(), expected)
            os.environ[flag] = "off"
            os.environ["DOBI_SAVE_ADAPTIVE"] = "0"
            self.assertEqual(launcher.display_env(), {"DOBI_SAVE_DISPLAY": "raw"})

    def test_profile_defaults_and_opt_out(self):
        self.assertEqual(launcher.exclusions(), [])
        self.assertFalse(list(self.home.iterdir()))
        state = self.home / "token-use-harness" / "state.json"
        state.parent.mkdir()
        state.write_text(json.dumps({"skip_commands": ["short", "cat-log", "short"]}))
        self.assertEqual(launcher.exclusions(), ["cat-log", "short"])
        for text in ['{"session_reuse":false}', '{"skip_commands":["a b"]}', "{"]:
            state.write_text(text)
            with self.assertRaises(ValueError):
                launcher.exclusions()

    @unittest.skipUnless(sys.platform in ("darwin", "linux"), "POSIX launcher")
    def test_reject_remote_endpoints(self):
        for args in (
            ["--remote=wss://invalid"],
            ["exec", "--remote", "addr"],
            ["--remote-auth-token-env", "TOKEN"],
            ["--code-mode-host", "addr"],
        ):
            with self.assertRaisesRegex(ValueError, "private local"):
                launcher.launch(args)

    def test_host_discovery(self):
        cli = self.home / "CodexCLI.app/Contents/MacOS/codex"
        with self.assertRaisesRegex(ValueError, "missing"):
            launcher.native_host(cli)
        host = self.home / "bin/codex-code-mode-host"
        host.parent.mkdir()
        host.touch(mode=0o700)
        self.assertEqual(launcher.native_host(cli), host)
        self.assertEqual(launcher.native_host(host.parent / "codex"), host)
        with patch.dict(os.environ, TUH_CODEX_HOST="relative-host"):
            with self.assertRaises(ValueError):
                launcher.native_host(cli)

    @unittest.skipUnless(
        sys.platform in ("darwin", "linux") and shutil.which("node"),
        "POSIX and Node needed for zipapp check",
    )
    def test_packaged_launch_and_shutdown(self):
        from scripts.build_zipapp import build

        archive = self.home / "tool.pyz"
        build(archive)
        cli = self.home / "codex"
        cli.write_text("""#!/usr/bin/env python3
import os, socket, sys, time
from pathlib import Path
args = sys.argv[1:]
if args[0] == 'app-server':
    assert os.environ['TOKEN_USE_HARNESS_DISPLAY'] == '1'
    assert args[args.index('--code-mode-host')+1].startswith('http://127.0.0.1:')
    sock = socket.socket(socket.AF_UNIX)
    sock.bind(args[args.index('--listen')+1][7:])
    time.sleep(20)
else:
    assert args[0:2] == ['exec','--remote'] and args[3:] == ['one argument']
    path = Path(args[2][7:])
    assert path.is_socket() and path.parent.stat().st_mode & 0o077 == 0
    assert (path.parent / 'automatic.js').is_file()
    print(path.parent)
    sys.exit(7)
""")
        cli.chmod(0o700)
        (self.home / "codex-code-mode-host").touch(mode=0o700)
        env = dict(os.environ, PATH=str(self.home) + os.pathsep + os.environ["PATH"])
        result = subprocess.run(
            [sys.executable, "-ISB", archive, "codex", "exec", "one argument"],
            cwd=self.home,
            env=env,
            capture_output=True,
            text=True,
            timeout=15,
        )
        self.assertEqual(result.returncode, 7, result.stderr)
        self.assertFalse(Path(result.stdout.strip()).exists())
        self.assertFalse((self.home / "token-use-harness").exists())
        self.assertFalse((self.home / "hooks.json").exists())
