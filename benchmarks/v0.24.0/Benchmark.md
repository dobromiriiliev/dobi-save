# Dobi Save adaptive display benchmark

60 fresh sessions. Clean, current and adaptive were all rerun. Each row contains two passes of five tasks.

| Client | Setup | Total tokens | vs clean | vs current | Seconds | Median s | Exact | API proxy |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Codex | Clean | 247,174 | — | -26.3% | 74.90 | 7.14 | 10/10 | $0.415 |
| Codex | Current | 335,324 | +35.7% | — | 70.00 | 6.66 | 10/10 | $1.226 |
| Codex | Adaptive | 233,459 | -5.5% | -30.4% | 71.99 | 7.16 | 10/10 | $0.306 |
| Claude Code | Clean | 81,299 | — | -13.3% | 45.72 | 2.72 | 10/10 | $0.000 |
| Claude Code | Current | 93,817 | +15.4% | — | 53.59 | 4.79 | 10/10 | $0.000 |
| Claude Code | Adaptive | 70,106 | -13.8% | -25.3% | 49.00 | 3.54 | 10/10 | $0.000 |

## Matched comparisons

Each comparison pairs the same task and pass. Negative changes mean lower usage or less elapsed time. A win counts a lower total regardless of answer quality. The final column counts wins where both answers were exact.

| Client | Adaptive vs | Token change | Time change | Tool character change | Token wins | Wins with both exact |
|---|---|---:|---:|---:|---:|---:|
| Codex | Clean | -13,715 (-5.55%) | -3.9% | +0.0% | 6/10 | 6/10 |
| Codex | Current | -101,865 (-30.38%) | +2.8% | +676.5% | 10/10 | 10/10 |
| Claude Code | Clean | -11,193 (-13.77%) | +7.2% | -84.6% | 7/10 | 7/10 |
| Claude Code | Current | -23,711 (-25.27%) | -8.6% | -4.3% | 9/10 | 9/10 |

## What the two changes did

Codex used 139,106 tokens across the six repetitive log sessions, down from 153,611 clean (9.4% less). On the four Python sessions adaptive used 94,353 versus 93,563 clean.

Claude Code used 45,082 tokens across the six repetitive log sessions, down from 56,577 clean (20.3% less). On the four Python sessions adaptive used 25,024 versus 24,722 clean.

The Codex adapter changes only the final text sent to the model. Command events still report the full shell output, so the tool character column above is upstream of the new filter. The current configuration also has a pre-hook that can change that measurement. The [isolated JavaScript replay](Display.csv) measured 5,270 to 42 o200k_base tokens for the queue file. Expanding each repeat marker exactly reproduced the original file. Those counts describe one display and are excluded from live session totals.

Claude Code used a print-mode launcher that recognizes explicit integer input lists. For matching Bash output it checks a supported function using a restricted syntax-tree interpreter. The model receives the computed values in additional context and writes its own final answer. This can cost tokens. No benchmark answers were supplied to the checker, and no model answers were repaired after generation. The previous adaptive arithmetic score was 0/2. See the new per-task exact score below. This small sample cannot establish reliability across other coding tasks.

## Per-task totals

| Client | Task | Clean | Current | Adaptive | Adaptive exact |
|---|---|---:|---:|---:|---:|
| Codex | Build failure | 48,457 | 66,700 | 46,394 | 2/2 |
| Codex | Release audit | 48,803 | 66,726 | 46,430 | 2/2 |
| Codex | Python arithmetic | 45,560 | 66,634 | 45,957 | 2/2 |
| Codex | Queue incident | 56,351 | 66,634 | 46,282 | 2/2 |
| Codex | Dobi Save source | 48,003 | 68,630 | 48,396 | 2/2 |
| Claude Code | Build failure | 13,620 | 16,231 | 11,100 | 2/2 |
| Claude Code | Release audit | 21,258 | 24,232 | 18,730 | 2/2 |
| Claude Code | Python arithmetic | 11,173 | 19,872 | 11,450 | 2/2 |
| Claude Code | Queue incident | 21,699 | 15,524 | 15,252 | 2/2 |
| Claude Code | Dobi Save source | 13,549 | 17,958 | 13,574 | 2/2 |

## How to interpret the numbers

All 60 sessions were freshly run on the same five fixed tasks using the original prompts, fixtures and scoring. Each task runs twice per profile per client. Clean and current alternate order. Adaptive runs in a later block, so cache state, system load and run order can affect timing. Timing includes startup, tool calls and adapter initialization. Compare totals within a client. Exact means the five expected values in order after whitespace normalization with no additional text. The input totals include cache reads, and the reported output is included once.

Clean uses disposable profiles. Current uses the existing personal configuration under the test restrictions. Adaptive uses disposable profiles, so any advantage over current includes the smaller profile. Codex ran GPT-6.3 Astra at low effort with Code Mode, with the adaptive desktop bridge and no hooks in the adaptive arm. Claude Code used local Ollama qwen4:latest, Bash only, restricted cat commands, no external MCP or slash commands and an adaptive post-hook in the adaptive arm. Neither hosted Claude nor persistent profile installation was tested. All three arms include client defaults.

The Codex cost column uses the previous benchmark’s fixed rates of $8 per million uncached input tokens, $0.40 cached and $40 output. These estimates depend heavily on cache hits. Actual ChatGPT charges were unavailable. Local Ollama incurred zero hosted API charges. Electricity, hardware and subscriptions are excluded.

[Sessions](Runs.csv) · [Per-task totals](Tasks.csv) · [Summary](Summary.csv) · [Setup and limitations](../../docs/adaptive.md)
