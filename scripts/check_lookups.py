"""Repeat the four published v0.18.0 lookup questions against pinned source."""

import argparse
import csv
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
REV = "1f1dd8fb52df8845eb3686c3b2fff8d030888294"
FILES = ("budget.py", "code_mode.py", "local.py", "retrieve.py")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--app", type=Path, help="path to the release zip application")
    parser.add_argument("--tokens", action="store_true", help="use optional tiktoken with o200k_base")
    args = parser.parse_args()
    cli = [str(args.app.resolve())] if args.app else ["-m", "token_harness"]
    if args.tokens:
        import tiktoken
        enc = tiktoken.get_encoding("o200k_base")

        def count(value):
            return len(enc.encode_ordinary(value.decode()))
    else:
        count = len
    with (ROOT / "docs/benchmarks/v0.18.0-lookups.csv").open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if tuple(row["file"] for row in rows) != FILES:
        parser.error("expected the four published test cases")
    passed = before = after = 0
    with TemporaryDirectory() as folder:
        for row in rows:
            name = row["file"]
            source = subprocess.check_output(["git", "show", f"{REV}:token_harness/{name}"], cwd=ROOT)
            expected = row["required_line"].encode()
            if source.count(expected) != 1:
                parser.error(f"missing or ambiguous target in {name}")
            path = Path(folder).resolve() / name
            path.write_bytes(source)
            result = subprocess.run([sys.executable, "-B", *cli, "local", str(path),
                                     "--auto", "-q", row["question"]], cwd=ROOT,
                                    stdout=subprocess.PIPE, timeout=220)
            out = result.stdout
            valid = (result.returncode == 0 and expected in out and len(out) <= 4096
                     and out.startswith(f"[tuh:local excerpt via {row['model']},".encode()))
            passed += int(valid)
            before += count(source)
            # Charge a full read for a failed retrieval.
            after += count(out) if valid else count(source)
            print(name, "pass" if valid else "miss", count(source), count(out), flush=True)
    print(f"{passed}/{len(rows)} targets. {before} -> {after}", "tokens" if args.tokens else "bytes")
    return 0 if passed == len(rows) else 1


if __name__ == "__main__":
    sys.exit(main())
