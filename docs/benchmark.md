# Dobi Save v0.14.0 on 1,339 Codex commands

[Home](../README.md) · [Previous replay](benchmark-v0.13.0.md) · [Research](research.md) · [Measure your own tasks](guide.md)

**Dobi Save v0.14.0 saved 6,871 more displayed tokens (0.48%) than v0.13.0** on 1,820 results from two Codex Code Mode sessions. The same separate excerpt filter was present in both replays. Together they saved **650,443 tokens (31.43%)** against the estimated baseline without either tool.

| Configuration | Displayed tokens | Saved vs baseline | Reduction |
| --- | ---: | ---: | ---: |
| Neither tool, estimated | 2,069,286 | — | — |
| v0.6.0 + filter, recorded | 1,905,573 | 163,713 | 7.91% |
| v0.13.0 desktop + filter, replay | 1,425,714 | 643,572 | 31.10% |
| **v0.14.0 desktop + filter, replay** | **1,418,843** | **650,443** | **31.43%** |

With history cleared at every compaction the combined saving was **17.07%**. Of the 1,820 results, 271 shrank compared with v0.13.0, 1,470 stayed the same size and 79 grew. The new matcher added about 3.1 ms per eligible display in a local timing test.

This is a development replay of visible tool text. The sample informed the changes. The automatic gains come from the Codex display adapter. There was no qualifying Claude Code session. Billing, task quality and model comprehension require separate measurements.

## What changed

Three automatic changes account for the difference. The matcher checks exact spans that moved after edits on both ends. The dictionary counts shared prefixes of log fields, including fields inside paths and pipe-separated rows. For numbered source listings, the adapter compares preserving the original numbers against representing them as a range. It charges for definitions, labels and references. The Python hooks stayed fixed. The optional search and offline commands were outside the measured workload.

On the display with the largest improvement over v0.13.0, 2,794 tokens became 2,258. Across all 79 increases the total penalty was 1,448 tokens. The largest increase was 147. Both versions reduced the same unusually repetitive 2,581-token display to 40 tokens (98.45%). That outlier describes a single display.

## Sensitivity to retained evidence

| Replay | v0.13.0 + filter | v0.14.0 + filter | Extra saved |
| --- | ---: | ---: | ---: |
| Two sessions, bounded history | 1,425,714 | 1,418,843 | 6,871 |
| Reset at all 20 compactions | 1,722,562 | 1,716,002 | 6,560 |
| Only unambiguous, unclipped single displays | 1,487,039 | 1,480,826 | 6,213 |
| Last 165 commands, starting empty | 167,691 | 166,988 | 703 |

The primary run keeps at most 384 reads and 3,145,728 UTF-16 units per scope. Of 4,201 references to earlier reads, 2,552 crossed a context compaction. The model may need to fetch evidence again. The estimates assume zero additional retrievals. Clearing history at compactions saved 353,284 tokens against the estimated baseline. The strict run keeps excluded results at recorded size. The final row is a subset of the same sample with 252 results and is not independent validation.

## Verification and limitations

- The frozen sample was recorded with v0.6.0 and the separate filter. The estimated baseline restores 163,713 tokens from 107 matched excerpt reads. It gives no credit for unmatched mentions. A developer without the filter might have requested fewer lines. [See the original coverage checks](benchmark-v0.13.0.md#coverage-and-verification).
- A native Code Mode host processed 868 inert display strings, including 839 exact matches and 29 reproducible clipped displays. No historical shell command ran. An independent decoder and native recall recovered all 770 changed displays. Native checks verified 4,201 prior references, including 1,963 to original text. Of 1,583 partial-line citations, 917 referred to original text.
- Eligible displays went from 1,239,931 recorded tokens to 760,072 under v0.13.0 and 753,201 under v0.14.0. The other 665,642 tokens remained in every recorded or replayed total. Each text block counts once with `o200k_base`. Verification lookups are outside the sample.
- In two standalone passes per version over the 868 blocks, v0.13.0 took 11.87–12.31 seconds and v0.14.0 took 14.62–15.02 seconds. Timing includes input and serialization and excludes model latency. Sharing a machine and the small number of runs limit timing precision.
- The public repository contains synthetic tests and aggregate measurements. Session text and individual records remain private. Use the [budget evaluator](budget.md) on matched tasks to include retries, cache reads and writes, extra retrievals and success checks.
