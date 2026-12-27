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


# Rabin–Karp over whole lines. Separate identical-line runs stay with pack().
# Bound the index and candidate window so even very noisy input stays local.
MAX_ROWS = 32_768
MAX_PERIOD = 64
BASE = 65_537
MASK = (1 << 64) - 1


def repeated_blocks(rows):
    """Yield (start, width, copies) for adjacent, exactly equal line blocks."""
    n = len(rows)
    if n < 4 or n > MAX_ROWS:
        return
    # A line ID is just a local symbol. The prefix table lets us slide or
    # resize a polynomial hash window without re-reading any line text.
    symbols, last = {}, {}
    prefix = [0]
    following = [n] * n
    for i, line in enumerate(rows):
        symbol = symbols.setdefault(line, len(symbols) + 1)
        prefix.append((prefix[-1] * BASE + symbol) & MASK)
        if symbol in last:
            following[last[symbol]] = i
        last[symbol] = i
    powers = [1]
    for _ in range(MAX_PERIOD):
        powers.append((powers[-1] * BASE) & MASK)

    def window(start, width):
        return (prefix[start + width] - prefix[start] * powers[width]) & MASK

    i = 0
    while i + 3 < n:
        # Don't mistake runs of a single line for repeated 2-line blocks.
        first_change = i + 1
        while first_change < n and rows[first_change] == rows[i]:
            first_change += 1
        if first_change - i >= MAX_PERIOD:
            i = first_change
            continue
        j = following[i]
        limit = min(i + MAX_PERIOD, (i + n) // 2)
        while j <= limit:
            width = j - i
            if j > first_change and window(i, width) == window(j, width):
                # Fingerprints only shortlist candidates. Verify EVERY copy.
                block = rows[i:j]
                end = j
                while end + width <= n and rows[end : end + width] == block:
                    end += width
                copies = (end - i) // width
                if copies > 1:
                    label = f"{TAG}block {width} lines x{copies}]"
                    saved = (copies - 1) * sum(len(row) + 1 for row in block)
                    if saved > len(label) + 1:
                        yield i, width, copies
                        i = end
                        break
            j = following[j]
        else:
            i += 1


def pack_blocks(rows):
    """Keep every unmatched range and the first copy of each matched block."""
    cursor = 0
    for start, width, copies in repeated_blocks(rows):
        yield from pack(rows[cursor:start])
        yield f"{TAG}block {width} lines x{copies}]"
        yield from rows[start : start + width]
        cursor = start + width * copies
    yield from pack(rows[cursor:])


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
    result = "\n".join(pack_blocks(value.removesuffix("\n").split("\n")))
    if value.endswith("\n"):
        result += "\n"
    return result if len(result.encode()) * 5 <= before * 4 else value


def handle(client, event, skip_commands=()):
    if not isinstance(event, dict) or event.get("hook_event_name") != "PostToolUse":
        return None
    args = event.get("tool_input")
    if event.get("tool_name") != "Bash" or not isinstance(args, dict):
        return None
    command = args.get("command")
    if not isinstance(command, str) or RAW in command or args.get("run_in_background"):
        return None
    # A conservative name match also covers pipelines, wrappers and absolute
    # paths. A quoted mention may skip a rewrite, which is safe.
    if skip_commands and set(skip_commands).intersection(
        re.findall(r"[\w.+-]+", command)
    ):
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
        if len(sys.argv) < 2 or len(data) > MAX_EVENT:
            return
        result = handle(sys.argv[1], json.loads(data), sys.argv[3:])
        if result:
            print(json.dumps(result, allow_nan=False))
    except (ValueError, TypeError, RecursionError, OSError):
        # An unrecognised event should pass through with its original output.
        return


if __name__ == "__main__":
    main()
