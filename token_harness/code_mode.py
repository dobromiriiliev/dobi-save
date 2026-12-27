"""Codex Code Mode adapter. Never evaluate the command in the hook."""

import json
import os
import re
import shlex
import sys
from pathlib import Path

LIMIT = 2 * 1024 * 1024
NESTED = re.compile(r"exec-[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")
TOOLS = {"cat", "head", "tail", "ls", "rg", "grep", "egrep", "fgrep"}
# Recognize syntax before unquoting. Never reassemble or evaluate shell words.
NAME = re.compile(r"[a-z]+")
WORD = re.compile(
    r"""[A-Za-z0-9_./:@%+,-][A-Za-z0-9_./:@%+=,*{}-]*|'[^'\n]*'|"[^"$\x60\\\n]*" """,
    re.X,
)
# A fixed directory keeps expansions from producing option words. Permit
# a single wildcard component OR a bounded list of literal sibling names.
PATTERN = re.compile(
    r"(?:/|[a-zA-Z0-9_.][a-zA-Z0-9_.-]*/)(?:[a-zA-Z0-9_.-]+/)*"
    r"(?:[a-zA-Z0-9_.-]*\*[a-zA-Z0-9_.*-]*(?:/[a-zA-Z0-9_./-]+)?|"
    r"[a-zA-Z0-9_.-]*\{[a-zA-Z0-9_.-]+(?:,[a-zA-Z0-9_.-]+){1,15}\}[a-zA-Z0-9_.-]*)"
)
# Multiple quoted directory bindings are allowed only at the front of a
# read. Each right-hand side must have a known, absolute path origin.
EXPORTED_PATH = re.compile(
    r'([A-Z]{1,3})="(?:(/)|\$(?:([A-Z]+)|\{([A-Z]+)(:h)?\})/)([a-zA-Z0-9_./ @%+=,-]+)"'
)
PATH_ARG = re.compile(r'"\$([A-Za-z_][A-Za-z_0-9]*)(/[A-Za-z0-9_./ @%+=,-]*)?"')
BIND = re.compile(r'([A-Za-z_][A-Za-z_0-9]*)="\$HOME/[A-Za-z0-9_./ @%+=,-]+"')
SPACE = re.compile(r"[ \t]*")
SEPARATOR = re.compile(r";|&&|\n|\|")
PRINT = re.compile(r"(?:[0-9]+(?:,(?:[0-9]+|\$))?|\$)p")
THREAD_SETTING = re.compile(
    r"(?:(?:OPENBLAS|MKL|OMP|NUMEXPR|BLIS|RAYON)_NUM_THREADS|VECLIB_MAXIMUM_THREADS)=[1-9][0-9]{0,2}"
)


RESERVED = frozenset("IFS ENV UID GID TMP TZ RPS OPT CD SH ERR PWD".split())
MASK_SETTING = re.compile(r"umask[ \t]+0?77[ \t]*[;\n][ \t]*")


def directories(text, pos, paths):
    """Consume a whole export, committing names only after all values check."""
    added = set()
    while True:
        pos = SPACE.match(text, pos).end()
        binding = EXPORTED_PATH.match(text, pos)
        if not binding:
            return None
        name, absolute, simple, braced, parent, tail = binding.groups()
        if (
            name in paths
            or name in added
            or name in RESERVED
            or (parent and Path(os.environ.get("SHELL", "")).name != "zsh")
            or (not absolute and (simple or braced) not in paths)
            or tail.split("/")[0] in {"dev", "proc"}
            or ".." in tail.split("/")
            or tail.startswith("/")
        ):
            return None
        added.add(name)
        pos = binding.end()
        end = SPACE.match(text, pos).end()
        if text[end : end + 1] in (";", "\n"):
            paths.update(added)
            return SPACE.match(text, end + 1).end()
        if end == pos or len(added) >= 8:
            return None


def stage(text, pos, paths, piped):
    """Read one complete simple command and its literal arguments."""
    name = NAME.match(text, pos)
    if not name:
        return None
    pos = name.end()
    args = []
    while pos < len(text) and text[pos] in " \t":
        pos = SPACE.match(text, pos).end()
        if pos == len(text) or SEPARATOR.match(text, pos):
            break
        var = PATH_ARG.match(text, pos)
        if var and var[1] not in paths:
            return None
        word = var or WORD.match(text, pos)
        if not word:
            return None
        arg = word[0]
        if arg[0] in "\"'":
            arg = arg[1:-1]
        elif any(char in arg for char in "*{}"):
            if (
                piped
                or name[0] not in TOOLS | {"wc", "nl"}
                or "**" in arg
                or ".." in arg
                or not PATTERN.fullmatch(arg)
            ):
                return None
        if arg == "-" or arg.startswith(("/dev/", "/proc/")):
            return None
        args.append(arg)
        pos = word.end()
    return name[0], args, pos


def files(args):
    # In particular, never accept more sed options after a print expression.
    return bool(args) and all(arg and not arg.startswith("-") for arg in args)


def read_stage(name, args, piped):
    if name == "du" and not piped:
        return (
            len(args) > 1 and args[0] in ("-s", "-sh", "-hs", "-sk") and files(args[1:])
        )
    if name == "cut" and piped:
        return len(args) == 1 and bool(
            re.fullmatch(r"-[cb][1-9][0-9]{0,6}-[1-9][0-9]{0,6}", args[0])
        )
    if name == "sed":
        if len(args) < 2 or args[0] != "-n":
            return False
        ranges = args[1].split(";")
        return (
            len(ranges) <= 32
            and all(PRINT.fullmatch(part.strip(" \t")) for part in ranges)
            and (not args[2:] if piped else files(args[2:]))
        )
    if name in ("nl", "wc"):
        flags = r"-ba|-bt|-v[0-9]+" if name == "nl" else r"-[clmw]+"
        i = 0
        while i < len(args) and re.fullmatch(flags, args[i]):
            i += 1
        return i == len(args) if piped else files(args[i:])
    if piped:
        if name in ("head", "tail"):
            if not args:
                return True
            return bool(
                (len(args) == 1 and re.fullmatch(r"(?:-[nc][+-]?|[-+])[0-9]+", args[0]))
                or (
                    len(args) == 2
                    and args[0] in ("-n", "-c")
                    and re.fullmatch(r"[+-]?[0-9]+", args[1])
                )
            )
        if name in ("grep", "egrep", "fgrep"):
            return bool(
                args
                and not args[-1].startswith("-")
                and all(re.fullmatch(r"-[iEFvwnx]+", a) for a in args[:-1])
            )
        return (
            (name == "cat" and args in ([], ["-n"]))
            or (name == "sort" and not args)
            or (name == "uniq" and args in ([], ["-c"]))
        )
    if name not in TOOLS or (not args and name != "ls"):
        return False
    for arg in args:
        if arg.startswith(
            (
                "--pre",
                "--json",
                "--null",
                "--hostname-bin",
                "--follow",
                "--retry",
                "--search-zip",
            )
        ):
            return False
        if name == "tail" and re.match(r"^-[^-]*[fF]", arg):
            return False
        if name == "rg" and re.match(r"^-[^-]*z", arg):
            return False
    return True


def eligible(command, skips):
    if not isinstance(command, str) or len(command) > 8192:
        return False
    if "token-use-harness:raw" in command or set(skips).intersection(
        re.findall(r"[\w.+-]+", command)
    ):
        return False
    if any(
        (ord(c) < 32 and c not in "\t\n") or 0xD800 <= ord(c) <= 0xDFFF for c in command
    ):
        return False
    if any(c in command for c in "\x60<>#!") or "$(" in command:
        return False
    text = command.strip(" \t")
    paths = {"HOME", "PWD"}
    pos = 0
    # These two initial shell options do not accept scripts or positional
    # parameters. The actual command, including its error policy, runs intact.
    options = re.match(r"set[ \t]+-(?:e|eu|ue)[ \t]*[;\n][ \t]*", text)
    if options:
        pos = options.end()
    mask = MASK_SETTING.match(text, pos)
    if mask:
        pos = mask.end()
    bound = BIND.match(text, pos)
    if bound:
        name = bound[1]
        if (
            name in paths
            or not re.fullmatch(r"[A-Za-z]{1,3}|ROOT|BASE|FILE", name)
            or name in RESERVED
        ):
            return False
        paths.add(name)
        pos = SPACE.match(text, bound.end()).end()
        if text[pos : pos + 1] != ";":
            return False
        pos = SPACE.match(text, pos + 1).end()

    # Validate every stage before requesting a rewrite. Setup commands cannot
    # be piped, appear on their own or end a list. No arbitrary assignments.
    reads = depth = 0
    exports = 0
    for stage_index in range(24):
        if not depth and not reads and text.startswith("export ", pos):
            next_pos = directories(text, pos + 7, paths)
            if next_pos is not None:
                exports += 1
                if exports > 8:
                    return False
                pos = next_pos
                continue
        if stage_index - exports >= 16:
            return False
        parsed = stage(text, pos, paths, depth > 0)
        if not parsed:
            return False
        name, args, pos = parsed
        sep = SEPARATOR.match(text, pos)
        op = sep[0] if sep else ""
        if name in ("cd", "export", "pwd", "date"):
            if depth or op == "|":
                return False
            if name == "cd":
                if (
                    not op
                    or len(args) != 1
                    or not files(args)
                    or args[0].startswith("+")
                ):
                    return False
            elif name == "export":
                if (
                    reads
                    or not op
                    or not args
                    or not all(
                        THREAD_SETTING.fullmatch(arg)
                        or arg == "PYTHONDONTWRITEBYTECODE=1"
                        for arg in args
                    )
                ):
                    return False
            elif args and not (name == "date" and args == ["-u"]):
                return False
        else:
            if not read_stage(name, args, depth > 0):
                return False
            reads += 1
        if not sep:
            return pos == len(text) and reads > 0
        depth = depth + 1 if op == "|" else 0
        if depth > 3:
            return False
        pos = SPACE.match(text, sep.end()).end()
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
    parts = [str(python), "-I", "-S", "-B", str(script), "filter"]
    # The launcher's final display owns session reuse. Keep standalone
    # filtering and never add two kinds of references to the same output.
    if (
        "--no-session-reuse" not in skips
        and event.get("session_id")
        and os.environ.get("TOKEN_USE_HARNESS_DISPLAY") != "1"
    ):
        import runpy

        try:
            path = runpy.run_path(str(sibling))["transcript"]("codex", event)
            if path:
                parts.append(path.name)
        except (OSError, ValueError, KeyError, TypeError, RuntimeError):
            return None
    pipe = shlex.join(parts)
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


def filter_stdout(source, dest, rollout=None):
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
                logic = runpy.run_path(str(Path(__file__).with_name("hook.py")))
                if rollout:
                    compacted = logic["session_compact"](text, "codex", rollout=rollout)
                else:
                    # Let the final display match full rows before aliasing phrases.
                    display = os.environ.get("TOKEN_USE_HARNESS_DISPLAY") == "1"
                    compacted = logic["compact"](text, defer_literals=display)
                data = compacted.encode("utf-8")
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
    if sys.argv[1:2] == ["filter"] and len(sys.argv) <= 3:
        filter_stdout(
            sys.stdin.buffer,
            sys.stdout.buffer,
            sys.argv[2] if len(sys.argv) == 3 else None,
        )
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
