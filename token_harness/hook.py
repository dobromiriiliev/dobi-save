"""Standalone PostToolUse filter. Reads one event, never runs the command."""

import json
import re
import sys
from itertools import groupby

MAX_EVENT = 2 * 1024 * 1024
RAW = "token-use-harness:raw"
TAG = "[tuh:"
PATH = re.compile(r"^((?:/?[\w.@+-]+/)+)[\w.@+-]+(?::.*)?$")
DOTS = re.compile(r"^(\.{64,})(\s*(?:\[\s*\d+%\])?)$")
# Plain Codex events can omit completion metadata. Only compact simple
# inspection commands there, never infer a build or test exit code from text.
LOOKUP = re.compile(
    r"(?:cat|head|tail|ls|rg|grep|egrep|fgrep|tree|fd|git\s+ls-files)(?:\s|$)"
)
GUARDS = ("{", "diff --git ", "--- ", "@@ ", "<?xml", "-----BEGIN ")


def directory(line):
    match = PATH.match(line)
    if match and len(match[1]) >= 16:
        return match[1]
    return None


def pack(lines):
    """Represent ordered runs with counts. Keep each distinct line in place."""
    for prefix, group in groupby(lines, directory):
        rows = list(group)
        if prefix and len(rows) >= 5 and len(set(rows)) > 1:
            yield f"{TAG}prefix for next {len(rows)} lines] {prefix}"
            for row in rows:
                yield row[len(prefix) :]
            continue
        for row, copies in groupby(rows):
            count = sum(1 for _ in copies)
            if count > 1 and (count - 1) * (len(row) + 1) > 32:
                yield f"{TAG}line x{count}] {row}"
            elif dots := DOTS.match(row):
                for _ in range(count):
                    yield f"{TAG}{len(dots[1])} dots]{dots[2]}"
            else:
                for _ in range(count):
                    yield row


def compact(value):
    if not isinstance(value, str) or len(value) < 1024:
        return value
    if (
        TAG in value
        or "\x00" in value
        or "\x1b" in value
        or "\r" in value
        or value.lstrip().startswith(GUARDS)
        or re.match(r'\[\s*(?:["{\[\]\d-]|true\b|false\b|null\b)', value.lstrip())
        or "\ndiff --git " in value
        or "\n@@ " in value
    ):
        return value
    before = len(value.encode())
    if before < 4096:
        return value
    result = "\n".join(pack(value.removesuffix("\n").split("\n")))
    if value.endswith("\n"):
        result += "\n"
    return result if len(result.encode()) * 5 <= before * 4 else value


def handle(client, event):
    if not isinstance(event, dict) or event.get("hook_event_name") != "PostToolUse":
        return None
    args = event.get("tool_input")
    if event.get("tool_name") != "Bash" or not isinstance(args, dict):
        return None
    command = args.get("command")
    if not isinstance(command, str) or RAW in command or args.get("run_in_background"):
        return None
    response = event.get("tool_response")
    if isinstance(response, dict):
        if any(
            response.get(k)
            for k in (
                "isImage",
                "interrupted",
                "backgroundTaskId",
                "session_id",
                "timed_out",
            )
        ):
            return None
        if client == "claude":
            if not all(isinstance(response.get(k), str) for k in ("stdout", "stderr")):
                return None
            updated = {
                **response,
                **{k: compact(response[k]) for k in ("stdout", "stderr")},
            }
            if updated != response:
                return {
                    "hookSpecificOutput": {
                        "hookEventName": "PostToolUse",
                        "updatedToolOutput": updated,
                    }
                }
            return None
        if client != "codex" or type(response.get("exit_code")) is not int:
            return None
        # A structured shell result must retain metadata such as the exit code.
        updated = {
            k: compact(v)
            if k in ("output", "stdout", "stderr", "aggregated_output")
            else v
            for k, v in response.items()
        }
        if updated == response:
            return None
        text = json.dumps(updated, ensure_ascii=False, separators=(",", ":"))
    elif client == "codex" and isinstance(response, str):
        if not LOOKUP.match(command.strip()) or any(
            c in command for c in ";&|<>()$" + chr(96) + "\n\r"
        ):
            return None
        text = compact(response)
        if text == response:
            return None
        text = "[tuh:compact lookup, exit status unavailable]\n" + text
    else:
        return None
    # Leave large replacements to the client's normal output handling.
    if len(text.encode()) > 7000:
        return None
    return {"continue": False, "stopReason": text}


def main():
    try:
        data = sys.stdin.buffer.read(MAX_EVENT + 1)
        if len(sys.argv) not in (2, 3) or len(data) > MAX_EVENT:
            return
        result = handle(sys.argv[1], json.loads(data))
        if result:
            print(json.dumps(result, allow_nan=False))
    except (ValueError, TypeError, RecursionError, OSError):
        # An unrecognised event should pass through with its original output.
        return


if __name__ == "__main__":
    main()
