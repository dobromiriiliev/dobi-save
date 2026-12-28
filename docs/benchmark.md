# Dobi Save v0.16.0 on 2,537 Codex commands

[Home](../README.md) · [Previous replay](benchmark-v0.15.0.md) · [Shell matching](display.md) · [Web restoration](automatic.md#numbered-web-and-pdf-results)

**v0.16.0 saved 39,805 more displayed tokens than v0.15.0 across all tools (1.04%).** Web and PDF responses contributed 32,529 tokens, or 81.72% of that gain. The results containing 2,537 shell commands saved 7,276 tokens (0.29%) compared with v0.15.0. The largest percentage improvement from the upgrade on one shell display was **47.09%**, from 172 to 91 tokens.

## Same sample, two scopes

The replay covers 32 fresh Codex sessions and 3,657 results. Of those, 2,388 contained one or more shell commands. The remaining 1,269 included web tools. The first row is a subset of the second. There were no qualifying fresh Claude Code sessions.

| Scope | Neither tool, estimated | Recorded with excerpt filter | v0.15.0 + filter | v0.16.0 + filter | Combined saved | Combined reduction |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Results containing commands | 3,739,197 | 3,269,957 | 2,486,485 | 2,479,209 | 1,259,988 | **33.70%** |
| All tool results | 5,137,160 | 4,667,920 | 3,836,819 | 3,797,014 | 1,340,146 | **26.09%** |

Across the full sample, Dobi Save v0.16.0 removed 870,906 tokens (18.66%) beyond the recorded output. The filter supplied the other 469,240 tokens. The combined rate rose from 25.31% to 26.09%, an increase of 0.77 percentage points using unrounded rates. The estimated baseline without either tool adds back verified differences for 638 excerpt reads. The choices an agent would make with both tools off are unknown.

## Where v0.15.0 still spent tokens

These categories partition the 3,836,819 displayed tokens remaining under v0.15.0. The replay gives zero new credit for an unchanged or ineligible result.

| Category | v0.15.0 | v0.16.0 | What changed |
| --- | ---: | ---: | --- |
| 614 excluded single-command results | 1,120,404 | 1,120,404 | Kept the existing excerpt filter and exclusions intact |
| 1,271 eligible shell displays | 1,055,053 | 1,047,777 | Matched shorter dense rows and repeated fields, searched further for text shifted by edits |
| 108 verified complete web displays | 675,568 | 643,039 | Shared repeated passages within one response and removed repeated quote bars |
| Remaining text outside command results | 674,766 | 674,766 | Left other tools, uncertain or partial web results and surrounding text alone |
| 503 other command results plus status text for eligible displays | 311,028 | 311,028 | Preserved failures, ambiguous or mixed outputs, already marked results and status text |

**Web and PDF output.** v0.15.0 already grouped 14,002 numbered labels into 459 ranges. v0.16.0 uses a closing delimiter for each range and reuses 218 complete rows and 329 exact spans within the same response. With original line labels, those copies alone saved 18,942 tokens. The remaining 13,587 tokens of the upgrade came from the change in range formatting, including interactions at token boundaries. Of 108 responses, 101 shrank, seven tied and none grew. The original 723,197 tokens fell to 643,039, an 11.08% reduction. Source headers and word limits stayed intact. No web text entered session memory.

**Shell output.** The 1,271 eligible displays started at 1,838,525 tokens. v0.16.0 reduced them by 790,748 tokens (43.01%). Shorter dense matches and a deeper search raised the number of shell references from 7,704 to 9,448. Additional word boundaries help match identifiers with mixed case or digits. The history limit stayed at 384 reads and 3,145,728 UTF-16 units per session. Two sessions accounted for 7,266 of the 7,276 additional shell tokens saved.

**Tradeoffs.** Compared with v0.15.0, 692 results shrank by 40,615 tokens, 2,881 tied and 84 grew by a combined 810 tokens. The largest increase was 69 tokens. Thirty sessions improved, two tied and none grew overall. The local shell helper averaged 16.7 ms per eligible display for v0.15.0 and 23.4 ms for v0.16.0, about 6.7 ms extra. This was a two-pass Node timing check with reversed order on the second pass. It excludes the bridge, tools and model.

## Dependence on session history

| Scenario | v0.15.0 + filter | v0.16.0 + filter | Upgrade saved | Combined reduction |
| --- | ---: | ---: | ---: | ---: |
| Retain bounded history | 3,836,819 | 3,797,014 | 39,805 | 26.09% |
| Clear history at all 31 compactions | 4,324,088 | 4,286,905 | 37,183 | 16.55% |
| Reopen every reference across compactions | 4,417,745 | 4,392,440 | 25,305 | 14.50% |
| Strict shell matches only | 3,963,002 | 3,956,321 | 6,681 | 22.99% |

The main replay assumes no extra retrievals. The reopening scenario charges the referenced text once per occurrence, excluding request overhead. v0.16.0 had 5,874 references crossing compactions across 820 results, costing 595,426 tokens under that assumption. v0.15.0 had 4,737 across 782 results, costing 580,926. In this stress test the shell changes alone cost 7,224 additional tokens, while the web improvement kept the overall advantage positive. The strict scenario changes only 1,154 exact, unclipped, single shell helper displays. Each row represents a separate replay or estimate.

## Verification and scope

The native Codex Code Mode host received inert recorded strings through local tool stubs. No historical shell commands, JavaScript or searches ran. The comparison required one successful verified command with a matching display, or one complete direct web call with intact metadata and sufficient display budget. Shell coverage included 1,237 exact matches and 34 reproducible clipped outputs. The host recovered every changed shell display (1,139 for v0.15.0 and 1,143 for v0.16.0) and every changed web display (53 and 101). An independent decoder verified original text and reference offsets. The v0.15.0 replay reproduced the prior per-result totals exactly.

Counts use `o200k_base` on visible output, including labels and definitions. The sample informed development. These numbers estimate displayed text only. Exact recovery does not measure model comprehension, agent retries, billing, cache traffic or total task cost. The changes affect the optional Codex adapter. Claude Code and Python hooks are unchanged.
