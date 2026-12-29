# Dobi Save

**Shorter tool results for Codex and Claude Code.** Dobi Save replaces repeated logs with counts and unchanged lines with references to earlier output in the same session. New diagnostics stay visible. The Bash filters run locally with Python 3.10+ and need no model or API key.

[**Download v0.32.0**](https://github.com/dobromiriiliev/dobi-save/releases/download/v0.32.0/dobi-save.pyz) · [Install](#install) · [Automatic Ollama](#set-up-ollama) · [Project memory](#project-memory-and-google-drive-for-desktop) · [Code Mode](#codex-code-mode) · [Benchmarks](#benchmarks) · [Release notes](CHANGELOG.md) · [MIT](LICENSE)

[![Synthetic log before and after filtering. Dobi Save replaces 120 identical three-line retries with one copy and a count, retaining the final error. The log shrinks from 5,184 to 92 UTF-8 bytes.](docs/visuals/rolling-blocks.svg)](docs/rabin-karp.md)

**Clean setup comparison** · On [1,000 Python repairs](benchmarks/v0.32.0/repairs/), v0.32.0 used slightly more tokens and took longer in both clients. The speed results below compare two versions of Dobi Save on a different workload.

## What's new in v0.32.0

**20.4% less time across the benchmark suite.** In 36 fresh sessions on one Mac, 18 runs of the same workloads took 153.79 seconds on v0.31.0 and 122.43 seconds on v0.32.0. The largest consistent gain came from focused questions about a single setting.

| Whole-task median | v0.31.0 | v0.32.0 | Speedup |
| --- | ---: | ---: | ---: |
| Codex, nine sessions per version | 9.24 s | 8.73 s | **1.06×** |
| Claude Code with local Qwen, nine sessions per version | 5.94 s | 2.44 s | **2.44×** |
| Both clients combined | 7.76 s | 5.25 s | **1.48×** |

The macOS Bash worker can now start alongside the first hook and prepare its tokenizer before the next request. For eligible questions, automatic lookup can pass a single matching setting to the chat model without launching Ollama to rank excerpts. The focused question finished **5.66× faster** in Claude Code and **2.02× faster** in Codex. Single log reads were slower in both clients, and Claude Code also slowed down on four sequential reads.

[See all six workloads](#benchmarks) · [Speed settings and privacy](docs/speed-v032.md) · [Enable fast hooks](#optional-speed-settings) · [MCP catalog meter](docs/speed-v030.md)

| What you want | Where to start |
| --- | --- |
| Try the filter without changing settings | [Run the demo](#try-it-without-installing) |
| Compact repeated Bash output in either client | [Install the hooks](#install) |
| Shorten Codex Code Mode displays while retaining the original JavaScript result | [Use the desktop or CLI adapter](#codex-code-mode) |
| Answer a focused file question from original lines | [Enable automatic Ollama lookups](#set-up-ollama) |
| Share reviewed project notes between Codex and Claude Code | [Set up local memory or Google Drive](#project-memory-and-google-drive-for-desktop) |
| Run a whole CLI session on a local model | [Launch a local chat](#run-a-local-chat) |
| Measure your own workload | [Audit local files](#audit-your-own-logs) · [Compare paired runs](#measure-token-use-offline) |

## Install

Download [dobi-save.pyz](https://github.com/dobromiriiliev/dobi-save/releases/download/v0.32.0/dobi-save.pyz) and [SHA256SUMS](https://github.com/dobromiriiliev/dobi-save/releases/download/v0.32.0/SHA256SUMS) into the same folder. Verify the file before running it.

```sh
grep '  dobi-save.pyz$' SHA256SUMS | shasum -a 256 -c -
```

Use Python 3.10 or newer. On Windows, substitute `py -3` for `python3` where appropriate.

### Adaptive installation

Prepare the public o200k_base vocabulary once in a Python environment with tiktoken. Use the same cache directory for setup and both clients. See [persistent cache options](docs/adaptive.md). The isolated hooks use this encoding as a common metric. Claude model tokenization can differ. Without the verified cache, adaptive Bash hooks pass through and Code Mode uses its previous conservative filter.

```sh
python3 -m pip install tiktoken
python3 -c "import tiktoken; tiktoken.get_encoding('o200k_base')"
```

Use this option to switch the existing managed filter in place or install it for the first time.

```sh
python3 dobi-save.pyz install both --adaptive --dry-run
python3 dobi-save.pyz install both --adaptive
python3 dobi-save.pyz status both
```

For Codex, refresh the [desktop adapter](#codex-code-mode) or start with `python3 dobi-save.pyz codex`. Adaptive mode removes the legacy nested pre-hook so that only the display adapter handles nested reads. Restart the desktop app after upgrading. Review changed user hooks in both clients. Use `install both --no-adaptive` to return to the standard filter. Existing exclusions are retained. [Decision rules, raw mode and Claude print checks](docs/adaptive.md)

### Optional speed settings

For a faster Bash worker with full Codex display scoring, use `--fast-hooks` alone on an adaptive install. Adding `--fast-display` trades compression for lower Codex processing time. The v0.31.0 display replay measured 9.55% more tool-output tokens with that option. [Worker privacy and rollback](docs/speed-v031.md)

After preparing the adaptive vocabulary above, preview the commands and review the generated hooks. The worker needs a compiler at `/usr/bin/cc` and a private hook directory. Omit `--fast-display` to keep full Codex scoring on a first install, or use `--no-fast-display` to turn it off.

```sh
python3 dobi-save.pyz install both --adaptive --fast-hooks --fast-display --dry-run
python3 dobi-save.pyz install both --adaptive --fast-hooks --fast-display
python3 dobi-save.pyz status both
```

Review changed commands before trusting them. For an existing macOS desktop adapter, run `python3 dobi-save.pyz desktop install --stage-only` and fully quit and reopen Codex. Otherwise follow [Code Mode setup](#codex-code-mode). Start a new Claude Code session. The first call starts a worker that exits after 90 seconds of inactivity. [Requirements and removal](docs/speed-v031.md)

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
uv tool install git+https://github.com/dobromiriiliev/dobi-save@v0.32.0
dobi-save install both
dobi-save status both
```

From a source checkout use `python3 -m token_harness` or run `python3 scripts/build_zipapp.py` and use `python3 dist/dobi-save.pyz`. The previous CLI name `token-use-harness` still works.

**Upgrading to v0.32.0**

1. Use the new application for `install both --dry-run`, then `install both`. Existing exclusions are preserved. If you use [automatic lookup](#automatic-file-questions), repeat `ollama auto both` with your existing model options. If you use the [desktop adapter](#codex-code-mode), refresh it separately.
2. Review the refreshed Bash `PostToolUse` hook and, if enabled, `UserPromptSubmit` in each client. Trust the exact commands you reviewed in Codex. If you already enabled the macOS desktop adapter, run `python3 dobi-save.pyz desktop install --stage-only` to refresh its files. Fully quit and reopen the clients.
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

For example, “What is the retry queue color in `worker.py`?” can return the source line `retry_queue_color = "amber-372"` directly. This shortcut requires a unique multiword setting and a short literal assignment in a supported file. Ambiguous questions keep the standard ranking path. Set `DOBI_SAVE_DIRECT=0` before launching the client to disable just this shortcut. [Eligibility and limits](docs/speed-v032.md)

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

Automatic lookups now skip duplicate passages and keep up to four distinct context blocks alongside pinned evidence. Matching block selections can be reused in the same directory for seven days. The hook checks the current file, query, model tag and candidate blocks each time. [Cache details and controls](docs/project-memory.md#local-ollama-selection-cache)

**Setup checks.** Ollama compares three label formats on fixed examples. If a shorter format preserves all seven numeric fields, a second test checks a repeated lookup with a changed value. Both presentations must return five correct fields and the compact one must save at least four local prompt tokens. A passing profile enables shorter line ranges in both clients and [verified space restoration in Code Mode](docs/automatic.md#restored-spaces-in-code-mode). The hooks and adapter apply these rules without a model call per command. [How calibration works](docs/local.md#repeated-lookups-in-v0220)

Use `--no-calibration` with the same setup options to keep automatic file lookup and use the standard display format. Restart the client after changing profiles.

Set `DOBI_SAVE_AUTO=0` before launching a client to pause automatic context and restore standard labels. Remove the prompt hooks separately with `python3 dobi-save.pyz ollama auto-remove both`. [Review the hook](token_harness/prompt.py) · [Review setup](token_harness/auto_setup.py)

### Automatic model selection

Omit `--model` when you have all three tags below. When a lookup needs ranking, Dobi Save selects one model. Logs take precedence.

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

## Project memory and Google Drive for desktop

Codex and Claude Code can use the same approved notes when opened in the same working directory. Use project memory for decisions, preferences, test results and handoffs. The local commands work on macOS and Linux without a model. The [optional prompt hook](#automatic-file-questions) can bring matching notes into a fresh chat.

### Save a local note

Start in the folder containing the download. Use the same project directory for subsequent commands.

```sh
APP="$PWD/dobi-save.pyz"
cd /path/to/project
python3 "$APP" memory add decision "The replay benchmark reports unusually large sessions separately."
python3 "$APP" memory find "replay benchmark"
```

With the prompt hook enabled, open a fresh session and ask **“What does project memory say about the replay benchmark?”** The hook looks for at least two matching words and can add up to two approved notes. It labels them as untrusted. Verify important details against current sources.

### Exchange notes on macOS

Open Google Drive for desktop and confirm the intended account in Finder. Choose a private folder. Replace the example account and project name below on each participating Mac or checkout.

```sh
python3 "$APP" memory connect --account name@example.org --project example-project
python3 "$APP" memory status
python3 "$APP" memory add workflow "Run the release tests before packaging." --days 30 --share
python3 "$APP" memory sync
```

Dobi Save writes queued notes to `My Drive/Dobi Save/Memory v1/example-project`. The desktop app handles cloud transfer. On a receiving checkout, connect to the same account and project. Run `memory sync`, then `memory review`. Read each note before running `memory approve FULL_RECORD_ID`. Notes remain available locally when Drive is offline.

**What leaves your machine?** Only notes explicitly queued with `--share` are sent by normal sync. They are plain JSON. Avoid secrets, raw code, transcripts and command output. The chat provider can receive matching note text. No Drive permissions change. Ranking fingerprints and block IDs stay local unless you request `memory sync --rankings`. Imported rankings can affect selected lines. Use that option only in a trusted space.

Set `DOBI_SAVE_MEMORY=0` before starting a client to disable automatic memory and ranking reuse. `memory disconnect` stops exchange while keeping local and Drive files. Notes expire for lookup after 90 days by default. Expiry does not delete stored files. [All 13 note types, directory boundaries and removal](docs/project-memory.md) · [Review the implementation](token_harness/memory.py)

## Benchmarks

### v0.32.0 compared with clean client profiles

We graded the same 1,000 Python expression repairs in each configuration, ten per fresh session. Both arms used the same models and a short file read. The clean profiles loaded no Dobi Save, Lens, personal hooks or project guidance.

| Client | Setup | Total tokens | Completed session time | Median | Repairs passed | Model API cost |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Codex | Clean | 2,435,680 | 1,003.5 s | 9.87 s | 967/1,000 | $4.36 est. |
| Codex | v0.32.0 | 2,438,580 | 1,063.9 s | 10.32 s | 973/1,000 | $4.37 est. |
| Claude Code + local Qwen | Clean | 876,484 | 1,352.3 s | 4.05 s | 860/1,000 | $0 |
| Claude Code + local Qwen | v0.32.0 | 893,242 | 1,607.2 s | 6.24 s | 896/1,000 | $0 |

Neither client saved total tokens on these short repairs. Codex prices are API equivalents. Local Qwen incurred no API charge and hardware costs are excluded. Ten interrupted Claude Code attempts returned no token counters. Including their time limits, clean took 1,652.3 s and v0.32.0 took 2,807.2 s. With a 150-second first-attempt cutoff, Claude Code passed 838 repairs clean and 844 with Dobi Save. These figures do not measure hosted Claude or long sessions with repeated reads.

[Full results and uncertainty](benchmarks/v0.32.0/repairs/) · [400 sessions](benchmarks/v0.32.0/repairs/sessions.csv) · [4,000 grades](benchmarks/v0.32.0/repairs/grades.csv) · [Reproduction guide](benchmarks/v0.32.0/repairs/REPRODUCE.md)

### v0.32.0 whole-task speed compared with v0.31.0

We timed client startup through the final answer on generated tasks. Each row represents three pairs of fresh sessions with alternating version order. Codex used gpt-6.3-astra in Code Mode. Claude Code used local `qwen4:latest`. The lookup cache was disabled for this comparison. Results may differ with cached lookups, hosted Claude or other task mixes.

| Client and workload | v0.31.0 median | v0.32.0 median | Change in time |
| --- | ---: | ---: | ---: |
| Codex, focused setting | 8.73 s | 4.33 s | 50.4% less |
| Codex, single log read | 7.03 s | 8.73 s | 24.2% more |
| Codex, four sequential reads | 17.49 s | 15.21 s | 13.0% less |
| Claude Code, focused setting | 7.35 s | 1.30 s | 82.3% less |
| Claude Code, single log read | 2.22 s | 2.44 s | 9.6% more |
| Claude Code, four sequential reads | 6.83 s | 9.18 s | 34.5% more |

Twelve of 18 pairs finished sooner. The fastest individual pair was one Claude Code lookup at 11.44×. The combined median improved 1.48×. On the four-read task Claude Code reported longer model calls while its median Bash hook stayed at 7.5 ms. All answers contained the required fields. In one run per version Qwen also mistook a display reference for original file text.

In a separate ten-pair direct hook test, the median first call fell from 72.45 to 67.09 ms and the next scored call fell from 16.47 to 4.54 ms. Later warm calls were around 2 ms in both versions. These hook timings exclude the chat model and client.

[Full benchmark](benchmarks/v0.32.0/Benchmark.md) · [36 session timings](benchmarks/v0.32.0/Runs.csv) · [Worker timings](benchmarks/v0.32.0/HookTiming.csv) · [Run the worker test](benchmarks/v0.32.0/hook_latency.py)

### v0.31.0 speed compared with v0.30.0

Three alternating-order passes used recorded results without executing historical commands. Codex covered 831 displays from 138 session groups. The first cell per group improved 12.03× and later cells improved 9.69×. Across all 2,493 comparisons, p95 fell from 44.56 to 2.62 ms. Fast display retained 724,128 tokens, compared with 660,981 for full scoring and 733,034 before display filtering.

Claude Code used 100 historical Bash results from 11 sessions. Direct launch included a 60.87 ms first call, followed by consecutive calls with a warm worker. Across 300 comparisons the total processing speedup was 7.97×. The median depended on launch method, from 1.58× for the original archive-loaded driver to 12.15× for direct launch. Client scheduling and idle gaps matter.

**Installed release check.** Repeating the replay with installed files gave 10.05× in Codex and 11.81× for Claude direct launch. Fresh sessions in both clients passed the filtering and exclusion checks. Claude Code’s own four-call hook check measured **3.21×** (45 to 14 ms median), including a slower first call. These numbers describe individual processing steps.

[Full results and methodology](benchmarks/v0.31.0/Benchmark.md) · [v0.30.0 measurements](benchmarks/v0.30.0/Benchmark.md)

### v0.29.0 speed compared with the local v0.28.0 build

| Local processing step | Sample | v0.28.0 | v0.29.0 | Time saved |
|---|---:|---:|---:|---:|
| Codex display, precompiled | 4,847 commands | 53.139 s | 47.703 s | **10.23%** |
| Codex adapter, including fresh compilation | 696 requests | 13.883 s | 12.446 s | **10.35%** |
| Claude Code Bash hook, fresh Python process | 100 results | 10.373 s | 8.582 s | **17.27%** |
| HTTP/2 child-process transport with test receiver | 128 requests | 316 ms | 250 ms | 20.96% |
| In-memory framing with counting sink | 4,847 frames | 424 ms | 18 ms | 95.78% |

These are median totals on an Apple M5 Max. Codex display tests used 57 session files. The Claude Code sample came from 11 earlier sessions because the concurrent window contained only verification fixtures. Transport tests used inert request bodies at recorded lengths. The framing multiplier uses summed times across four passes. Rows overlap and should be read separately.

The Codex adapter dropped from 3,406,036 to 2,617,753 bytes per default adaptive request. In v0.29.0 each request carried the complete vocabulary. The measurements exclude model inference, command execution and billing. They cannot predict a 10× improvement in chat speed. [Method and limitations](benchmarks/v0.29.0/Benchmark.md) · [Per-pass measurements](benchmarks/v0.29.0/Runs.csv)

### v0.26.0 on 1,136 Codex command results

| Configuration | Display tokens | Tokens saved | Reduction |
| --- | ---: | ---: | ---: |
| Without Dobi Save or Dobi Token Lens | 731,831 | 0 | 0% |
| v0.23.0 | 584,137 | 147,694 | 20.18% |
| v0.25.0 | 583,655 | 148,176 | 20.25% |
| **v0.26.0** | **577,670** | **154,161** | **21.07%** |

Compared with v0.25.0, 494 commands improved, 600 tied and 42 grew by 111 tokens combined. The net saving was 5,985 tokens. The largest percentage improvement on one command was 34.83% (89 to 58). No result exceeded the baseline.

This in-sample replay counted displayed text with o200k_base across 51 Codex sessions. It does not measure bills, total conversation tokens, speed or answer quality. No comparable Claude Code commands were available. The earlier 7,702-command study below used a different sample. [Breakdown and methodology](benchmarks/v0.26.0/Benchmark.md)

### v0.25.0 on 7,702 Codex command results

| Display configuration | Tokens | Saved vs raw | Reduction |
|---|---:|---:|---:|
| Without Dobi Save or Lens | 8,540,127 | 0 | 0% |
| v0.23.0 | 6,482,033 | 2,058,094 | 24.099% |
| v0.24.0 | 8,539,017 | 1,110 | 0.013% |
| **v0.25.0** | **6,479,564** | **2,060,563** | **24.128%** |

Across 57 sessions, 5,235 results shrank and 2,467 stayed the same. The biggest percentage reduction reused 400 lines in **11 tokens instead of 5,263** (99.79%). v0.23.0 matched that result. Against v0.23.0, 1,709 commands improved and 854 regressed, for a net saving of 2,469 tokens.

This replay measured displayed text with o200k_base. It cannot establish whole-session savings, billing or speed. All six separate Claude Code results used Lens and stayed at 610 tokens in total. There was no clean Claude baseline. [Method and limitations](benchmarks/v0.25.0/Benchmark.md)

### v0.24.0 on 60 fresh sessions

Each profile ran the same five tasks twice per client. Totals include cached and fresh input plus output. Current means the existing personal profile with v0.23.0 and its other integrations.

| Client | Clean | Current | Adaptive | Saved vs clean | Saved vs current |
| --- | ---: | ---: | ---: | ---: | ---: |
| Codex · GPT-6.3 Astra | 247,174 | 335,324 | **233,459** | 5.55% | 30.38% |
| Claude Code · local Qwen4 | 81,299 | 93,817 | **70,106** | 13.77% | 25.27% |

Codex took 72.0 seconds adaptive versus 74.9 clean and 70.0 current. Claude Code took 49.0 seconds adaptive versus 45.7 clean and 53.6 current. Both clients used slightly more tokens on the Python tasks than clean. Repetitive logs accounted for the savings.

Adaptive ran last in disposable profiles with the Codex display bridge or the Claude print launcher. Comparing with current also measures the removal of unrelated profile context. The persistent installer retains those settings and uses a conservative ASCII estimate for Bash. Hosted Claude was outside this test.

The queue log alone shrank from 5,270 to 42 estimated tokens in a separate JavaScript display replay. Expanding the repeat markers recovered the complete input. This ratio applies only to that display.

[Method and timing](benchmarks/v0.24.0/Benchmark.md) · [All 60 answers](benchmarks/v0.24.0/Runs.csv) · [Reproduce the display check](benchmarks/v0.24.0/README.md)

### v0.23.0 on 3,869 recorded commands

Both releases used the same Token Lens exclusions and automatic Ollama setup. The estimated baseline removes both Dobi Save and Dobi Token Lens. Each percentage uses the corresponding comparison column as its denominator.

| Sample | Commands | Neither tool, est. | v0.22.0 | v0.23.0 | Saved vs neither | Saved vs v0.22.0 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **All sessions** | **3,869** | **6,205,928** | **4,730,322** | **4,701,442** | **1,504,486 (24.24%)** | **28,880 (0.61%)** |
| Without X2 | 3,114 | 5,016,266 | 4,074,650 | 4,072,564 | 943,702 (18.81%) | 2,086 (0.0512%) |
| X2 alone | 755 | 1,189,662 | 655,672 | 628,878 | 560,784 (47.14%) | 26,794 (4.09%) |
| Codex | 3,866 | 6,203,103 | 4,727,619 | 4,698,739 | 1,504,364 (24.25%) | 28,880 (0.61%) |
| Claude Code | 3 | 2,825 | 2,703 | 2,703 | 122 (4.32%) | 0 (0.00%) |

**One Codex session, X2, supplied 92.78% of the upgrade savings.** It was the only session that used a particular space conversion before printing shell results. The new adapter recognized 22 more of those results. Outside X2, reusing dictionary definitions contributed 1,845 of the 2,086 additional tokens saved.

| Source of additional savings | All sessions | Without X2 |
| --- | ---: | ---: |
| Recognizing restored shell output alongside literal lines | 25,680 | 0 |
| Matching longer passages after blank or common lines | 663 | 241 |
| Reusing exact dictionary definitions | 2,537 | 1,845 |

The largest single upgrade reduced one result from 3,797 to 246 tokens (93.52%). Across all 24 sessions, seven improved and 17 stayed level. The median session saved zero additional tokens. Only three Claude Code commands were available.

### Did automatic Ollama or memory help?

None of the 44 historical prompts triggered either lookup, so both contributed **zero** to this replay. In a separate synthetic test, each client returned all seven target lines. The new hook reduced injected text from 1,871 to 1,313 tokens per client (**29.82%**). An excerpt can still increase total usage if the assistant reads the full file afterward.

The replay counts 4,687 visible results and metadata with `o200k_base`. This development sample helped shape the implementation. It excludes other chat traffic, caching, local inference and billing. All 2,453 compacted reads passed exact recall checks.

[Full method and results](docs/benchmark-v0.23.0.md) · [Previous comparison](docs/benchmark-v0.22.0.md) · [Measure your own workload](#measure-token-use-offline)

### Why savings vary by workload

The more of a result that repeats, the more room there is to save. If little repeats, even a very short reference has little effect.

![Illustrative surface. Total share saved equals the repeated share of the original result times the reduction on that share. If half repeats and references remove 80 percent of those tokens, the result is 40 percent shorter.](docs/visuals/reuse-surface.png)

*Illustrative calculation rendered with Soundings Math. The two horizontal directions represent shares from 0% to 100%. Height shows the fraction saved when the rest of the result stays unchanged.*

## Codex Code Mode

The adapter compares whole rows, references to earlier text and a combination of references and [local phrase definitions](docs/display.md#local-phrase-definitions). It chooses the display with the lowest estimated cost. On supported builds the adapter reduces displayed results while JavaScript retains the original output. Use `tuh.recall(2)` to recover a complete earlier read.

When a dictionary entry reads `&B=[d7:A]|`, it reuses the text of slot A from read 7. Inspect that text with `tuh.definition(7, "A")`. Dictionary references stay in the current session. [Display rules](docs/automatic.md#restored-spaces-in-code-mode)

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
| Stop Drive exchange for the current directory | `python3 dobi-save.pyz memory disconnect` |
| Clear cached project rankings | `python3 dobi-save.pyz memory clear-cache` |
| Remove automatic prompt lookups | `python3 dobi-save.pyz ollama auto-remove both` |
| Remove the separate Ollama lookup helpers and instructions | `python3 dobi-save.pyz ollama remove both` |
| Remove only Claude Code Bash hooks and their standard guidance | `python3 dobi-save.pyz uninstall claude` |
| Remove the desktop adapter and login item | `python3 dobi-save.pyz desktop uninstall` |
| Remove both Bash hook installations and their standard guidance | `python3 dobi-save.pyz uninstall` |

### Privacy and troubleshooting

For eligible output, the Bash hooks read a bounded portion of the current client's local session transcript. They use earlier tool results as references. The Bash hooks write no separate history and make no network requests. The optional [Code Mode bridge](docs/automatic.md#local-transport) uses an unauthenticated loopback port on this computer. To keep all results self-contained and prevent transcript reads, install with `--no-session-reuse`. Your client controls its own retention and processing. The harness cannot redact secrets. The optional [Ollama prompt hook](docs/local.md#automatic-prompt-lookups) can read a file before interactive tool approval and include excerpts or approved notes in the chat. Removing hooks leaves [project memory](docs/project-memory.md#controls-and-removal) on disk.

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
