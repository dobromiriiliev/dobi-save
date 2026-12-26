"""A small, deliberately literal baseline for context selection."""


def excerpt(text, terms, *, radius=1, limit_bytes=4096):
    """Return numbered windows in source order. Never silently cut a match."""
    if not isinstance(text, str) or "\x00" in text:
        raise ValueError("expected plain text")
    if (
        type(radius) is not int
        or radius < 0
        or type(limit_bytes) is not int
        or limit_bytes < 1
    ):
        raise ValueError("radius must be nonnegative and byte limit positive")
    if isinstance(terms, str):
        raise ValueError("supply a list of terms")
    terms = list(terms)
    if not terms or any(not isinstance(t, str) or not t.strip() for t in terms):
        raise ValueError("supply nonempty literal terms")
    words = [t.casefold() for t in terms]
    lines = text.splitlines()
    windows = []
    for i, line in enumerate(lines):
        folded = line.casefold()
        if any(w in folded for w in words):
            start, end = max(i - radius, 0), min(i + radius + 1, len(lines))
            if windows and start <= windows[-1][1]:
                windows[-1] = (windows[-1][0], end)
            else:
                windows.append((start, end))
    if not windows:
        raise ValueError("no match, try a different term or inspect the source")
    output, previous = [], 0
    for start, end in windows:
        if start > previous:
            output.append(f"[omitted {previous + 1}-{start}]")
        output.extend(f"{i + 1}: {lines[i]}" for i in range(start, end))
        previous = end
    if previous < len(lines):
        output.append(f"[omitted {previous + 1}-{len(lines)}]")
    result = "\n".join(output) + "\n"
    if len(result.encode("utf-8")) > limit_bytes:
        raise ValueError(
            "all matching windows exceed the byte limit, narrow the query or raise it"
        )
    return result
