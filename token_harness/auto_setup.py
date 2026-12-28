"""Install an independent, reversible prompt hook for selected clients."""

from importlib.resources import files
import io
import os
from pathlib import Path
import shlex
import shutil
import sys
from zipfile import ZipFile, ZipInfo

from . import local, ollama_setup
from .installer import CLIENTS, FOLDER, Change, apply, dump, parse, profile, read, sha
from .prompt import EVENT

NAME = "prompt-auto.pyz"


def add_commands(group):
    for action in ("auto", "auto-remove", "auto-status"):
        parser = group.add_parser(action, help={
            "auto": "enable automatic local lookups on focused file questions",
            "auto-remove": "remove only automatic prompt lookups",
            "auto-status": "check automatic lookup files and models",
        }[action])
        parser.add_argument("target", choices=(*CLIENTS, "both"), nargs="?", default="both")
        if action == "auto":
            parser.add_argument("--model", type=local.model_tag, help="use one installed model for every question")
        if action != "auto-status":
            parser.add_argument("--dry-run", action="store_true")
        parser.set_defaults(handler=manage)


def bundle():
    out = io.BytesIO()
    with ZipFile(out, "w") as archive:
        for name, source in (("__main__.py", "prompt.py"), ("local.py", "local.py")):
            archive.writestr(ZipInfo(name), files("token_harness").joinpath(source).read_bytes())
    return out.getvalue()


def entry(script, digest, model, executable, binary):
    args = [executable, "-I", "-S", "-B", str(script), binary, model, digest[:12]]
    if any(ord(ch) < 32 for part in args for ch in part):
        raise ValueError("Unsupported path for automatic lookup")
    return {"hooks": [{"type": "command", "command": shlex.join(args), "timeout": 36}]}


def belongs(item):
    if not isinstance(item, dict) or not isinstance(item.get("hooks"), list):
        raise ValueError("Invalid prompt hook list")
    return any(NAME in str(h) for h in item["hooks"])


def plan(client, action, model, binary):
    root, filename = profile(client)
    folder = root / FOLDER
    if folder.is_symlink():
        raise ValueError("Refusing linked installation folder")
    script, manifest, config = folder / NAME, folder / "prompt-auto.json", root / filename
    previous, raw, before = read(script), read(manifest), read(config)
    state, data = parse(raw, manifest), parse(before, config)
    hooks = data.get("hooks", {})
    if not isinstance(hooks, dict) or not isinstance(hooks.get(EVENT, []), list):
        raise ValueError("Invalid hook configuration")
    groups = hooks.get(EVENT, [])
    found = [group for group in groups if belongs(group)]
    package = bundle()
    if raw is not None:
        if (state.get("version") != 1 or previous is None or state.get("sha") != sha(previous)
                or any(not isinstance(state.get(k), str) for k in ("model", "python", "binary"))
                or found != [entry(script, sha(previous), state["model"], state["python"], state["binary"])]):
            raise ValueError(f"Modified, missing or duplicate prompt hook in {root}")
        if action == "auto-status":
            if (previous != package or not Path(state["python"]).is_file()
                    or not Path(state["binary"]).is_file() or state["binary"] != binary):
                raise ValueError(f"Refresh automatic lookup in {root}")
            print(f"{client} automatic lookup configured (check trust in the client)")
            return [], (state["model"],) if state["model"] else ollama_setup.AUTO
        if action == "auto-remove":
            groups.remove(found[0])
            if not groups and state.get("added_event"):
                del hooks[EVENT]
            if not hooks and state.get("added_hooks"):
                del data["hooks"]
            after = dump(data) if data or not state.get("new_file") else None
            return [Change(config, before, after), Change(script, previous, None),
                    Change(manifest, raw, None)], ()
    elif found or previous is not None:
        raise ValueError(f"Unmanaged automatic lookup in {root}")
    elif action != "auto":
        print(f"{client} automatic lookup absent")
        return [], ()
    else:
        state.update(version=1, new_file=before is None, added_hooks="hooks" not in data,
                     added_event=EVENT not in hooks)
    python = str(Path(getattr(sys, "_base_executable", None) or sys.executable).resolve())
    state.update(python=python, binary=binary, model=model, sha=sha(package))
    group = entry(script, sha(package), model, python, binary)
    if found:
        groups[groups.index(found[0])] = group
    else:
        groups.append(group)
    hooks[EVENT] = groups
    data["hooks"] = hooks
    changes = [Change(script, previous, package), Change(manifest, raw, dump(state)),
               Change(config, before, dump(data))]
    print(client, group["hooks"][0]["command"])
    return [c for c in changes if c.before != c.after], (model,) if model else ollama_setup.AUTO


def manage(args):
    if os.name != "posix":
        raise ValueError("Automatic lookups require POSIX")
    clients = tuple(CLIENTS) if args.target == "both" else (args.target,)
    if len({profile(c)[0] for c in clients}) != len(clients):
        raise ValueError("Separate the two client profiles")
    binary = shutil.which("ollama")
    if not binary and Path("/opt/homebrew/bin/ollama").is_file():
        binary = "/opt/homebrew/bin/ollama"
    if args.operation == "auto" and (not binary or not Path(binary).is_absolute()):
        raise ValueError("Install Ollama on an absolute PATH before enabling prompt lookups")
    if args.operation == "auto":
        print("Prompt hooks may read a named project file or README.md for project setup questions "
              "before file-tool approval. Selected lines enter the chat. Avoid sensitive profiles.")
    changes, tags, ready = [], set(), True
    for client in clients:
        edits, models = plan(client, args.operation, getattr(args, "model", None) or "", binary)
        changes.extend(edits)
        tags.update(models)
        ready &= bool(models)
    for change in changes:
        print("remove" if change.after is None else "write", change.path)
    if getattr(args, "dry_run", False):
        print("Preview only. No inference or changes.")
        return 0
    if tags:
        ollama_setup.verify(tags, binary=binary)
    if args.operation == "auto-status":
        return 0 if ready else 1
    apply(changes)
    if changes:
        print("Restart sessions. Review the new UserPromptSubmit hook in Codex /hooks if present.")
    else:
        print("No changes needed.")
    return 0
