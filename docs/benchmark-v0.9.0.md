# How much output did v0.9.0 save?

[Home](../README.md) · [Matching rules](display.md) · [Desktop and CLI setup](automatic.md) · [Measure a complete task](../README.md#measure-token-use-offline)

Across 350 commands in six Codex Code Mode sessions, **v0.9.0 saved 13,017 more displayed tokens than v0.8.0**. That is a 3.41% drop in output size. Both versions ran with the same existing local filter and exclusions. The filter runs separately and is optional.

| Configuration | Displayed tokens | Saved vs neither tool | Reduction |
| --- | ---: | ---: | ---: |
| Neither tool, estimated | 425,236 | 0 | 0.00% |
| Existing filter only, recorded | 422,612 | 2,624 | 0.62% |
| v0.6.0 with filter | 422,148 | 3,088 | 0.73% |
| v0.8.0 desktop with filter | 382,217 | 43,019 | 10.12% |
| **v0.9.0 desktop with filter** | **369,200** | **56,036** | **13.18%** |

Relative to the recorded output with the filter alone, the harness saved 53,412 of 422,612 tokens (12.64%). The combined saving grew from 43,019 to 56,036 tokens, a 30.26% increase in tokens saved.

## Why matching order matters

An early substitution can hide a line that already appeared in a previous result. v0.9.0 keeps the classic repeated-block, range, path and excerpt filters. For eligible nested reads, it then checks for matching lines across displays before abbreviating phrases within the current result. A later result can cite only plain lines. [How references work](display.md#read-and-resolve-references)

| Change applied in sequence | Additional tokens saved | Tokens left |
| --- | ---: | ---: |
| Start with v0.8.0 desktop and the existing filter | — | 382,217 |
| Keep classic filters and defer phrase replacement | 1,231 | 380,986 |
| Shorten phrases after matching lines | 5,447 | 375,539 |
| Refine phrase boundaries and match shorter, dense rows | 785 | 374,754 |
| Keep up to 64 reads under the same text limit | 5,554 | 369,200 |

The order matters for interpreting each incremental result. Doubling the text limit in a separate trial produced no additional savings. The v0.9.0 limit was 393,216 UTF-16 code units per scope.

## Where it helped and where it cost more

- Compared with v0.8.0, 96 responses shrank, 220 stayed the same and five grew by 114 tokens combined. The largest improvement on one response was 2,041 to 618 tokens (69.72%). The largest increase was 55 tokens.
- Both releases cut one result from 1,958 to 363 tokens (81.46%) against the baseline. The best full session with v0.9.0 saved 17,891 of 94,374 tokens (18.96%).
- v0.9.0 beat v0.8.0 in all six sessions. Five beat the estimated baseline. In the sixth, the existing filter added 110 tokens and v0.9.0 recovered 53, leaving 57 extra.
- The early filters saved 607 tokens. The display helper saved 54,257 after counting references and definitions. Its 208 read headers cost 1,452, leaving 52,805 net. Together with 2,624 saved by the existing filter, these add up to 56,036.

## What happens when history is lost?

The main replay kept a bounded history for each session and assumed no extra recalls. Each alternative below changes one assumption. Both percentage columns use the same estimated 425,236-token baseline.

| Replay | v0.8.0 with filter | v0.9.0 with filter | Extra saved by v0.9.0 |
| --- | ---: | ---: | ---: |
| Retain history | 382,217 (10.12%) | 369,200 (13.18%) | 13,017 |
| Skip 35 displays that were already clipped | 393,691 (7.42%) | 385,028 (9.46%) | 8,663 |
| Clear history at each recorded context compaction | 409,254 (3.76%) | 401,942 (5.48%) | 7,312 |

A stored reference can outlive the model’s view of the earlier result. Recalls, app restarts, evictions and extra turns can reduce savings. Clear history after resets and check the cost of recalls on your own tasks.

## Measurement and limitations

1. The private sample contains 350 unique commands grouped into 321 responses. Some responses contain several commands. Each visible text block after the script status counted once using `o200k_base`. Only changes with a subsequent usage record received credit.
2. The baseline estimates output without the harness or the existing filter. Eight of ten shortened filter results could be reconstructed from matching inputs under the same output limits. Two remained at their recorded sizes. Both versions skipped all 34 commands handled by the other filter.
3. The bundled macOS Codex Code Mode host processed recorded results as inert data. Historical commands never ran. The display step covered 207 exact matches and 35 clipped displays reproduced byte for byte. The remaining 108 commands received no display savings.
4. All changed representations expanded exactly. Validation recovered all 208 stored originals. Those deliberate test recalls were outside the measured workload. Lossy previews stayed off.
5. The same sample informed development. Only aggregate results are public, so the exact private replay cannot be reproduced from this repository. These counts measure displayed text. They do not establish accuracy on new tasks, Claude Code savings, full model input, cache usage, latency or billing.

For an independent check, run the [synthetic examples](../README.md#try-it-without-installing), then compare matched tasks with the same correctness checks and all retries, headers and recalls included. Keep private logs outside the repository.
