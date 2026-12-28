# Dobi Save v0.15.0 on 2,116 Codex commands

[Home](../README.md) · [Previous replay](benchmark-v0.14.0.md) · [Research](research.md) · [Measure your own tasks](guide.md)

**v0.15.0 saved 56,127 more displayed tokens than v0.14.0 across all tools (1.64%).** The 2,116 shell commands accounted for 8,498 of those tokens. Separate web and PDF results accounted for 47,629. A separate excerpt filter stayed fixed in both replays.

## Two ways to count the same sample

There were 3,148 results in 32 fresh Codex sessions. Of those, 1,984 results contained one or more shell commands. The other 1,164 results included web tools. Use the first row to evaluate just the shell commands and the second to compare with earlier full-session totals. The rows overlap.

| Scope | Neither tool, estimated | Recorded with filter | v0.14.0 + filter | v0.15.0 + filter | Upgrade saved | Combined reduction |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Results containing shell commands | 3,196,836 | 2,758,085 | 2,076,653 | 2,068,155 | 8,498 (0.41%) | 35.31% |
| All tool results | 4,551,210 | 4,112,459 | 3,431,027 | 3,374,900 | 56,127 (1.64%) | 25.85% |

For the full sample, v0.15.0 removed 737,559 tokens from the recorded text (17.93%). The other 438,751 tokens of the combined 1,176,310 come from 452 matched excerpt reads. The estimate without either tool adds back only their verified source-to-excerpt deltas. We cannot reconstruct the reads an agent would have chosen with the filter disabled.

## What changed

- **Web and PDF results.** v0.14.0 left the labels intact. The [automatic adapter](automatic.md#numbered-web-and-pdf-results) now represents 14,002 line labels in 459 ranges. The 108 verified complete blocks went from 723,197 to 675,568 tokens. Of those, 53 shrank, 55 stayed unchanged and none grew. Every original line was recovered. Citation headers, source records and word limits stayed intact.
- **Shell output.** The [display helper](display.md) can cite multiple literal spans around edits, reuse shorter dense rows and match more repeated fields. Across 1,144 eligible blocks, the original 1,642,255 tokens fell to 960,823 in v0.14.0 and 952,325 in v0.15.0. Two sessions supplied the entire incremental shell gain.
- **Tradeoffs.** Compared with v0.14.0, 524 results shrank by 56,580 tokens in total, 2,567 stayed unchanged and 57 grew by a combined 453 tokens. The largest increase was 88 tokens. Nineteen sessions improved and thirteen tied. Two passes per version in reverse order on the second run through the shell helper averaged 15.0 versus 18.7 ms per eligible block. This local Node measurement excludes tool calls, model time and the desktop bridge.

## Dependence on history

| Scenario | v0.14.0 + filter | v0.15.0 + filter | Upgrade saved | Combined reduction |
| --- | ---: | ---: | ---: | ---: |
| Retain bounded session history | 3,431,027 | 3,374,900 | 56,127 | 25.85% |
| Clear history at all 27 compactions | 3,849,943 | 3,797,221 | 52,722 | 16.57% |
| Reopen every cross-compaction citation | 3,923,871 | 3,877,931 | 45,940 | 14.79% |
| Strict shell matches only | 3,504,061 | 3,496,781 | 7,280 | 23.17% |

The main estimate assumes no new lookups. The reopening test charges the text of each span once per occurrence, including repeated ones. It excludes request overhead. The strict test permits only 1,044 exact, single, unclipped helper displays and leaves all other text at recorded size. When all 1,144 shell matches are allowed but web formatting is disabled, v0.15.0 totals 3,422,529 tokens.

## Method and limits

The native Code Mode host replayed recorded visible blocks through both adapters in isolated sessions. Tool stubs supplied inert strings. No historical command or JavaScript ran, and no web request was repeated. One verified completed command and a matching visible block were required for shell replay. Web replay required a single direct call, an intact string display, recognizable source metadata and sufficient display budget. No shell result was also credited as a web result. An independent decoder reconstructed every changed block and the host checked recall or inline expansion. The main v0.14.0 total matched the previous replay exactly.

Token counts use `o200k_base` on visible text, including headers and definitions. This development sample informed the changes. There were no qualifying fresh Claude Code sessions. Changes affect the optional Codex adapter. The figures do not establish a reduction in billed tokens, cache traffic, total task cost or task time. Exact text recovery alone cannot establish model comprehension. Private transcripts and session identifiers are excluded.
