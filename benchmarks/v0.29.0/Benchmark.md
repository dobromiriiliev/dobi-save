# Dobi Save v0.29.0 • Local speed benchmark

29 December 2026 · Apple M5 Max · Node v25.8.1 · Python 3.13.5 · Compared with the local v0.28.0 candidate

**The Codex display adapter used 10.23% less time on 4,847 recorded commands. The Claude Code Bash hook used 17.27% less time on 100 historical results.** The reduction averaged about 1.12 ms per Codex display and 17.91 ms per Claude hook when dividing the median total difference by the event count. No measured display or hook reply changed.

## Replay of recorded results

| Test | Events | v0.28.0 | v0.29.0 | Time saved |
|---|---:|---:|---:|---:|
| Codex original | 1,643 | 10.824 s | 10.085 s | 6.82% |
| Codex later | 3,204 | 41.465 s | 37.046 s | 10.66% |
| Codex combined | 4,847 | 53.139 s | 47.703 s | 10.23% |
| Claude Code | 100 | 10.373 s | 8.582 s | 17.27% |

Each number is the median total elapsed time for one pass across three paired passes. Combined rows sum both windows within a pass before taking medians. Medians need not add up. Both versions ran locally in alternating order on the same machine. System load varied and some trials overlapped. Results were directionally consistent across passes. [Individual timings](Runs.csv) include per-pass medians and 95th percentiles where available.

### Codex

- The original 1,643 eligible commands come from 54 sessions from 28 December 20:36:14 to 29 December 07:56 UTC. They matched the prior sample by event index and original and observed token counts within each session. The next 3,204 commands cover 55 sessions through 09:38 UTC. The windows share 52 session files, giving 57 distinct files. Replay resets memory at session and window boundaries.
- The test used adaptive style 11, the verified local o200k_base table, the original display budgets, command metadata, recorded results and available preceding display context. It used 65 warm-up commands per window. The adapter was already compiled. On the combined sample the median across passes of the per-command 95th percentile fell from 38.51 to 33.99 ms.
- The benchmark checked the final displayed text, original result identity and output content on every pair. It also checked recovery when the displayed text began with a new read ID. All 14,541 pairs passed. Data can include development work, tests and previously clipped output. Lens commands, ambiguous multi-command cells, empty results, recognizable prior filtering and cases that could not be reconstructed confidently were excluded.
- This comparison measures the two adapters on recorded results. It does not count model inference, command execution, network delay, user-visible completion time or billing. No recorded commands or JavaScript were run.

### Claude Code

- The concurrent window contained only eight Bash records from verification fixtures. The historical search started 1 December and ended at the first Codex window's start. A seeded sample (290) of 100 distinct successful Bash command and stdout pairs from 10,322 eligible pairs covered 11 sessions on 20–25 December. Filters excluded secondary agents, background tasks, duplicate pairs, errors, mismatched output, recognizable filters and test markers.
- Each event used a new isolated Python process with the adaptive hook and a verified local vocabulary. The timer includes startup and process I/O. Only recorded Bash inputs and structured tool results were supplied, without transcript history. Sixteen of the 100 produced a nonempty hook reply. All 300 paired responses were byte-identical. This sample does not assess full-session reuse, automatic prompts or Ollama generation.

## Where the 3.4 MB went

The default adaptive preload fell from **3,406,036 to 2,617,753 bytes** per eligible request, down **23.14%**. That saves **3,820,807,701 bytes** of logical framing in a modeled pass with one request per selected command. These bytes stay in local adapter traffic. They are unrelated to model tokens.

The bridge now stores the first 12 key bits implicitly in each vocabulary bucket and omits recoverable padding. It checks the full remaining key on lookup and keeps the pinned vocabulary digest. It streams the header, immutable adapter and original source separately under backpressure. Each request still carries the table so a fresh runtime works without trusting previous requests or sharing session state. A runtime with a supported, verified vocabulary cache could eliminate more overhead.

| Test | Events | v0.28.0 | v0.29.0 | Time saved |
|---|---:|---:|---:|---:|
| Fresh total | 696 | 13.883 s | 12.446 s | 10.35% |
| Frame and decode | 696 | 0.367 s | 0.313 s | 14.82% |
| Compile and install | 696 | 7.285 s | 6.340 s | 12.97% |
| Fresh display | 696 | 6.237 s | 5.789 s | 7.18% |
| Child IPC | 128 | 0.316 s | 0.250 s | 20.96% |
| In-memory framing | 4,847 | 0.424 s | 0.018 s | 95.78% |

**Fresh compilation.** We took up to the first eight eligible commands in each session per window, 331 original and 365 later. For each, Node framed an inert body matching the recorded source byte length and budget, reassembled and decoded it, compiled the adapter with a unique comment, installed it on a fresh context object and displayed the recorded output. Ten warm-ups per window preceded three passes. The first three stages below Fresh total partition that trial. All 2,088 pairs matched on the full displayed array. The fresh run models a new compilation in an existing Node process. It does not start the native Codex host.

**Child IPC.** A separate experiment sent 64 evenly spaced request shapes per window over HTTP/2 through child-process pipes to a Node receiver. It assembled the bytes, checked framing and acknowledged their length. Three paired passes followed ten warm-up pairs. This measures transport with a stand-in receiver, excluding JS compilation and execution.

**In-memory framing.** The fastest isolated operation was **24.01×** faster by the ratio of summed times across four passes. A counting sink accepts chunks without copying them. The test used all 4,847 recorded size and budget pairs, 256 warm-ups per window and version, and alternating AB/BA passes. All 72 split and contiguous comparisons matched each version's own reference bytes. The table uses median totals, so its ratio differs from the ratio of sums. These experiments overlap in scope and cannot be added or applied to entire chats.

## Changes and limits

- The token counter stops evaluating a candidate that cannot win. It preserves invalid-input checks, ties and exact cached totals.
- History matching avoids impossible interior searches on short rows while retaining edge matches. Candidate hits still require exact comparisons. Phrase scoring reuses shared prefix lengths and bounded scores for one display.
- Python defers optional imports and decodes the verified ranks directly from bytes. Local lookup reuses scoring features and JSON byte costs for repeated blocks. Approved memory search rejects impossible matches early and retrieval avoids repeated source analysis. The last two paths were regression tested separately and have no attributed speed gain in the replay.
- No provider cache settings, speculative execution, model choices, file approvals or cross-project permissions changed. The adapter cannot enforce hosted-model scheduling or decoding. Compiling the adapter remains a major cost in the fresh trial.
- The test suite passed 210 Python tests and 19 JavaScript test scripts. Vocabulary checks included all 199,998 entries, all two-byte inputs, collision probes and modified keys. Output parity is limited to the tested events. The aggregate files exclude transcripts, code from user sessions and command payloads.

## Fresh client checks

Two fresh sessions per client exercised the installed build. A shell scenario checked a repeated line, a retained diagnostic, two identical files and an excluded command. A separate question asked for a value in a synthetic Python file. Both clients returned the value without a file-tool call. Codex used the desktop adapter with Code Mode enabled. Claude Code used a local Qwen model via Ollama. These checks verify integration and are separate from the timed replay.

To check the framing implementation locally, run `node tests/frame-speed.cjs` from the source tree. That synthetic test compares contiguous and segmented preparation in the current version. The historical comparison above includes the stream transform and a counting sink. The raw history is private.
