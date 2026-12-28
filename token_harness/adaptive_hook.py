"""Installed in place of the ordinary entry point, after the standalone filter."""

import json
import os
import re
import sys


def adaptive_result(event, client, skips, filter_event, off):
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
    if not isinstance(raw, str) or not 1024 <= len(raw) <= 65536 or not raw.isascii():
        return
    reply = filter_event(client, event, skips, reuse=off not in skips)
    if not reply:
        return
    # Conservative ASCII estimate including the complete JSON envelope.
    lower = len(re.findall(r"(?:^|\s)[A-Za-z0-9]+", raw))
    upper = len(json.dumps(reply, allow_nan=False)) + 8
    if lower - upper >= 96 and upper * 5 <= lower * 4:
        return reply


if __name__ == "__main__":
    try:
        data = sys.stdin.buffer.read(MAX_EVENT + 1)  # noqa: F821
        if len(data) <= MAX_EVENT:  # noqa: F821
            reply = adaptive_result(json.loads(data), sys.argv[1], sys.argv[3:],
                                    handle, OFF)  # noqa: F821
            if reply:
                print(json.dumps(reply, allow_nan=False))
    except (ValueError, TypeError, KeyError, IndexError, OSError, RecursionError):
        pass
