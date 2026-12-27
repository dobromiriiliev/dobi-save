# Token Use Harness

Automatically shorten repetitive shell results in **Codex** and **Claude Code**. A local hook folds repeated lines, long directory prefixes and test progress while keeping distinct messages in order. Brief instructions encourage focused searches and reuse of verified results.

Python 3.10+ · No runtime dependencies · No API keys or telemetry · [MIT](LICENSE)

## Install in both clients

With [uv](https://docs.astral.sh/uv/) and Git, run this once.

```sh
uvx --from git+https://github.com/dobromiriiliev/token-use-harness@v0.2.0 token-use-harness install
```

**Already have Python?** [Download the single-file installer](https://github.com/dobromiriiliev/token-use-harness/releases/download/v0.2.0/token-use-harness.pyz) and run `python3 token-use-harness.pyz install` from its folder. On Windows with the Python launcher, use `py -3` in place of `python3`.

The default updates both user profiles for all projects. Append `codex` or `claude` for just one. Append `--dry-run` to preview files, or `--hooks-only` to skip the short instruction block.

1. **Codex** — Start a new session, open [`/hooks`](https://learn.chatgpt.com/docs/hooks#review-and-trust-hooks) and review the new Bash hook. Trust it to activate it.
2. **Claude Code** — Start a new session and check [`/hooks`](https://code.claude.com/docs/en/hooks) for the Bash entry under `PostToolUse`. Accept any client review prompt if you agree.

After that, supported shell commands use the hook automatically. Replace `install` with `status` for a local self-test or `uninstall` to remove the integration. [Installation guide, examples and troubleshooting](docs/install.md) · [Release and checksum](https://github.com/dobromiriiliev/token-use-harness/releases/tag/v0.2.0)

## What changes

Suppose a log repeats the same waiting message 300 times, then reports a failure. The model can see the following two lines instead of 301.

```text
[tuh:line x300] worker waiting for the next item
failed item 17
```

The original file and command stay intact. Small or mostly unique results pass through. When Codex supplies text without an exit code, the filter limits itself to simple lookups and flags the missing status. Add `# token-use-harness:raw` to a shell command to keep literal output. Client output limits still apply.

**Savings depend on the workload.** The hook runs locally after a command. The optional guidance consumes some context. Neither a smaller log nor a successful self-test measures a change in billed tokens.

## Measure token use offline

Use the included comparison tools to see whether a change saves tokens on the same tasks while preserving required answers. They count every recorded request, check your grades and flag individual regressions. You can also test whether an excerpt keeps the evidence you need before a model call.

- All examples use synthetic data. The harness never searches for chat histories.
- [Optimization guide](docs/guide.md) · [Data format and adapters](docs/format.md)

### Try the evaluator

From the repository root, run the following commands. Use `python3` in place of `python` if needed.

```sh
python -m token_harness compare examples/runs.jsonl
python -m examples.paired
python -m unittest discover -s tests
```

The first example compares two invented tasks.

| Metric | Baseline | Candidate |
| --- | ---: | ---: |
| Passed checks | 2/2 | 2/2 |
| Calls | 3 | 2 |
| Fresh input | 1,200 | 980 |
| Cache writes | 100 | 100 |
| Cache reads | 4,000 | 2,200 |
| Output | 400 | 320 |
| Tokens excluding reads | 1,700 | 1,400 |
| Total processed | 5,700 | 3,600 |

The candidate uses 300 fewer tokens excluding reads. Look at the two tasks before adopting it. The lookup improved by 400 while the summary regressed by 100. If most of your traffic is summaries, this change could be a poor choice. The numbers illustrate the arithmetic only.

## See a smaller context fail

A log names a parcel on one line. The cause and final disposition are on the lines around it.

```sh
python -m token_harness excerpt examples/queue.log --term P7
python -m token_harness probe examples/queue.log --term P7 \
  --require 'Destination offline' --require 'Moved to quarantine'
```

Try the same probe with `--radius 0`. It returns exit code 1 because both required phrases disappear. The probe measures UTF-8 bytes and literal retention. Check the actual answer separately.

## Test your own change

1. Choose a workload, a correctness check, and a minimum effect before the experiment.
2. Adapt [the paired example](examples/paired.py) or export [one JSON line per task, trial and strategy](docs/format.md). Include retries and verification. Keep your data outside the checkout.
3. Apply a threshold and inspect individual regressions.

```sh
python -m token_harness compare examples/runs.jsonl \
  --metric excluding_reads --min-pairs 2 --min-reduction 10 --json
```

Exit code **0** means the stated checks passed. **1** means a comparison or evidence check failed. **2** means invalid data, options, or input. A pass does not establish statistical significance, savings on a bill, or performance on other tasks.

## Contributing

Start with a small synthetic counterexample and a test. Run the test command above. Do not attach real prompts, private logs, usage exports, credentials or internal evaluation material to issues and pull requests. For sensitive defects, share a minimal synthetic reproducer through a private channel where available.

<!-- dobi-readme:v2 ac639308df6233b92489bb84b5340f3fc37902d8 eebef2659f02b2c54f24c72b01fe8eb2c6ad37c250e5afad34590e28419bec2b -->

## Feature walkthrough

The paired example runs two strategies on the same tasks and checks each answer with the same grader.

[Source](examples/paired.py) · [Portfolio](https://dobromiriiliev.github.io/)

[![Input is tasks. Operation is run_pairs. Output is runs.](docs/visuals/feature-guide.svg)](examples/paired.py)

The comparison includes every matched pair. A failed check in either strategy blocks acceptance, and its token use stays in the totals.

### How it works

**Select input tasks** · Pass a dictionary of task labels and inputs to `run_pairs`. The example uses two addition problems.

**Compute paired results** · `run_pairs` alternates which strategy goes first and yields one record per attempt. The example collects the records and calls `compare` to check the minimum pair count and token reduction.

<!-- /dobi-readme -->
