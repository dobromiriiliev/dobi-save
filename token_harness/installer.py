"""Manage user-level integrations without running commands from settings."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shlex
import stat
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from importlib.resources import files
from pathlib import Path

CLIENTS = {
    "codex": ("CODEX_HOME", ".codex", "hooks.json"),
    "claude": ("CLAUDE_CONFIG_DIR", ".claude", "settings.json"),
}
ACTIONS = ("install", "uninstall", "status")
FOLDER = "token-use-harness"
MARK = "<!-- token-use-harness:start -->"
GUIDANCE = f"""{MARK}
For large lookups, search first and read relevant ranges. Reuse verified results
until inputs change. Prefer focused tests and concise logs. Expand for missing
evidence and always complete required checks. For literal shell output, append
the comment '# token-use-harness:raw' to the original command when safe.
<!-- token-use-harness:end -->
""".encode()


def add_commands(commands):
    for name in ACTIONS:
        parser = commands.add_parser(
            name,
            help={
                "install": "enable user-level shell optimizations",
                "uninstall": "remove managed hooks and guidance",
                "status": "inspect local configuration and run a synthetic check",
            }[name],
        )
        parser.add_argument(
            "target", choices=(*CLIENTS, "both"), nargs="?", default="both"
        )
        if name != "status":
            parser.add_argument(
                "--dry-run", action="store_true", help="preview with no writes"
            )
        if name == "install":
            guide = parser.add_mutually_exclusive_group()
            guide.add_argument(
                "--hooks-only",
                action="store_true",
                help="omit or remove the guidance block",
            )
            guide.add_argument(
                "--with-guidance",
                action="store_true",
                help="enable the instruction block",
            )
            parser.add_argument(
                "--session-reuse",
                action=argparse.BooleanOptionalAction,
                default=None,
                help="reuse exact visible rows in the current local session (default on)",
            )
            parser.add_argument("--adaptive", action=argparse.BooleanOptionalAction,
                                default=None, help="gate Bash results and use display-only Code Mode filtering")
            parser.add_argument("--fast-display", action=argparse.BooleanOptionalAction,
                                default=None, help="Codex only: trade compression for lower Code Mode latency")
            parser.add_argument("--fast-hooks", action=argparse.BooleanOptionalAction,
                                default=None, help="reuse an isolated adaptive worker for 90 seconds")
            adapter = parser.add_mutually_exclusive_group()
            adapter.add_argument(
                "--code-mode",
                dest="code_mode",
                action="store_true",
                default=None,
                help="enable Codex nested lookups (automatic with bash or zsh on POSIX)",
            )
            adapter.add_argument(
                "--no-code-mode",
                dest="code_mode",
                action="store_false",
                help="remove the Codex Code Mode adapter",
            )
            skip = parser.add_mutually_exclusive_group()
            skip.add_argument(
                "--skip-command",
                action="append",
                metavar="NAME",
                help="skip commands containing this tool name (repeat to set a list)",
            )
            skip.add_argument(
                "--clear-skips",
                action="store_true",
                help="clear saved command exclusions",
            )


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate JSON keys")
    return obj


def parse(data, path):
    if data is None:
        return {}
    try:
        obj = json.loads(data.decode("utf-8-sig"), object_pairs_hook=unique)
        if isinstance(obj, dict):
            return obj
    except (ValueError, RecursionError):
        pass
    raise ValueError(f"Expected a valid JSON object with unique keys in {path}")


def dump(obj):
    return (
        json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    ).encode()


def read(path):
    if path.is_symlink() or (path.exists() and not path.is_file()):
        raise ValueError(f"Refusing symlink or non-file at {path}")
    try:
        return path.read_bytes()
    except FileNotFoundError:
        return None


@dataclass
class Change:
    path: Path
    before: bytes | None
    after: bytes | None
    executable: bool = False

    def write(self, reverse=False):
        old, new = (self.after, self.before) if reverse else (self.before, self.after)
        if read(self.path) != old:
            raise ValueError(
                f"Concurrent change at {self.path}. Retry after closing the client."
            )
        if new is None:
            self.path.unlink()
            return
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        with tempfile.NamedTemporaryFile(dir=self.path.parent, delete=False) as tmp:
            try:
                tmp.write(new)
                tmp.close()
                if self.executable:
                    os.chmod(tmp.name, 0o700)
                elif old is not None:
                    os.chmod(tmp.name, stat.S_IMODE(self.path.stat().st_mode) & 0o777)
                os.replace(tmp.name, self.path)
            finally:
                Path(tmp.name).unlink(missing_ok=True)


def apply(changes):
    done = []
    try:
        for change in changes:
            change.write()
            done.append(change)
    except (OSError, ValueError, KeyboardInterrupt):
        for change in reversed(done):
            try:
                change.write(reverse=True)
            except (ValueError, OSError):
                print(f"Check {change.path} after incomplete rollback", file=sys.stderr)
        raise


def sha(data):
    return hashlib.sha256(data).hexdigest()


def validate_skips(names):
    if (
        not isinstance(names, list)
        or len(names) > 32
        or not all(
            isinstance(name, str)
            and re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.+-]{0,63}", name)
            for name in names
        )
    ):
        raise ValueError(
            "Supply up to 32 simple tool names without paths or shell syntax"
        )
    return sorted(set(names))


def command_group(python, script, client, digest, skips, reuse=True, worker=None):
    parts = [python, "-I", "-S", "-B", str(script), client, digest[:12]]
    if not reuse:
        parts.append("--no-session-reuse")
    parts.extend(skips)
    if worker:
        parts = [str(script.with_name("hook-client")),
                 str(script.with_name(worker["name"]))] + parts
    if any(any(ord(c) < 32 for c in part) for part in parts):
        raise ValueError("Control character in installation path")
    if os.name == "nt":
        if any(ch in part for part in parts for ch in '"$%!' + chr(96)):
            raise ValueError("Unsupported shell characters in Windows path")
        cmd = " ".join('"' + p.replace("\\", "/") + '"' for p in parts)
    else:
        cmd = shlex.join(parts)
    return {
        "matcher": "^Bash$",
        "hooks": [{"type": "command", "command": cmd, "timeout": 5}],
    }


def smoke_test(script, client, skips):
    """Exercise our own verified script using synthetic data and this interpreter."""
    sample = "worker waiting for the next item\n" * 300 + "failed item 17"
    response = (
        sample
        if client == "codex"
        else dict(stdout=sample, stderr="", interrupted=False, isImage=False)
    )
    event = dict(
        hook_event_name="PostToolUse",
        tool_name="Bash",
        tool_input=dict(command="cat fixture.log"),
        tool_response=response,
    )
    try:
        proc = subprocess.run(
            [sys.executable, "-I", "-S", "-B", str(script), client],
            input=dump(event),
            capture_output=True,
            timeout=5,
        )
        obj = json.loads(proc.stdout)
        result = (
            obj["stopReason"]
            if client == "codex"
            else obj["hookSpecificOutput"]["updatedToolOutput"]["stdout"]
        )
        if (
            proc.returncode == 0
            and "x300" in result
            and result.endswith("failed item 17")
        ):
            if skips:
                # Compare with the same input in a simulated excluded pipeline.
                # No supplied command is actually run.
                event["tool_input"]["command"] = "cat " + " ".join(skips)
                probe = subprocess.run(
                    [
                        sys.executable,
                        "-I",
                        "-S",
                        "-B",
                        str(script),
                        client,
                        "test",
                        *skips,
                    ],
                    input=dump(event),
                    capture_output=True,
                    timeout=5,
                )
                if probe.returncode or probe.stdout:
                    raise ValueError("command exclusion failed")
            return f"{len(sample)} -> {len(result.encode())} bytes in a synthetic check"
    except (KeyError, ValueError, TypeError, subprocess.TimeoutExpired, OSError):
        pass
    raise ValueError(f"Local hook self-test failed for {client}")


def profile(client):
    key, default, name = CLIENTS[client]
    root = Path(os.environ.get(key) or Path.home() / default).expanduser()
    if not root.is_absolute():
        raise ValueError(f"Set {key} to an absolute path")
    return root.resolve(), name


def guidance_path(root, client):
    if client == "claude":
        return root / "CLAUDE.md"
    override = root / "AGENTS.override.md"
    return override if (read(override) or b"").strip() else root / "AGENTS.md"


def guidance_change(path, old, enabled, state):
    data = read(path)
    content = data or b""
    content.decode("utf-8")
    if old:
        block = b"\n" * old["gap"] + GUIDANCE
        if content.count(MARK.encode()) != 1 or block not in content:
            raise ValueError(
                f"Guidance edited in {path}. Restore the managed block before updating."
            )
        if enabled:
            state["guide"] = old
            return None
        cleaned = content.replace(block, b"", 1)
        return Change(path, data, cleaned if cleaned or old["existed"] else None)
    if MARK.encode() in content:
        raise ValueError(f"Unexpected managed block in {path}")
    gap = 0 if not content else 1 if content.endswith(b"\n") else 2
    state["guide"] = dict(name=path.name, gap=gap, existed=data is not None)
    return Change(path, data, content + (b"\n" * gap) + GUIDANCE)


def check_adapter(script, skips):
    """Check the wrapper and the byte filter without executing a shell string."""
    cmd = [sys.executable, "-I", "-S", "-B", str(script)]
    event = dict(
        hook_event_name="PreToolUse",
        tool_name="Bash",
        tool_use_id="exec-00000000-0000-4000-8000-000000000000",
        tool_input={"command": "cat fixture.log"},
    )
    try:
        pre = subprocess.run(
            [*cmd, "pre", "test"], input=dump(event), capture_output=True, timeout=5
        )
        reply = json.loads(pre.stdout)["hookSpecificOutput"]
        pipe = reply["updatedInput"]["command"]
        if (
            pre.returncode
            or "cat fixture.log" not in pipe
            or not pipe.endswith(" filter")
        ):
            raise ValueError
        sample = b"checking the queue\nwaiting for a retry\n" * 200 + b"failure"
        filtered = subprocess.run(
            [*cmd, "filter"], input=sample, capture_output=True, timeout=5
        )
        if (
            filtered.returncode
            or not filtered.stdout.startswith(b"[tuh:block 2 lines x200]")
            or not filtered.stdout.endswith(b"failure")
        ):
            raise ValueError
        if skips:
            event["tool_input"]["command"] = "cat " + skips[0]
            excluded = subprocess.run(
                [*cmd, "pre", "test", *skips],
                input=dump(event),
                capture_output=True,
                timeout=5,
            )
            if excluded.returncode or excluded.stdout:
                raise ValueError
    except (KeyError, ValueError, TypeError, subprocess.TimeoutExpired, OSError) as exc:
        raise ValueError(
            "Code Mode adapter self-test failed. Check Python and SHELL (bash or zsh)."
        ) from exc
    print(
        "codex: Code Mode adapter configured, nested lookup and stdout filter checks passed"
    )


def plan_adapter(folder, hooks, state, args, interpreter, skips, reuse):
    """Keep PreToolUse ownership separate from the original Bash hook."""
    path = folder / "code_mode.py"
    previous = read(path)
    old = state.get("code_mode")
    groups = hooks.get("PreToolUse", [])
    if not isinstance(groups, list):
        raise ValueError("Expected a list of PreToolUse groups")
    entries = [
        g for g in groups if FOLDER + "/" + path.name in str(g).replace("\\", "/")
    ]
    index = len(groups)
    if old is not None:
        if (
            not isinstance(old, dict)
            or type(old.get("created")) is not bool
            or previous is None
            or old.get("digest") != sha(previous)
        ):
            raise ValueError(f"Missing or changed Code Mode adapter at {path}")
        group = command_group(
            state["python"],
            path,
            "pre",
            sha((old["digest"] + state["digest"]).encode()),
            state.get("skip_commands", []),
            state.get("session_reuse", True),
        )
        if entries != [group]:
            raise ValueError("Missing, modified or duplicate Code Mode hook")
        index = groups.index(group)
    elif "inactive_pre_digest" in state:
        if entries or previous is None or sha(previous) != state["inactive_pre_digest"]:
            raise ValueError(f"Changed inactive Code Mode adapter at {path}")
    elif previous is not None or entries:
        raise ValueError(f"Unmanaged Code Mode adapter at {path}")
    enabled = old is not None
    supported = os.name == "posix" and Path(os.environ.get("SHELL", "")).name in (
        "bash",
        "zsh",
    )
    if args.cmd == "install":
        if state.get("adaptive"):
            if args.code_mode is not None:
                raise ValueError("Choose --no-adaptive before changing legacy Code Mode hooks")
            state.pop("code_mode_disabled", None)
            enabled = False
        elif args.code_mode is not None:
            state["code_mode_disabled"] = not args.code_mode
            enabled = args.code_mode
        elif not enabled:
            enabled = supported and not state.get("code_mode_disabled", False)

    if args.cmd == "uninstall" or not enabled:
        if old is None:
            if args.cmd == "uninstall" and "inactive_pre_digest" in state:
                return [Change(path, previous, None)]
            return []
        groups.pop(index)
        if not groups and old["created"]:
            del hooks["PreToolUse"]
        del state["code_mode"]
        # Existing app-server processes cache hook commands until restart.
        # Keep the verified script available without registering it again.
        if args.cmd == "install" and state.get("adaptive"):
            state["inactive_pre_digest"] = old["digest"]
            return []
        return [Change(path, previous, None)]
    source = files("token_harness").joinpath(path.name).read_bytes()
    if args.cmd == "status":
        if previous != source:
            raise ValueError("Run install again to refresh the Code Mode adapter")
        check_adapter(path, skips)
        return []
    if os.name != "posix" or Path(os.environ.get("SHELL", "")).name not in (
        "bash",
        "zsh",
    ):
        raise ValueError("Code Mode requires bash or zsh on a POSIX system")
    state.pop("inactive_pre_digest", None)
    state["code_mode"] = dict(
        digest=sha(source), created=old["created"] if old else "PreToolUse" not in hooks
    )
    # Review the adapter again if it or its shared filter changes.
    token = sha(
        (
            sha(source) + sha(files("token_harness").joinpath("hook.py").read_bytes())
        ).encode()
    )
    groups[index : index + 1] = [
        command_group(interpreter, path, "pre", token, skips, reuse)
    ]
    hooks["PreToolUse"] = groups
    return [Change(path, previous, source)]


def plan_rank_index(folder, state, enabled):
    """Only manage our own unchanged optional vocabulary companion."""
    from .offline import INDEX_NAME, INDEX_SHA, build_rank_index, read_rank_index

    path = folder / INDEX_NAME
    owned = state.get("rank_index") == INDEX_SHA
    if not (owned and enabled and path.exists()):
        state.pop("rank_index", None)
    if path.is_symlink() or path.exists():
        if owned and enabled:
            # A refresh leaves the file in place. Verify its bytes at removal.
            state["rank_index"] = INDEX_SHA
        elif owned and (previous := read_rank_index(path)) is not None:
            return [Change(path, previous, None)]
        return []
    if enabled and sys.byteorder == "little":
        try:
            index = build_rank_index()
        except (OSError, ValueError):
            return []  # No verified local cache. Hooks still support later setup.
        state["rank_index"] = INDEX_SHA
        return [Change(path, None, index)]
    return []


def plan(client, args):
    root, config_name = profile(client)
    folder = root / FOLDER
    if folder.is_symlink():
        raise ValueError(f"Refusing linked directory at {folder}")
    manifest, script, config = (
        folder / "state.json",
        folder / "hook.py",
        root / config_name,
    )
    state_bytes, previous, original = read(manifest), read(script), read(config)
    state = parse(state_bytes, manifest)
    obj = parse(original, config)
    hooks = obj.get("hooks", {})
    if not isinstance(hooks, dict) or not isinstance(
        hooks.get("PostToolUse", []), list
    ):
        raise ValueError(f"Unexpected hooks structure in {config}")
    groups = hooks.get("PostToolUse", [])
    install = args.cmd == "install"
    source = files("token_harness").joinpath("hook.py").read_bytes()
    interpreter = str(
        Path(getattr(sys, "_base_executable", None) or sys.executable).resolve()
    )
    if state_bytes is not None:
        expected_version = 2 if client == "codex" and "code_mode" in state else 1
        if state.get("version") != expected_version or state.get("client") != client:
            raise ValueError(f"Unrecognized installation at {folder}")
        if previous is None or state.get("digest") != sha(previous):
            raise ValueError(
                f"Installed hook missing or changed at {script}. Check it before reinstalling."
            )
        try:
            group = command_group(
                state["python"],
                script,
                client,
                state["digest"],
                validate_skips(state.get("skip_commands", [])),
                state.get("session_reuse", True),
                state.get("worker"),
            )
            if groups.count(group) != 1:
                raise ValueError(
                    f"Hook entry missing, changed or duplicated in {config}"
                )
            index = groups.index(group)
            old = state.get("guide")
            allowed = (
                ("AGENTS.md", "AGENTS.override.md")
                if client == "codex"
                else ("CLAUDE.md",)
            )
            if old is not None and (
                old["name"] not in allowed
                or type(old["gap"]) is not int
                or old["gap"] not in (0, 1, 2)
                or not isinstance(old["existed"], bool)
            ):
                raise ValueError(f"Invalid guide state at {folder}")
            created = state["created"]
            if not isinstance(created, list) or not set(created) <= {
                "file",
                "hooks",
                "event",
            }:
                raise ValueError(f"Invalid state file at {manifest}")
        except (KeyError, TypeError, AttributeError) as exc:
            raise ValueError(f"Invalid state file at {manifest}") from exc
    else:
        if previous is not None or FOLDER + "/" + script.name in str(groups).replace(
            "\\", "/"
        ):
            raise ValueError(f"Unmanaged hook found. Check {folder} and {config}")
        if not install:
            print(f"{client}: not installed ({root})")
            return [], args.cmd != "status"
        old, index = None, len(groups)
        created = [
            key
            for key, absent in (
                ("file", original is None),
                ("hooks", "hooks" not in obj),
                ("event", "PostToolUse" not in hooks),
            )
            if absent
        ]
        state = dict(version=1, client=client, created=created)
    checking = args.cmd == "status"
    # Keep the previous integration mode on upgrade unless explicitly changed.
    guidance = bool(old) or state_bytes is None
    if install and (args.with_guidance or args.hooks_only):
        guidance = args.with_guidance
    guide = guidance_path(root, client) if (install or checking) and guidance else None
    changes = []
    if old:
        path = root / old["name"]
        change = guidance_change(path, old, guide == path, state)
        if change:
            if checking:
                raise ValueError(
                    f"Instruction precedence changed for {client}. Run install again."
                )
            state.pop("guide")
            changes.append(change)
    if guide and (not old or guide.name != old["name"]):
        changes.append(guidance_change(guide, None, True, state))
    disabled = client == "claude" and obj.get("disableAllHooks") is True
    if disabled:
        print("claude: disableAllHooks is set. Hooks will stay disabled.")
    skips = state.get("skip_commands", [])
    if install:
        if args.clear_skips:
            skips = []
        elif args.skip_command:
            skips = validate_skips(args.skip_command)
    reuse = state.get("session_reuse", True)
    if (
        type(reuse) is not bool
        or type(state.get("code_mode_disabled", False)) is not bool
    ):
        raise ValueError(f"Invalid reuse or adapter state at {folder}")
    if install and args.session_reuse is not None:
        reuse = args.session_reuse
    if install and getattr(args, "adaptive", None) is not None:
        state["adaptive"] = args.adaptive
    if state.get("adaptive"):
        if client == "codex" and not reuse:
            raise ValueError("Adaptive display requires session reuse. Choose --no-adaptive or --session-reuse.")
        source = source[:source.index(b"def main():")]
        for module in ("offline.py", "adaptive_hook.py"):
            source += files("token_harness").joinpath(module).read_bytes() + b"\n"
        print(f"{client}: adaptive filter enabled")
    if client == "codex" and install:
        if getattr(args, "fast_display", None) is not None:
            state["fast_display"] = args.fast_display
        if state.get("fast_display") and not state.get("adaptive"):
            raise ValueError("Fast display requires --adaptive")
    worker = state.get("worker")
    fast = getattr(args, "fast_hooks", None)
    requested = (bool(worker) if fast is None else fast) and (install or checking)
    if worker or requested:
        from .native_client import CLIENT, build_client
        helper = folder / "hook-client"
        old_client = read(helper)
        if (worker and (not old_client or worker.get("sha") != sha(old_client))) or (
                not worker and old_client is not None):
            raise ValueError(f"Unmanaged or modified helper at {helper}")
        if requested:
            if not state.get("adaptive") or sys.platform not in ("darwin", "linux"):
                raise ValueError("Fast hooks require --adaptive on macOS or Linux")
            if folder.exists() and (folder.stat().st_uid != os.getuid() or folder.stat().st_mode & 0o077):
                raise ValueError("Fast hooks require a private hook directory (0700)")
            code = files("token_harness").joinpath("warm.py").read_bytes()
            key = sha(source + code + CLIENT + dump([client, skips, reuse, interpreter]))[:16]
            name = key + ".sock"
            if len(os.fsencode(folder / name)) > 103:
                raise ValueError("Profile path is too long for fast hooks")
            if worker and worker.get("src") == sha(CLIENT):
                binary = old_client
                if not os.access(helper, os.X_OK):
                    raise ValueError("Worker client is not executable")
            elif checking:
                raise ValueError("Run install again to refresh the local worker")
            else:
                binary = build_client()
            state["worker"] = {"sha": sha(binary), "src": sha(CLIENT), "name": name}
            # Insert the helper only into opt-in builds, after defining adaptive_result.
            at = source.rindex(b'if __name__ == "__main__":')
            source = (source[:at] + b"WORKER_PATH = " + ascii(str(folder / name)).encode()
                      + b"\n" + code + b"\n" + source[at:])
            print(f"{client}: local worker enabled (90s idle)")
        else:
            state.pop("worker", None)
        if not checking:
            changes.append(Change(helper, old_client, binary if requested else None, executable=True))
    if not checking and (state.get("adaptive") or "rank_index" in state):
        changes.extend(plan_rank_index(folder, state, install and state.get("adaptive")))
    adapter = []
    if client == "codex":
        adapter = plan_adapter(folder, hooks, state, args, interpreter, skips, reuse)
        # Older installers cannot safely remove the additional entry.
        state["version"] = 2 if "code_mode" in state else 1
    if checking or install:
        print(
            f"{client}: session reuse {'on (recent visible results in this local transcript)' if reuse else 'off'}"
        )
        if client == "codex" and install and "code_mode" in state:
            print(
                "codex: nested Bash lookups use PreToolUse allow + stdout filter. Opt out with --no-code-mode."
            )
    if checking:
        if previous != source or not Path(state["python"]).is_file():
            raise ValueError(f"Run install again to refresh {client}")
        mode = "hook + guidance" if old else "hook only"
        print(f"{client}: configured ({mode}), {smoke_test(script, client, skips)}")
        if skips:
            print(f"{client}: excluded command names: {', '.join(skips)}")
        return [], not disabled
    if install:
        state.update(
            python=interpreter,
            digest=sha(source),
            skip_commands=skips,
            session_reuse=reuse,
        )
        groups[index : index + 1] = [
            command_group(interpreter, script, client, state["digest"], skips, reuse, state.get("worker"))
        ]
        hooks["PostToolUse"] = groups
        obj["hooks"] = hooks
    else:
        groups.pop(index)
        if not groups and "event" in created:
            del hooks["PostToolUse"]
        if not hooks and "hooks" in created:
            del obj["hooks"]
    new = None if not obj and "file" in created else dump(obj)
    if new is not None and obj == parse(original, config):
        new = original
    runtime = adapter + [
        Change(script, previous, source if install else None),
        Change(manifest, state_bytes, dump(state) if install else None),
    ]
    settings = Change(config, original, new)
    ordered = (
        runtime + changes + [settings] if install else [settings] + changes + runtime
    )
    return [c for c in ordered if c.before != c.after], True


def manage(args):
    clients = tuple(CLIENTS) if args.target == "both" else (args.target,)
    if len({profile(c)[0] for c in clients}) != len(clients):
        raise ValueError(
            "Use separate configuration directories for Codex and Claude Code"
        )
    if (args.cmd == "install" and args.target == "claude" and
            (args.code_mode is not None or getattr(args, "fast_display", None) is not None)):
        raise ValueError("Code Mode options apply to Codex only")
    changes, ok = [], True
    for client in clients:
        selected, valid = plan(client, args)
        changes.extend(selected)
        ok &= valid
    if args.cmd != "status":
        for c in changes:
            action = (
                "remove"
                if c.after is None
                else "create"
                if c.before is None
                else "update"
            )
            print(f"{action} {c.path}")
        if args.dry_run:
            print("Preview only. No files changed.")
            return 0
        apply(changes)
        if args.cmd == "uninstall":
            for c in changes:
                if c.path.name == "state.json":
                    try:
                        c.path.parent.rmdir()
                    except OSError:
                        pass
        print(
            "Changes applied. Start a new session." if changes else "No changes needed."
        )
    if args.cmd != "uninstall" and (ok or args.cmd == "install"):
        if "codex" in clients:
            print(
                "Codex: review and trust the managed hooks in /hooks before first use or after changes."
            )
        if "claude" in clients:
            print(
                "Claude Code: verify the Bash PostToolUse entry in /hooks in a new session."
            )
    return 0 if ok else 1
