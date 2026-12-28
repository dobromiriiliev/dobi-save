# Dobi Save

**Shorter tool results for Codex and Claude Code.** Dobi Save replaces repeated logs with counts and unchanged lines with references to earlier output in the same session. New diagnostics stay visible. The Bash filters run locally with Python 3.10+ and need no model or API key.

[**Download v0.22.0**](https://github.com/dobromiriiliev/dobi-save/releases/download/v0.22.0/dobi-save.pyz) · [Install](#install) · [Automatic Ollama](#set-up-ollama) · [Code Mode](#codex-code-mode) · [Benchmarks](#benchmarks) · [Release notes](CHANGELOG.md) · [MIT](LICENSE)

[![Synthetic log before and after filtering. Dobi Save replaces 120 identical three-line retries with one copy and a count, retaining the final error. The log shrinks from 5,184 to 92 UTF-8 bytes.](docs/visuals/rolling-blocks.svg)](docs/rabin-karp.md)

In a [replay of 3,869 commands](docs/benchmark-v0.22.0.md), **v0.22.0 with Dobi Token Lens saved 1,475,606 displayed tokens (23.78%)** against the estimated baseline without either tool. Of that total, the upgrade from v0.21.0 accounted for **451,964 tokens (8.72%)** with Lens held constant. One Codex session accounted for 99.89% of that improvement. [See how the results vary by workload](#benchmarks).

| What you want | Where to start |
| --- | --- |
| Try the filter without changing settings | [Run the demo](#try-it-without-installing) |
| Compact repeated Bash output in either client | [Install the hooks](#install) |
| Shorten Codex Code Mode displays while retaining the original JavaScript result | [Use the desktop or CLI adapter](#codex-code-mode) |
| Answer a focused file question from original lines | [Enable automatic Ollama lookups](#set-up-ollama) |
| Run a whole CLI session on a local model | [Launch a local chat](#run-a-local-chat) |
| Measure your own workload | [Audit local files](#audit-your-own-logs) · [Compare paired runs](#measure-token-use-offline) |

## Install

Download [dobi-save.pyz](https://github.com/dobromiriiliev/dobi-save/releases/download/v0.22.0/dobi-save.pyz) and [SHA256SUMS](https://github.com/dobromiriiliev/dobi-save/releases/download/v0.22.0/SHA256SUMS) into the same folder. Check the application’s SHA-256 against its entry before running it. Use Python 3.10 or newer. On Windows, substitute `py -3` for `python3` where appropriate.

### Both clients

```sh
python3 dobi-save.pyz --version
python3 dobi-save.pyz demo
python3 dobi-save.pyz install both --dry-run
```

Review the preview. The default installation adds user-level Bash hooks and a short instruction block. For session reuse the hooks read recent results from the current client’s local transcript. Add `--no-session-reuse` for self-contained results or `--hooks-only` to omit the instruction block. The [Ollama prompt hook](#set-up-ollama) is a separate opt-in.

```sh
python3 dobi-save.pyz install both
python3 dobi-save.pyz status both
```

Open a fresh session in each client and complete the reviews below. For one client, use only its commands.

### Codex

```sh
python3 dobi-save.pyz install codex
python3 dobi-save.pyz status codex
```

Review new or changed commands in [`/hooks`](https://learn.chatgpt.com/docs/hooks#review-and-trust-hooks). Only the client can grant trust. The Bash post-hook processes completed results. On POSIX with Bash or zsh, the pre-hook asks permission to rewrite selected nested reads so stdout is filtered before it reaches JavaScript. Use `install codex --no-code-mode` to omit that integration.

### Claude Code

```sh
python3 dobi-save.pyz install claude
python3 dobi-save.pyz status claude
```

Check the Bash `PostToolUse` entry in [`/hooks`](https://code.claude.com/docs/en/hooks) in a fresh session. The installer merges it into user settings and adds guidance to `CLAUDE.md` by default. Managed settings can disable hooks.

### Installing from source or upgrading

For a persistent CLI, install from the release tag with [uv](https://docs.astral.sh/uv/) and Git.

```sh
uv tool install git+https://github.com/dobromiriiliev/dobi-save@v0.22.0
dobi-save install both
dobi-save status both
```

From a source checkout use `python3 -m token_harness` or run `python3 scripts/build_zipapp.py` and use `python3 dist/dobi-save.pyz`. The previous CLI name `token-use-harness` still works.

**Upgrading from v0.21.0**

1. Use the new application for `install both --dry-run`, then `install both`. Existing exclusions are preserved. If you use [automatic lookup](#automatic-file-questions), repeat `ollama auto both` with your existing model options. If you use the [desktop adapter](#codex-code-mode), refresh it separately.
2. Start fresh sessions. Review both Codex Bash commands and, if enabled, `UserPromptSubmit`. The nested pre-hook’s identifier changes when the shared filter changes. Check the corresponding Claude Code entries.
3. Run `status both` and, if enabled, `ollama auto-status both`. [Test a real session](docs/install.md#see-it-work-in-a-session) after the installation checks pass.

Already use an excerpt tool? Add `--skip-command log-slicer` to the install command, substituting the executable’s name. Repeat the flag for every tool to exclude. For one literal read, append `# token-use-harness:raw` to the original shell command. [Installation, activation and removal](docs/install.md)

## Set up Ollama

### Automatic file questions

On macOS or Linux, the optional prompt hook can select lines from **one file** when you submit a focused question. It never searches the directory for candidates. Try one of these questions in a project with a matching file.

| Ask in either client | What the hook checks |
| --- | --- |
| What caused the build to fail? | A failure diagnostic in `build.log` |
| What caused the test failure? | A failure diagnostic in `test.log` |
| How can I run this project locally? | Setup instructions in `README.md` |
| In `bridge.ts#L148`, which scheduler handles the queue? | Line 148 plus up to two eligible lines on each side |
| Explain `engine.py:148:9` | Line 148 in the named file |
| Explain the retry queue in `worker.ts`. | Lines matching the question in the named file |

The three implicit filenames refer only to the working directory. Dobi Save leaves native `@file` attachments to the client. [Lookup rules and exclusions](docs/local.md#what-triggers-a-read)

> [!IMPORTANT]
> The hook can read a file **before file-tool approval**. Selection runs locally, but your chat provider can receive the selected lines. Sensitive-data checks can miss secrets. Review the [privacy limits](docs/local.md#automatic-prompt-lookups) before enabling it.

[Install Ollama](https://ollama.com/download) and start the app. Pick a model from `ollama list` or pull one. With a single model, use its tag in both setup commands.

```sh
ollama pull granite3.3:8b
python3 dobi-save.pyz ollama auto both --model granite3.3:8b --dry-run
python3 dobi-save.pyz ollama auto both --model granite3.3:8b
python3 dobi-save.pyz ollama auto-status both
```

Review `UserPromptSubmit` in each client and grant trust in Codex after inspection. Start fresh sessions in a non-sensitive project. Try a question above, or ask “In dispatch.log, what is the retry destination for the heliotrope job?” The file must be larger than 4 KiB and no larger than 256 KiB. Missing or unsuitable files leave the chat unchanged.

**Setup checks.** Ollama compares three label formats on fixed examples. If a shorter format preserves all seven numeric fields, a second test checks a repeated lookup with a changed value. Both presentations must return five correct fields and the compact one must save at least four local prompt tokens. A passing profile enables shorter line ranges in both clients and [verified space restoration in Code Mode](docs/automatic.md#restored-spaces-in-code-mode). The hooks and adapter apply these rules without a model call per command. [How calibration works](docs/local.md#repeated-lookups-in-v0220)

Use `--no-calibration` with the same setup options to keep automatic file lookup and use the standard display format. Restart the client after changing profiles.

Set `DOBI_SAVE_AUTO=0` before launching a client to pause automatic context and restore standard labels. Remove the prompt hooks separately with `python3 dobi-save.pyz ollama auto-remove both`. [Review the hook](token_harness/prompt.py) · [Review setup](token_harness/auto_setup.py)

### Automatic model selection

Omit `--model` when you have all three tags below. Dobi Save selects one model for each eligible lookup. Logs take precedence.

| Request | Model |
| --- | --- |
| A `.log`, `.txt` or `.out` file | [DeepSeek R1 8B](https://ollama.com/library/deepseek-r1:8b) |
| Other eligible questions containing how, why, compare, trace, interaction, workflow or lifecycle | [Qwen 4](https://ollama.com/library/qwen4) |
| Remaining focused questions | [Granite 3.3 8B](https://ollama.com/library/granite3.3:8b) |

```sh
ollama pull granite3.3:8b
ollama pull qwen4:latest
ollama pull deepseek-r1:8b
python3 dobi-save.pyz ollama auto both --dry-run
python3 dobi-save.pyz ollama auto both
python3 dobi-save.pyz ollama auto-status both
```

### Instruction-based lookups

If you prefer the assistant to choose when to run a lookup, install the separate helper and guidance. Replace `both` with `claude` or `codex` for one client. Leave off `--model` for three-model routing.

```sh
python3 dobi-save.pyz ollama setup both --model granite3.3:8b --dry-run
python3 dobi-save.pyz ollama setup both --model granite3.3:8b
python3 dobi-save.pyz ollama status both
```

You can also run a lookup directly on a non-sensitive source file without installing either integration.

```sh
python3 dobi-save.pyz local src/worker.py --auto --model granite3.3:8b \
  -q 'How does the job retry after a timeout?'
```

The model ranks a bounded list of blocks. Dobi Save validates the IDs and prints original lines, diagnostics and gaps. The manual command defaults to 4,096 UTF-8 bytes. Use exact searches for identifiers and the original file for edits and complete reviews. [Options and troubleshooting](docs/local.md) · [Selector source](token_harness/local.py)

### Run a local chat

Launch one client with a local model for the entire session. The default is `qwen4:latest`. Pull it first or specify another installed model with tool support and at least 65,536 tokens of context. These commands do not require hook or lookup setup.

```sh
python3 dobi-save.pyz chat codex
python3 dobi-save.pyz chat claude
python3 dobi-save.pyz chat claude --model qwen4:latest -q 'What does a process exit code of zero mean?'
```

Choose one command. Omit `-q` to open the interactive client. The temporary server stops when the client exits. Normal sessions retain their original providers. The local launch routes model inference through Ollama. Client tools, permissions, history and network access still apply. The one-shot Codex path skips apps, plugins, memory reads and subagents to reduce startup context. [Client behavior and limits](docs/local.md#run-a-client-on-a-local-model)

## Benchmarks

### v0.22.0 on 3,869 recorded commands

Both versions ran with automatic Ollama and Dobi Token Lens enabled. The estimated baseline removes both Dobi Save and Dobi Token Lens. The last column measures the change from v0.21.0.

| Client | Commands | Neither tool, estimated | v0.21.0 | v0.22.0 | Saved by upgrade |
| --- | ---: | ---: | ---: | ---: | ---: |
| Codex | 3,866 | 6,203,103 | 5,179,583 | 4,727,619 | 451,964 |
| Claude Code | 3 | 2,825 | 2,703 | 2,703 | 0 |
| **Combined** | **3,869** | **6,205,928** | **5,182,286** | **4,730,322** | **451,964** |

**Where the savings came from.** One helper restored spaces before printing output, so v0.21.0 missed repeated text. Code Mode now checks the entire conversion before reusing prior text. It preserves the original result for JavaScript. This change saved **451,412 tokens**, including later reuse. Shorter numbered headings saved **552**. Across 4,687 results, 585 shrank, 4,095 stayed the same and seven grew by a combined 109 tokens.

- **Overall** the combined saving was **23.78%**. Keeping Lens in the baseline instead gives an estimated 1,412,180 tokens saved by Dobi Save (22.99%).
- **Concentration matters.** One 755-command Codex session saved 44.89% against neither tool. Across the other 3,114 commands, upgrading from v0.21.0 saved 519 tokens (0.01%). Three Claude Code commands are too few to estimate typical savings.
- **Best single result** fell from 3,340 tokens to 45 (98.65%) using four checked references to earlier text. It had no upstream clipping.

The replay uses `o200k_base` for displayed text and result metadata. It excludes other chat traffic, caching, local inference and billing. This sample informed development.

### Did the automatic file lookup help?

None of the 44 recorded inputs qualified for file lookup, so the replay assigns it **zero tokens saved**. In separate tests with synthetic files and local models, each client’s v0.22.0 hook returned the required line on **7 of 7** questions, up from 1 of 7 with v0.21.0. An excerpt saves context only when it replaces a more expensive read.

[Method and verification](docs/benchmark-v0.22.0.md) · [Earlier 2,828-command replay](docs/benchmark-v0.21.0.md) · [Measure your own workload](#measure-token-use-offline)

### Why savings vary by workload

The more of a result that repeats, the more room there is to save. If little repeats, even a very short reference has little effect.

![Illustrative surface. Total share saved equals the repeated share of the original result times the reduction on that share. If half repeats and references remove 80 percent of those tokens, the result is 40 percent shorter.](docs/visuals/reuse-surface.png)

*Illustrative calculation rendered with Soundings Math. The two horizontal directions represent shares from 0% to 100%. Height shows the fraction saved when the rest of the result stays unchanged.*

## Codex Code Mode

The adapter compares whole rows, references to earlier text and a combination of references and [local phrase definitions](docs/display.md#local-phrase-definitions). It chooses the display with the lowest estimated cost. On supported builds the adapter reduces displayed results while JavaScript retains the original output. Use `tuh.recall(2)` to recover a complete earlier read.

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

With one compact [label profile](docs/display.md#optional-shorter-headers-in-v0210), the first reference becomes `[tuh:back1 part1 L1-50]`. Both commands still run. The hook compares exact displayed rows in the current session. Changed rows stay in place and common warnings remain visible. If there is no usable history, the [single-result filters](docs/markers.md) still run. [Try a two-read example](docs/install.md#automatic-session-reuse).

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

1. **Choose eligible output.** The default hook receives the completed Bash result. The nested pre-hook can filter stdout before JavaScript reads it. It skips small text, marked results, excluded commands, common patches and structured data patterns.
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
| Remove automatic prompt lookups | `python3 dobi-save.pyz ollama auto-remove both` |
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

<details>
<summary>Reproduce a comparison and check a failure case</summary>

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

</details>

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
