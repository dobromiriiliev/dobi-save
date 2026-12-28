"""Install a standalone local lookup helper and one removable client instruction."""

import shlex
import sys
from importlib.resources import files
from pathlib import Path

from . import local
from .installer import (CLIENTS, FOLDER, Change, apply, dump, guidance_path,
                        parse, profile, read, sha)

START = b"<!-- dobi-save-local:start -->"
END = b"<!-- dobi-save-local:end -->"
AUTO = ("granite3.3:8b", "qwen4:latest", local.DEFAULT_MODEL)


def add_commands(commands):
    parser = commands.add_parser("ollama", help="configure optional local file lookups")
    group = parser.add_subparsers(dest="operation", required=True)
    from . import auto_setup
    auto_setup.add_commands(group)
    for name in ("setup", "status", "remove"):
        cmd = group.add_parser(name)
        cmd.add_argument("target", choices=(*CLIENTS, "both"), nargs="?", default="both")
        if name == "setup":
            cmd.add_argument("--model", metavar="TAG", help="use one installed tag for all lookups")
        if name != "status":
            cmd.add_argument("--dry-run", action="store_true", help="preview without starting Ollama or writing")
        cmd.set_defaults(handler=manage)


def block(script, tag):
    python = Path(getattr(sys, "_base_executable", None) or sys.executable).resolve()
    parts = [str(python), "-I", "-S", "-B", str(script)]
    if tag:
        parts += ["--model", tag]
    if any(any(ord(c) < 32 or c == "`" for c in part) for part in parts):
        raise ValueError("Unsupported character in client or interpreter path")
    command = shlex.join(parts)
    text = ("If a Dobi Save automatic lookup already answers the question, use that evidence directly. "
            "Otherwise, for one focused question about a large non-sensitive source file or plain log, "
            f"run `{command} 'FILE' -q 'QUESTION'` once. Use existing search for exact matches "
            "and directories. Skip secrets, transcripts, edits and full reviews. Never re-filter excerpts.")
    return START + b"\n" + text.encode() + b"\n" + END


def strip_block(path, data, state):
    content = data or b""
    gap = state.get("gap")
    if (type(gap) is not int or gap not in (0, 1, 2)
            or type(state.get("existed")) is not bool
            or content.count(START) != 1 or content.count(END) != 1):
        raise ValueError(f"Missing or duplicate Ollama instructions in {path}")
    first = content.index(START) - gap
    last = content.index(END) + len(END) + 1
    if first < 0 or sha(content[first:last]) != state.get("block"):
        raise ValueError(f"Ollama instructions changed in {path}. Restore the original block first.")
    result = content[:first] + content[last:]
    return result if result or state["existed"] else None


def plan(client, args):
    root, _ = profile(client)
    folder = root / FOLDER
    if folder.is_symlink():
        raise ValueError(f"Refusing linked directory at {folder}")
    script, manifest = folder / "local.py", folder / "ollama.json"
    code, raw = read(script), read(manifest)
    state = parse(raw, manifest)
    source = files("token_harness").joinpath("local.py").read_bytes()
    path = guidance_path(root, client)
    changes = []
    if raw is not None:
        allowed = ("CLAUDE.md",) if client == "claude" else ("AGENTS.md", "AGENTS.override.md")
        if (state.get("version") != 1 or state.get("name") not in allowed
                or code is None or sha(code) != state.get("script")
                or not isinstance(state.get("model"), str)):
            raise ValueError(f"Unexpected Ollama state or modified helper in {folder}")
        old_path = root / state["name"]
        original = read(old_path)
        clean = strip_block(old_path, original, state)
        if args.operation == "remove":
            return [Change(old_path, original, clean), Change(script, code, None),
                    Change(manifest, raw, None)], ()
        if args.operation == "status":
            if path != old_path or source != code or not Path(state.get("python", "")).is_file():
                raise ValueError(f"{client} lookup needs an update. Repeat ollama setup with the desired model.")
            tag = state["model"]
            print(f"{client} lookup configured in {path}")
            return [], (local.model_tag(tag),) if tag else AUTO
        if old_path != path:
            changes.append(Change(old_path, original, clean))
            original = clean = read(path)
    elif code is not None:
        raise ValueError(f"Unmanaged helper at {script}")
    elif args.operation != "setup":
        print(f"{client} has no managed Ollama setup")
        return [], ()
    else:
        original = clean = read(path)

    content = clean or b""
    content.decode("utf-8")
    if START in content or END in content:
        raise ValueError(f"Existing unmanaged Ollama instructions in {path}. Review them before setup.")
    tag = local.model_tag(args.model) if args.model is not None else ""
    gap = 0 if not content else 1 if content.endswith(b"\n") else 2
    snippet = b"\n" * gap + block(script, tag) + b"\n"
    state = dict(version=1, name=path.name, model=tag, script=sha(source), block=sha(snippet),
                 gap=gap, existed=clean is not None,
                 python=str(Path(getattr(sys, "_base_executable", None) or sys.executable).resolve()))
    changes.extend([Change(script, code, source), Change(manifest, raw, dump(state)),
                    Change(path, original, content + snippet)])
    return [c for c in changes if c.before != c.after], (tag,) if tag else AUTO


def verify(tags, *, binary=None):
    # Check local metadata only. Never pass a file, ask a question or pull a model.
    try:
        with local.server(11434, True, binary=binary) as port:
            for tag in sorted(tags):
                try:
                    local.local_info(port, tag)
                except ValueError as exc:
                    raise ValueError(f"Cannot verify {tag} ({exc}). Check ollama list or run ollama pull {tag}.") from exc
                print(f"Verified local model {tag}")
    except FileNotFoundError as exc:
        raise ValueError("Install Ollama and add ollama to PATH before setup.") from exc


def manage(args):
    clients = tuple(CLIENTS) if args.target == "both" else (args.target,)
    if len({profile(c)[0] for c in clients}) != len(clients):
        raise ValueError("Use separate configuration directories for Codex and Claude Code")
    changes, tags, ready = [], set(), True
    for client in clients:
        selected, models = plan(client, args)
        changes.extend(selected)
        tags.update(models)
        ready &= bool(models)
    for change in changes:
        print("remove" if change.after is None else "write", change.path)
    if getattr(args, "dry_run", False):
        if tags:
            print("Models to verify", ", ".join(sorted(tags)))
        print("Preview only. Ollama was not started and no files changed.")
        return 0
    if tags:
        verify(tags)
    if args.operation == "status":
        return 0 if ready else 1
    apply(changes)
    print("Start a new client session." if changes else "No changes needed.")
    return 0
