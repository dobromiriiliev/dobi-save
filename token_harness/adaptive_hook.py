"""Installed in place of the ordinary entry point, after the standalone filter."""

import json
import os
import re
import sys

if __package__:
    from .offline import offline_count
    from . import hook as filters
else:
    filters = sys.modules[__name__]


def alternatives(value, client, event, reuse):
    # Every candidate starts from the same input. Never stack two formats.
    if (filters.TAG in value or re.search(r"[\x00-\x08\x0b-\x1f\x7f]", value)
            or value.lstrip().startswith(filters.GUARDS + ("[",))
            or "\ndiff --git " in value or "\n@@ " in value):
        return
    rows = value.removesuffix("\n").split("\n")
    if len(rows) > 8192:
        return
    ending = "\n" if value.endswith("\n") else ""
    yield "\n".join(filters.pack_blocks(rows)) + ending
    yield "\n".join(filters.pack_numbers(rows)) + ending
    yield filters.pack_path(value)
    yield "\n".join(filters.pack_excerpts(rows)) + ending
    yield filters.pack_literals(value)
    if reuse:
        path = filters.transcript(client, event)
        if path:
            yield filters.replace_visible(value, filters.history(client, path, event.get("tool_use_id")))


def dump(value):
    return json.dumps(value, allow_nan=False, ensure_ascii=False, separators=(",", ":"))



def adaptive_result(event, client, skips, filter_event, off, load=offline_count):
    if (not isinstance(event, dict) or os.getenv("DOBI_SAVE_ADAPTIVE") == "0"
            or os.getenv("TOKEN_USE_HARNESS_RAW") or event.get("agent_id")
            or event.get("subagent_id")):
        return
    if client == "codex" and str(event.get("tool_use_id", "")).startswith("exec-"):
        return  # Only the JS display adapter owns nested reads.
    response = event.get("tool_response")
    if isinstance(response, dict):
        if response.get("exit_code", 0) != 0 or response.get("stderr"):
            return
        streams = [response[k] for k in ("stdout", "output", "aggregated_output") if response.get(k)]
        if len(streams) != 1:
            return
        raw = streams[0]
    elif client == "codex":
        raw = response
    else:
        return
    if not isinstance(raw, str) or not 64 <= len(raw) <= 65536:
        return
    skips = (*skips, "lens-read", "read-excerpts", "token-lens")
    reuse = off not in skips

    def render(transform):
        return filter_event(client, event, skips, reuse=reuse, transform=transform)

    # Validate the event, command, Lens exclusions and client flags first.
    choices = {}
    def collect(value):
        if value == raw:
            for variant in alternatives(raw, client, event, reuse):
                if variant and variant != raw:
                    choices[variant] = None
        return value

    render(collect)
    if not choices:
        return
    # Every wrapper adds bytes. Avoid the cold vocabulary load only
    # when every possible Codex response already exceeds the limit.
    if (client == "codex" and filter_event is filters.handle and
            all(len(v) > filters.CODEX_REPLY_BYTES for v in choices)):
        return
    try:
        count = load()
        before = count(raw)
        best = before
        winner = None
        for value in choices:
            if count(value) >= before:
                continue
            reply = render(lambda _: value)
            if reply:
                cost = count(dump(reply))
                if cost < best:
                    best, winner = cost, reply
        return winner
    except (OSError, ValueError, ImportError):
        return


if __name__ == "__main__":
    try:
        data = sys.stdin.buffer.read(MAX_EVENT + 1)  # noqa: F821
        if len(data) <= MAX_EVENT:  # noqa: F821
            reply = adaptive_result(json.loads(data), sys.argv[1], sys.argv[3:],
                                    handle, OFF)  # noqa: F821
            if reply:
                print(dump(reply))
    except (ValueError, TypeError, KeyError, IndexError, OSError, RecursionError, AttributeError):
        pass
