# Dobi Save v0.13.0 on 1,339 Codex commands

[Home](../README.md) · [Display rules](display.md) · [Previous benchmark](benchmark-v0.12.0.md) · [Measure your own tasks](guide.md)

**v0.13.0 saved 31,541 more displayed tokens (2.16%) than v0.12.0** on the same 1,820 results from two Codex Code Mode sessions. With a separate excerpt filter held fixed, the combined saving reached **643,572 tokens (31.10%)** against the estimated baseline without either tool.

| Configuration | Displayed tokens | Saved vs baseline | Reduction |
| --- | ---: | ---: | ---: |
| Neither tool, estimated | 2,069,286 | — | — |
| v0.6.0 + filter, recorded | 1,905,573 | 163,713 | 7.91% |
| v0.12.0 desktop + filter, replay | 1,457,255 | 612,031 | 29.58% |
| **v0.13.0 desktop + filter, replay** | **1,425,714** | **643,572** | **31.10%** |

The sample was recorded with v0.6.0 before the upgrade. Both newer versions ran offline on this sample. v0.13.0 removed 479,859 tokens (25.18%) beyond the recorded setup. The comparison counts visible tool text once with `o200k_base`, including script status, definitions and references. The sample guided development. Billing, total context use, caching, extra lookups and task quality need separate measurements. No fresh Claude Code session qualified. The Python hooks are unchanged.

## Where v0.12.0 missed savings

Of 1,457,255 tokens remaining, 791,613 came from 868 display blocks eligible for replay. Suppose one read prints a function, the next prints the same function plus a new test, and a third repeats both. The second display may have replaced the function with a reference. Searching only the displayed rows then misses the continuous match in the third read.

v0.13.0 also searches the original text already held in the same session. One reference can cover the full matching range. It can also cite an unchanged part of an edited line. Original and displayed offsets have separate markers. Matching stops at protected rows. No source lookup follows another reference, reruns a command or retrieves text removed upstream.

483 results with at least one original-text reference accounted for 27,528 of the 31,541 additional tokens saved (87.28%). Those results also benefited from other changes. The table separates the steps by enabling them in order on the same displays. Intermediate figures come from the standalone helper and depend on order. The final build matched the native replay.

| Step | Extra tokens saved | Remaining tokens |
| --- | ---: | ---: |
| v0.12.0 with the separate filter | — | 1,457,255 |
| Match consecutive rows in an earlier original result | 18,149 | 1,439,106 |
| Reuse exact parts of original lines | 2,950 | 1,436,156 |
| Look for longer identifying prefixes and suffixes and compare more candidates | 561 | 1,435,595 |
| Include qualifying single rows and widen the bounded row search | 618 | 1,434,977 |
| Shorten local phrase and number labels | 4,627 | 1,430,350 |
| Expand partial-line candidates and accept denser short spans | 1,872 | 1,428,478 |
| Adjust the minimum row size and density | 1,148 | 1,427,330 |
| Compare narrow and wide phrase searches earlier | 1,616 | 1,425,714 |

Increasing retained history alone saved only 307 tokens. A more aggressive short-row rule added 941 tokens and grew 183 results. Both changes were left out of v0.13.0. History still holds at most 384 reads and 3,145,728 UTF-16 units. Extra comparisons cost time and temporary space. In two alternating standalone passes per version over all 868 displays, v0.12.0 took 4.59–4.62 seconds and v0.13.0 took 9.28–9.42 seconds. That adds about 5.5 ms per display on this machine. These timings include reading and serializing the fixture and exclude model latency.

## Sensitivity to session history

| Scope | Commands | Results | Neither, estimated | v0.12.0 + filter | v0.13.0 + filter | Saved vs neither | Extra vs v0.12.0 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Session 1 | 745 | 948 | 1,221,316 | 859,556 | 843,703 | 377,613 (30.92%) | 15,853 (1.84%) |
| Session 2 | 594 | 872 | 847,970 | 597,699 | 582,011 | 265,959 (31.36%) | 15,688 (2.62%) |
| Both sessions | 1,339 | 1,820 | 2,069,286 | 1,457,255 | 1,425,714 | 643,572 (31.10%) | 31,541 (2.16%) |
| Reset at every compaction | 1,339 | 1,820 | 2,069,286 | 1,735,426 | 1,722,562 | 346,724 (16.76%) | 12,864 (0.74%) |
| Only 796 exact single displays | 1,339 | 1,820 | 2,069,286 | 1,514,166 | 1,487,039 | 582,247 (28.14%) | 27,127 (1.79%) |
| Later commands with history | 165 | 252 | 221,353 | 135,298 | 129,207 | 92,146 (41.63%) | 6,091 (4.50%) |
| Later commands starting empty | 165 | 252 | 221,353 | 169,025 | 167,691 | 53,662 (24.24%) | 1,334 (0.79%) |

The first two rows are distinct sessions. Other rows overlap. The final two cover the same 165 commands added since the 1,174-command snapshot. Starting empty allows new history to accumulate. Both groups informed development.

Of 3,761 references to earlier reads, 2,387 (63.47%) crossed a context compaction. The primary replay keeps bounded history and assumes zero extra retrievals. Clearing history at all 20 compactions reduced the combined saving to 346,724 tokens (16.76%), still 12,864 ahead of v0.12.0 under the same conditions. The strict run keeps history and leaves excluded results at recorded size.

## Individual displays

- **98.45% below the original.** Session 2, result 592 fell from 2,581 display tokens to 324 with v0.12.0 and 40 with v0.13.0. Two of five references crossed a compaction. Clearing history raised the v0.13.0 display to 366 tokens. With script status included, the retained-history result went from 2,594 to 53.
- **7,257 tokens removed from one display.** Session 2, result 42 fell from 7,598 to 341. All eight references crossed a compaction.
- **937 tokens saved over v0.12.0 on one display.** Session 2, result 870 went from 1,376 to 439. The largest percentage improvement over v0.12.0 was 87.65% on result 592 in the same session.
- Across the full comparison with v0.12.0, 589 results shrank, 1,206 were unchanged in size and 25 grew by 172 tokens combined. The largest increase was 30 tokens. All totals include the increases.

## Coverage and verification

1. The estimated baseline restores 163,713 tokens on 107 matched filter reads across 87 results. Those reads selected 77,994 of 241,707 candidate tokens. The 63 unmatched mentions and unverified v0.6.0 reductions earned no credit. Removing 6,977 tokens of estimated credit on clipped results lowers the combined reduction to 30.87%. A person without a filter might read less than the full candidate.
2. The two versions received identical recorded text. Of the 868 eligible blocks, 839 matched directly and 29 were reproducible clipped displays. The native Code Mode host received inert strings. No historical shell command ran again. Two results without a later usage record were excluded. Eligible displays went from 1,239,931 tokens to 791,613 with v0.12.0 and 760,072 with v0.13.0.
3. Independent expansion and native recall recovered all 762 changed v0.13.0 displays. Native lookups verified all 3,761 previous-read references, including 1,585 to original text. Of 1,140 slices, 582 used original text. v0.12.0 had 757 changed displays and 5,325 previous-read references. Validation calls were outside the measured workload.
4. The remaining 665,642 tokens outside eligible displays include status text, 336,114 in results involving the separate filter or its exclusions, 158,707 without a paired command, 71,965 from multiple commands and 37,044 from failed commands. These volumes cannot be assumed removable. The exclusions and conditions for accepting a command were unchanged.
