# Token Use Harness v0.12.0 on 1,174 Codex commands

[Home](../README.md) · [Display rules](display.md) · [Previous benchmark](benchmark-v0.11.0.md) · [Measure your own tasks](guide.md)

**v0.12.0 saved 25,942 more displayed tokens (1.92%) than v0.11.0.** Both versions used the same separate filter on the same two Codex Code Mode sessions. With that filter, v0.12.0 saved **525,976 tokens (28.46%)** against the estimated baseline without either tool.

| Configuration | Displayed tokens | Saved vs baseline | Reduction |
| --- | ---: | ---: | ---: |
| Neither tool, estimated | 1,847,933 | — | — |
| v0.6.0 + filter, recorded | 1,711,971 | 135,962 | 7.36% |
| v0.11.0 desktop + filter, replay | 1,347,899 | 500,034 | 27.06% |
| **v0.12.0 desktop + filter, replay** | **1,321,957** | **525,976** | **28.46%** |

The recorded setup remained on v0.6.0. The newer versions ran offline. v0.12.0 used 390,014 fewer tokens (22.78%) than the recorded output. Only Codex contributed usable data. No fresh Claude Code session qualified. The Python hooks are unchanged.

## Where v0.11.0 missed savings

Of the 1,347,899 tokens remaining in v0.11.0, 747,413 were in replayable displays. Long measurements with different digits often shared their format across intervening lines. Partial line changes defeated full-row matching. Earlier references were verbose, and repeated phrases sometimes competed for the same eight definitions.

The changes below were enabled in order on identical results. Each step includes the cost of new markers and definitions. Attribution depends on the order. Intermediate versions ran through the standalone helper. The complete versions ran through the native Code Mode host.

| Change | Additional tokens saved | Tokens remaining |
| --- | ---: | ---: |
| Start with v0.11.0 and the separate filter | — | 1,347,899 |
| Shorten citations while distinguishing rows that need expansion | 5,594 | 1,342,305 |
| Increase bounded history from 320 to 384 reads and from 2,359,296 to 3,145,728 UTF-16 units | 1,628 | 1,340,677 |
| Match shorter reads and row runs, consider more sources and check estimated cost | 3,870 | 1,336,807 |
| Rank phrases by estimated token density and size, and widen search windows | 3,486 | 1,333,321 |
| Share number patterns across nonadjacent rows | 4,766 | 1,328,555 |
| Cite matching parts of changed rows and compare with whole-row layouts | 6,099 | 1,322,456 |
| Retry a narrower phrase search when all eight definitions fill | 499 | 1,321,957 |

The final replay used 682 partial-row references and 116 shared patterns for 799 nonadjacent rows. It retained the original signs, exponents, padding and line endings. Warnings stayed visible. The larger history and extra comparisons cost local memory and processing time. The renderer uses an estimate when choosing layouts. The benchmark counts the rendered text with `o200k_base`.

## Results and sensitivity to history

| Scope | Commands | Results | Neither, estimated | v0.11.0 + filter | v0.12.0 + filter | Saved vs neither | Extra vs v0.11.0 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Session 1 | 652 | 814 | 1,060,182 | 777,483 | 761,195 | 298,987 (28.20%) | 16,288 (2.09%) |
| Session 2 | 522 | 754 | 787,751 | 570,416 | 560,762 | 226,989 (28.81%) | 9,654 (1.69%) |
| Both sessions | 1,174 | 1,568 | 1,847,933 | 1,347,899 | 1,321,957 | 525,976 (28.46%) | 25,942 (1.92%) |
| Reset history at every compaction | 1,174 | 1,568 | 1,847,933 | 1,581,996 | 1,561,517 | 286,416 (15.50%) | 20,479 (1.29%) |
| Only 697 exact single displays | 1,174 | 1,568 | 1,847,933 | 1,398,292 | 1,376,396 | 471,537 (25.52%) | 21,896 (1.57%) |
| Later commands with history | 327 | 473 | 402,182 | 277,058 | 270,625 | 131,557 (32.71%) | 6,433 (2.32%) |
| Later commands starting empty | 327 | 473 | 402,182 | 303,305 | 298,170 | 104,012 (25.86%) | 5,135 (1.69%) |

Only the first two rows are independent session totals. The following rows overlap. The last two rows cover commands added since the earlier 847-command replay. Starting empty discards history from the first 847 commands and allows each session to accumulate new history. This workload informed development, including the later sample.

**3,464 of 4,302 earlier-read citations crossed a context compaction.** The primary result assumes no additional retrievals. Clearing history at all 17 compactions reduced the combined saving to **286,416 tokens (15.50%)**, still 20,479 fewer than v0.11.0 under the same assumption. The stricter eligibility run keeps history and counts excluded responses at recorded size.

## Individual displays

- **95.43% below original display size.** Session 2, result 110 went from 4,816 tokens to 230 with v0.11.0 and 220 with v0.12.0. All 25 references crossed a compaction. Clearing history raised the v0.12.0 display to 4,786 tokens. With script status included, the main comparison was 4,829 to 243 to 233.
- **83.61% smaller than v0.11.0.** Session 1, result 504 went from 970 to 159 tokens, the largest improvement over v0.11.0 by both percentage and volume. All six references needed retained history. This display originally used 2,526 tokens.
- **7,014 tokens saved on one display.** Session 2, result 42 went from 7,598 to 584. v0.11.0 used 625.
- **78 results grew** by 1,421 tokens combined compared with v0.11.0. The largest increase was 87 tokens. Another 528 results shrank and 962 had the same token count. All totals include regressions.

## Remaining tokens and verification

1. The final 1,321,957 tokens include 721,471 in replayed display blocks. The other 600,486 include script status, 312,250 tokens in single-command responses involving the existing filter or its exclusions, 144,984 in responses without a paired command, 54,738 in multi-command responses and 34,990 in failed-command responses. These totals describe text volume. Much of it requires intact output or falls outside the adapter.
2. The same 1,568 tool results were held fixed, including 762 eligible blocks totaling 1,111,485 original tokens. Of these, 733 matched directly and 29 clipped displays were reproduced exactly. No historical command ran again. The host received inert output strings. The replay counted status lines, headers and all unchanged text. Two results without later usage evidence were excluded.
3. Independent expansion and native recall recovered every changed display, 664 in v0.12.0 and 633 in v0.11.0. Native lookups verified all 4,302 earlier-read references using `tuh.rows()` and `tuh.slice()`. Validation calls were outside the measured workload.
4. The estimated baseline restores 135,962 tokens from 102 matched filter reads across 82 results. The filter selected 72,829 of 208,791 candidate source tokens. Unmatched mentions and unverified v0.6.0 reductions earned no credit. Removing 6,977 estimated tokens of credit on clipped results would lower the combined reduction to 28.19%. Someone without a filter might request less text than the full candidate.
5. The study counts visible tool text once. Billing, total context usage, cached input and task quality require separate measurements.
