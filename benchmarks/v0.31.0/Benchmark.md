# Dobi Save v0.31.0 local latency benchmark

On this Mac the optional Codex speed profile reduced median native display processing from **18.15 to 1.78 ms**. The optional Claude Code worker reduced median Bash hook time from **30.66 to 2.52 ms** with direct process launch. The same worker achieved only **1.58×** in the original memory-heavy replay harness. These numbers measure local work. They exclude model latency and cannot establish how long an entire conversation takes.

## Paired comparisons

Each row pools three alternating-order passes. Ratios use unrounded medians. The last column divides total v0.30.0 processing time by total v0.31.0 processing time. The two cell groups are subsets of Codex validation. Launch methods and reruns are separate experiments.

| Scenario | Pairs | 0.30 median ms | 0.31 median ms | Median speedup | p95 ms | Total speedup |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Codex validation | 2,493 | 18.154 | 1.777 | 10.22× | 44.56 → 2.62 | 11.27× |
| First cell per group | 414 | 21.270 | 1.768 | 12.03× | 39.75 → 3.00 | 12.64× |
| Later cells | 2,079 | 17.238 | 1.779 | 9.69× | 45.57 → 2.58 | 10.99× |
| Codex initial run | 2,493 | 16.315 | 1.537 | 10.61× | 39.80 → 2.08 | 11.83× |
| Claude direct launch | 300 | 30.656 | 2.524 | 12.15× | 49.81 → 13.66 | 7.97× |
| Claude lightweight fork | 300 | 28.896 | 3.725 | 7.76× | 48.61 → 14.42 | 6.09× |
| Claude full archive fork | 300 | 64.220 | 40.578 | 1.58× | 84.48 → 51.43 | 1.61× |

## How much compression was retained?

The 831 final Codex displays contained **733,034** o200k_base tokens before display filtering, **660,981** under v0.30.0, and **724,128** under fast display. That is **63,147 extra tokens (+9.55%)** compared with v0.30.0. Fast display kept 8,906 of the earlier 72,053 tokens saved. Twenty displays shrank and none grew against the unfiltered replay. They were checked with tiktoken. These counts cover the target strings once, excluding prior prints, model input, generated responses and billing. The original replay strings may already include other optimizations.

For a token-limited workflow, enable just the fast Bash hooks and keep normal Code Mode scoring. Fast display is for users who prioritize local latency and accept less compression. The change could slow down a complete workflow if extra model input outweighs the local time saved.

## Codex methodology

The replay reused the [v0.30.0 sample](../v0.30.0/Benchmark.md). Recorded data came from Dec 28, 2026 at 20:36:14 UTC through Dec 29 at 11:42 UTC, split at 07:56 UTC. The first eight eligible results at most from each of 138 session-window groups yielded 331 and 500 records. Sampling favors short sessions.

Each version used a local native Code Mode host with a mocked shell result. No recorded shell command or historical JavaScript was executed. Native sessions were reopened on each pass. The timer covered the request transform, HTTP/2 exchange, native compilation, mock decoding and display through response end. Host launch, session opening, request construction and final decoding were outside it. The mock checked for an installed observer without requesting explicit helper methods. Those methods use a larger script. Median injected bytes fell from 123,473 to 5,943. Original object identity, output contents and prior prints were checked. Final validation also compared output digests across passes for each version. No instability was observed. A separate local relay check exercised one malformed cell and 35 subsequent valid cells with session state.

## Claude Code methodology

The latest window contained only verification fixtures. The same seeded sample of 100 distinct successful historical Bash pairs from 11 Claude Code sessions on Dec 20–25, 2026 was used. Temporary profiles used the generated hook commands, a verified local tokenizer cache and no transcript path. The initial cold event was included. Events ran consecutively and the worker was allowed to stay warm across passes. Production gaps longer than 90 seconds require another startup. At direct launch the first v0.31.0 call took 60.87 ms. All 300 outputs matched byte for byte in each launch test, with 16 nonempty responses per pass.

The original Python driver held the archive in memory and specified the working directory on every subprocess launch. The second driver loaded only the selected records. The direct-launch driver also entered the temporary working directory once and used the system spawn path with no per-call directory override. Both versions used identical launch settings within each comparison. Actual client scheduling, shells, approvals, idle gaps and process cleanup can change performance. These tests do not measure the launcher used by a live Claude Code session.

## Verification

Tests ran on Apple Silicon with Node 25.8.1 and Python 3.13. The local build passed 228 Python tests and 26 JavaScript test files. Separate temporary profiles verified dry run, installation, cold and warm responses, command exclusions, configuration status and rollback for both clients. These initial tests used temporary settings. The original data remains private.

## Installed release verification

A separate run used the installed v0.31.0 desktop bridge and the installed Claude Code hook command. It repeated the three passes above with new native Codex sessions and the direct-launch Claude driver. The Codex token totals were unchanged. All 300 Claude output comparisons matched byte for byte.

| Installed replay | Pairs | 0.30 median ms | 0.31 median ms | Median speedup | p95 ms | Total speedup |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Codex Code Mode | 2,493 | 18.604 | 1.851 | 10.05× | 44.38 → 2.51 | 11.15× |
| Claude direct launch | 300 | 28.353 | 2.401 | 11.81× | 50.01 → 14.06 | 7.97× |

Fresh Codex and Claude Code sessions each processed four read-only fixture commands. Both compacted repeated content, reused a prior result, preserved an end marker and left an excluded read intact. Separate sessions answered a file question through the automatic local lookup without using a tool.

Claude Code with local Qwen also reported its own Bash hook timings. A temporary v0.30.0 profile recorded 49, 36, 61 and 41 ms. The installed v0.31.0 profile recorded 67, 7, 21 and 6 ms. The median fell from 45 to 14 ms (**3.21×**). The first call got slower. One incomplete baseline trial with a mistyped command was discarded and repeated. Four events per version are a functional check, too few to predict typical speed. Codex timing comes from the native replay. No end-to-end chat speedup was established.

[Speed controls and installation](../../docs/speed-v031.md)
