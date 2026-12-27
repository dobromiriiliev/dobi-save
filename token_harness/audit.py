"""Measure independent text files without writing files or printing their contents."""

from pathlib import Path

from .hook import MAX_EVENT, compact


def measure(path):
    if not path.is_file():
        raise ValueError(f"Expected a regular file: {path}")
    with path.open("rb") as stream:
        data = stream.read(MAX_EVENT + 1)
    if len(data) > MAX_EVENT or b"\x00" in data:
        raise ValueError(f"Expected text up to {MAX_EVENT} bytes: {path}")
    try:
        original = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError(f"Expected UTF-8: {path}") from exc
    return len(data), len(compact(original).encode())


def audit(paths, jobs=1):
    """Run one bounded filter per distinct file, then restore input order."""
    if not 1 <= jobs <= 8:
        raise ValueError("Use 1 to 8 workers")
    paths = [Path(p) for p in paths]
    if not paths:
        raise ValueError("Supply at least one file")
    seen = set()
    for path in paths:
        stat = path.stat()
        key = (stat.st_dev, stat.st_ino)
        if key in seen:
            raise ValueError(f"Same file specified twice: {path}")
        seen.add(key)
    if jobs == 1 or len(paths) == 1:
        sizes = [measure(path) for path in paths]
    else:
        from concurrent.futures import ProcessPoolExecutor
        from multiprocessing import get_context

        with ProcessPoolExecutor(
            max_workers=min(jobs, len(paths)), mp_context=get_context("spawn")
        ) as pool:
            sizes = list(pool.map(measure, paths))
    rows = [dict(index=i, before=b, after=a) for i, (b, a) in enumerate(sizes, 1)]
    before = sum(b for b, _ in sizes)
    after = sum(a for _, a in sizes)
    return dict(
        unit="UTF-8 bytes", files=rows, before=before, after=after, saved=before - after
    )
