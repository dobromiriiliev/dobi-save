# Contributing to Dobi Save

Thank you for helping make smaller tool results useful. A good issue starts with the smallest synthetic example that changes the outcome.

## Reproduce a problem

Include the client name and version, Python version, operating system, command shape, expected result and actual result. For filter problems, include a short script that generates the input. If a warning disappeared, show exactly where you expected it.

Keep private logs, prompts, usage exports, local settings and credentials out of public issues and commits. For sensitive defects, use private reporting where available.

## Test a change

From the repository root with Python 3.10 or newer, run the following.

```sh
python3 -m unittest discover -s tests
python3 -m token_harness demo
python3 -m token_harness compare examples/runs.jsonl
python3 scripts/build_zipapp.py
python3 dist/dobi-save.pyz demo
```

For the optional Code Mode helper, also run `for f in tests/*.cjs; do node "$f" || exit 1; done` with a modern Node runtime. The tests create temporary profiles. No accounts or model calls are needed. For manual setup tests, point `CODEX_HOME` and `CLAUDE_CONFIG_DIR` to two separate absolute scratch directories. Use `install --dry-run` before making changes.

## What to check

- **Matcher changes** should cover a positive case, a nearly identical counterexample and a collision. Check exact order, repetitions, whitespace and trailing newlines.
- **Integration changes** should test both client event shapes, raw mode, exclusion names, repeat installation, existing settings and uninstall. The hook must run with isolated Python and only the standard library.
- **Session reuse changes** should exercise both clients with synthetic history. Check resets, skipped commands, unavailable history, changed diagnostics, line numbering and exact reconstruction. Keep real transcripts out of test fixtures.
- **Performance changes** should report input size, preserved evidence and elapsed time. Use paired tasks and provider counters for claims about model tokens.
- **Documentation changes** should match the current demo output and use relative links within the repository.

## Code map

| Module | Responsibility |
| --- | --- |
| [hook.py](token_harness/hook.py) | Event handling, transcript lookup, Rabin–Karp matching and text formatting |
| [code_mode.py](token_harness/code_mode.py) | Nested Codex lookup selection, input rewrite and bounded stdout filtering |
| [installer.py](token_harness/installer.py) | Profile discovery, settings merge, local smoke tests and rollback |
| [local.py](token_harness/local.py), [ollama_setup.py](token_harness/ollama_setup.py) and [chat.py](token_harness/chat.py) | Evidence selection, reversible per-client setup and local provider launch |
| [audit.py](token_harness/audit.py) and [demo.py](token_harness/demo.py) | Offline size measurements and reproducible examples |
| [compare.py](token_harness/compare.py) and [usage.py](token_harness/usage.py) | Matched comparisons and normalized counters |
| [experiment.py](token_harness/experiment.py) | Paired strategy execution |
| [excerpt.py](token_harness/excerpt.py) and [probe.py](token_harness/probe.py) | Evidence selection and retention checks |
