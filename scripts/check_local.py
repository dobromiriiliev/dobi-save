"""Check evidence selection against known lines in Dobi Save itself."""

import argparse
import json
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
CASES = [
    ("hook.py", "How does history reading stop after the requested records when working backwards?",
     "floor = max(0, end - SESSION_LIMIT)"),
    ("installer.py", "What prevents overwriting a concurrent change when writing settings?",
     "if read(self.path) != old:"),
    ("display.js", "Where does the cache remove the oldest read to make room at its size limit?",
     "const first = reads.shift();"),
    ("display.js", "Where are overlap and alias replacement collisions rejected?",
     "if (out.replace(/@[A-P]/g"),
    ("installer.py", "How is the temporary file atomically replaced with os.replace?",
     "os.replace(tmp.name, self.path)"),
    ("hook.py", "Where is pack_numbers defined for consecutive line numbers?",
     "def pack_numbers(rows):"),
]


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--model", required=True)
    cli.add_argument("--port", type=int, default=11434)
    cli.add_argument("--app", type=Path, help="test a built zipapp instead of source")
    args = cli.parse_args()
    app = [str(args.app.resolve())] if args.app else ["-m", "token_harness"]
    passed = True
    for name, question, expected in CASES:
        file = ROOT / "token_harness" / name
        source = file.read_bytes()
        if expected.encode() not in source:
            cli.error(f"update the expected source line for {name}")
        start = time.monotonic()
        proc = subprocess.run(
            [sys.executable, "-B", *app, "local", str(file), "-q", question,
             "--model", args.model, "--port", str(args.port), "--limit-bytes", "4800"],
            cwd=ROOT, stdout=subprocess.PIPE, timeout=210,
        )
        hit = (proc.returncode == 0 and expected.encode() in proc.stdout
               and len(proc.stdout) <= 4800 < len(source))
        print(json.dumps(dict(file=name, model=args.model, hit=hit, source_bytes=len(source),
                              excerpt_bytes=len(proc.stdout), seconds=round(time.monotonic()-start, 2))),
              flush=True)
        passed &= hit
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
