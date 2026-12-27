# Token Use Harness v0.11.0 on 847 Codex commands

[Home](../README.md) · [Display rules](display.md) · [Previous v0.10.0 benchmark](benchmark-v0.10.0.md) · [Measure your own tasks](guide.md)

**v0.11.0 used 51,924 fewer displayed tokens than v0.10.0 (4.62%).** With the same separate filter enabled, the combined reduction against the estimated baseline without either tool reached **374,910 tokens (25.93%)**. Both sessions improved.

The two recorded Codex Code Mode sessions contain 1,095 tool results from 847 commands. A result can include multiple commands or none. The sample informed development, so these are in-sample estimates. The live setup remained on v0.6.0 with the filter. Both newer versions ran offline on the same results. No fresh Claude Code session qualified, and the Python hooks are unchanged.

## Results by session

| Sample | Commands | Results | Neither, estimated | v0.10.0 + filter | v0.11.0 + filter | Saved vs neither | Extra vs v0.10.0 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Codex 1 | 496 | 614 | 883,830 | 686,619 | 648,060 | 235,770 (26.68%) | 38,559 (5.62%) |
| Codex 2 | 351 | 481 | 561,921 | 436,146 | 422,781 | 139,140 (24.76%) | 13,365 (3.06%) |
| **Total** | 847 | 1,095 | 1,445,751 | 1,122,765 | 1,070,841 | 374,910 (25.93%) | 51,924 (4.62%) |

The recorded setup used 1,336,207 tokens, saving 109,544 (7.58%) against the estimated baseline. The v0.10.0 replay saved 322,986 (22.34%) against the same baseline. v0.11.0 saved a further 265,366 tokens (19.86%) over that recording. Compared with v0.10.0, 384 results shrank, 703 stayed the same and 8 grew by 103 tokens combined. The largest increase was 39 tokens.

## Where v0.10.0 missed savings

Of the 1,122,765 tokens left in v0.10.0, 649,206 were in 540 replayable display blocks. A leading brace or bracket excluded 36 of those blocks even when a command printed multiple kinds of output. Repeated measurements often differed in every row. Earlier phrase substitutions could prevent an otherwise exact match, and 1,333 citations to previous reads plus 185 citations within a display carried their own token cost.

v0.11.0 accepted 29 additional mixed reports, totaling 41,721 original display tokens. It packed 2,314 rows into 147 numeric tables and made 114 citations that expand earlier table cells or local phrases. It retained the exact spelling of numbers, including signs, padding, decimal places and exponents. Matching excludes references and protected diagnostics.

The following steps were enabled in sequence on the same data. Attribution depends on order. Intermediate configurations ran through the standalone display helper. The complete releases ran in the native host.

| Change | Extra tokens saved | Tokens remaining |
| --- | ---: | ---: |
| Start with v0.10.0 + filter | — | 1,122,765 |
| Recognize data samples followed by plain text or code | 15,600 | 1,107,165 |
| Retain more recent reads and text per session | 5,742 | 1,101,423 |
| Shorten row citations and omit duplicate endpoints | 7,092 | 1,094,331 |
| Pack numeric columns and match earlier rows after expanding their local definitions | 14,299 | 1,080,032 |
| Try more repeated phrases, including long pairs | 4,322 | 1,075,710 |
| Compare layouts with and without phrase definitions | 4,869 | 1,070,841 |

The session limit rose from 256 to 320 reads and from 1,572,864 to 2,359,296 UTF-16 code units for original and rendered text together. This trades more local memory and processing for fewer repeated rows. The display compares possible layouts with a size estimate. The benchmark scores their actual text with `o200k_base`.

## What happens when context is compacted?

| Replay assumption | v0.10.0 + filter | v0.11.0 + filter | Saved vs neither | Extra vs v0.10.0 |
| --- | ---: | ---: | ---: | ---: |
| Retain bounded history per session | 1,122,765 | 1,070,841 | 374,910 (25.93%) | 51,924 (4.62%) |
| Clear history at all 13 compactions | 1,271,112 | 1,240,605 | 205,146 (14.19%) | 30,507 (2.40%) |
| Retain history, allow only 492 exact single displays | 1,158,983 | 1,111,073 | 334,678 (23.15%) | 47,910 (4.13%) |

The main run assumes no extra calls to recover earlier output. **1,211 of 1,528 citations to earlier reads crossed a compaction.** Codex can summarize away text that the helper still holds. Retrievals can reduce the benefit. The reset run measures the effect of discarding that history. The last run changes only display eligibility, counting excluded results at their recorded sizes.

## Largest individual changes

- **95.22% fewer tokens on one display.** Session 2, result 110 went from 4,816 tokens to 309 in v0.10.0 and 230 in v0.11.0. All 17 references depended on retained history. With resets this display used 4,810 tokens. With script status included the main comparison is 4,829 to 322 to 243.
- **85.13% fewer than v0.10.0 on another display.** Session 1, result 538 went from 1,116 to 166 tokens. Its original display was 1,109 tokens.
- **6,973 tokens saved on a single display** was the largest absolute drop against baseline. Session 2, result 42 went from 7,598 to 625. v0.10.0 used 711.
- **1,635 extra tokens saved over v0.10.0** was the largest absolute improvement. Session 1, result 76 went from 2,104 to 469 in both the main and reset runs.
- **85.40% fewer tokens with resets** was the best single display under that assumption. Session 2, result 475 went from 2,028 to 296. v0.10.0 used 326.

## Remaining limits

The final 1,070,841 tokens include 597,282 in the replayed blocks. The other 473,559 cover excluded or ambiguous commands, surrounding text and status lines. Within those results, 246,195 were in single-command responses involving the existing filter or its exclusions, 116,085 in responses with no associated shell command, 45,767 in multi-command responses and 26,966 in failed-command responses. Only a portion of that text may be compressible. The adapter keeps existing exclusions and avoids filtering partial or failed output.

## Verification and baseline

- Both releases processed the same inert command results through the bundled native Codex Code Mode host. No historical command ran again. Of the 540 eligible blocks, 517 matched directly and 23 clipped displays were reproduced exactly. The replay kept every unaffected response, script status, reference, header and definition in the totals.
- An independent decoder recovered every changed display, and native recall matched the original text for all 454 changed v0.11.0 displays and 425 changed v0.10.0 displays. A separate validation checked all 1,528 earlier-read citations through `tuh.rows()`. Validation calls were outside the workload.
- The baseline restores 109,544 estimated tokens from 77 matched filter reads in 63 responses. The filter selected 52,988 of 162,532 candidate source tokens. No separate v0.6.0 saving was verifiable. Unmatched mentions received no credit. Removing 6,977 tokens of estimated savings on clipped results gives a combined reduction of 25.57%. Client limits could affect other results too.
- The study counts visible tool text once. It does not measure total model input, cache use, billing, task quality or future Claude Code usage.
