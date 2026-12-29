"""Measure a saved MCP tools/list page locally, without loading any servers."""

import json
import os
import re
from collections import Counter
from pathlib import Path

from .offline import offline_count


MAX_BYTES = 2 * 1024 * 1024
SCOPE = "Compact tools array only. Excludes client formatting and discovery costs."


def _unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate JSON key")
    return result


def _compact(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":"))


def _read(path):
    if not path.is_file():
        raise ValueError("expected a local tools/list JSON file")
    with path.open("rb") as stream:
        data = stream.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("tools/list snapshot exceeds 2 MiB")
    try:
        page = json.loads(data.decode("utf-8"), object_pairs_hook=_unique)
        if isinstance(page, dict):
            page = page.get("result", page)
        tools = page.get("tools") if isinstance(page, dict) else None
        if not isinstance(tools, list) or len(tools) > 4096:
            raise ValueError
        names = set()
        for tool in tools:
            if not isinstance(tool, dict):
                raise ValueError
            name = tool.get("name")
            if (
                not isinstance(name, str)
                or not re.fullmatch(r"[a-zA-Z0-9_.-]{1,128}", name)
                or name in names
                or not isinstance(tool.get("inputSchema"), dict)
                or not isinstance(tool.get("description", ""), str)
            ):
                raise ValueError
            names.add(name)
        _compact(tools).encode("utf-8")
    except (ValueError, RecursionError):
        raise ValueError(
            "expected valid tools/list JSON with up to 4096 unique tool names "
            "(1-128 ASCII letters, digits, ., _ or -) and inputSchema objects"
        ) from None
    return tools, bool(page.get("nextCursor"))


def _normalized(text):
    return " ".join(text.casefold().split()).rstrip(".")


def measure(path, keep=(), top=10, export=None):
    if not 1 <= top <= 4096:
        raise ValueError("--top must be between 1 and 4096")
    tools, more = _read(path)
    requested = set(keep)
    if requested.difference(tool["name"] for tool in tools):
        raise ValueError("--keep names must appear in this snapshot")
    descriptions = [_normalized(t.get("description", "")) for t in tools]
    frequency = Counter(descriptions)
    rows = []
    definitions = []
    retained = []
    for tool, description in zip(tools, descriptions):
        name = tool["name"]
        flags = []
        if description and frequency[description] > 1:
            flags.append("duplicate_description")
        if description and description == _normalized(re.sub(r"[_.-]+", " ", name)):
            flags.append("restates_name")
        definition = _compact(tool)
        definitions.append(definition)
        selected = not requested or name in requested
        if selected:
            retained.append(definition)
        rows.append(dict(name=name, kept=selected, flags=flags))

    # Count both entire arrays independently. Token boundaries can cross commas.
    before = "[" + ",".join(definitions) + "]"
    after = "[" + ",".join(retained) + "]"
    try:
        count = offline_count()
        total, kept = count(before), count(after)
        sizes = [count(text) for text in definitions]
        unit = "o200k_base tokens"
    except (OSError, ValueError, re.error, RecursionError):
        total, kept = len(before.encode()), len(after.encode())
        sizes = [len(text.encode()) for text in definitions]
        unit = "UTF-8 bytes only"
    for row, size in zip(rows, sizes):
        row["size"] = size
    rows.sort(key=lambda row: (-row["size"], row["name"]))
    if export is not None:
        if more or not requested:
            raise ValueError("--export needs --keep and a complete catalog")
        # The model-facing subset includes the original field values and
        # constraints. No edits to the source, permission checks or servers.
        payload = ('{"tools":' + after + '}\n').encode()
        with os.fdopen(os.open(export, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as stream:
            stream.write(payload)
    return {
        "scope": SCOPE,
        "more_pages": more,
        "unit": unit,
        "tools": len(tools),
        "deferred": len(tools) - len(retained),
        "before": total,
        "after": kept,
        "estimated_savings": total - kept,
        "flagged_tools": sum(bool(row["flags"]) for row in rows),
        "largest": rows[:top],
    }


def run(args):
    report = measure(args.snapshot, args.keep, args.top, args.export)
    if args.json:
        print(json.dumps(report, separators=(",", ":")))
        return 0
    print(SCOPE)
    if report["more_pages"]:
        print("Partial inventory (nextCursor present).")
    print(
        f"{report['tools']} tools, {report['deferred']} deferred, "
        f"{report['flagged_tools']} flagged. {report['unit']}"
    )
    print(
        f"{report['before']} -> {report['after']} "
        f"(estimated savings {report['estimated_savings']})"
    )
    for row in report["largest"]:
        status = "keep" if row["kept"] else "defer"
        print(f"{row['size']:>8} {status:5} {row['name']}", *row["flags"])
    return 0


def add_commands(commands):
    parser = commands.add_parser(
        "mcp-meter", help="measure a saved MCP tools/list page offline"
    )
    parser.add_argument("snapshot", type=Path, help="local JSON file up to 2 MiB")
    parser.add_argument(
        "--keep",
        action="append",
        default=[],
        metavar="NAME",
        help="model keeping only named tools (repeatable, default keep all)",
    )
    parser.add_argument(
        "--export", type=Path, metavar="NEW_JSON",
        help="save selected definitions including their metadata to a new private file",
    )
    parser.add_argument("--top", type=int, default=10, help="largest tools to show")
    parser.add_argument("--json", action="store_true")
    parser.set_defaults(handler=run)
