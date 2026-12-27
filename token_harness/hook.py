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


# Keep every source line. Width is the minimum space-padded field width,
# never a request to pad the source text that follows the separator.
NUMBER = re.compile(r"^( {0,12})([1-9][0-9]{0,8})([\t:-])")
DIRECTORY = re.compile(r"/(?:[\w.@+ -]+/){2,}")
ALIAS = "@P/"


def pack_numbers(rows):
    """Only count uninterrupted sequences with an exactly reproducible prefix."""
    i = 0
    while i < len(rows):
        match = NUMBER.match(rows[i])
        if not match:
            yield rows[i]
            i += 1
            continue
        start = int(match[2])
        width = match.end(2) if match[1] else 0
        sep = match[3]
        end = i + 1
        while end < len(rows) and end - i < 40:
            prefix = str(start + end - i).rjust(width) + sep
            if not rows[end].startswith(prefix):
                break
            end += 1
        if end - i >= 12:
            delimiter = "tab" if sep == "\t" else sep
            yield f"{TAG}lines {start}-{start + end - i - 1} width {width} {delimiter}]"
            for j in range(i, end):
                yield rows[j][max(width, len(str(start + j - i))) + 1 :]
        else:
            yield from rows[i:end]
        i = end


def pack_path(value):
    """Define one unambiguous, field-local alias for a repeated literal path."""
    if ALIAS in value or value.count("/") < 12:
        return value
    counts = {}
    for match in DIRECTORY.finditer(value):
        path = match[0]
        if len(path) >= 24 and not path.startswith("/ "):
            counts[path] = counts.get(path, 0) + 1
    path = max(
        (p for p in counts if counts[p] >= 4),
        key=lambda p: (len(p) - len(ALIAS)) * (counts[p] - 1),
        default=None,
    )
    if not path:
        return value
    return f"{TAG}replace {ALIAS} with {path}]\n" + value.replace(path, ALIAS)


def pack_excerpts(rows):
    """Reference exact non-overlapping passages in this field, without nesting."""
    index = {}
    used = bytearray(len(rows))
    labels = {}
    copies = {}
    for i in range(len(rows) - 3):
        if used[i]:
            continue
        key = tuple(rows[i : i + 4])
        prev = index.get(key)
        index[key] = i
        if prev is None or i - prev <= 4 or any(used[prev : prev + 4]):
            continue
        length = 4
        while (
            length < 256
            and i + length < len(rows)
            and prev + length < i - 1
            and not used[prev + length]
            and rows[prev + length] == rows[i + length]
        ):
            length += 1
        if sum(map(len, rows[i : i + length])) < 240:
            continue
        label = len(labels) + 1
        labels[prev] = (label, length)
        copies[i] = (label, length)
        used[prev : prev + length] = used[i : i + length] = b"\1" * length

    i = 0
    while i < len(rows):
        if i in copies:
            label, length = copies[i]
            yield f"{TAG}repeat excerpt {label}]"
            i += length
        else:
            if i in labels:
                label, length = labels[i]
                yield f"{TAG}excerpt {label}, {length} lines]"
            yield rows[i]
            i += 1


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
    rows = value.removesuffix("\n").split("\n")
    ending = "\n" if value.endswith("\n") else ""
    best, size = value, before
    if before >= 4096:
        classic = "\n".join(pack_blocks(rows)) + ending
        n = len(classic.encode())
        if n * 5 <= before * 4:
            best, size = classic, n
    if 1 <= len(rows) <= MAX_ROWS and size > 128:
        # Choose just one representation. Do not hide markers in other markers.
        for candidate in (
            "\n".join(pack_numbers(rows)) + ending,
            pack_path(value),
            "\n".join(pack_excerpts(rows)) + ending,
        ):
            n = len(candidate.encode())
            if n < size and before - n >= 128 and n * 20 <= before * 19:
                best, size = candidate, n
    return best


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
