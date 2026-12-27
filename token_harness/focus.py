"""Explicit extraction for disposable plain-text background notes."""

import re
import sys
from collections import Counter
from math import log
from pathlib import Path

# Conservative hints, not a parser. Keep the entire matching paragraph.
_PROTECT = re.compile(
    r"""[\d_`"“”‘’'<>={}\[\]/\\]|^[ \t]*[#$]|~~~"""
    r"|\b(?:must|shall|never|only|require[ds]?|without|cannot|except|unless|not|"
    r"no|always|avoid|stop|errors?|fatal|denied|warnings?|fail(?:ed|ure)?|panic|traceback)\b",
    re.I | re.M,
)
_WORD = re.compile(r"\w+")
_MAX_BYTES = 2 * 1024 * 1024


def _paragraphs(text):
    start = 0
    fence = ""
    lines = text.splitlines(keepends=True)
    for index, line in enumerate(lines):
        stripped = line.strip()
        if fence:
            if len(stripped) >= len(fence) and not stripped.strip(fence[0]):
                fence = ""
        elif match := re.match(r"`{3,}|~{3,}", stripped):
            fence = match.group()
        elif not stripped:
            yield start, index, "".join(lines[start : index + 1])
            start = index + 1
    if start < len(lines):
        yield start, len(lines) - 1, "".join(lines[start:])


def focus(text, query, *, keep=(), limit_bytes=4096):
    """Select verbatim blocks and mark skipped intervals by line number."""
    if not isinstance(text, str) or "\0" in text or len(text.encode()) > _MAX_BYTES:
        raise ValueError("use a UTF-8 plain text file up to 2 MiB")
    if type(limit_bytes) is not int or limit_bytes < 1:
        raise ValueError("expected a positive byte limit")
    words = set(_WORD.findall(query.casefold()))
    if not words or len(words) > 64:
        raise ValueError("choose 1–64 search words")
    if isinstance(keep, str) or len(keep) > 64 or any(not s.strip() for s in keep):
        raise ValueError("use up to 64 nonempty exact phrases")
    blocks = list(_paragraphs(text))
    if len(blocks) > 8192:
        raise ValueError("split notes longer than 8,192 paragraphs")
    terms = []
    counts = Counter()
    chosen, found = set(), set()
    for i, (_, _, block) in enumerate(blocks):
        hits = words.intersection(_WORD.findall(block.casefold()))
        counts.update(hits)
        terms.append(hits)
        pins = {s for s in keep if s in block}
        if pins or _PROTECT.search(block):
            chosen.add(i)
        found.update(pins)
    if found != set(keep):
        raise ValueError("a required phrase was absent or spanned paragraphs")
    if not counts:
        raise ValueError("no matching paragraph, try another query")

    def render(ids):
        chunks = []
        start = 0
        for i in sorted(ids):
            first, last, block = blocks[i]
            if first > start:
                chunks.append(f"[omitted {start + 1}-{first}]\n")
            chunks.append(block)
            start = last + 1
        if start <= blocks[-1][1]:
            chunks.append(f"[omitted {start + 1}-{blocks[-1][1] + 1}]\n")
        return "".join(chunks)

    if len(text.encode()) <= limit_bytes:
        return text
    # Reserve space for protected evidence first. Prefer more query terms,
    # then uncommon ones. Charge all gap markers against the same budget.
    result = render(chosen)
    if len(result.encode()) > limit_bytes:
        raise ValueError("protected paragraphs exceed the budget, raise --limit-bytes")
    weights = {w: log(1 + len(blocks) / n) for w, n in counts.items()}
    ranked = sorted(
        (i for i, hits in enumerate(terms) if hits and i not in chosen),
        key=lambda i: (-len(terms[i]), -sum(weights[w] for w in sorted(terms[i])), i),
    )
    seen = {blocks[i][2].strip() for i in chosen}
    for i in ranked[:128]:
        key = blocks[i][2].strip()
        if key in seen:
            continue
        candidate = render(chosen | {i})
        if len(candidate.encode()) <= limit_bytes:
            chosen.add(i)
            seen.add(key)
            result = candidate
    if not any(terms[i] for i in chosen):
        raise ValueError("no relevant paragraph fits, raise --limit-bytes")
    return result


def _run(args):
    with args.file.open("rb") as stream:
        data = stream.read(_MAX_BYTES + 1)
    result = focus(
        data.decode("utf-8"), args.query, keep=args.keep, limit_bytes=args.limit_bytes
    )
    sys.stdout.buffer.write(result.encode("utf-8"))
    return 0


def add_commands(subparsers):
    parser = subparsers.add_parser(
        "focus", help="select paragraphs from disposable background notes"
    )
    parser.add_argument("file", type=Path)
    parser.add_argument("--query", required=True)
    parser.add_argument(
        "--keep", action="append", default=[], help="pin an exact phrase"
    )
    parser.add_argument("--limit-bytes", type=int, default=4096)
    parser.set_defaults(handler=_run)
