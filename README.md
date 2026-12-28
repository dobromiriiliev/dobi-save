# Dobi Save

**Give Codex and Claude Code shorter tool results.** Dobi Save collapses repeated logs, points back to unchanged lines in the same session and keeps new errors visible. With Ollama, you can also select relevant lines from a large file or run a whole CLI session on a local model.

[Download v0.20.0](https://github.com/dobromiriiliev/dobi-save/releases/download/v0.20.0/dobi-save.pyz) · [Install](#install) · [Set up Ollama](#set-up-ollama) · [Benchmarks](#benchmarks) · [Release notes](CHANGELOG.md) · [MIT](LICENSE)

| What you want | What to use | Requirements |
| --- | --- | --- |
| Shorter Bash output in normal sessions | [Client hooks](#install) | Python 3.10+ and a client with command hooks |
| Shorter displays in Codex Code Mode | [Desktop or CLI adapter](#codex-code-mode) | Compatible Codex build and Node 20+ |
| Selected source lines for a specific question | [Ollama lookups](#set-up-ollama) | One local model, or three for automatic routing |
| A local model for the entire session | [Local chat](#run-a-local-chat) | Codex CLI or Claude Code and a tool-capable local model |

The Bash filters use the Python standard library and run without a model, account or API key. The optional prompt hook uses a local Ollama model to select evidence before the assistant answers.

[![The synthetic retry log shrinks from 5,184 to 92 bytes while keeping the final error.](docs/visuals/rolling-blocks.svg)](docs/rabin-karp.md)

## Install

Download [dobi-save.pyz](https://github.com/dobromiriiliev/dobi-save/releases/download/v0.20.0/dobi-save.pyz) and open a terminal in its folder. Use Python 3.10 or newer. On Windows, substitute `py -3` for `python3` where appropriate. Check the file against [SHA256SUMS](https://github.com/dobromiriiliev/dobi-save/releases/download/v0.20.0/SHA256SUMS) before running it.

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
uv tool install git+https://github.com/dobromiriiliev/dobi-save@v0.20.0
dobi-save install both
dobi-save status both
```

From a source checkout use `python3 -m token_harness` in place of `python3 dobi-save.pyz`. The same install commands update existing profiles and preserve exclusions. The previous `token-use-harness` name still works. The Bash hooks are unchanged from v0.17.0. If you enabled automatic file questions, rerun [`ollama auto`](#automatic-file-questions-in-v0200) with your preferred model settings and review the updated command. Refresh the [Code Mode adapter](#codex-code-mode) separately to get the new display compression. Keep your Python interpreter available.

Already have a context tool? Use `install both --hooks-only --skip-command log-slicer`, replacing the example executable name with your own. Repeat `--skip-command` for other tools. For a literal read, append `# token-use-harness:raw` to the original shell command. [Installation, activation and removal](docs/install.md)

## Set up Ollama

### Automatic file questions in v0.20.0

On macOS or Linux, [install Ollama](https://ollama.com/download) and download the [v0.20.0 app](https://github.com/dobromiriiliev/dobi-save/releases/download/v0.20.0/dobi-save.pyz). Run these commands in the download folder. If `ollama list` already shows a suitable local model, skip the pull and substitute its tag. The prompt hook is optional and works independently of the Bash filters.

```sh
ollama pull granite3.3:8b
python3 dobi-save.pyz ollama auto both --model granite3.3:8b --dry-run
python3 dobi-save.pyz ollama auto both --model granite3.3:8b
python3 dobi-save.pyz ollama auto-status both
```

Review the new `UserPromptSubmit` command in each client. In Codex use `/hooks` to trust the command after inspection. Start fresh sessions. With an ordinary project log larger than 4 KiB, try **What is the retry destination for the heliotrope job in dispatch.log?** No special command is needed in the chat. Omit `--model` if you have all [three local models](#automatic-model-selection).

You can also ask **In dispatch.log, what is the retry destination for the heliotrope job?** or **How do I install this project?** The second form checks only `README.md` in the working directory. If the file is missing, too small or unsuitable, your normal workflow continues.

**Privacy** — Enabling this hook allows it to read an eligible named file or the working directory’s `README.md` for a setup question before the client asks for permission to use a file tool. Selection runs locally. Your usual chat provider receives the selected lines. Sensitive-data checks can miss secrets. Enable this only in profiles where those reads are acceptable.

Use `DOBI_SAVE_AUTO=0` in the client's environment to pause automatic lookups or run `python3 dobi-save.pyz ollama auto-remove both` to remove them. The ordinary Bash filters and optional manual helper are independent. [Read the limits and review the hook](docs/local.md#automatic-prompt-lookups).

### Instruction-based lookups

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

To choose a local model by question type, install all three tags and enable automatic lookup without `--model`. Each eligible question uses one model. For the separate instruction-based helper, use `ollama setup both` instead.

```sh
ollama pull granite3.3:8b
ollama pull qwen4:latest
ollama pull deepseek-r1:8b
python3 dobi-save.pyz ollama auto both --dry-run
python3 dobi-save.pyz ollama auto both
python3 dobi-save.pyz ollama auto-status both
```

| First matching request | Selected tag |
| --- | --- |
| A `.log`, `.txt` or `.out` file | [DeepSeek R1 8B](https://ollama.com/library/deepseek-r1:8b) |
| A source question using how, why, compare, trace, interaction, workflow or lifecycle | [Qwen 4](https://ollama.com/library/qwen4) |
| Other focused source questions | [Granite 3.3 8B](https://ollama.com/library/granite3.3:8b) |

For manual lookups, the model ranks a bounded list of source blocks. Dobi Save validates the IDs and prints original lines, common diagnostics and explicit gaps. The default output limit is 4,096 UTF-8 bytes. Small files pass through without model inference. A restricted shell may return a labeled text match if it denies local server startup. Use exact searches for identifiers, and read the original for edits, audits and complete reviews. Avoid sensitive files. A hosted assistant can see the selected lines.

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

### Replay of 1,666 recorded commands

**426,753 fewer displayed tokens (16.69%)** compared with an estimated baseline without Dobi Save or Dobi Token Lens. Keeping Lens in place, v0.20.0 saved **1,068 more tokens (0.050%)** than v0.19.0. The improvement came from the Codex Code Mode display helper.

| Client | Commands | Neither tool, estimated | v0.19.0 + Lens | v0.20.0 + Lens | Saved vs neither | Extra vs v0.19.0 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Codex | 1,663 | 2,553,595 | 2,128,018 | 2,126,950 | 426,645 (16.71%) | 1,068 |
| Claude Code | 3 | 2,825 | 2,717 | 2,717 | 108 (3.82%) | 0 |
| **Combined** | **1,666** | **2,556,420** | **2,130,735** | **2,129,667** | **426,753 (16.69%)** | **1,068** |

The replay covered 2,042 text results in 12 sessions. The largest percentage reduction on one complete result was **96.33%**, from 1,388 tokens to 51, in both versions. Only three Claude Code shell commands were available. The new display strategy was tuned on this sample. Counts use `o200k_base` and exclude responses, caching and provider pricing.

### Automatic Ollama lookup tests

None of the 19 user prompts in the recorded window qualified for automatic lookup. **Ollama contributed zero additional tokens saved in the replay.** The prompt hook runs before the assistant chooses commands, so filenames introduced in those commands arrive too late.

In separate tests on both clients, v0.20.0 returned the required source line for **5 of 5 questions**, up from 1 of 5. The five excerpts used **2,278 tokens versus 32,949** for five full reads (93.09% less). Asking the same questions with the filename first went from 0 of 5 to 5 of 5. The largest single reduction was 98.43%, from 10,053 tokens to 158. These tests measure evidence returned. A focused search may already be cheaper, and a client can still request more context.

[Method and limitations](docs/benchmark.md) · [Previous 166-command replay](docs/benchmark-v0.18.0.md) · [Run your own comparison](#measure-token-use-offline)

## Codex Code Mode

v0.20.0 compares whole rows, references to earlier text and a combination of references and [local phrase definitions](docs/display.md#local-phrase-definitions). It chooses the display with the lowest estimated cost. On supported builds the adapter reduces displayed results while JavaScript retains the original output. Use `tuh.recall(2)` to recover a complete earlier read.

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
| Remove automatic prompt lookups (v0.20.0) | `python3 dobi-save.pyz ollama auto-remove both` |
| Remove the separate Ollama lookup helpers and instructions | `python3 dobi-save.pyz ollama remove both` |
| Remove only Claude Code Bash hooks and their standard guidance | `python3 dobi-save.pyz uninstall claude` |
| Remove the desktop adapter and login item | `python3 dobi-save.pyz desktop uninstall` |
| Remove both Bash hook installations and their standard guidance | `python3 dobi-save.pyz uninstall` |

### Privacy and troubleshooting

For eligible output, the Bash hooks read a bounded portion of the current client's local session transcript. They use earlier tool results as references. The Bash hooks write no separate history and make no network requests. The optional [Code Mode bridge](docs/automatic.md#local-transport) uses an unauthenticated loopback port on this computer. To keep all results self-contained and prevent transcript reads, install with `--no-session-reuse`. Your client controls its own retention and processing. The harness cannot redact secrets. The optional [Ollama prompt hook](docs/local.md#automatic-prompt-lookups) can read a file before interactive tool approval and include excerpts in the chat.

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
