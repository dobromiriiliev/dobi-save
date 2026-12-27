"""Opt-in Codex Code Mode adapter. Never evaluate the command in the hook."""

import json
import os
import re
import shlex
import sys
from pathlib import Path

LIMIT = 2 * 1024 * 1024
NESTED = re.compile(r"exec-[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")
TOOLS = {"cat", "head", "tail", "ls", "rg", "grep", "egrep", "fgrep"}
# A small grammar for literal lookups. Do not use shlex.split to validate shell
# programs: stripping quotes can turn syntax into apparently harmless words.
WORD = re.compile(r"""[A-Za-z0-9_./:@%+=,-]+|'[^']*'|"[^"$\x60\\]*" """, re.X)
PATH_ARG = re.compile(r'"\$([A-Za-z_][A-Za-z_0-9]*)(/[A-Za-z0-9_./ @%+=,-]*)?"')
BIND = re.compile(r'([A-Za-z_][A-Za-z_0-9]*)=("\$HOME/[A-Za-z0-9_./ @%+=,-]+")')
REDUCER = re.compile(r"(head|tail)[ \t]+(?:-n[ \t]+)?-?[0-9]+")
SPACE = re.compile(r"[ \t]*")


def eligible(command, skips):
    if not isinstance(command, str) or len(command) > 8192:
        return False
    if "token-use-harness:raw" in command or set(skips).intersection(
        re.findall(r"[\w.+-]+", command)
    ):
        return False
    if any((ord(c) < 32 and c != "\t") or 0xD800 <= ord(c) <= 0xDFFF for c in command):
        return False
    # No escapes, command substitutions, redirects, globs or comments.
    if any(c in command for c in "\\`<>#!") or "$(" in command:
        return False
    text = command.strip(" \t")
    paths = {"HOME"}
    pos = 0
    bound = BIND.match(text)
    if bound:
        name = bound[1]
        if not re.fullmatch(r"[A-Za-z]{1,3}|ROOT|BASE|FILE", name) or name in {
            "IFS",
            "ENV",
            "PWD",
            "UID",
            "GID",
        }:
            return False
        paths.add(name)
        pos = SPACE.match(text, bound.end()).end()
        if text[pos : pos + 1] != ";":
            return False
        pos = SPACE.match(text, pos + 1).end()

    for _ in range(16):
        tool = WORD.match(text, pos)
        if not tool or tool[0] not in TOOLS:
            return False
        pos = tool.end()
        count = 0
        while pos < len(text) and text[pos] in " \t":
            pos = SPACE.match(text, pos).end()
            if text[pos : pos + 1] in (";", "|"):
                break
            var = PATH_ARG.match(text, pos)
            if var and var[1] not in paths:
                return False
            word = var or WORD.match(text, pos)
            if not word:
                return False
            arg = word[0].strip("'\"")
            if (
                arg.startswith(
                    (
                        "/dev/",
                        "/proc/",
                        "--pre",
                        "--json",
                        "--null",
                        "--hostname-bin",
                        "--follow",
                        "--retry",
                    )
                )
                or arg == "-"
            ):
                return False
            if tool[0] == "tail" and re.match(r"^-[^-]*[fF]", arg):
                return False
            count += 1
            pos = word.end()
        if not count and tool[0] != "ls":
            return False
        if text[pos : pos + 1] == "|":
            reducer = REDUCER.match(text, SPACE.match(text, pos + 1).end())
            if not reducer:
                return False
            pos = SPACE.match(text, reducer.end()).end()
        if pos == len(text):
            return True
        if text[pos] != ";":
            return False
        pos = SPACE.match(text, pos + 1).end()
    return False


def handle(event, skips=()):
    if not isinstance(event, dict) or event.get("hook_event_name") != "PreToolUse":
        return None
    uid = event.get("tool_use_id")
    args = event.get("tool_input")
    if (
        event.get("tool_name") != "Bash"
        or not isinstance(uid, str)
        or not NESTED.fullmatch(uid)
        or not isinstance(args, dict)
        or set(args) - {"command", "description"}
        or args.get("description")
        or os.name != "posix"
        or Path(os.environ.get("SHELL", "")).name not in ("bash", "zsh")
    ):
        return None
    cmd = args.get("command")
    if not eligible(cmd, skips):
        return None
    script = Path(__file__).resolve()
    python = Path(sys.executable).resolve()
    sibling = script.with_name("hook.py")
    if sibling.is_symlink() or not (sibling.is_file() and python.is_file()):
        return None
    pipe = shlex.join([str(python), "-I", "-S", "-B", str(script), "filter"])
    # Keep the original pipefail setting inside the read group. The outer
    # pipeline must propagate failure even when the filter succeeds.
    rewrite = (
        "[[ -o pipefail ]] && set -- -o || set -- +o; "
        'set -o pipefail && (set "$1" pipefail; ' + cmd + ") | " + pipe
    )
    return {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "allow",
            "updatedInput": {"command": rewrite},
        }
    }


def filter_stdout(source, dest):
    import runpy
    import select
    import time

    data = bytearray()
    deadline = time.monotonic() + 0.5
    # Flush and stream verbatim if the producer is slow or the result is
    # oversized. Never buffer a long-running command until completion.
    while len(data) <= LIMIT:
        left = deadline - time.monotonic()
        if left <= 0 or not select.select([source], [], [], left)[0]:
            break
        chunk = source.read1(65536)
        if not chunk:
            try:
                text = data.decode("utf-8")
                compact = runpy.run_path(str(Path(__file__).with_name("hook.py")))[
                    "compact"
                ]
                data = compact(text).encode("utf-8")
            except Exception:
                pass  # Missing filter, non-UTF-8 or an unknown shape: retain the bytes.
            dest.write(data)
            return
        data.extend(chunk)
    dest.write(data)
    dest.flush()
    while chunk := source.read1(65536):
        dest.write(chunk)
        dest.flush()


def main():
    if sys.argv[1:] == ["filter"]:
        filter_stdout(sys.stdin.buffer, sys.stdout.buffer)
    elif sys.argv[1:2] == ["pre"]:
        try:
            data = sys.stdin.buffer.read(LIMIT + 1)
            if len(data) <= LIMIT:
                result = handle(json.loads(data), sys.argv[3:])
                if result:
                    print(json.dumps(result))
        except (ValueError, RecursionError, OSError):
            pass


if __name__ == "__main__":
    main()
