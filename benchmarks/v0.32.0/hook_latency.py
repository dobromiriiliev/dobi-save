"""Time two trusted zipapps in temporary profiles, with synthetic Bash output.

Run with Python 3.10+, an existing verified o200k_base cache, and /usr/bin/cc.
No recorded commands, actual CLI sessions, model calls or user settings used.
"""
import argparse
import csv
import json
import os
from pathlib import Path
import shlex
import statistics
import subprocess
import sys
import tempfile
import time


def measure(archive, root):
    env = {key: os.environ[key] for key in (
        "TMPDIR", "TEMP", "TMP", "TIKTOKEN_CACHE_DIR", "DATA_GYM_CACHE_DIR",
    ) if key in os.environ}
    env.update(PATH=os.defpath, HOME=str(root), CLAUDE_CONFIG_DIR=str(root))
    subprocess.run([sys.executable, "-I", str(archive), "install", "claude",
                    "--adaptive", "--hooks-only", "--fast-hooks", "--skip-command",
                    "lens-read", "--skip-command", "read-excerpts", "--skip-command", "token-lens"],
                   env=env, cwd=root, check=True, stdout=subprocess.DEVNULL)
    config = json.loads((root / "settings.json").read_bytes())
    command = config["hooks"]["PostToolUse"][0]["hooks"][0]["command"]
    argv = shlex.split(command)
    sock = Path(argv[1])
    if Path(argv[0]) != root / "token-use-harness/hook-client" or sock.exists():
        raise RuntimeError("expected a cold worker")
    if not (sock.parent / "o200k-v1.bin").is_file():
        raise RuntimeError("prepare the verified tokenizer cache before running")
    event = dict(hook_event_name="PostToolUse", tool_name="Bash",
                 tool_input={"command": "cat queue.log"},
                 tool_response=dict(stdout="進捗確認 完了\n" * 35 + "STOP code=Q99\n",
                                    stderr="", exit_code=0))
    data = json.dumps(event).encode()
    timings = []
    reply = None
    for n in range(4):
        if n == 1:
            # Allow the peer to become ready as it would between model turns.
            time.sleep(.25)
        if n and not sock.is_socket():
            raise RuntimeError("missing worker")
        start = time.perf_counter_ns()
        result = subprocess.run(argv, env=env, input=data, capture_output=True,
                                timeout=5, close_fds=False, check=True)
        timings.append((time.perf_counter_ns() - start) / 1e6)
        if result.stderr or b"Q99" not in result.stdout or (n and result.stdout != reply):
            raise RuntimeError("worker result mismatch or unavailable tokenizer")
        reply = result.stdout
    return timings, reply


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archives", type=Path, nargs=2, help="trusted prior and current zipapps")
    parser.add_argument("--pairs", type=int, default=10, choices=range(1, 21))
    args = parser.parse_args()
    results = [[], []]
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["pair", "version", "first_ms", "next_scored_ms", "warm_1_ms", "warm_2_ms"])
    for i in range(args.pairs):
        previous = None
        for j in [i % 2, 1 - i % 2]:
            with tempfile.TemporaryDirectory(dir="/tmp") as folder:
                times, reply = measure(args.archives[j].resolve(), Path(folder).resolve())
            if previous is not None and reply != previous:
                raise RuntimeError("versions disagree")
            previous = reply
            results[j].append(times)
            writer.writerow([i + 1, ("prior", "candidate")[j], *times])
            sys.stdout.flush()
    for group in results:
        print("medians ms", [round(statistics.median(c), 3) for c in zip(*group)], file=sys.stderr)


if __name__ == "__main__":
    main()
