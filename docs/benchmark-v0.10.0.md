# How much output did v0.10.0 save?

[Home](../README.md) · [Display rules](display.md) · [Measure your own tasks](guide.md) · [Earlier v0.9.0 benchmark](benchmark-v0.9.0.md)

In two Codex Code Mode sessions, **v0.10.0 saved 61,384 displayed tokens over v0.9.0 (6.24%)**. Both versions used the same separate local filter and skipped its results. This comparison isolates the change between releases.

## What the totals include

The replay covers **622 commands and 794 tool results**. One result can contain several commands or none. The totals include unchanged text, script status and all markers. We used a snapshot of ongoing work and tuned the changes on that same sample. The earlier 350-command study used different sessions and counted text after script status.

| Configuration | Displayed tokens | Saved vs neither tool | Reduction |
| --- | ---: | ---: | ---: |
| Neither tool, estimated | 1,180,343 | — | — |
| v0.6.0 with filter, recorded | 1,099,070 | 81,273 | 6.89% |
| v0.9.0 desktop with filter, replay | 983,548 | 196,795 | 16.67% |
| **v0.10.0 desktop with filter, replay** | **922,164** | **258,179** | **21.87%** |

Compared with the recorded setup, v0.10.0 saved an additional 176,906 tokens (16.10%). Compared with v0.9.0, 175 responses shrank by 61,999 tokens, 593 stayed the same and 26 grew by 615 tokens combined.

## Which changes helped?

The old store often discarded results before the next related read. Increasing the maximum read count alone saved nothing in this sample. Increasing the text allowance alone saved 21,826 tokens. Increasing both saved 39,744. The later changes below build on that larger history, so the order affects attribution.

| Changes applied in sequence | Extra tokens saved | Tokens left |
| --- | ---: | ---: |
| Start with v0.9.0 and the existing filter | — | 983,548 |
| Retain more earlier reads and text | 39,744 | 943,804 |
| Index relevant rows and accept intact CRLF endings | 7,431 | 936,373 |
| Group consecutive line numbers | 7,049 | 929,324 |
| Cite repeated plain rows in the current result | 5,789 | 923,535 |
| Match shorter dense blocks and consider more starting positions | 1,371 | 922,164 |

The [display helper](display.md) can now keep up to 256 reads and 1,572,864 UTF-16 code units per session scope, counting original and rendered text together. That is four times the previous limits. Doubling both limits again saved only 2,119 more tokens in the history-only test. Use `tuh.clear()` to drop the current history or request `# token-use-harness:raw` before a sensitive read.

## How much does the result depend on history?

Each row below uses the same baseline. The first two runs replayed 414 display blocks. The last run accepted only 380 exact single displays, leaving the rest at their recorded sizes.

| Replay | v0.9.0 + filter | v0.10.0 + filter | Extra saved vs v0.9.0 | v0.10.0 vs baseline |
| --- | ---: | ---: | ---: | ---: |
| Retain bounded session history | 983,548 | 922,164 | 61,384 (6.24%) | 21.87% |
| Clear history at all ten compactions | 1,060,994 | 1,043,983 | 17,011 (1.60%) | 11.55% |
| Retain history, accept only exact single displays | 1,003,102 | 950,613 | 52,489 (5.23%) | 19.46% |

**Best single display.** A block went from 4,816 tokens without either tool to 3,821 with v0.9.0 and 309 with v0.10.0. That is a 93.58% drop against the baseline and 91.91% against v0.9.0. All 17 references crossed a compaction. Clearing history left 4,823 tokens including the read header, seven more than the original. In the reset run, the largest absolute improvement over v0.9.0 came from two references within one display, which saved 1,733 tokens.

**Retrieval costs.** Of 1,022 references to earlier reads, 771 crossed a compaction. The model can lose sight of text that the helper still stores. The main run assumes no extra retrievals. Recalls, restarts and additional turns can reduce savings.

## Measurement and limitations

1. The recorded setup used v0.6.0 with an independent local filter. We added back 81,273 tokens from 58 matched filter reads to estimate the volume without either tool. The filter selected 40,966 of 122,239 candidate source tokens. We could verify no separate v0.6.0 reduction. Client limits might have clipped larger results. Removing 6,977 tokens of credit from already clipped results reduces combined savings to 21.41%. The direct comparison between versions is independent of this estimate.
2. The native macOS Code Mode host processed recorded text through a stub. No historical commands ran. The main replay used 398 exact displays and 16 clipped displays reproduced byte for byte. Ambiguous, failed and excluded results stayed at their logged sizes. The 414 display blocks alone went from 729,208 recorded tokens to 613,686 in v0.9.0 and 552,302 in v0.10.0.
3. An independent decoder exactly reconstructed all 344 changed displays. Separate recall checks recovered the same 344 originals. Those test calls were outside the workload. All references, 155 local definitions and 2,404 read-header tokens counted toward the result. Lossy previews stayed off.
4. We counted each visible text block once with `o200k_base`. These figures cover displayed text only. They do not measure total model input, cached reads, cost, latency or answer quality. No Claude Code session qualified in this sample. Only aggregate results are public. The repository has no private traces.

For an independent check, try the [synthetic examples](../README.md#try-it-without-installing) and compare matched tasks with the same correctness checks, including every retry and recall.
