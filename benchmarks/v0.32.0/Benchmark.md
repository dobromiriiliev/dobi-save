# Dobi Save v0.32.0 • Fresh session benchmark

**The median across this mix fell from 7.76 to 5.25 seconds (1.48×).** The 18 v0.32.0 tasks took 122.43 seconds total, down from 153.79 seconds (20.4% less time). Twelve of 18 pairs finished sooner. The 10× end-to-end target remains open.

## Whole-task wall time

Three matching runs per version and workload, using fresh clients on one Mac. For each client the combined median pools all nine sessions per version. Totals are shown separately to distinguish latency from time spent on the full workload.

| Client and task | v0.31.0 median | v0.32.0 median | Speedup | Pairs faster |
| --- | ---: | ---: | ---: | ---: |
| Codex • focused setting | 8.73 s | 4.33 s | 2.02× | 3/3 |
| Codex • single log read | 7.03 s | 8.73 s | 0.81× | 1/3 |
| Codex • four sequential reads | 17.49 s | 15.21 s | 1.15× | 2/3 |
| **Codex combined** | **9.24 s** | **8.73 s** | **1.06×** | **6/9** |
| Claude Code • focused setting | 7.35 s | 1.30 s | 5.66× | 3/3 |
| Claude Code • single log read | 2.22 s | 2.44 s | 0.91× | 1/3 |
| Claude Code • four sequential reads | 6.83 s | 9.18 s | 0.74× | 2/3 |
| **Claude Code combined** | **5.94 s** | **2.44 s** | **2.44×** | **6/9** |

Codex took 102.11 → 86.20 seconds total (15.6% less). Claude Code with local Qwen took 51.68 → 36.23 seconds (29.9% less). We used generated tasks throughout.

## Where the time went

**Focused settings.** The fastest relative pair was one Claude lookup, 7.350 → 0.643 seconds (11.44×). Across the three Claude trials the prompt hook itself fell from 3,605 to 42 ms median (85.83×). The old path ran local model ranking and Claude made an extra grep call each time. The new path supplied one original setting line and all three answers used zero tools. Generated output length also differed. Codex used zero tools on this task with either version.

**Reads.** The single-read median rose 24.2% in Codex and 9.6% in Claude Code. In the four-read task Claude Code's median Bash hook time remained 7.5 ms over 12 calls per version. Its median reported API time increased from 4.85 to 7.30 seconds and median output rose from 551 to 724 tokens. The median wall time rose 34.5% even though two pairs were faster. The differing response lengths and small sample do not establish a causal explanation for every slowdown.

In one session the first v0.31.0 Bash hook took 2,186 ms in the live check. This outlier is included. It did not recur in ten separate cold-start trials. Even removing all four v0.32.0 Bash hooks in the middle four-read run would save at most 27 ms out of 9.18 seconds if everything else stayed fixed. Reaching a typical 10× gain requires avoiding model work, especially unnecessary turns.

**Answer checks.** All 36 answers contained the requested values or displayed markers. This is a field check only. On one four-read trial per version, Qwen incorrectly described a display reference as actual file contents. One baseline single-read answer also added labels despite a request for values alone. Dobi Save did not change the underlying files. Avoid relying on compression markers for claims about original bytes.

## Post-install checks

Six additional fresh sessions verified the installed release. We excluded these from the timing tables. In each client, a focused question and a rephrased question returned the expected values without any tool calls. A four-read sequence verified abbreviated output, reuse of earlier text, preservation of the final error code and unmodified output for an excluded command.

Separate checks of the installed hooks confirmed that the focused question used the literal match and the rephrased question used local Ollama. Both clients skipped a fixture containing a synthetic password. Their worker replies matched standalone Python output, and all three configured command exclusions passed.

## Independent worker checks

Ten alternating pairs used a fresh temporary Claude profile per version per pair. Direct invocation of each generated hook received the same synthetic repeated log four times, without a transcript. The 250 ms gap between calls one and two is outside the timings. Installation, compilation and the chat client are excluded. Every reply matched across versions and calls.

| Direct hook call | Prior median | Candidate median | Speedup |
| --- | ---: | ---: | ---: |
| First process launch and scoring | 72.45 ms | 67.09 ms | 1.08× |
| Next scored request | 16.47 ms | 4.54 ms | 3.62× |
| Third request | 2.12 ms | 2.01 ms | 1.06× |
| Fourth request | 1.96 ms | 1.99 ms | 0.99× |

## What the earlier 3.21× measured

The prior Claude Code comparison timed four Bash hooks in each version. The v0.30.0 calls took 49, 36, 61 and 41 ms. In v0.31.0 they took 67, 7, 21 and 6 ms. Dividing the medians gives 45/14 = 3.21×. Summing them instead gives 187/101 = 1.85×. Those hooks saved 86 ms across the full four-command sequence. A direct-launch replay with consecutive calls and no transcript path measures different work.

On the first v0.31.0 event the foreground process imports Python modules, starts a separate Python worker, handles the event and can load tokenizer data itself. The worker loads its own tokenizer on its first scored candidate. A noncompressible read can defer that cost to a subsequent duplicate. Live events may also require transcript lookup. The 21 ms call was a duplicate read. Its timing is consistent with lazy loading, though that earlier trace cannot attribute every millisecond.

## What changed

- On supported macOS systems the native client starts the isolated worker alongside the foreground hook. The worker primes the verified tokenizer if a local index is present. The earlier Python startup path remains available as a fallback.
- A focused automatic lookup can now return a single eligible literal setting as source evidence without launching Ollama for ranking. The chat model still answers the question. Ambiguous, unsupported or diagnostic-heavy files retain the earlier path. Existing file and sensitive-data checks apply.
- Neither change rewrites the shell command. The Codex JavaScript display implementation, underlying chat models, user trust and project memory policy are unchanged.

## Method and limitations

Each version ran three trials per task per client. The 36 fresh processes ran sequentially, alternating version order within each task and rotating the task order. Both versions used temporary profiles, adaptive filtering, fast Bash workers, fast Codex display, matching command exclusions and automatic prompt lookup. No extra guidance, recall hooks or custom MCP servers were added. Lookup memory was disabled to compare uncached selection. This favors the shortcut over workloads where the prior rank cache hits. Sessions shared each version's profile, so a worker could remain warm for 90 seconds across sessions.

- Codex used an ephemeral read-only app-server thread with Code Mode, gpt-6.3-astra and low reasoning effort. Timing covers client launch, initialization, hook checks and the turn through completion. Server teardown is excluded.
- Claude Code used a new print-mode process with local qwen4:latest, low effort and a separate already-running loopback Ollama server. Timing covers process creation through exit. Automatic ranking uses the usual separate local Ollama process. These results do not measure hosted Claude. The client reports its own hook and API durations. Treat these as diagnostics, since they may overlap other work.
- The setting question used a generated 251-line Python file with one literal assignment and 250 distractors. It was the same fixture previously used to check automatic lookup. The single-read task requested five values from a queue log. The four-read task required separate sequential reads of a repeated file, two equal files and an excluded file. It used the existing client-specific fixtures and checked displayed lines and an end marker. The task deliberately disallowed batching. No historical commands ran.
- All wall times include model generation. The clients can choose different tools, reasoning lengths and answer lengths. Three pairs per workload cannot establish general performance. The samples give equal weight to each workload, with no adjustment for actual usage frequency. Ratios divide medians computed before rounding. A ratio below 1 means a slowdown. Total-time ratios use the sums of the same runs. Combined results are for this mix only.

[Individual session timings](Runs.csv) · [Independent cold-worker timings](HookTiming.csv) · [Cold-worker benchmark script](hook_latency.py)
