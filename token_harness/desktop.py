"""Manage an optional, reversible macOS desktop integration."""

import os
import plistlib
import shutil
import stat
import subprocess
import sys
from importlib.resources import files
from pathlib import Path

from .desktop_entry import preferences
from .installer import Change, FOLDER, apply, dump, parse, profile, read, sha
from .launcher import native_host

LABEL = "org.token-use-harness.desktop"
KEY = "CODEX_CLI_PATH"
ENTRY = "codex-tuh-desktop"
SOURCES = ("automatic.js", "display.js", "bridge.cjs")
CLI_PATHS = (
    "/Applications/ChatGPT.app/Contents/Resources/codex-cli/CodexCLI.app/Contents/MacOS/codex",
    "/Applications/Codex.app/Contents/Resources/codex",
)


def command(commands):
    parser = commands.add_parser(
        "desktop", help="manage automatic macOS desktop displays"
    )
    sub = parser.add_subparsers(dest="action", required=True)
    setup = sub.add_parser(
        "install", help="enable the adapter for the current GUI login"
    )
    scope = setup.add_mutually_exclusive_group()
    scope.add_argument("--stage-only", action="store_true", help="install files only")
    scope.add_argument(
        "--at-login", action="store_true", help="also restore the setting at sign-in"
    )
    setup.add_argument("--dry-run", action="store_true")
    sub.add_parser("status", help="check installed files and GUI environment")
    sub.add_parser("uninstall", help="remove only managed desktop changes")


def check_program(args, expected):
    try:
        check = subprocess.run(
            args, capture_output=True, timeout=10, check=True, env={"PATH": os.defpath}
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError(f"Unable to verify {args[0]}") from exc
    if expected not in check.stdout:
        raise ValueError(f"Unsupported runtime at {args[0]}")
    return check.stdout


def payload():
    cli = next((Path(p) for p in CLI_PATHS if os.access(p, os.X_OK)), None)
    if cli is None:
        raise ValueError("Compatible macOS Codex app not found in /Applications")
    if os.environ.get("TUH_CODEX_HOST"):
        raise ValueError("Desktop requires the bundled host. Unset TUH_CODEX_HOST.")
    host = native_host(cli)
    bundled = "/Applications/ChatGPT.app/Contents/Resources/cua_node/bin/node"
    node = bundled if os.access(bundled, os.X_OK) else shutil.which("node")
    if not node or not Path(node).is_absolute():
        raise ValueError("Install Node 20+ on an absolute PATH")
    check_program([cli, "app-server", "--help"], b"--code-mode-host")
    check_program(
        [node, "-p", "Number(process.versions.node.split('.')[0]) >= 20"], b"true"
    )
    python = str(Path(sys.executable).resolve())
    if any(c.isspace() for c in python) or len(os.fsencode(python)) > 110:
        raise ValueError(
            "Run with an absolute Python path without whitespace (up to 110 bytes)"
        )
    package = files("token_harness")
    script = package.joinpath("desktop_entry.py").read_bytes()
    header = f"#!{python} -ISB\n".encode()
    call = f"\nstart({str(cli)!r}, {node!r}, {str(host)!r})\n".encode()
    return {
        **{f: package.joinpath(f).read_bytes() for f in SOURCES},
        ENTRY: header + script + call,
    }


def launchctl(*args):
    rc = subprocess.run(["/bin/launchctl", *args], capture_output=True, text=True)
    if rc.returncode and not (
        args[0] == "getenv" and rc.returncode == 1 and not rc.stderr
    ):
        raise ValueError(f"launchctl {args[0]} failed. Run from your macOS GUI login.")
    return rc.stdout.rstrip("\n")


def login_item(entry):
    return plistlib.dumps(
        {
            "Label": LABEL,
            "ProgramArguments": ["/bin/launchctl", "setenv", KEY, str(entry)],
            "RunAtLoad": True,
        }
    )


def managed(folder):
    manifest = folder / "manifest.json"
    raw = read(manifest)
    old = parse(raw, manifest)
    if raw is not None and (
        old.get("format") != 1
        or not isinstance(old.get("files"), dict)
        or set(old["files"]) != {*SOURCES, ENTRY}
    ):
        raise ValueError(f"Unexpected desktop manifest at {manifest}")
    for name in (*SOURCES, ENTRY):
        contents = read(folder / name)
        if raw is None and contents is None:
            continue
        if contents is None or sha(contents) != old.get("files", {}).get(name):
            raise ValueError(f"Unexpected or modified desktop file at {folder / name}")
    return raw


def manage(args):
    if sys.platform != "darwin":
        raise ValueError("Desktop integration currently supports macOS only")
    root = profile("codex")[0]
    folder = root / FOLDER / "desktop"
    entry = folder / ENTRY
    plist = Path.home() / "Library" / "LaunchAgents" / (LABEL + ".plist")
    for path in (root, folder.parent, folder, plist.parent):
        if path.is_symlink():
            raise ValueError(f"Refusing linked directory at {path}")
    manifest = folder / "manifest.json"
    previous = managed(folder)
    existing = read(plist)
    item = login_item(entry)
    if existing is not None and existing != item:
        raise ValueError(f"Refusing unrelated login item at {plist}")
    current = launchctl("getenv", KEY)
    active = current == str(entry)
    if args.action == "status":
        print("Desktop files:", entry if previous else "absent")
        print("GUI setting:", "enabled" if active else "other" if current else "unset")
        print("Restore at login:", "yes" if existing else "no")
        if previous and preferences(root) is None:
            print("This profile has opted out of display reuse.")
        return int(
            bool(previous and not os.access(entry, os.X_OK))
            or bool(active and not previous)
        )
    installing = args.action == "install"
    changes = []
    if installing:
        for path in (root, folder.parent, folder):
            if path.exists():
                info = path.stat()
                if info.st_uid != os.getuid() or info.st_mode & 0o022:
                    raise ValueError(f"Use a profile only you can modify at {path}")
        if not args.stage_only:
            for override in (current, os.environ.get(KEY)):
                if override and override != str(entry):
                    raise ValueError(f"Refusing to override another {KEY}")
        if preferences(root) is None:
            raise ValueError("Code Mode or reuse is disabled in this profile")
        data = payload()
        after = dump(
            dict(format=1, files={name: sha(value) for name, value in data.items()})
        )
        changes.extend(
            Change(folder / name, read(folder / name), v) for name, v in data.items()
        )
        changes.append(Change(manifest, previous, after))
        if args.at_login:
            changes.append(Change(plist, existing, item))
        if args.dry_run:
            print("Desktop adapter:", entry)
            if not args.stage_only:
                print("GUI setting:", KEY, "=", entry)
            if args.at_login:
                print("Login item:", plist)
            print("Preview only. No files changed.")
            return 0
    else:
        if existing:
            changes.append(Change(plist, existing, None))
        if previous:
            changes.extend(
                Change(folder / name, read(folder / name), None)
                for name in (ENTRY, *SOURCES)
            )
            changes.append(Change(manifest, previous, None))
    changes = [c for c in changes if c.before != c.after]
    if not installing and active:
        launchctl("unsetenv", KEY)
    executable = previous is not None and os.access(entry, os.X_OK)
    applied = False
    try:
        apply(changes)
        applied = True
        if installing:
            if stat.S_IMODE(entry.stat().st_mode) != 0o700:
                entry.chmod(0o700)
            if not args.stage_only and not active:
                launchctl("setenv", KEY, str(entry))
    except (OSError, ValueError, KeyboardInterrupt):
        if applied:
            for change in reversed(changes):
                change.write(reverse=True)
        if executable and entry.is_file() and not entry.is_symlink():
            entry.chmod(0o700)
        if not installing and active and executable:
            launchctl("setenv", KEY, str(entry))
        raise
    if not installing:
        if folder.is_dir() and not any(folder.iterdir()):
            folder.rmdir()
        print("Desktop integration removed. Reopen the app normally.")
    elif args.stage_only:
        print("Desktop files staged. GUI setting and login items unchanged.")
    else:
        print(
            "Desktop integration configured. Fully quit and reopen the app when ready."
        )
    return 0
