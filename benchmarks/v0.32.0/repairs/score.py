"""Score completed batches exactly once and checkpoint per-session outcomes."""

import hashlib
import json
import sys
import time
from pathlib import Path

from problems import fix
from suite import parse, tasks

root = Path("private")
selected = list(tasks())[:1000]


def ids():
    return [
        f"{client}-{i:03}-{o}"
        for i in range(100)
        for client in ("cl", "cx")
        for o in (0, 1)
    ]


def check():
    count = 0
    for uid in ids():
        path = root / (uid + ".json")
        out = root / (uid + ".score")
        if out.exists():
            count += 1
            continue
        if not path.is_file():
            continue
        row = json.loads(path.read_bytes())
        limit = 10 * row["batch"]
        repairs = parse(row["answer"])
        grades = []
        for t, a in zip(selected[limit : limit + 10], repairs, strict=True):
            state = fix(t, a)
            if state == "guard_error":
                raise ValueError((uid, t["id"], state))
            grades.append([t["id"], state, hashlib.sha256(a.encode()).hexdigest()])
        out.with_suffix(".partial").write_text(json.dumps(grades))
        out.with_suffix(".partial").replace(out)
        count += 1
    return count


if __name__ == "__main__":
    while True:
        n = check()
        print(n, flush=True)
        if n == 400 or "--watch" not in sys.argv:
            break
        time.sleep(40)
