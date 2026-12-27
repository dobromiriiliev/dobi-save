import contextlib
import io
import os
import plistlib
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from token_harness import desktop, desktop_entry

ARGS = [
    "-c",
    "features.code_mode_host=true",
    "app-server",
    "--analytics-default-enabled",
]


@unittest.skipUnless(os.name == "posix", "macOS permissions and paths")
class Desktop(unittest.TestCase):
    def setUp(self):
        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        home = Path(stack.enter_context(tempfile.TemporaryDirectory())).resolve()
        self.root = home / ".codex"
        self.folder = self.root / "token-use-harness/desktop"
        self.entry = self.folder / desktop.ENTRY
        self.plist = home / "Library/LaunchAgents" / (desktop.LABEL + ".plist")
        stack.enter_context(
            patch.dict(
                os.environ,
                {"HOME": str(home), "CODEX_HOME": str(self.root)},
                clear=True,
            )
        )
        stack.enter_context(patch.object(sys, "platform", "darwin"))
        stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
        self.gui = {}

        def ctl(action, key, value=None):
            self.assertEqual(key, desktop.KEY)
            if action == "getenv":
                return self.gui.get(key, "")
            if action == "unsetenv":
                del self.gui[key]
            elif action == "setenv":
                self.gui[key] = value
            else:
                self.fail(action)

        self.ctl = stack.enter_context(
            patch.object(desktop, "launchctl", side_effect=ctl)
        )
        stack.enter_context(
            patch.object(
                desktop,
                "payload",
                return_value={p: p.encode() for p in (*desktop.SOURCES, desktop.ENTRY)},
            )
        )

    def manage(self, action="install", login=False, stage=False, dry=False):
        return desktop.manage(
            SimpleNamespace(
                action=action, at_login=login, stage_only=stage, dry_run=dry
            )
        )

    def test_stage_login_and_remove(self):
        self.manage(login=True, dry=True)
        self.assertFalse(self.root.exists())
        self.manage(stage=True)
        self.assertFalse(self.gui or self.plist.exists())
        self.assertEqual(self.entry.stat().st_mode & 0o777, 0o700)
        self.manage(login=True)
        self.assertEqual(self.gui, {desktop.KEY: str(self.entry)})
        item = plistlib.loads(self.plist.read_bytes())
        self.assertTrue(item["RunAtLoad"])
        self.assertEqual(
            item["ProgramArguments"],
            ["/bin/launchctl", "setenv", desktop.KEY, str(self.entry)],
        )
        self.assertEqual(self.manage("status"), 0)
        before = self.entry.stat().st_ino
        self.manage(login=True)
        self.assertEqual(before, self.entry.stat().st_ino)
        other = self.folder.parent / "state.json"
        other.write_bytes(b"{}")
        self.manage("uninstall")
        self.assertFalse(self.gui or self.plist.exists() or self.entry.exists())
        self.assertEqual(other.read_bytes(), b"{}")
        self.manage("uninstall")

    def test_refuse_foreign_or_modified_files(self):
        self.gui[desktop.KEY] = "/another"
        with self.assertRaisesRegex(ValueError, "another"):
            self.manage()
        self.manage(stage=True)
        self.manage("uninstall")
        self.assertEqual(self.gui[desktop.KEY], "/another")
        self.gui.clear()
        self.manage(login=True)
        self.plist.write_bytes(b"foreign")
        with self.assertRaisesRegex(ValueError, "unrelated"):
            self.manage("uninstall")
        self.assertEqual(self.plist.read_bytes(), b"foreign")
        self.entry.write_bytes(b"custom")
        with self.assertRaisesRegex(ValueError, "modified"):
            self.manage()
        self.assertEqual(self.entry.read_bytes(), b"custom")

    def test_rollback_activation(self):
        self.ctl.side_effect = ["", ValueError("setenv failed")]
        with self.assertRaisesRegex(ValueError, "setenv failed"):
            self.manage(login=True)
        self.assertFalse(self.entry.exists() or self.plist.exists())

    def test_uninstall_failure_restores_env(self):
        self.manage(login=True)
        with (
            patch.object(desktop, "apply", side_effect=OSError("busy")),
            self.assertRaises(OSError),
        ):
            self.manage("uninstall")
        self.assertEqual(self.gui[desktop.KEY], str(self.entry))
        self.assertTrue(os.access(self.entry, os.X_OK))

    def test_refuse_shared_or_linked_paths(self):
        self.root.mkdir()
        self.root.chmod(0o777)
        with self.assertRaisesRegex(ValueError, "only you"):
            self.manage()
        self.root.chmod(0o700)
        self.folder.parent.symlink_to(self.root)
        with self.assertRaisesRegex(ValueError, "linked"):
            self.manage()

    def test_adapter_forwards_and_respects_profile(self):
        self.folder.parent.mkdir(parents=True)
        settings = self.folder.parent / "state.json"
        settings.write_text('{"skip_commands":["example"]}')
        bridge = Mock()
        with (
            patch.object(
                desktop_entry, "connect", return_value=(bridge, "http://127.0.0.1:42")
            ) as connect,
            patch.object(os, "execve") as execute,
            patch.object(sys, "argv", ["shim", *ARGS]),
        ):
            os.environ[desktop.KEY] = "shim"
            desktop_entry.start("cli", "node", "host")
            self.assertEqual(connect.call_args.args[-1], ["example"])
            cli, args, env = execute.call_args.args
            self.assertEqual(
                args, [cli, *ARGS, "--code-mode-host", "http://127.0.0.1:42"]
            )
            self.assertNotIn(desktop.KEY, env)
            self.assertEqual(env["TOKEN_USE_HARNESS_DISPLAY"], "1")
            self.assertEqual(env["NO_PROXY"], "127.0.0.1")
            for data in (
                '{"session_reuse":false}',
                '{"code_mode_disabled":true}',
                '{"skip_commands":["bad name"]}',
                "{",
            ):
                settings.write_text(data)
                with contextlib.redirect_stderr(io.StringIO()):
                    desktop_entry.start("cli", "node", "host")
                self.assertEqual(execute.call_args.args[1], ["cli", *ARGS])
                self.assertNotIn("TOKEN_USE_HARNESS_DISPLAY", execute.call_args.args[2])
            connect.assert_called_once()

    def test_passthrough_and_startup_failure(self):
        with (
            patch.object(os, "execve") as execute,
            patch.object(
                desktop_entry, "connect", side_effect=OSError("missing")
            ) as bridge,
            contextlib.redirect_stderr(io.StringIO()),
        ):
            for args in (
                ["--version"],
                ["exec", *ARGS],
                ["app-server"],
                [*ARGS, "--listen", "stdio://"],
                [*ARGS, "--code-mode-host=test"],
                [*ARGS, "--help"],
                ARGS,
            ):
                with patch.object(sys, "argv", ["shim", *args]):
                    desktop_entry.start("cli", "node", "host")
                self.assertEqual(execute.call_args.args[1], ["cli", *args])
                self.assertNotIn("TOKEN_USE_HARNESS_DISPLAY", execute.call_args.args[2])
            bridge.assert_called_once()
