"""Resume missing Claude batches with a logged, bounded retry for transport timeouts."""

import json
import subprocess
import time
from pathlib import Path

from run import parse, run

logfile = Path("private/timeouts.csv")
if not logfile.exists():
    logfile.write_text("client,batch,optimized,timeout_seconds\n")
# The study extended both deadlines in batch 97 after three interrupted attempts.
recovery = (
    sum(
        line.startswith("Claude Code,97,1,")
        for line in logfile.read_text().splitlines()
    )
    >= 3
)
for i in range(100):
    for opt in [i % 2, 1 - i % 2]:
        path = Path(f"private/cl-{i:03}-{opt}.json")
        if path.exists():
            continue
        deadline = 600 if i == 97 and recovery else 150
        for attempt in range(3):
            try:
                x = run("cl", i, opt, deadline)
                break
            except subprocess.TimeoutExpired:
                with open("private/timeouts.csv", "a") as log:
                    print(f"Claude Code,{i},{opt},{deadline}", file=log)
                if attempt == 2:
                    raise
                time.sleep(2)
        path.with_suffix(".tmp").write_text(json.dumps(x))
        path.with_suffix(".tmp").replace(path)
        print(
            i,
            opt,
            round(x["elapsed"], 2),
            x["input"],
            x["output"],
            x["tools"],
            x["hooks"],
            sum(bool(a) for a in parse(x["answer"])),
            flush=True,
        )
