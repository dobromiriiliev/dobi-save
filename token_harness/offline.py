"""Offline o200k_base for isolated -I -S hooks. No external imports or fetches."""

import os
import re


INDEX_NAME = "o200k-v1.bin"
INDEX_SIZE = 4294814
INDEX_SHA = "124db03ad8e0d54dad22a3a2bb13d40cf38b687f03dca91a0f7b7df6aa5c2238"
_SLOT_COUNT = 1 << 19


def _verified_vocab():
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
    return raw


def build_rank_index():
    """Installer only. The index contains public vocabulary bytes and ranks."""
    import hashlib
    from binascii import a2b_base64, crc32
    from struct import pack_into, unpack_from

    raw = _verified_vocab()
    # Linear probing with zero for empty slots. Each nonzero offset points
    # to a 24-bit rank, one length byte, and the exact bytes of the token.
    blob = bytearray(4 * _SLOT_COUNT)
    for rank, line in enumerate(raw.splitlines()):
        token = a2b_base64(line.partition(b" ")[0])
        slot = crc32(token) % _SLOT_COUNT
        while unpack_from("<I", blob, slot * 4)[0]:
            slot = (slot + 1) % _SLOT_COUNT
        pack_into("<I", blob, slot * 4, len(blob))
        blob.extend((rank | len(token) << 24).to_bytes(4, "little"))
        blob.extend(token)
    if len(blob) != INDEX_SIZE or hashlib.sha256(blob).hexdigest() != INDEX_SHA:
        raise ValueError("Unexpected o200k_base index")
    return bytes(blob)


def read_rank_index(path):
    """Treat a missing, changed or unsupported companion as a cache miss."""
    import hashlib

    try:
        if path.is_symlink() or not path.is_file() or path.stat().st_size != INDEX_SIZE:
            return None
        with path.open("rb") as stream:
            blob = stream.read(INDEX_SIZE + 1)
        if hashlib.sha256(blob).hexdigest() == INDEX_SHA:
            return blob
    except OSError:
        pass
    return None


def _lookup(raw):
    from binascii import a2b_base64, crc32
    from pathlib import Path
    import sys

    if sys.byteorder == "little" and "__file__" in globals():
        blob = read_rank_index(Path(__file__).with_name(INDEX_NAME))
        if blob is not None:
            slots = memoryview(blob)[:4 * _SLOT_COUNT].cast("I")

            def lookup(key, default=None):
                slot = crc32(key) % _SLOT_COUNT
                while (offset := slots[slot]):
                    if blob[offset + 3] == len(key) and blob.startswith(key, offset + 4):
                        return int.from_bytes(blob[offset:offset + 3], "little")
                    slot = (slot + 1) % _SLOT_COUNT
                return default

            return lookup

    # The digest pins the exact single-space format.
    return {
        a2b_base64(line.partition(b" ")[0]): i
        for i, line in enumerate(raw.splitlines())
    }.get


def offline_count(rank=None):
    # Only load optional dependencies after finding a candidate. The original
    # cache is mandatory even when the installer supplied a verified index.
    import unicodedata

    if rank is None:
        rank = _lookup(_verified_vocab())
    memo = {}

    def size(word):
        if word in memo:
            return memo[word]
        data = word.encode()
        if len(data) > 2048:
            raise ValueError("Oversized piece")
        if rank(data) is not None:
            memo[word] = 1
            return 1
        parts = [data[i:i + 1] for i in range(len(data))]
        scores = [rank(a + b, 200000) for a, b in zip(parts, parts[1:])]
        while scores:
            low = min(scores)
            if low == 200000:
                break
            at = scores.index(low)
            parts[at:at+2] = [parts[at] + parts[at+1]]
            scores.pop(at)
            for j in (at-1, at):
                if 0 <= j < len(scores):
                    scores[j] = rank(parts[j] + parts[j+1], 200000)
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
