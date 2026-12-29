"""Download two pinned public corpus files into inputs/ and verify their hashes."""

import hashlib
import subprocess
from pathlib import Path

from problems import files

sources = {
    "mbpp.jsonl": "https://raw.githubusercontent.com/google-research/google-research/f82046ba5aabbbb427dbfd38a254d26bff08b533/mbpp/mbpp.jsonl",
    "HumanEval.jsonl.gz": "https://raw.githubusercontent.com/openai/human-eval/463c980b59e818ace59f6f9803cd92c749ceae61/data/HumanEval.jsonl.gz",
}
if __name__ == "__main__":
    Path("inputs").mkdir(mode=0o700, exist_ok=True)
    Path("private").mkdir(mode=0o700, exist_ok=True)
    for name, url in sources.items():
        data = subprocess.check_output(
            ["/usr/bin/curl", "--proto", "=https", "-fsSL", "--max-time", "60", url]
        )
        if hashlib.sha256(data).hexdigest() != files[name]:
            raise ValueError("Unexpected corpus file " + name)
        (Path("inputs") / name).write_bytes(data)
