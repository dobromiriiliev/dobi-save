"""Offline o200k_base for isolated -I -S hooks. No external imports or fetches."""

import os
import re


def offline_count():
    # The installer embeds this module in a fresh process for every event.
    # Load optional dependencies only after the filter has found a candidate.
    from pathlib import Path

    cache = os.getenv("TIKTOKEN_CACHE_DIR") or os.getenv("DATA_GYM_CACHE_DIR")
    if not cache:
        import tempfile

        cache = Path(tempfile.gettempdir()) / "data-gym-cache"
    path = Path(cache) / "fb374d419588a4632f3f557e76b4b70aebbca790"
    if not path.is_absolute() or not path.is_file() or path.stat().st_size != 3613922:
        raise ValueError("Missing o200k_base cache")
    import hashlib

    with path.open("rb") as stream:
        raw = stream.read(3613923)
    if hashlib.sha256(raw).hexdigest() != "446a9538cb6c348e3516120d7c08b09f57c36495e2acfffe59a5bf8b0cfb1a2d":
        raise ValueError("Unexpected o200k_base ranks")
    from binascii import a2b_base64
    import unicodedata

    # The digest pins the exact single-space format. Decode directly from
    # bytes, avoiding wrapper conversions for all 199,998 entries.
    ranks = {
        a2b_base64(line.partition(b" ")[0]): i
        for i, line in enumerate(raw.splitlines())
    }
    memo = {}

    def size(word):
        if word in memo:
            return memo[word]
        data = word.encode()
        if len(data) > 2048:
            raise ValueError("Oversized piece")
        if data in ranks:
            return 1
        parts = [data[i:i + 1] for i in range(len(data))]
        scores = [ranks.get(a + b, 200000) for a, b in zip(parts, parts[1:])]
        while scores:
            low = min(scores)
            if low == 200000:
                break
            at = scores.index(low)
            parts[at:at+2] = [parts[at] + parts[at+1]]
            scores.pop(at)
            for j in (at-1, at):
                if 0 <= j < len(scores):
                    scores[j] = ranks.get(parts[j] + parts[j+1], 200000)
        memo[word] = len(parts)
        return len(parts)

    def count(text):
        # Build character classes from just this string. Python re lacks \p{...}.
        chars = set(text)
        def group(*cats):
            return "".join(re.escape(c) for c in sorted(chars)
                           if unicodedata.category(c).startswith(cats)) or r"\U0010ffff"
        upper = group("Lu", "Lt", "Lm", "Lo", "M")
        lower = group("Ll", "Lm", "Lo", "M")
        nums = group("N")
        all_ln = group("L", "N")
        prefix = rf"[^\r\n{all_ln}]?"
        tail = r"(?i:'s|'t|'re|'ve|'m|'ll|'d)?"
        pattern = (rf"{prefix}[{upper}]*[{lower}]+{tail}|{prefix}[{upper}]+[{lower}]*{tail}"
                   rf"|[{nums}]{{1,3}}| ?[^\s{all_ln}]+[\r\n/]*|\s*[\r\n]+|\s+(?!\S)|\s+")
        return sum(size(m[0]) for m in re.finditer(pattern, text))
    return count
