# Finding repeated blocks with Rabin–Karp

[Overview](../README.md) · [Live filter](../token_harness/hook.py) · [Batch audit](../token_harness/audit.py) · [Matcher tests](../tests/test_blocks.py)

A failed queue worker might print the same three lines 120 times. A line-by-line counter cannot fold that sequence because no line matches its immediate neighbor. A moving window can compare the three lines as a unit.

![Compact queue retry example](visuals/rolling-blocks.svg)

The first marker in the compact result means that the next **three** lines occurred **120 times in total**. The error is outside the block. To reproduce the example, run `python3 -m token_harness demo` from a checkout or `python3 token-use-harness.pyz demo` from the download folder.

## Two paths through the same filter

```mermaid
flowchart TB
    subgraph Interactive["A · Interactive client"]
        A["Completed Bash result"] --> B{"Eligible text?"}
        B -->|No| C["Keep original result"]
        B -->|Yes| D["Index whole lines"]
        D --> E["Compare rolling fingerprints"]
        E --> F["Verify matching text exactly"]
        F --> G["Fold repeats and prefixes"]
        G --> H{"Enough bytes saved?"}
        H -->|No| C
        H -->|Yes| I["Return compact tool text"]
    end
    subgraph Batch["B · Offline audit with two workers"]
        J["Selected files"] --> K["Worker 1 · whole file A"]
        J --> L["Worker 2 · whole file B"]
        K --> M["Filter and count A"]
        L --> N["Filter and count B"]
        M --> O["Collect counts in input order"]
        N --> O
    end
```

## The matching rule

The Rabin–Karp scanner looks for **adjacent exact repeats** within one text field. A [separate four-line index](markers.md#repeated-excerpts) handles exact passages with other text in between. It never compares against other conversations, files or earlier commands. Frequency and order can be evidence. If a warning separates two runs of retries, the warning stays between them.

| Incoming sequence | Possible result |
| --- | --- |
| `ABC ABC ABC E` | Three copies of `ABC`, then `E` |
| `ABC ABC X ABC ABC E` | Two copies of `ABC`, then `X`, two copies of `ABC`, then `E` |
| `ABC ABD E` | Both sequences stay visible |
| `AAA A` | The single-line counter handles this case |

Each letter represents one complete line. The table illustrates matching. Actual short strings pass through unchanged.

### Computing a rolling fingerprint

1. Assign each distinct line a small integer ID within this result. Keep each line’s next occurrence so that candidate windows start with the same text.
2. Build a polynomial prefix table. With base `b = 65537` and arithmetic modulo `2^64`, start with `P[0] = 0` and set `P[i+1] = P[i] × b + id[i]`.
3. Obtain a fingerprint for any window starting at `i` with width `w` using `P[i+w] − P[i] × b^w` under the same modulus. Precomputed powers let the scanner slide or resize a window in constant arithmetic work.
4. Compare the windows at `i` and `i+w`. A different fingerprint rules out equality. **A matching fingerprint still requires exact line-by-line comparison.** Verify every additional copy before increasing the count.
5. Emit a label and one literal block when the count saves space. Move past those copies, leaving the next distinct line available for further inspection.

The algorithm picks the first useful adjacent match at each position. It does not search for a globally shortest encoding. The index uses memory proportional to the number of indexed lines. Each position examines at most 64 candidate widths, with extra work for exact checks. Lookalike text, changes in capitalization, whitespace and Unicode normalization remain distinct.

### Bounds and fallback behavior

| Guard | Effect |
| --- | --- |
| 2–64 lines per candidate | Bounds the search for a period. A longer repeated block may pass through |
| More than 32,768 lines in a field | Skips the multi-line index. Other compact formats can still apply |
| Fewer than 1,024 characters | Leaves the field alone |
| Under 4,096 bytes or less than 20% savings | Skips the original packing formats. [Other formats](markers.md) have separate thresholds |
| Over 2 MiB in a live input event | Skips the whole event |
| Over 7,000 bytes in a direct Codex post-hook replacement | Leaves the original client result in place |

The [test suite](../tests/test_blocks.py) forces every fingerprint to collide, changes a line in the middle of a run, checks boundary widths and reconstructs 250 seeded random inputs from match spans. This verifies the matching decisions. A separate [paired evaluation](format.md) is needed to test the quality of a model answer.

## Parallel work

The interactive hook handles one completed event in one process. Starting a worker pool for each command would add overhead. The offline `audit` command supports **1–8 worker processes** across independently selected files.

```sh
python3 token-use-harness.pyz audit build.log tests.log
python3 token-use-harness.pyz audit --jobs 2 build.log tests.log --json
```

The two runs should return identical counts for unchanged inputs. Every worker processes a complete file, so a chunk boundary cannot split an eligible block. The parent collects sizes in input order even when workers finish out of order. The audit rejects duplicate file identities within a batch, unreadable inputs, NUL bytes, invalid UTF-8 and files over 2 MiB. Use regular text files. Diagnostics can include a failing path. A successful report contains counts and file positions only.

The audit measures the standalone text filter before command exclusions, client wrappers and truncation. It does not modify the files. Compare wall time on your own workload before adding workers. Process startup can cost more than the saved work for small inputs.

## Research context

The [architecture and parallelization figure](https://www.researchgate.net/figure/a-System-Architecture-b-Parallelization-of-Rabin-Karp-Rolling-hash-algorithm-using_fig4_330911554) from Naga Malleswari TYJ and Vadivu G’s [2019 paper in the Journal of Cloud Computing](https://doi.org/10.1186/s13677-019-0125-z) describes deduplication for virtual machine migration. The authors divide boundary detection and hashing between threads. Their system operates on disk images.

Here the natural boundary is a complete output line. The live path uses a prefix table and exact comparisons. Parallelism applies across whole files during an offline audit. The diagram above describes this repository’s implementation. The example measurements come from [local synthetic inputs](../token_harness/demo.py).
