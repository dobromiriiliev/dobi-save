# Dobi Save v0.17.0 on 2,764 Codex commands

[Home](../README.md) · [Previous replay](benchmark-v0.16.0.md) · [Shell matching](display.md) · [Web restoration](automatic.md#numbered-web-and-pdf-results)

**Dobi Save v0.17.0 saved 1,031,938 displayed tokens (20.71%) on top of an existing excerpt filter.** Of that total, **18,656 tokens** came from upgrading v0.16.0 to v0.17.0, a **0.47%** reduction across the same 3,931 tool results. Shell output contributed 10,736 of those tokens and web and PDF results contributed 7,920.

| Configuration | Displayed tokens | Saved vs baseline | Reduction |
| --- | ---: | ---: | ---: |
| Neither tool, estimated | 5,453,026 | — | — |
| Recorded with a separate excerpt filter | 4,983,786 | 469,240 | 8.61% |
| v0.16.0 + filter, replay | 3,970,504 | 1,482,522 | 27.19% |
| **v0.17.0 + filter, replay** | **3,951,848** | **1,501,178** | **27.53%** |

The two tools together saved **34.90%** on the 2,599 results containing commands. Across all tools, 30 of 32 Codex sessions improved over v0.16.0 and two tied. Clearing history at each context compaction reduced the combined saving from 27.53% to **16.64%**.

This offline replay used a development sample with no qualifying Claude Code sessions. The estimates cover displayed text. Billing, total model usage and task quality require separate measurement.

## Separating command results from web results

The 2,764 commands appeared in 2,599 tool results. The other 1,332 results included 108 complete web displays. The first row below includes the second row and surrounding text. Web results appear separately.

| Scope | Starting tokens | v0.16.0 | v0.17.0 | Upgrade saved | Upgrade rate |
| --- | ---: | ---: | ---: | ---: | ---: |
| All 2,599 results containing commands, vs neither tool | 4,048,753 | 2,646,389 | 2,635,653 | 10,736 | 0.41% |
| 1,439 eligible shell displays, vs recorded text | 2,110,836 | 1,177,712 | 1,166,976 | 10,736 | 0.91% |
| 108 complete web displays, vs recorded text | 723,197 | 643,039 | 635,119 | 7,920 | 1.23% |

The estimated baseline adds back 469,240 tokens verified across 644 matched excerpt reads in 418 results. Both replays kept the filter active and gave no credit for unmatched reads. The baseline holds the agent's choices fixed. Running the same tasks again could produce different choices.

## Where the upgrade helped

**Shell output.** Repeated fields often begin at punctuation, inside a mixed identifier or beside a changing number. v0.17.0 tries more starting positions and shorter aliases. It also compares layouts that leave repeated blocks available for a single reference. Local phrase definitions rose from 1,215 to 1,734. The largest upgrade on a complete result saved **574 tokens (37.15%)**, taking it from 1,545 to 971. Across eligible shell displays, v0.17.0 saved 44.71% relative to recorded text.

**Web and PDF output.** Grouping more short runs of labels and extending the maximum range let the adapter cover 14,858 labels in 636 ranges, up from 14,002 in 459. It reused 348 whole rows and 524 partial passages, up from 218 and 329. A short reference format shares a single legend across four or more copies. The best complete web result fell from 7,368 to 6,796 tokens on upgrade. Web content stays within its own response.

**What stayed unchanged.** Of the 3,970,504 tokens left by v0.16.0, 2,149,753 were outside the eligible display bodies. These included 1,128,159 tokens from 619 single-command results excluded to avoid duplicating the existing filter. Failed commands, ambiguous matches and surrounding status text received no extra credit.

## Tradeoffs

Compared with v0.16.0, 537 results shrank by a total of 20,396 tokens, 3,213 tied and 181 grew by 1,740 tokens. The largest increase was 194 tokens. The formatter estimates token cost locally, so an individual result can cost more under the evaluation tokenizer.

Across two in-memory passes per version over all 1,439 shell displays, the helper averaged 18.67 ms per display for v0.16.0 and 21.36 ms for v0.17.0. The second pair ran in reverse order. The extra 2.69 ms excludes command execution, web formatting, storage I/O and model time.

## Dependence on earlier text

| Full sample scenario | v0.16.0 + filter | v0.17.0 + filter | Upgrade saved | Combined reduction |
| --- | ---: | ---: | ---: | ---: |
| Keep bounded history | 3,970,504 | 3,951,848 | 18,656 | 27.53% |
| Clear history at all 34 compactions | 4,565,721 | 4,545,481 | 20,240 | 16.64% |
| Reopen every reference across compactions | 4,689,531 | 4,668,469 | 21,062 | 14.39% |
| Strict shell matches only | 4,146,341 | 4,136,264 | 10,077 | 24.15% |

The main replay retains up to 384 reads and 3,145,728 UTF-16 units per session and assumes no additional retrieval. In v0.17.0, 6,578 of 10,509 references crossed compactions in 931 results. Reopening those references once per occurrence would add 716,621 tokens, excluding request overhead. The corresponding cost in v0.16.0 was 719,027. The strict test permits only 1,312 exact, unclipped single shell displays and leaves web output unchanged. Each scenario stands alone.

## Verification

The native Codex Code Mode host received inert recorded strings through local stubs. No historical commands, JavaScript or searches ran. The replay used 1,404 exact shell matches and 35 reproducibly clipped outputs. The host recovered every changed shell display (1,288 in each version) and web display (101 in v0.16.0 and 102 in v0.17.0). An independent decoder verified text, source metadata and references. Recovery of a clipped result covers only what reached the adapter.

All 3,931 rows matched the prior v0.16.0 run on this same sample. The [earlier published benchmark](benchmark-v0.16.0.md) covered 2,537 commands. This comparison replays both versions on the larger sample. Counts use `o200k_base` on displayed text, including headers, definitions and references. Exact recovery does not establish how a model uses a reference or how often it needs another read.
