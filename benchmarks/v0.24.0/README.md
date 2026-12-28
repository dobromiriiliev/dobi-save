# Reproduce the display measurements

Use Node 20+ and Python 3.11+ with tiktoken and a locally cached o200k_base encoding. Run from the project root in a local checkout. The replay writes Display.csv at the root.

```sh
export O="$PWD"
cd benchmarks/v0.24.0
python3 display_replay.py
```

The six files are the same inputs as the live suite. The replay runs the JavaScript preload in a local Node VM and checks exact reconstruction. It makes no model calls. The file fixture.py constructs the prompts and reference answers for the five tasks. Arguments to fixture() are the integers 0 through 4 in report order. Callers should delete each returned temporary directory when finished.

Runs.csv contains the live answers and timing observations. The first column named "first" is a flag for the first of the two baseline profiles for that case. Adaptive always ran in a later block. Live results depend on personal configuration, model versions, hardware and caches. No credentials or private profile configuration are bundled.
