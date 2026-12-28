# Dobi Save v0.20.0 benchmarks

[Home](../README.md) · [Previous release](benchmark-v0.18.0.md) · [Ollama guide](local.md) · [Compare your own runs](format.md)

## Recorded commands

Across 1,666 recorded commands, v0.20.0 with Dobi Token Lens used **426,753 fewer displayed tokens (16.69%)** than the estimated baseline with both tools removed. Upgrading from v0.19.0 saved **1,068 tokens (0.050%)** with Lens held constant. All of that improvement came from Code Mode.

| Client | Commands | Text results | Neither tool, estimated | v0.19.0 + Lens | v0.20.0 + Lens | Saved vs neither | Extra vs v0.19.0 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Codex | 1,663 | 2,027 | 2,553,595 | 2,128,018 | 2,126,950 | 426,645 (16.71%) | 1,068 |
| Claude Code | 3 | 15 | 2,825 | 2,717 | 2,717 | 108 (3.82%) | 0 |
| **Combined** | **1,666** | **2,042** | **2,556,420** | **2,130,735** | **2,129,667** | **426,753 (16.69%)** | **1,068** |

The v0.19.0 preview saved 425,685 tokens (16.65%) against the same baseline. Excluding harness development leaves 1,379 commands with 402,779 tokens saved (17.74%) in v0.20.0, including 1,012 extra over v0.19.0. This subset is already in the combined row.

### What changed

The [Code Mode display helper](display.md#local-phrase-definitions) compares complete rows, references to slices of earlier rows and a mix that leaves shorter repeats available to a local dictionary. It estimates the size of the displayed text, including its definitions. JavaScript keeps the original result.

- Of 950 marked reads, 50 shrank by a combined 1,194 tokens, 16 grew by 126 tokens and 884 stayed the same. The worst increase was 46 tokens.
- The best individual improvement over v0.19.0 was 1,809 to 1,633 tokens (9.73%). The baseline for this result was 3,981.
- The largest percentage reduction against baseline was 1,388 to 51 tokens (96.33%) through session reuse. The largest absolute reduction was 8,660 to 1,303 tokens. Both versions achieved these results.

### How the replay works

1. Hold the same 11 Codex sessions and one Claude Code session fixed. Count displayed tool text and metadata with `o200k_base`. A result may contain multiple commands or none. Keep unchanged results and non-shell tools in the total.
2. Reconstruct the baseline from available original outputs. Expand 41 matched Lens lookups in 40 displays, adding 45,041 tokens while respecting the original output limits. Hold unrecoverable results equal. The commands were never executed again.
3. Replay both displays in order through the native Codex host. Shared histories required 1,922 restoration checks per version for the 950 marked reads. All restored exactly. Count each recorded result once. Check six web results, one numbered output and three Claude Code shell responses separately.
4. Check ordinary user prompts for eligibility without submitting transcripts to a model. None of the 19 prompts named a supported file or matched a project setup question. Some commands belonged to work that started before the sample. A filename in a later shell command cannot trigger an earlier prompt lookup.

The baseline is an estimate of the same work. Removing both tools could change the commands an assistant chooses. The display strategy was tuned on this sample, and three Claude Code commands are too few to generalize. This experiment excludes model responses, global instructions, caching, local compute and billing. Only aggregate results are published.

## Controlled Ollama lookups

The installed v0.19.0 and isolated v0.20.0 prompt hooks received identical questions about public release source files and synthetic fixtures. Each client produced the counts below. A hit means the returned excerpt included the predetermined line. Each context count includes the header, warning, quoting and omission markers.

| Questions per client | v0.19.0 hits | v0.20.0 hits | Full reads | v0.20.0 context | Reduction vs full reads |
| --- | ---: | ---: | ---: | ---: | ---: |
| Five source questions, filename last | 1/5 | 5/5 | 32,949 | 2,278 | 93.09% |
| Same questions, filename first | 0/5 | 5/5 | 32,949 | 1,778 | 94.60% |
| Installation question without a filename | 0/1 | 1/1 | 829 | 122 | 85.28% |
| Three randomized answers in a log, TypeScript and README | 0/3 | 3/3 | 9,245 | 1,007 | 89.11% |

The largest controlled reduction was **98.43%**, from 10,053 tokens to 158 for a question about collision handling in `display.js`. On the one original question handled by both versions, context fell from 700 tokens to 589. A skipped lookup earns no savings credit.

The selector used one local model per question, chosen from Granite 3.3 8B, Qwen 4 and DeepSeek R1 8B. Median hook time was 2.27 seconds over 28 successful v0.20.0 invocations across the two clients. The range was 1.91 to 3.33 seconds on the test machine. Setting `DOBI_SAVE_AUTO=0` suppressed output in every control.

These tests measure the presence of relevant evidence compared with full file reads. A targeted search may already cost less. The assistant might still request more context, so a useful excerpt does not establish a reduction in end-to-end usage. None of these controlled reductions are included in the recorded replay.

## Check on your machine

Use a disposable project with a non-sensitive file larger than 4 KiB and no larger than 256 KiB. Put a unique value in a line such as “The heliotrope job retry destination is wharf-72”. After [enabling the hook](local.md#automatic-prompt-lookups), open a fresh session and ask “In dispatch.log, what is the retry destination for the heliotrope job?” Check the answer and the client's tool activity. Repeat in a new session with a different value and `DOBI_SAVE_AUTO=0`. For a task-level comparison count all follow-up reads and check answer quality in both runs.
