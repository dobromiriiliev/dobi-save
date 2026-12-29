# Dobi Save v0.32.0 on 1,000 Python repairs

**Dobi Save did not reduce total tokens or elapsed time on this workload.** Codex used 0.12% more tokens and took 6.02% longer. Claude Code with local Qwen used 1.91% more reported tokens and took 18.84% longer across completed sessions. After counting the time spent on failed attempts, Claude Code took 69.89% longer.

More repairs passed after retries. With the original 150-second limit on the first attempt, each client gained just six passing repairs out of 1,000. The 95% intervals for first-attempt accuracy include zero for both clients. For a short code file read once, the clean configuration is a reasonable default. To assess repeated reads and log compression, use a longer workload that exercises those features.

## Results

Each row covers the same 1,000 problems in 100 fresh sessions. Each session handled ten independent repairs in one prompt. The experiment produced 4,000 grades across 400 completed sessions. A second grading pass with independently regenerated tasks reproduced every grade.

| Client | Setup | Total tokens | Time for 100 sessions | Median per session | Passed | API cost¹ |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Codex | clean | 2,435,680 | 1,003.5 s | 9.87 s | 967/1,000 | $4.36 |
| Codex | v0.32.0 | 2,438,580 | 1,063.9 s | 10.32 s | 973/1,000 | $4.37 |
| Claude Code + local Qwen | clean | 876,484 | 1,352.3 s | 4.05 s | 860/1,000 | $0.00 |
| Claude Code + local Qwen | v0.32.0 | 893,242 | 1,607.2 s | 6.24 s | 896/1,000 | $0.00 |

¹ Codex used ChatGPT sign-in. The dollar amounts estimate [GPT-6.3 Astra Standard API pricing](https://developers.openai.com/api/docs/models/gpt-6.3-astra) at $8 per million uncached input tokens, $0.40 per million cached input tokens and $40 per million output tokens. No separate cache writes were reported. These are comparison prices. Subscription billing and actual debits were unavailable. Claude Code used local Qwen through Ollama with no metered model API charge. Hardware, power and subscription costs are excluded.

Claude Code had 10 [incomplete attempts](timeouts.csv) at the 150-second limit. All affected batches were retried. After three timeouts on optimized batch 97, both arms of that batch received a 600-second limit for recovery. Counting the timeout limits, clean took 1,652.3 s including 2 timeouts, and v0.32.0 took 2,807.2 s including 8 timeouts. The CLI did not return final token counters for those attempts. The main table covers completed attempts. Time including retries omits idle gaps and backoff.

The clean run of batch 97 finished in 242.12 seconds and passed five repairs. The optimized retry finished in 1.66 seconds and passed six. The first-attempt comparison counts both as zero because neither delivered an answer on its first try within 150 seconds.

All changes compare Dobi Save with clean. Negative time or token changes indicate a reduction. Positive pass-rate changes indicate more correct answers. Intervals resample 100 matched **batches** with replacement 10,000 times (seed 320, percentile interval). This preserves the shared prompt and runtime of ten tasks. Intervals spanning zero do not resolve the direction of the effect. They do not capture all uncertainty from rerunning a model or changing the workload.

## Codex

| Measure | Clean | Dobi Save v0.32.0 |
| --- | ---: | ---: |
| All input tokens | 2,415,970 | 2,419,154 |
| Cached portion | 2,073,737 | 2,073,790 |
| Uncached portion | 342,233 | 345,364 |
| Output tokens | 19,710 | 19,426 |
| Total tokens per passing repair | 2,518.8 | 2,506.2 |
| 95th percentile session | 12.71 s | 14.09 s |
| Shell calls | 100 | 100 |

Dobi Save used fewer tokens in **47/100** matched batches and finished sooner in **42/100**. Both setups passed 965 repairs. Only clean passed 2, only Dobi Save passed 8, and neither passed 25.

| Paired result | Change and 95% interval |
| --- | ---: |
| Total tokens | +0.12% (-0.06 to +0.30%) |
| Total time | +6.02% (+2.00 to +10.43%) |
| Test pass rate | +0.60 pp (+0.00 to +1.20 pp) |
| Estimated API cost | +0.31% (-4.44 to +5.40%) |

## Claude Code with local Qwen

| Measure | Clean | Dobi Save v0.32.0 |
| --- | ---: | ---: |
| All input tokens | 704,225 | 698,832 |
| Cached portion | 560,420 | 554,317 |
| Uncached portion | 143,805 | 144,515 |
| Output tokens | 172,259 | 194,410 |
| Total tokens per passing repair | 1,019.2 | 996.9 |
| 95th percentile session | 54.04 s | 67.56 s |
| Shell calls | 105 | 105 |

Dobi Save used fewer tokens in **42/100** matched batches and finished sooner in **31/100**. Both setups passed 822 repairs. Only clean passed 38, only Dobi Save passed 74, and neither passed 66.

| Paired result | Change and 95% interval |
| --- | ---: |
| Total tokens | +1.91% (-11.23 to +15.51%) |
| Total time | +18.84% (-28.11 to +106.43%) |
| Test pass rate | +3.60 pp (+1.40 to +6.00 pp) |
| Pass rate before retries | +0.60 pp (-3.90 to +5.00 pp) |
| Time including timeout limits | +69.89% (+6.93 to +171.43%) |

Counting a batch as ten first-attempt failures when its first attempt did not finish within 150 seconds, **838/1,000 clean** and **844/1,000 with Dobi Save** passed before retries. This is a sensitivity check added after timeouts appeared. We have no final answer or usable token record for the interrupted attempts.

## Why token usage changed

Codex generated 284 fewer output tokens with Dobi Save, while input rose by 3,184. Local Qwen used 5,393 fewer input tokens and 22,151 more output tokens. Its uncached input actually rose by 710 tokens. A shorter input does not guarantee fewer total tokens. This study cannot isolate the cause of the different generation lengths.

The grader rejected 19 expressions in each Codex arm and four clean versus three optimized Claude Code expressions under its restricted syntax policy. These count as failures even if they might have run correctly in a less restricted environment. The grades measure success under this policy.

## What was tested

- **Task mix.** 851 [MBPP](https://github.com/google-research/google-research/tree/master/mbpp) and 149 [HumanEval](https://github.com/openai/human-eval) problems adapted for Python expression repair. Each program has one missing expression. The original solution passed its checks and the incomplete version failed. Each answer was inserted into the original syntax tree and tested separately. A function can pass the supplied assertions and still have bugs. The public source problems may be familiar to these models.
- **Clean baseline.** A fresh client profile and temporary working directory for every session, with no Dobi Save, Token Lens, personal instructions, extra MCP servers, project memory or user hooks. Codex retained access to its sign-in. Clean means isolated client configuration on the same Mac. We did not reinstall macOS or disable provider caching.
- **Treatment.** The same base profile plus only the installed [v0.32.0 release](https://github.com/dobromiriiliev/dobi-save/releases/tag/v0.32.0) Bash and prompt hooks and the desktop Code Mode adapter for Codex. Adaptive filtering and fast workers were enabled. No separate private recall hook or Lens installation was loaded. A warm worker could persist between sessions. Automatic lookup was available. The task did not require a local setting lookup.
- **Clients.** Codex 0.180.0-alpha.5.1 used GPT-6.3 Astra, low effort, ephemeral read-only Code Mode threads. Claude Code 2.1.346 used local Qwen4 via Ollama on loopback with cloud disabled, model digest prefix `a6ea9e374c39`, 32,768-token context. No hosted Claude results are implied. Tokenizers, caching and reporting differ across clients. Compare arms within each client.
- **Timing.** One 128 GiB Apple Silicon Mac ran one sequence per client, overlapping in time, with background grading. Within each client, even batches ran clean first and odd batches ran optimized first. Client startup through final answer is included, along with any extra tool calls. For Codex this ends at turn completion and excludes server teardown. For Claude Code it ends at process exit. Data preparation, model preload, test grading and setup are excluded. Summed session durations are not the elapsed time of the parallel experiment.
- **Scope.** Each prompt requested one shell read of a small file followed by ten expression answers. This tests overhead and correctness on short, mostly unique source files. It gives little opportunity for repeated-log compression, multi-turn session reuse or direct setting lookup. It does not measure large repository changes, full software delivery, or personal usage. Answer length and tool choices vary even when tasks match.
- **Counting.** Each client’s reported input includes cached reads once. Output includes any reasoning counted by that client. We do not add a second reasoning charge. The totals concern the main model. A separate hook’s local inference is outside these counters. No per-task cost or latency is inferred from a shared session.

[Reproduce and audit](REPRODUCE.md) · [Task manifest](manifest.csv) · [Sessions](sessions.csv) · [Grades](grades.csv) · [Machine-readable summary](summary.json) · [Earlier comparison with v0.31.0](../Benchmark.md)
