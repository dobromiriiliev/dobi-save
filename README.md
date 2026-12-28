# Dobi Save

**Shorten repetitive command output in Codex and Claude Code.** Local hooks keep the failure, the retry count and one copy of the log. The optional Codex Code Mode adapter also reuses lines from previous reads. An offline evaluator helps you measure the difference on your own tasks.

[Stable v0.17.0](https://github.com/dobromiriiliev/dobi-save/releases/download/v0.17.0/dobi-save.pyz) · [Install](#install) · [Benchmark](#benchmark-on-2764-codex-commands) · [See the demo](#try-it-without-installing) · [Rabin–Karp](docs/rabin-karp.md) · [Optimization guide](docs/guide.md) · [MIT](LICENSE)

[![A synthetic queue log with 120 identical three-line retries and a final error goes from 5,184 to 92 UTF-8 bytes. The error and exact count are retained.](docs/visuals/rolling-blocks.svg)](docs/rabin-karp.md)

Python 3.10+ · Standard library hooks · No telemetry · Offline evaluator

## v0.18.0 development build

The Code Mode adapter now shares a [dictionary header](docs/display.md#local-phrase-definitions) across repeated phrases and preserves common indentation. Custom decoders need to recognize `[tuh:dict N]` and the declared two-character aliases. Existing Python hooks and Claude Code settings stay unchanged.

The optional [local Ollama command](docs/local.md) selects original lines for a question before a hosted assistant sees the result. It marks omissions, preserves pinned lines and leaves automatic hooks model-free. Try it from this checkout with `deepseek-r1:8b` installed, or pass `--model` with another local GGUF or MLX tag.

```sh
python3 -m token_harness local token_harness/hook.py --start \
  -q 'Where are repeated blocks detected?' --keep 'def repeated_blocks('
```

## Benchmark on 2,764 Codex commands

**Dobi Save v0.17.0 saved 1,031,938 displayed tokens (20.71%) on top of an existing excerpt filter.** Of that total, **18,656 tokens** came from upgrading v0.16.0 to v0.17.0, a **0.47%** reduction across the same 3,931 tool results. Shell output contributed 10,736 of those tokens and web and PDF results contributed 7,920.

| Configuration | Displayed tokens | Saved vs baseline | Reduction |
| --- | ---: | ---: | ---: |
| Neither tool, estimated | 5,453,026 | — | — |
| Recorded with a separate excerpt filter | 4,983,786 | 469,240 | 8.61% |
| v0.16.0 + filter, replay | 3,970,504 | 1,482,522 | 27.19% |
| **v0.17.0 + filter, replay** | **3,951,848** | **1,501,178** | **27.53%** |

The two tools together saved **34.90%** on the 2,599 results containing commands. Across all tools, 30 of 32 Codex sessions improved over v0.16.0 and two tied. Clearing history at each context compaction reduced the combined saving from 27.53% to **16.64%**.

This offline replay used a development sample with no qualifying Claude Code sessions. The estimates cover displayed text. Billing, total model usage and task quality require separate measurement.

[Benchmark details](docs/benchmark.md) · [Previous results](docs/benchmark-v0.16.0.md) · [Methods from 40 research papers](docs/research.md)

## New in v0.17.0

- **Shell output.** The [display helper](docs/display.md#local-phrase-definitions) shortens repeated fields in logs and code. It compares the cost of short definitions with the savings from reusing larger blocks.
- **Web and PDF results.** The [Code Mode adapter](docs/automatic.md#numbered-web-and-pdf-results) groups more line labels and reuses shorter passages within one response. Citations and word limits stay visible. `tuh.restoreWeb(compact)` still reads older displays.

Existing v0.16.0 users can update the Code Mode adapter without changing the Python hooks or Claude Code settings. Custom decoders should recognize the declared `%` or `@` aliases and the optional `[tuh:copy =row]` legend.

## Choose a feature

| Use case | Where to start |
| --- | --- |
| Repeated logs or shifted code | Update the [Code Mode adapter](docs/automatic.md) for automatic matching and cost-aware dictionaries. |
| Recover a detail from an earlier read | Use [`tuh.search` and `tuh.evidence`](docs/memory.md) to expand only the relevant rows. |
| Find a Python symbol and its inputs | [`dobi-save retrieve`](docs/retrieve.md) follows links across selected Python files. |
| Select disposable background prose | [`dobi-save focus`](docs/focus.md) ranks whole paragraphs, keeps pinned evidence and marks omitted lines. |
| Choose a reasoning budget | [`dobi-save budget`](docs/budget.md) compares trials by task group and accounts for caches and retries. |

The three command-line tools are optional. With a downloaded archive, replace `dobi-save` with `python3 dobi-save.pyz`. No hook selects paragraphs or changes your model settings.

## Use the normal Codex desktop app

On compatible macOS builds, the harness can shorten repeated output at the point Code Mode displays it. JavaScript keeps the original command result for parsing. A changed warning stays visible, and `tuh.recall(2)` can bring back the full second read.

[Download dobi-save.pyz](https://github.com/dobromiriiliev/dobi-save/releases/download/v0.17.0/dobi-save.pyz) and run this once from the download folder. Fully quit and reopen the app from the Dock. Keep opening it normally.

```sh
python3 dobi-save.pyz desktop install --at-login
```

This experimental option sets `CODEX_CLI_PATH` for your macOS GUI login and installs a removable login item. Other apps can see the setting. It requires Node 20+, a compatible bundled Codex CLI and host, and a trusted local machine. Read [compatibility, local transport and removal](docs/automatic.md) before enabling it. For a single CLI session on macOS or Linux, run `python3 dobi-save.pyz codex`.

The desktop adapter and hooks update separately. To use both, run the desktop command and the [hook installer](#install) from the same release. Review any new or changed Codex commands in `/hooks`. Both Codex and Claude Code can [reuse earlier tool results](docs/install.md#automatic-session-reuse) through hooks alone. Savings depend on repetition and client support.

## Install

**Upgrading from Token Use Harness?** Download `dobi-save.pyz` and run the same installation commands you used before. Dobi Save updates the existing hooks in place and keeps your exclusions. If you use the desktop adapter, update it separately. The `token-use-harness` command, profile directories, `# token-use-harness:raw` and `tuh` references still work.

**With [uv](https://docs.astral.sh/uv/) and Git**, install for both user profiles in one command.

```sh
uvx --from git+https://github.com/dobromiriiliev/dobi-save@v0.17.0 dobi-save install
```

**With Python**, [download the single file](https://github.com/dobromiriiliev/dobi-save/releases/download/v0.17.0/dobi-save.pyz) and run the following from its folder. Windows users with the Python launcher can substitute `py -3` for `python3`.

```sh
python3 dobi-save.pyz install
```

The same command upgrades both clients. Open a fresh session and complete any client review. The installer never grants trust. No extra JavaScript, database or API key is needed for automatic reuse.

**Codex Code Mode** · On POSIX with `SHELL` set to Bash or zsh, the default install also adds a pre-hook. For [selected nested reads](docs/install.md#codex-code-mode) it requests `allow` for a rewritten command that filters stdout before JavaScript receives it. Review any new or changed Codex hooks. Use `--no-code-mode` to leave nested calls untouched. For exact text, add `# token-use-harness:raw` to the original read.

| Client | Activation | What changes |
| --- | --- | --- |
| **Codex** | Open [`/hooks`](https://learn.chatgpt.com/docs/hooks#review-and-trust-hooks), review each new Bash hook and trust it if you agree | One `PostToolUse` hook, a Code Mode `PreToolUse` hook on supported shells and optional global instructions |
| **Claude Code** | Check [`/hooks`](https://code.claude.com/docs/en/hooks) for the Bash `PostToolUse` entry and review any prompt | One user hook in `settings.json` plus optional global instructions |

The default covers all projects for both clients. Append `codex` or `claude` to target one. Choose `--dry-run` to preview every path. [Full setup, upgrade and removal instructions](docs/install.md) · [Release checksum](https://github.com/dobromiriiliev/dobi-save/releases/download/v0.17.0/SHA256SUMS)

### Already using a context tool?

Keep your existing instructions with `--hooks-only`. Exclude any tool that already trims output by its executable name. For example, if you use a tool named `log-slicer`, run the following.

```sh
python3 dobi-save.pyz install --hooks-only --skip-command log-slicer
```

Repeat `--skip-command` for more names. Reinstalling preserves your choices and updates the existing entry. For a single raw lookup, ask the agent to run `cat build.log # token-use-harness:raw`.

## What a repeated read looks like

Suppose you read a report twice in separate turns. On the second read, only line 51 has changed. When the earlier report is available locally, the result can look like this.

```text
[tuh:same as 1 result back, part 1 lines 1-50]
WARNING worker 51 stopped
[tuh:same as 1 result back, part 1 lines 52-85]
```

Both commands still run. The hook compares exact displayed rows in the current session. Changed rows stay in place and common warnings remain visible. If there is no usable history, the [single-result filters](docs/markers.md) still run. [Try a two-read example](docs/install.md#automatic-session-reuse).

## Try it without installing

Run `python3 dobi-save.pyz demo`. From a checkout, use `python3 -m token_harness demo`. The [eight synthetic examples](token_harness/demo.py) run locally without editing settings.

| Shell text | Before | After | Bytes saved |
| --- | ---: | ---: | ---: |
| 120 three-line retries and one error | 5,184 | 92 | 98.2% |
| A warning between two runs of retries | 5,206 | 180 | 96.5% |
| 300 copies of one line and a failure | 9,914 | 63 | 99.4% |
| 180 paths under one directory | 7,090 | 1,932 | 72.8% |
| 120 numbered source lines | 3,252 | 2,502 | 23.1% |
| 100 paths inside messages | 6,080 | 3,335 | 45.1% |
| A repeated excerpt around a change | 1,621 | 870 | 46.3% |
| 250 distinct messages | 7,390 | 7,390 | 0% |

These are **UTF-8 byte counts before client formatting**. The examples deliberately include high repetition and a control with no savings. Client metadata, optional guidance, tokenization, cache behavior and retries affect the actual cost. Use [paired evaluations](#measure-token-use-offline) to check your workload.

## How the filter works

1. **Choose eligible output.** The default hook receives the completed Bash result. The Code Mode adapter filters stdout before JavaScript reads it. It skips small text, marked results, excluded commands, common patches and structured data patterns.
2. **Find repeated blocks.** Rabin–Karp fingerprints flag adjacent groups of 2–64 lines. Each candidate must match the original lines exactly. The filter keeps one copy and the total count. A changed line breaks the match.
3. **Shorten other repetition.** Identical neighboring lines, repeated directory prefixes and long rows of test progress dots have separate compact formats.
4. **Compare alternatives.** The filter tries line ranges, path abbreviations, repeated excerpts and a fallback for literal text shared by changing lines.
5. **Check earlier results.** A session reference must beat the best standalone representation by at least 128 UTF-8 bytes and 5%. [Examples, thresholds and tests](docs/markers.md)

The nested command hook sees selected shell output. The [desktop and CLI integrations](docs/automatic.md) also apply the [display helper](docs/display.md) when JavaScript shows a complete result. The helper uses its own history and recall rules. For simple direct Codex lookups without exit metadata, the result flags the unknown status. [How the matcher works](docs/rabin-karp.md) · [Client limits](docs/install.md#what-runs-automatically)

## Audit your own logs

Use the offline `audit` command to estimate the potential savings on specific files before changing either client. It reports byte counts in input order. It leaves the files unchanged and omits contents and filenames from successful reports.

```sh
python3 dobi-save.pyz audit --jobs 2 build.log tests.log --json
```

Each worker handles one complete file. That keeps a repeated block together even when it spans many lines. One worker is the default. Parallel processing is optional and applies only to offline batches. [Parallel design and limits](docs/rabin-karp.md#parallel-work)

## Everyday commands

| Goal | Command with the downloaded file |
| --- | --- |
| Preview changes to one client | `python3 dobi-save.pyz install codex --dry-run` |
| Disable transcript reads in both profiles | `python3 dobi-save.pyz install --no-session-reuse` |
| Restore automatic reuse | `python3 dobi-save.pyz install --session-reuse` |
| Restore nested lookups | `python3 dobi-save.pyz install codex --code-mode` |
| Disable nested Codex reads and display reuse at next launch | `python3 dobi-save.pyz install codex --no-code-mode` |
| Test installed filters with synthetic data | `python3 dobi-save.pyz status` |
| Add guidance to an existing hooks-only profile | `python3 dobi-save.pyz install --with-guidance` |
| Clear exclusions | `python3 dobi-save.pyz install --clear-skips` |
| Remove only Claude Code integration | `python3 dobi-save.pyz uninstall claude` |
| Remove the desktop adapter and login item | `python3 dobi-save.pyz desktop uninstall` |
| Remove both clients’ hooks and managed guidance | `python3 dobi-save.pyz uninstall` |

### Privacy and troubleshooting

For eligible output, the hooks read a bounded portion of the current client's local session transcript. They use earlier tool results as references. The hooks write no separate history and make no network requests. The optional [Code Mode bridge](docs/automatic.md#local-transport) uses an unauthenticated loopback port on this computer. To keep all results self-contained and prevent transcript reads, install with `--no-session-reuse`. Your client controls its own retention and processing. The harness cannot redact secrets.

- **No visible change?** Run `status`, verify the hook in a new session and try [the synthetic log](docs/install.md#see-it-work-in-a-session). The terminal panel may display the full log while the model gets the short version.
- **Using another Bash hook?** Check its behavior before combining result replacements. Exclude commands it already handles. Per-project or managed policies can also affect activation.
- **No savings on real tasks?** Try hooks-only mode and compare again. Small commands incur hook startup time, and the guidance uses context. [Troubleshooting](docs/install.md#troubleshooting)

## Measure token use offline

Give the evaluator a baseline and a candidate for each task and trial. Include failed attempts and retries. It tracks fresh input, cache writes, cache reads, output and whether both answers passed the same checks. A lower total can hide a regression on an individual task.

[Data format and model adapters](docs/format.md) · [Worked evaluation](examples/paired.py) · [Guide to token optimization](docs/guide.md)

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

### See a smaller context fail

A log names a parcel on one line. The cause and final disposition are on the lines around it.

```sh
python -m token_harness excerpt examples/queue.log --term P7
python -m token_harness probe examples/queue.log --term P7 \
  --require 'Destination offline' --require 'Moved to quarantine'
```

Try the same probe with `--radius 0`. It returns exit code 1 because both required phrases disappear. The probe measures UTF-8 bytes and literal retention. Check the actual answer separately.

### Test your own change

1. Choose a workload, a correctness check, and a minimum effect before the experiment.
2. Adapt [the paired example](examples/paired.py) or export [one JSON line per task, trial and strategy](docs/format.md). Include retries and verification. Keep your data outside the checkout.
3. Apply a threshold and inspect individual regressions.

```sh
python -m token_harness compare examples/runs.jsonl \
  --metric excluding_reads --min-pairs 2 --min-reduction 10 --json
```

Exit code **0** means the stated checks passed. **1** means a comparison or evidence check failed. **2** means invalid data, options, or input. A pass does not establish statistical significance, savings on a bill, or performance on other tasks.

## Contributing

See [the contribution guide](CONTRIBUTING.md) for tests, release checks and safe examples. Use synthetic data in issues and pull requests. [Release history](CHANGELOG.md) · [MIT license](LICENSE)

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
