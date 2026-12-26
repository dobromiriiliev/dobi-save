"""Convert final request counters into one disjoint set of token counts."""

import re

FIELDS = ("fresh", "writes", "reads", "output")


def label(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", value):
        raise ValueError(
            "use an opaque ID of 1–80 letters, digits, dashes or underscores"
        )
    return value


def count(value):
    if type(value) is not int or not 0 <= value < 2**53:
        raise ValueError("expected a nonnegative integer below 2**53")
    return value


def _get(data, key):
    if not isinstance(data, dict) or key not in data:
        raise ValueError(f"missing {key}")
    return data[key]


def request(rid, *, fresh, writes, reads, output):
    """One final usage event. All four token fields must be known."""
    return dict(
        id=label(rid),
        fresh=count(fresh),
        writes=count(writes),
        reads=count(reads),
        output=count(output),
    )


def openai(rid, usage):
    """Responses API usage with cache reads and writes inside input_tokens."""
    details = _get(usage, "input_tokens_details")
    reads = count(_get(details, "cached_tokens"))
    # A schema without separate writes leaves them in the fresh bucket.
    writes = count(details.get("cache_write_tokens", 0))
    total_input = count(_get(usage, "input_tokens"))
    output = count(_get(usage, "output_tokens"))
    if "total_tokens" in usage and count(usage["total_tokens"]) != total_input + output:
        raise ValueError("total_tokens does not match input plus output")
    if reads + writes > total_input:
        raise ValueError("cache reads and writes exceed input")
    return request(
        rid,
        fresh=total_input - reads - writes,
        writes=writes,
        reads=reads,
        output=output,
    )


def anthropic(rid, usage):
    """Messages usage with fresh input, cache creation and cache reads separate."""
    return request(
        rid,
        fresh=_get(usage, "input_tokens"),
        writes=_get(usage, "cache_creation_input_tokens"),
        reads=_get(usage, "cache_read_input_tokens"),
        output=_get(usage, "output_tokens"),
    )
