# Dobi Save

**Give Codex and Claude Code shorter tool results.** Dobi Save collapses repeated logs, points back to unchanged lines in the same session and keeps new errors visible. With Ollama, you can also select relevant lines from a large file or run a whole CLI session on a local model.

[Download v0.18.0](https://github.com/dobromiriiliev/dobi-save/releases/download/v0.18.0/dobi-save.pyz) · [Install](#install) · [Set up Ollama](#set-up-ollama) · [Benchmarks](#benchmarks) · [Release notes](CHANGELOG.md) · [MIT](LICENSE)

| What you want | What to use | Requirements |
| --- | --- | --- |
| Shorter Bash output in normal sessions | [Client hooks](#install) | Python 3.10+ and a client with command hooks |
| Shorter displays in Codex Code Mode | [Desktop or CLI adapter](#codex-code-mode) | Compatible Codex build and Node 20+ |
| Selected source lines for a specific question | [Ollama lookups](#set-up-ollama) | One local model, or three for automatic routing |
| A local model for the entire session | [Local chat](#run-a-local-chat) | Codex CLI or Claude Code and a tool-capable local model |

The hooks use the Python standard library. They run without a model, account or API key of their own. Ollama is optional and runs separately from the hooks.

[![The synthetic retry log shrinks from 5,184 to 92 bytes while keeping the final error.](docs/visuals/rolling-blocks.svg)](docs/rabin-karp.md)

## Install

Download [dobi-save.pyz](https://github.com/dobromiriiliev/dobi-save/releases/download/v0.18.0/dobi-save.pyz) and open a terminal in its folder. Use Python 3.10 or newer. On Windows, substitute `py -3` for `python3` where appropriate. Check the file against [SHA256SUMS](https://github.com/dobromiriiliev/dobi-save/releases/download/v0.18.0/SHA256SUMS) before running it.

### Both clients

```sh
python3 dobi-save.pyz --version
python3 dobi-save.pyz install both --dry-run
python3 dobi-save.pyz install both
python3 dobi-save.pyz status both
```

Review the preview before applying changes. The installer adds user-level hooks and a short instruction block. Restart the clients and complete the reviews below. If you only use one client, run its individual commands instead.

### Codex

```sh
python3 dobi-save.pyz install codex
python3 dobi-save.pyz status codex
```

Open a fresh session and review each new or changed command in [`/hooks`](https://learn.chatgpt.com/docs/hooks#review-and-trust-hooks). Trust it only after inspection. The installer cannot grant trust. The Bash post-hook processes completed results. On POSIX with Bash or zsh the default installation also adds a pre-hook for selected nested reads. It requests permission to allow a rewritten command that filters stdout before JavaScript receives it. Use `install codex --no-code-mode` to omit that step.

### Claude Code

```sh
python3 dobi-save.pyz install claude
python3 dobi-save.pyz status claude
```

Start a new session and verify the Bash `PostToolUse` entry in [`/hooks`](https://code.claude.com/docs/en/hooks). Review any client prompts. The installer merges the entry into your user settings and adds guidance to `CLAUDE.md`. Managed settings can disable hooks.

### Installing from source or upgrading

With [uv](https://docs.astral.sh/uv/) and Git, install the CLI from the release tag. This gives you a persistent `dobi-save` command.

```sh
uv tool install git+https://github.com/dobromiriiliev/dobi-save@v0.18.0
dobi-save install both
dobi-save status both
```

From a source checkout use `python3 -m token_harness` in place of `python3 dobi-save.pyz`. The same install commands update existing profiles and preserve exclusions. The previous `token-use-harness` name still works. The Python hooks are unchanged from v0.17.0. Refresh the [Code Mode adapter](#codex-code-mode) separately to get the new display compression. Keep your Python interpreter available.

Already have a context tool? Use `install both --hooks-only --skip-command log-slicer`, replacing the example executable name with your own. Repeat `--skip-command` for other tools. For a literal read, append `# token-use-harness:raw` to the original shell command. [Installation, activation and removal](docs/install.md)

## Set up Ollama

**Start with one model.** [Install Ollama](https://ollama.com/download), start the app or run `ollama serve` in another terminal if needed, and choose a model that fits your machine. The following example uses [Granite 3.3 8B](https://ollama.com/library/granite3.3:8b). If you already have a suitable local model, use its tag from `ollama list` and skip the download.

```sh
ollama pull granite3.3:8b
python3 dobi-save.pyz ollama setup both --model granite3.3:8b --dry-run
python3 dobi-save.pyz ollama setup both --model granite3.3:8b
python3 dobi-save.pyz ollama status both
```

Replace `both` with `codex` or `claude` to configure one client. Setup verifies local weights before writing a standalone helper and one removable instruction block per profile. It works independently of hook installation. It does not change the primary chat model, grant shell permissions or download weights. Repeating setup updates the same block.

Open a new session. Ask a focused question about a large non-sensitive source file, such as “How does the job retry after a timeout in `src/worker.py`?” The assistant can invoke the helper and return relevant original lines. Look for `[tuh:local excerpt via …]` and the omitted line ranges. This is instruction-based. A client may choose another tool or require approval.

**To test a lookup directly**, substitute a real path. The direct command takes its own model option.

```sh
python3 dobi-save.pyz local src/worker.py --auto --model granite3.3:8b \
  -q 'How does the job retry after a timeout?'
```

### Automatic model selection

For machines with more memory and disk space, install all three tags and run setup without `--model`. The helper uses one model per lookup.

```sh
ollama pull granite3.3:8b
ollama pull qwen4:latest
ollama pull deepseek-r1:8b
python3 dobi-save.pyz ollama setup both
python3 dobi-save.pyz ollama status both
```

| First matching request | Selected tag |
| --- | --- |
| A `.log`, `.txt` or `.out` file | [DeepSeek R1 8B](https://ollama.com/library/deepseek-r1:8b) |
| A source question using how, why, compare, trace, interaction, workflow or lifecycle | [Qwen 4](https://ollama.com/library/qwen4) |
| Other focused source questions | [Granite 3.3 8B](https://ollama.com/library/granite3.3:8b) |

The model ranks a bounded list of source blocks. Dobi Save validates the IDs and prints original lines, common diagnostics and explicit gaps. The default output limit is 4,096 UTF-8 bytes. Small files pass through without model inference. A restricted shell may return a labeled text match if it denies local server startup. Use exact searches for identifiers, and read the original for edits, audits and complete reviews. Avoid sensitive files. A hosted assistant can see the selected lines.

[Lookup options, privacy and troubleshooting](docs/local.md) · [Review the installer](token_harness/ollama_setup.py) · [Review the selector](token_harness/local.py)

### Run a local chat

Launch one client with a local model for the entire session. The default is `qwen4:latest`. Pull it first or specify another installed model with tool support and at least 65,536 tokens of context. These commands do not require hook or lookup setup.

```sh
python3 dobi-save.pyz chat codex
python3 dobi-save.pyz chat claude
python3 dobi-save.pyz chat claude --model qwen4:latest -q 'What does a process exit code of zero mean?'
```

Choose one command. Omit `-q` to open the interactive client. The temporary server stops when the client exits. Normal sessions retain their original providers. The local launch routes model inference through Ollama. Client tools, permissions, history and network access still apply. The one-shot Codex path skips apps, plugins, memory reads and subagents to reduce startup context. [Client behavior and limits](docs/local.md#run-a-client-on-a-local-model)

## Benchmarks

### Replay of 166 commands

**54,739 fewer displayed tokens (18.07%)** against an estimated baseline with neither Dobi Save nor Dobi Token Lens. Of that saving, **3,806 tokens** came from upgrading v0.17.0 to v0.18.0 with Lens held constant. This replay covers 214 tool results across six Codex sessions and one Claude Code session. No Ollama savings are counted here.

| Client | Commands | Neither tool, estimated | v0.17.0 + Lens, recorded | v0.18.0 + Lens, replay | Reduction vs neither | Reduction vs v0.17.0 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Codex | 163 | 300,056 | 249,231 | 245,425 | 18.21% | 1.53% |
| Claude Code | 3 | 2,825 | 2,717 | 2,717 | 3.82% | 0% |
| **Total** | **166** | **302,881** | **251,948** | **248,142** | **18.07%** | **1.51%** |

The biggest single result fell from 3,278 tokens to 768, a **76.57% reduction**. v0.17.0 had already reduced it to 771. Across all results, 94 improved over v0.17.0, 108 tied and 12 grew. Three Claude Code commands are too few to generalize.

### Four focused source questions

| Input shown to the assistant | Displayed tokens | Required lines found |
| --- | ---: | ---: |
| Complete source files | 10,599 | 4/4 |
| Existing Token Lens lookup | 3,378 | 4/4 |
| Dobi Save with local Ollama selection | **1,364** | **4/4** |

The selected excerpts used **59.62% fewer tokens than Token Lens** and **87.13% fewer than full reads**. The four lookups took 9.37 seconds together on the test machine. Model selection was tuned on this small development sample. Retaining a line does not guarantee a correct answer. These figures exclude instruction text, invocation overhead and local computation.

Both tests measure displayed text. They have different denominators and cannot be added. Neither establishes bill savings. [Method, per-file results and limitations](docs/benchmark.md) · [Previous 2,764-command replay](docs/benchmark-v0.17.0.md) · [Run your own comparison](#measure-token-use-offline)

## Codex Code Mode

v0.18.0 shares a [dictionary header](docs/display.md#local-phrase-definitions) across repeated phrases and compresses common indentation. On supported builds the adapter reduces displayed results while JavaScript retains the original output. Use `tuh.recall(2)` to recover a complete earlier read.

For a single CLI session on macOS or Linux, run `python3 dobi-save.pyz codex`. For a compatible macOS desktop installation, preview the change before enabling it.

```sh
python3 dobi-save.pyz desktop install --at-login --dry-run
python3 dobi-save.pyz desktop install --at-login
python3 dobi-save.pyz desktop status
```

Fully quit and reopen the app. This experimental integration sets `CODEX_CLI_PATH` for the macOS GUI login and adds a removable login item. Other apps can see the setting. It needs a trusted machine, Node 20+ and a matching bundled Codex host. [Compatibility, local transport and removal](docs/automatic.md)

## Other tools

| Goal | Guide |
| --- | --- |
| Find relevant lines from earlier Code Mode results | [Session search and evidence](docs/memory.md) |
| Locate Python symbols and their dependencies | [Retrieve](docs/retrieve.md) |
| Select paragraphs while preserving pinned evidence | [Focus](docs/focus.md) |
| Compare reasoning budgets by task group | [Budget](docs/budget.md) |
| Understand the algorithms | [Rabin–Karp](docs/rabin-karp.md) · [Research notes on 40 papers](docs/research.md) |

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
| Remove the separate Ollama lookup helpers and instructions | `python3 dobi-save.pyz ollama remove both` |
| Remove only Claude Code hooks and their standard guidance | `python3 dobi-save.pyz uninstall claude` |
| Remove the desktop adapter and login item | `python3 dobi-save.pyz desktop uninstall` |
| Remove both hook installations and their standard guidance | `python3 dobi-save.pyz uninstall` |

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
