"""Standalone PostToolUse filter. Reads one event, never runs the command."""

import json
import os
import stat
import re
import sys
from itertools import groupby

CODEX_REPLY_BYTES = 7000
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


# Fallback for rows that change in the middle. Index short suffix windows
# at word boundaries only. Adjacent sorted windows expose shared literals.
WINDOW = 144
MAX_WINDOWS = 8192
LITERAL = re.compile(r"@[A-H]:")
ALERT = re.compile(
    r"\b(?:error|warn(?:ing)?|failed|failure|fatal|traceback|panic)\b", re.I
)
PIECES = re.compile(r"[A-Za-z]+|[0-9]{1,3}|[^\sA-Za-z0-9]")


def pack_literals(value):
    if ALIAS in value or LITERAL.search(value):
        return value
    windows = []
    for line in value.split("\n"):
        for match in re.finditer(r"\S+", line):
            i = match.start()
            if len(line) - i < 16:
                break
            windows.append(line[i : i + WINDOW])
            if len(windows) == MAX_WINDOWS:
                break
        if len(windows) == MAX_WINDOWS:
            break
    windows.sort()
    votes = {}
    for left, right in zip(windows, windows[1:]):
        if left[:16] != right[:16]:
            continue
        n = 16
        while n < min(len(left), len(right)) and left[n] == right[n]:
            n += 1
        # Keep variable word endings in the body, including changing digits.
        if n < len(left) or n < len(right) or n == WINDOW:
            while n and (left[n - 1].isalnum() or left[n - 1] == "_"):
                n -= 1
        key = left[:n].rstrip()
        if len(key) >= 16:
            votes[key] = votes.get(key, 0) + 1

    body = value
    labels = []
    lookup = {}
    for key in sorted(votes, key=lambda k: (len(k) - 3) * votes[k], reverse=True)[:64]:
        if ALERT.search(key) or "]" in key or "@" in key:
            continue
        copies = body.count(key)
        # A conservative proxy for token gain, in addition to the byte test.
        # Avoid compressing e.g. a single long word or indentation.
        if copies < 3 or (len(PIECES.findall(key)) - 3) * (copies - 1) < 30:
            continue
        alias = "@" + "ABCDEFGH"[len(labels)] + ":"
        label = f"{TAG}literal {alias} = {key}]\n"
        if (len(key) - len(alias)) * copies - len(label) < 96:
            continue
        lookup[alias] = key
        labels.append(label)
        body = body.replace(key, alias)
        if len(labels) == 8:
            break
    if not labels:
        return value
    # An alias suffix might itself participate in the next substitution.
    # Check the single-pass inverse, including boundary interactions.
    if LITERAL.sub(lambda m: lookup.get(m[0], ""), body) != value:
        return value
    return "".join(labels) + body


def compact(value, *, defer_literals=False):
    if not isinstance(value, str) or len(value) < 1024:
        return value
    if (
        TAG in value
        or re.match(r"\[read ?\d+(?: dict ?\d+)?\]", value)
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
        # Keep the original threshold for plain single-row runs.
        if (
            best is value
            and not (defer_literals and before <= 65536 and len(rows) <= 8192)
            and before <= 131072
            and len(set(rows)) > 1
        ):
            candidate = pack_literals(value)
            n = len(candidate.encode())
            if before - n >= 128 and n * 20 <= before * 19:
                best = candidate
    if best != value and "[tuh:lines " in best and label_style() in (11, 12):
        return re.sub(r"(?m)^\[tuh:lines (\d+-\d+) width (\d+) (tab|:|-)\]$",
                      r"[tuh:L\1 w\2 \3]", best)
    return best


# Cross-read reuse is deliberately stateless. Read a bounded suffix of the
# client's own visible transcript. Never index raw command events, prompts,
# hidden JS values, model reasoning, or a second session's files.
SESSION_LIMIT = 16 * 1024 * 1024
SESSION_ID = r"[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}"
ROLLOUT = re.compile(
    rf"rollout-(\d{{4}})-(\d\d)-(\d\d)T\d\d-\d\d-\d\d-({SESSION_ID})\.jsonl"
)
NOTICE = re.compile(
    r"\b(?:errors?|warn(?:ings?)?|failed|failure|fatal|traceback|panic|denied|exception)\b"
    r"|…\d+ tokens truncated…|^Total output lines:",
    re.I,
)
OFF = "--no-session-reuse"


def profile_root():
    from pathlib import Path

    return Path(__file__).resolve().parent.parent


def rollout_path(name):
    match = ROLLOUT.fullmatch(name)
    if match:
        return profile_root() / "sessions" / match[1] / match[2] / match[3] / name
    return None


def transcript(client, event):
    session = event.get("session_id")
    raw = event.get("transcript_path")
    if (
        not isinstance(event.get("tool_use_id"), str)
        or not event["tool_use_id"]
        or not isinstance(session, str)
        or not re.fullmatch(SESSION_ID, session)
        or not isinstance(raw, str)
        or not raw
        or len(raw) > 4096
        or event.get("agent_id")
        or event.get("agent_type")
    ):
        return None
    # Most events lack usable history. Avoid loading pathlib for those.
    from pathlib import Path

    path = Path(raw)
    if client == "codex":
        if (
            path.name.endswith("-" + session + ".jsonl")
            and rollout_path(path.name) == path
        ):
            return path
    if client == "claude" and path.name == session + ".jsonl":
        if (
            path.parent.parent == profile_root() / "projects"
            and path.parent.name not in ("", ".", "..")
        ):
            return path
    return None


def recent_records(path):
    """Read only regular files in this profile. No writes, no path search."""
    if path is None or path.resolve(strict=True) != path:
        return
    flags = (
        os.O_RDONLY
        | getattr(os, "O_NOFOLLOW", 0)
        | getattr(os, "O_NONBLOCK", 0)
        | getattr(os, "O_BINARY", 0)
    )
    with os.fdopen(os.open(path, flags), "rb") as stream:
        info = os.fstat(stream.fileno())
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_nlink != 1
            or (hasattr(os, "getuid") and info.st_uid != os.getuid())
        ):
            return
        end = info.st_size
        floor = max(0, end - SESSION_LIMIT)
        fragments = []
        # Work backwards in chunks. A large raw command record or image can
        # separate two adjacent displays by several MiB. Stop as soon as the
        # caller has the requested history. Never decode a partial record.
        while end > floor:
            size = min(128 * 1024, end - floor)
            stream.seek(end - size)
            data = stream.read(size)
            if len(data) != size or (end == info.st_size and not data.endswith(b"\n")):
                raise ValueError("Incomplete transcript")
            end -= size
            pieces = data.split(b"\n")
            last = pieces.pop()
            fragments.append(last)
            if not pieces:
                continue
            yield b"".join(reversed(fragments))
            fragments = [pieces[0]]
            yield from reversed(pieces[1:])
        if not floor and fragments:
            yield b"".join(reversed(fragments))


def visible_parts(client, record, session, current):
    """None denotes a reset. Empty lists are not tool outputs."""
    kind = record.get("type")
    if kind in ("compacted", "summary") or record.get("subtype") == "compact_boundary":
        return None
    if client == "claude":
        if record.get("sessionId", session) != session or record.get(
            "isCompactSummary"
        ):
            return None
        if kind != "user" or record.get("isSidechain") or record.get("isMeta"):
            return []
        blocks = record.get("message", {}).get("content")
        if not isinstance(blocks, list):
            return []
        results = [
            b
            for b in blocks
            if isinstance(b, dict)
            and b.get("type") == "tool_result"
            and b.get("tool_use_id")
            and b["tool_use_id"] != current
        ]
        if not results:
            return []
        if (
            len(results) != 1
            or results[0].get("is_error")
            or record.get("sessionId") != session
        ):
            return [None]
        return [results[0].get("content")]
    p = record.get("payload") or {}
    if kind == "session_meta":
        return None
    if kind == "event_msg" and p.get("type") in (
        "context_compacted",
        "thread_rolled_back",
    ):
        return None
    if kind != "response_item" or not p.get("call_id") or p.get("call_id") == current:
        return []
    out = p.get("output")
    if p.get("type") == "function_call_output":
        if isinstance(out, str) and "\nProcess exited with code 0\n" in out[:250]:
            return [out.partition("\nOutput:\n")[2]]
        return [None]
    if p.get("type") == "custom_tool_call_output":
        if not isinstance(out, list) or not out or not isinstance(out[0], dict):
            return [None]
        if not str(out[0].get("text", "")).startswith("Script completed"):
            return [None]
        return [
            part.get("text")
            if isinstance(part, dict) and part.get("type") == "input_text"
            else None
            for part in out[1:]
        ] or [None]
    return []


def history(client, path, current):
    session = path.stem[-36:]
    distance = used = 0
    decode = json.JSONDecoder().decode
    for line in recent_records(path):
        if not line:
            continue
        if (
            client == "codex"
            and len(line) > 262144
            and re.match(
                rb'^\{"timestamp":"[^"]{1,64}","type":"(?:event_msg|response_item)","payload":\{"type":"(?:item_completed|message)"[,}]',
                line,
            )
        ):
            continue
        # Only this literal prefix unambiguously selects UTF-8.
        record = (decode(line.decode("utf-8", "surrogatepass"))
                  if line[:2] == b'{"' else json.loads(line))
        parts = visible_parts(client, record, session, current)
        if parts is None:
            return
        if not parts:
            continue
        distance += 1
        if distance > 32:
            return
        for part, body in enumerate(parts, 1):
            if (
                not isinstance(body, str)
                or len(body) > 65536
                or "\0" in body
                or "\x1b" in body
            ):
                continue
            used += len(body)
            if used > 393216:
                return
            yield distance, part, body


def label_style():
    # This hook is also distributed as a standalone script under python -I.
    if os.environ.get("DOBI_SAVE_AUTO") == "0":
        return 0
    try:
        from pathlib import Path

        path = Path(__file__).with_name("prompt-auto.json")
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 8192:
            return 0
        data = json.loads(path.read_bytes())
        style = data.get("labels") if isinstance(data, dict) and data.get("version") == 1 else 0
        return style if type(style) is int and style in (1, 2, 11, 12) else 0
    except (OSError, ValueError, RecursionError):
        return 0


def replace_visible(value, prior):
    """Match complete rows against earlier displayed text, never across gaps."""
    rows = value.split("\n")
    if len(rows) > 8192:
        return value
    limit = len(rows) - int(value.endswith("\n"))
    wanted = {s for s in rows if s.strip() and not NOTICE.search(s)}
    if not wanted:
        return value
    index = {}
    stored = 0
    for back, part, body in prior:
        # A final newline terminates a line. It is not another source row.
        lines = body.removesuffix("\n").split("\n")
        for j, row in enumerate(lines):
            if row not in wanted:
                continue
            entries = index.setdefault(row, [])
            if len(entries) < 6:
                entries.append((back, part, lines, j))
                stored += 1
        if stored >= 24000:
            break
    if not index:
        return value
    result = []
    style = label_style()
    budget = 120000
    i = 0
    while i < len(rows):
        best = 0
        if budget > 0:
            for back, part, source, j in index.get(rows[i], ()):
                n = size = 0
                while (
                    budget > 0
                    and i + n < limit
                    and j + n < len(source)
                    and rows[i + n] == source[j + n]
                    and not NOTICE.search(rows[i + n])
                ):
                    budget -= 1
                    size += len(rows[i + n]) + 1
                    n += 1
                if n > best and size >= 160:
                    best = n
                    unit = "result" if back == 1 else "results"
                    if style in (1, 11):
                        label = f"{TAG}back{back} part{part} L{j + 1}-{j + n}]"
                    elif style in (2, 12):
                        label = f"{TAG}{back} back, part {part}, lines {j + 1}-{j + n}]"
                    else:
                        label = f"{TAG}same as {back} {unit} back, part {part} lines {j + 1}-{j + n}]"
        if best:
            result.append(label)
            i += best
        else:
            result.append(rows[i])
            i += 1
    return "\n".join(result)


def session_compact(value, client, event=None, *, rollout=None):
    """Session references must beat the best self-contained representation."""
    base = compact(value)
    if (
        not isinstance(value, str)
        or not 512 <= len(value) <= 65536
        or TAG in value
        or re.search(r"[\x00-\x08\x0b-\x1f\x7f]", value)
        or value.lstrip().startswith(GUARDS + ("[",))
        or "\ndiff --git " in value
        or "\n@@ " in value
    ):
        return base
    try:
        event = event or {}
        path = rollout_path(rollout) if rollout else transcript(client, event)
        if not path:
            return base
        candidate = replace_visible(
            value, history(client, path, event.get("tool_use_id"))
        )
        size = len(candidate.encode())
        before = len(base.encode())
        if before - size >= 128 and 20 * size <= 19 * before:
            return candidate
    except (
        OSError,
        ValueError,
        TypeError,
        RecursionError,
        RuntimeError,
        AttributeError,
        OverflowError,
    ):
        pass
    return base


def handle(client, event, skip_commands=(), *, reuse=True, transform=None):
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

    nested = client == "codex" and str(event.get("tool_use_id", "")).startswith("exec-")

    def output(value):
        if transform is not None:
            return transform(value)
        if reuse and not nested:
            return session_compact(value, client, event)
        display = nested and os.environ.get("TOKEN_USE_HARNESS_DISPLAY") == "1"
        return compact(value, defer_literals=display)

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
                "stdout": output(response["stdout"])
                if not response["stderr"] and response.get("exit_code", 0) == 0
                else compact(response["stdout"]),
                "stderr": compact(response["stderr"]),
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
            k: (
                output(v)
                if k != "stderr"
                and response["exit_code"] == 0
                and not response.get("stderr")
                else compact(v)
            )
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
        text = output(response)
        if text == response:
            return None
        text = "[tuh:compact lookup, exit status unavailable]\n" + text
    else:
        return None
    # Leave large replacements to the client's normal output handling.
    if len(text.encode()) > CODEX_REPLY_BYTES:
        return None
    return {"continue": False, "stopReason": text}


def main():
    try:
        data = sys.stdin.buffer.read(MAX_EVENT + 1)
        if len(sys.argv) < 2 or len(data) > MAX_EVENT:
            return
        result = handle(
            sys.argv[1], json.loads(data), sys.argv[3:], reuse=OFF not in sys.argv[3:]
        )
        if result:
            print(json.dumps(result, allow_nan=False))
    except (ValueError, TypeError, RecursionError, OSError):
        # An unrecognised event should pass through with its original output.
        return


if __name__ == "__main__":
    main()
