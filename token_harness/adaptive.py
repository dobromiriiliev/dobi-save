"""Single-event output selection. Never sends prompts, starts a model or reads history."""

import hashlib
import json
import os
from pathlib import Path
import sys
from . import hook

EXCLUDE = ("lens-read", "read-excerpts", "token-lens")
FIELDS = ("output", "stdout", "stderr", "aggregated_output")
MAX_BYTES = 65536
MIN_SAVING = 96


def counter(client, tokenizer=None):
    """Local, untruncated encodings only. Run in a disposable hook process."""
    if client == "codex" and tokenizer is None:
        import tiktoken
        import tiktoken.load

        def offline(*args, **kwargs):
            raise FileNotFoundError(
                "Pre-cache o200k_base before enabling adaptive mode"
            )

        # The stock loader verifies the cached ranks against a pinned hash.
        # A cache miss must never cause a network request from a hook.
        previous = tiktoken.load.read_file
        try:
            tiktoken.load.read_file = offline
            enc = tiktoken.get_encoding("o200k_base")
        finally:
            tiktoken.load.read_file = previous
        return lambda text: len(enc.encode_ordinary(text))
    if client == "claude" and tokenizer:
        from tokenizers import Tokenizer

        path = Path(tokenizer)
        if (
            not path.is_absolute()
            or not path.is_file()
            or path.stat().st_size > 64000000
        ):
            raise ValueError("Expected a local tokenizer file")
        raw = path.read_bytes()
        if (
            path.name.startswith("sha256-")
            and path.name != "sha256-" + hashlib.sha256(raw).hexdigest()
        ):
            raise ValueError("Unexpected tokenizer contents")
        enc = Tokenizer.from_buffer(raw)
        enc.no_truncation()
        enc.no_padding()
        return lambda text: len(enc.encode(text, add_special_tokens=False).ids)
    raise ValueError("No local tokenizer specified")


def dump(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def select(client, event, load, skips=EXCLUDE):
    """Compare the original with a conservative upper estimate including hook framing."""
    if client not in ("codex", "claude") or not isinstance(event, dict):
        return
    if os.environ.get("DOBI_SAVE_ADAPTIVE") == "0" or os.environ.get(
        "TOKEN_USE_HARNESS_RAW"
    ):
        return
    if event.get("agent_id") or event.get("subagent_id"):
        return
    response = event.get("tool_response")
    if isinstance(response, dict):
        if response.get("exit_code", 0) != 0 or response.get("stderr"):
            return
        parts = [response[k] for k in FIELDS if response.get(k)]
        if len(parts) != 1 or not isinstance(parts[0], str):
            return
        original = parts[0]
    elif client == "codex" and isinstance(response, str):
        original = response
    else:
        return
    if not 1024 <= len(original) <= MAX_BYTES or len(original.encode()) > MAX_BYTES:
        return
    result = hook.handle(client, event, skips, reuse=False)
    if not result:
        return
    if client == "claude":
        replacement = result["hookSpecificOutput"]["updatedToolOutput"]["stdout"]
    else:
        replacement = result["stopReason"]
    if not replacement or replacement == original:
        return
    count = load()
    before = min(count(original), count(dump(response)))
    after = max(count(replacement), count(dump(result)))
    if before - after >= MIN_SAVING and after * 5 <= before * 4:
        return result


def main(argv):
    try:
        if len(argv) not in (1, 2, 3):
            return
        raw = sys.stdin.buffer.read(hook.MAX_EVENT + 1)
        if len(raw) > hook.MAX_EVENT:
            return
        event = json.loads(raw)
        if len(argv) == 3:
            if argv[0] != "claude" or os.getenv("DOBI_SAVE_ADAPTIVE") == "0" or os.getenv("TOKEN_USE_HARNESS_RAW"):
                return
            from .integer_check import check
            checked = check(event, argv[2])
            if checked:
                print(dump(checked))
                return
        from .adaptive_hook import adaptive_result
        result = adaptive_result(event, argv[0], EXCLUDE, hook.handle, hook.OFF,
                                 lambda: counter(*argv[:2]))
        if result:
            print(dump(result))
    except Exception:
        # No change on a malformed event, tokenizer failure or missing dependency.
        return
