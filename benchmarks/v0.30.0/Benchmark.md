# Dobi Save v0.30.0 speed benchmark

The local build used **16.95% less processing time** across the selected Codex and Claude Code replays. The median total fell by 5.05 seconds over 931 events, a **1.20×** speedup. This falls short of the 10× target. Model inference, real shell execution, API latency, billing and answer quality are outside the measurement.

| Local work | Events | v0.29.0 | v0.30.0 | Change in time |
|---|---:|---:|---:|---:|
| Codex native Code Mode | 831 | 21.214 s | 17.162 s | −19.10% |
| First cell of each sample group | 138 | 3.008 s | 3.183 s | +5.83% |
| Later cells | 693 | 18.206 s | 13.979 s | −23.22% |
| Claude Code Bash hook | 100 | 8.560 s | 7.564 s | −11.63% |
| Combined local work | 931 | 29.774 s | 24.726 s | −16.95% |

First and later cells are subsets of the Codex row. Each reported time is the median of three pass totals. Combined time sums the two clients within each pass before taking the median. It reflects this sample mix. All three combined passes improved, by 16.67–17.43%. [Pass totals](Runs.csv)

## What got faster

The adaptive bridge sent **123,473 bytes** on a typical repeat cell instead of 2,617,753, a **21.2× smaller prefix**. This is a byte ratio. Across all 831 calls, including cold starts, the prefix total fell from 2,175,352,743 to 447,458,127 bytes. The native runtime still compiles a smaller script in every cell. Some large outputs need nearly the entire cached vocabulary during scoring. First calls are slower because they write tokenizer data to session storage. The median of per-pass Codex event medians fell from 22.57 to 17.79 ms and the corresponding 95th percentile from 50.00 to 43.64 ms.

A separate cold-start test used 20 alternating pairs of new Node processes. Median launch through prefix creation fell from 109.05 to 87.84 ms. The packed public vocabulary was identical. These synthetic measurements are excluded above.

## How the replays worked

- The baseline was v0.29.0 at commit 061c5a2. Tests ran on the same Apple Silicon Mac with Node 25.8.1 and Python 3.13. Each pair alternated execution order. Some passes overlapped parity checks and tests, so absolute times may vary. No original shell command or historical JavaScript was run.
- Codex input came from Dec 28, 2026 at 20:36:14 UTC through Dec 29 at 11:42 UTC, split at 07:56 UTC. After excluding ambiguous command groups, Lens lookups, already filtered, empty and other unrecoverable outputs, the two windows contained 1,643 and 7,783 eligible records. A session spanning both windows forms two groups.
- The native comparison took up to eight eligible records per group. It covered 331 in the first window and 500 in the second. Results improved 21.07% and 18.01% respectively. This sample emphasizes short sessions. Each pass used fresh native sessions, mocked tools and serialized historical inputs. The timed path covered the adapter transform, local HTTP/2 transport, native cell compilation, mock data decoding and display through response end. It excluded process launch, session opening, request assembly and final response decoding. The mock result replaced all external tools. All 2,493 pairs returned identical text, including 555 transformed displays per pass.
- An additional single-pass test compared **all 9,426** records in four parallel Node workers. Each retained group order and used the adapter compiled once per version per worker. Every final display matched, with raw object identity and numbered recall checked. Summed event time was 146.95 vs 134.66 seconds, **8.37% lower**. This is a display-only diagnostic with different timing boundaries. Do not add it to the table.
- The latest Claude window contained 12 verification fixtures. For actual usage we reused 100 distinct Bash command/result pairs selected with seed 290 from 10,322 eligible historical pairs. The sample covered 11 sessions from Dec 20–25, 2026. Each call started the version’s actual isolated Python hook in a temporary profile with a verified vocabulary and no transcript supplied. Sixteen replies per pass were nonempty. All 300 paired responses were byte-identical. The median individual call in the middle pass rose from 71.41 to 72.68 ms, with a small increase in all three passes.
- A separate native relay check sent a malformed first cell followed by 35 valid cells. It verified recovery, adapter availability and session state across a refresh. No live profile or approval settings changed.

## MCP tool definitions

Following [Vasanthan K’s guide to MCP schema overhead](https://medium.com/@vasanthank29/cutting-mcp-token-overhead-designing-tool-schemas-agents-can-afford-57c0c28b4ed3), the offline meter counted a compact array of seven Dobi Drive definitions from the local source. Keeping the five read tools would reduce 546 to 304 tokens. Exporting just search and content reading reduced **546 to 153 tokens**, or **71.98%**. The latter counts were cross-checked with tiktoken o200k_base. These are schema estimates. Client formatting, discovery, caching and Claude tokenization can change actual usage. No live tools were disabled and no estimate was added to the speed benchmark.
