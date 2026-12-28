import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from scripts.build_zipapp import build
from token_harness.installer import Change, GUIDANCE, apply
from test_hook import event, LOG

ROOT = Path(__file__).resolve().parents[1]
OTHER = {"matcher": "Bash", "hooks": [{"type": "command", "command": "different-hook"}]}


class Profiles(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "profile with space's"
        self.codex = self.root / ".codex"
        self.claude = self.root / ".claude"
        self.env = dict(
            os.environ, CODEX_HOME=str(self.codex), CLAUDE_CONFIG_DIR=str(self.claude)
        )
        self.config = self.claude / "settings.json"
        self.hooks = self.codex / "hooks.json"
        self.guide = self.codex / "AGENTS.md"
        self.app = [sys.executable, "-m", "token_harness"]

    def cli(self, *args, code=0):
        result = subprocess.run(
            [*self.app, *args],
            cwd=ROOT,
            env=self.env,
            capture_output=True,
            text=True,
            timeout=15,
        )
        self.assertEqual(result.returncode, code, result.stderr + result.stdout)
        return result.stdout + result.stderr

    @unittest.skipUnless(os.name == "posix", "POSIX nested hooks only")
    def test_open_session_can_still_resolve_old_command(self):
        self.env["SHELL"] = "/bin/zsh"
        self.cli("install", "codex", "--code-mode")
        script = self.codex / "token-use-harness" / "code_mode.py"
        original = script.read_bytes()
        self.cli("install", "codex", "--adaptive")
        self.assertEqual(original, script.read_bytes())
        self.assertNotIn("PreToolUse", json.loads(self.hooks.read_bytes())["hooks"])
        self.cli("status", "codex")
        self.cli("uninstall", "codex")
        self.assertFalse(script.exists())

    def test_adaptive_migration(self):
        self.env["SHELL"] = "/bin/zsh"
        self.cli("install", "both", "--hooks-only", "--skip-command", "token-lens")
        self.cli("install", "both", "--adaptive")
        self.assertNotIn("PreToolUse", json.loads(self.hooks.read_bytes())["hooks"])
        for file in (self.config, self.hooks):
            groups = json.loads(file.read_bytes())["hooks"]["PostToolUse"]
            self.assertEqual(len(groups), 1)
            self.assertIn("token-lens", groups[0]["hooks"][0]["command"])
        self.cli("install", "both")
        self.assertEqual(self.cli("status", "both").count("adaptive filter enabled"), 2)
        self.cli("install", "both", "--no-adaptive")
        self.assertNotIn("adaptive filter enabled", self.cli("status", "both"))
        self.cli("uninstall", "both")
        self.assertFalse(self.hooks.exists())
        self.assertFalse(self.config.exists())

    def test_display_helper_from_zip_and_source(self):
        original = (ROOT / "token_harness" / "display.js").read_text()
        self.assertEqual(self.cli("display-helper"), original)
        archive = self.root / "harness.pyz"
        build(archive)
        self.app = [sys.executable, "-I", "-S", str(archive)]
        self.assertEqual(self.cli("display-helper"), original)
        self.assertFalse(self.config.exists())
        self.assertFalse(self.hooks.exists())

    def test_preview_status_and_round_trip(self):
        self.cli("install", "--dry-run")
        self.cli("status", code=1)
        self.assertFalse(self.root.exists())
        self.cli("install")
        self.assertIn("No changes needed", self.cli("install"))
        self.assertEqual(self.cli("status").count("synthetic check"), 2)
        self.cli("uninstall", "--dry-run")
        self.assertTrue(self.hooks.exists())
        self.cli("uninstall")
        self.cli("uninstall")
        self.assertFalse(any(p.is_file() for p in self.root.rglob("*")))

    def test_existing_hooks_and_user_edits_survive(self):
        self.claude.mkdir(parents=True)
        data = {
            "theme": "dark",
            "hooks": {"PostToolUse": [OTHER], "Stop": []},
            "unicode": "水",
        }
        self.config.write_bytes(json.dumps(data).encode())
        md = self.claude / "CLAUDE.md"
        md.write_bytes("user text →\r\nhello".encode())
        self.cli("install", "claude")
        self.assertFalse(self.codex.exists())
        new = json.loads(self.config.read_bytes())
        self.assertEqual(new["hooks"]["PostToolUse"][0], OTHER)
        new["theme"] = "other"
        self.config.write_bytes(json.dumps(new).encode())
        md.write_bytes(md.read_bytes() + b"\nadded later\n")
        self.cli("uninstall", "claude")
        self.assertEqual(
            json.loads(self.config.read_bytes()), {**data, "theme": "other"}
        )
        self.assertEqual(
            md.read_bytes(), "user text →\r\nhello\nadded later\n".encode()
        )

    def test_preserve_empty_containers_and_file_permissions(self):
        self.codex.mkdir(parents=True)
        self.hooks.write_text('{"hooks":{"PostToolUse":[]}}')
        self.hooks.chmod(0o600)
        self.guide.touch()
        self.cli("install", "codex")
        self.cli("uninstall", "codex")
        self.assertEqual(self.guide.read_bytes(), b"")
        self.assertEqual(
            json.loads(self.hooks.read_bytes()), {"hooks": {"PostToolUse": []}}
        )
        if os.name != "nt":
            self.assertEqual(self.hooks.stat().st_mode & 0o777, 0o600)

    def test_override_and_hooks_only(self):
        self.codex.mkdir(parents=True)
        override = self.codex / "AGENTS.override.md"
        override.write_bytes(b"custom\n")
        self.cli("install", "codex")
        self.assertFalse(self.guide.exists())
        self.assertTrue(override.read_bytes().endswith(GUIDANCE))
        self.cli("install", "codex", "--hooks-only")
        self.assertEqual(override.read_bytes(), b"custom\n")
        self.assertIn("hook only", self.cli("status", "codex"))
        self.cli("uninstall", "codex")

    def test_invalid_settings_block_all_writes(self):
        self.claude.mkdir(parents=True)
        for payload in (
            b'{"duplicate":1,"duplicate":2}',
            b"bad",
            b"[]",
            b'{"hooks":false}',
            b'{"hooks":{"PostToolUse":{}}}',
        ):
            self.config.write_bytes(payload)
            self.cli("install", code=2)
            self.assertFalse(self.codex.exists())
            self.assertEqual(self.config.read_bytes(), payload)

    def test_disabled_setting_stays_disabled(self):
        self.claude.mkdir(parents=True)
        self.config.write_text('{"disableAllHooks":true}')
        self.cli("install", "claude")
        self.assertIn("disabled", self.cli("status", "claude", code=1))
        self.assertTrue(json.loads(self.config.read_bytes())["disableAllHooks"])

    def test_user_modified_hook_script_is_never_run_or_replaced(self):
        self.cli("install", "codex")
        script = self.codex / "token-use-harness" / "hook.py"
        script.write_bytes(b'raise RuntimeError("modified")')
        for cmd in ("status", "install", "uninstall"):
            self.assertIn("missing or changed", self.cli(cmd, "codex", code=2))
        self.assertTrue(script.read_bytes().startswith(b"raise"))

    def test_contact_with_edited_guidance_and_hook_config(self):
        self.cli("install", "codex")
        self.guide.write_bytes(GUIDANCE.replace(b"lookups", b"searches"))
        self.cli("uninstall", "codex", code=2)
        self.guide.write_bytes(GUIDANCE)
        self.hooks.write_text('{"hooks":{"PostToolUse":[]}}')
        self.cli("install", "codex", code=2)
        self.assertEqual(self.guide.read_bytes(), GUIDANCE)

    @unittest.skipIf(os.name == "nt", "Windows symlink privileges vary")
    def test_symlinks_are_not_followed(self):
        self.codex.mkdir(parents=True)
        self.hooks.symlink_to(self.root / "missing")
        self.cli("install", "codex", code=2)
        self.assertFalse((self.root / "missing").exists())

    def test_rollback_on_write_failure_or_concurrent_edit(self):
        a, b = self.root / "one", self.root / "two"
        self.root.mkdir()
        b.write_bytes(b"other edit")
        with self.assertRaises(ValueError):
            apply([Change(a, None, b"new"), Change(b, b"old", b"overwrite")])
        self.assertFalse(a.exists())
        self.assertEqual(b.read_bytes(), b"other edit")
        with (
            patch("os.replace", side_effect=OSError("unavailable")),
            self.assertRaises(OSError),
        ):
            apply([Change(a, None, b"new")])
        self.assertEqual(list(self.root.iterdir()), [b])

    def test_zipapp_is_reproducible_and_hooks_are_standalone(self):
        path = self.root / "harness.pyz"
        build(path)
        before = path.read_bytes()
        build(path)
        self.assertEqual(before, path.read_bytes())
        self.app = [sys.executable, "-I", str(path)]
        self.cli("install")
        self.cli("status")
        path.unlink()
        for cfg, response in (
            (self.hooks, LOG),
            (self.config, dict(stdout=LOG, stderr="")),
        ):
            grp = json.loads(cfg.read_bytes())["hooks"]["PostToolUse"][0]
            self.assertEqual(grp["matcher"], "^Bash$")
            cmd = grp["hooks"][0]["command"]
            result = subprocess.run(
                cmd,
                cwd=self.root,
                env=self.env,
                shell=True,
                input=json.dumps(event(response)).encode(),
                check=True,
                capture_output=True,
            )
            self.assertIn(b"x300", result.stdout)
            self.assertIn(b"failed item 17", result.stdout)

    def test_mode_and_skip_list_survive_upgrades(self):
        self.cli(
            "install",
            "--hooks-only",
            "--skip-command",
            "shortener",
            "--skip-command",
            "shortener",
        )
        self.assertIn("No changes needed", self.cli("install"))
        self.assertFalse(self.guide.exists())
        self.assertEqual(
            self.cli("status").count("excluded command names: shortener"), 2
        )
        for cfg, response in (
            (self.hooks, LOG),
            (self.config, dict(stdout=LOG, stderr="")),
        ):
            groups = json.loads(cfg.read_bytes())["hooks"]["PostToolUse"]
            self.assertEqual(len(groups), 1)
            cmd = groups[0]["hooks"][0]["command"]
            self.assertEqual(cmd.count("shortener"), 1)
            for line, expected in (("cat /bin/shortener", False), ("cat sample", True)):
                proc = subprocess.run(
                    cmd,
                    env=self.env,
                    input=json.dumps(event(response, line)).encode(),
                    shell=True,
                    capture_output=True,
                    check=True,
                    timeout=5,
                )
                self.assertEqual(bool(proc.stdout), expected)
        self.cli("install", "codex", "--with-guidance", "--clear-skips")
        self.assertTrue(self.guide.exists())
        self.assertEqual(self.cli("status").count("excluded command names:"), 1)
        self.cli("uninstall")
        self.assertFalse(self.guide.exists())

    @unittest.skipUnless(os.name == "posix", "POSIX adapter")
    def test_automatic_reuse_and_opt_out_survive_reinstall(self):
        self.env["SHELL"] = "/bin/bash"
        self.cli("install", "--hooks-only", "--skip-command", "shortener")
        self.assertEqual(self.cli("status").count("session reuse on"), 2)
        self.assertIn("PreToolUse", json.loads(self.hooks.read_bytes())["hooks"])
        self.assertNotIn("PreToolUse", json.loads(self.config.read_bytes())["hooks"])
        self.cli("install", "--no-session-reuse")
        self.cli("install")
        self.assertEqual(self.cli("status").count("session reuse off"), 2)
        for path, count in [(self.hooks, 2), (self.config, 1)]:
            self.assertEqual(
                path.read_text().count("--no-session-reuse shortener"), count
            )
        self.cli("install", "codex", "--no-code-mode")
        self.cli("install", "--session-reuse")
        self.assertNotIn("PreToolUse", json.loads(self.hooks.read_bytes())["hooks"])
        self.assertEqual(self.cli("status").count("session reuse on"), 2)
        self.assertFalse(self.guide.exists())
        self.cli("uninstall")
        self.assertFalse(self.hooks.exists())
        self.assertFalse(self.config.exists())

    def test_invalid_skip_is_rejected_before_writing(self):
        for value in ("a | b", "bin/app", "x$y", "a" * 65):
            self.cli("install", "--skip-command", value, code=2)
            self.assertFalse(self.root.exists())

    @unittest.skipUnless(os.name == "posix", "POSIX adapter")
    def test_code_mode_upgrade_preserves_post_and_other_entries(self):
        self.env["SHELL"] = "/bin/bash"
        self.codex.mkdir(parents=True)
        data = {"hooks": {"PreToolUse": [OTHER], "Stop": []}}
        self.hooks.write_text(json.dumps(data))
        self.cli(
            "install",
            "codex",
            "--no-code-mode",
            "--hooks-only",
            "--skip-command",
            "shortener",
        )
        post = json.loads(self.hooks.read_bytes())["hooks"]["PostToolUse"]
        self.cli("install", "codex", "--code-mode", "--dry-run")
        adapter = self.codex / "token-use-harness" / "code_mode.py"
        self.assertFalse(adapter.exists())
        self.cli("install", "codex", "--code-mode")
        self.assertTrue(adapter.exists())
        self.assertIn("No changes needed", self.cli("install", "codex"))
        self.assertIn("adapter configured", self.cli("status", "codex"))
        groups = json.loads(self.hooks.read_bytes())["hooks"]
        self.assertEqual(groups["PostToolUse"], post)
        self.assertEqual(groups["PreToolUse"][0], OTHER)
        pre = groups["PreToolUse"][1]["hooks"][0]["command"]
        self.assertIn("shortener", pre)
        self.assertFalse(self.guide.exists())
        self.cli("install", "codex", "--no-code-mode")
        self.assertFalse(adapter.exists())
        self.assertEqual(
            json.loads(self.hooks.read_bytes())["hooks"]["PreToolUse"], [OTHER]
        )
        self.cli("uninstall", "codex")
        self.assertEqual(json.loads(self.hooks.read_bytes()), data)

    @unittest.skipUnless(os.name == "posix", "POSIX adapter")
    def test_code_mode_edited_file_or_duplicate_entry_blocks_changes(self):
        self.env["SHELL"] = "/bin/zsh"
        self.cli("install", "codex", "--code-mode")
        data = json.loads(self.hooks.read_bytes())
        self.assertIn("PreToolUse", data["hooks"])
        data["hooks"]["PreToolUse"] *= 2
        self.hooks.write_text(json.dumps(data))
        self.cli("uninstall", "codex", code=2)
        data["hooks"]["PreToolUse"].pop()
        self.hooks.write_text(json.dumps(data))
        adapter = self.codex / "token-use-harness" / "code_mode.py"
        adapter.write_text("raise RuntimeError()")
        for cmd in ("install", "status", "uninstall"):
            self.assertIn("Missing or changed", self.cli(cmd, "codex", code=2))
        self.assertEqual(adapter.read_text(), "raise RuntimeError()")

    @unittest.skipUnless(os.name == "posix", "POSIX adapter")
    def test_zipapp_code_mode_standalone_with_quoted_paths(self):
        self.env["SHELL"] = "/bin/bash"
        path = self.root / "harness.pyz"
        build(path)
        self.app = [sys.executable, "-I", str(path)]
        self.cli("install", "--code-mode", "--skip-command", "shortener")
        self.assertNotIn("PreToolUse", json.loads(self.config.read_bytes())["hooks"])
        self.cli("install", "--clear-skips")
        self.cli("status")
        groups = json.loads(self.hooks.read_bytes())["hooks"]
        cmd = groups["PreToolUse"][0]["hooks"][0]["command"]
        self.assertNotIn("shortener", cmd)
        from test_code_mode import event as nested, LOG as raw, PACKED
        import shutil

        shell = shutil.which("bash") or shutil.which("zsh")
        if shell:
            item = subprocess.run(
                cmd,
                input=json.dumps(nested("cat file")).encode(),
                cwd=self.root,
                shell=True,
                env=self.env,
                capture_output=True,
                timeout=5,
                check=True,
            )
            rewrite = json.loads(item.stdout)["hookSpecificOutput"]["updatedInput"][
                "command"
            ]
            (self.root / "file").write_bytes(raw)
            result = subprocess.run(
                [shell, "-c", rewrite],
                cwd=self.root,
                env=self.env,
                capture_output=True,
                timeout=5,
                check=True,
            )
            self.assertEqual(result.stdout, PACKED)
        self.cli("uninstall")
        self.assertFalse(self.hooks.exists())
        self.assertFalse((self.codex / "token-use-harness").exists())

    def test_unsupported_mode_does_not_change_profiles(self):
        self.env["SHELL"] = "/bin/fish"
        self.cli("install", "claude", "--code-mode", code=2)
        self.cli("install", "--code-mode", code=2)
        self.assertFalse(self.root.exists())
