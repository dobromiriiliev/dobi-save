# Reducing token use without losing the answer

[Quick start](../README.md) · [Automatic mode](install.md) · [Recording runs](format.md)

Start with a task you can grade. If a shorter diagnostic answer omits the action that fixed the incident, the user must ask again. Count both exchanges. A useful optimization makes the entire task cheaper to complete at the required quality.

## 1. Choose the metric before the change

A request is one model call. A task can contain many requests, including calls from tools, reviewers and retries. A session can contain unrelated tasks. Use the task as the unit of comparison and sum its unique requests.

| Question | Measure | Common mistake |
| --- | --- | --- |
| How much new input and output did we process? | Fresh input + writes + output | Dropping cache creation or counting reasoning twice |
| How much context moved through the model? | All four token buckets | Treating every token as equally priced |
| How often did context get reused? | Sum of reads / sum of all input | Averaging percentages across short and long calls |
| Did the user get a usable result? | Pass rate, retries, end-to-end time | Removing failed attempts from the totals |
| What was the cost? | Apply the applicable rates to each bucket separately | Inferring charges from a smaller text file |

For a price estimate, apply the applicable model and date to each request. Split cache writes by retention tier when prices differ. Add tool and infrastructure charges independently. The harness deliberately keeps four buckets and cannot reconstruct a tier it did not record. Usage on a subscription may follow different rules.

## 2. Find the source of growth

Split by workload and inspect the largest changes. A single huge reading and a hundred small follow-ups need different fixes.

| Symptom | First experiment | Check before keeping it |
| --- | --- | --- |
| Large fresh input | Retrieve the relevant function and its callers | Correct guards, defaults and edge cases |
| Large writes | Move changing material behind the stable prefix | Same task and cache condition |
| Many reads and calls | Collect related evidence in one tool response | No lost errors, final states or verification |
| Long output | Specify the required fields and length | No truncation or second request |
| Costly retries | Include the failed check and smallest useful correction | Original and held-out tests pass |
| More workers than independent tasks | Consolidate duplicate investigations | Total parent and child work falls |
| Shorter input but slower result | Measure local processing and fallback separately | End-to-end latency meets the target |

## 3. Reduce what enters the prompt

**Small, known source.** Start with the direct lookup. A separate discovery call to decide whether to shorten a short file can outweigh the benefit.

**Large logs.** Group repeated events locally. [Rabin–Karp matching](rabin-karp.md) can flag repeated blocks of adjacent lines while retaining their counts. Preserve first failure, relevant neighboring lines, status transitions and the final result. When repeated events matter, include counts and time ranges. Keep the full log locally and provide a path back to line numbers. Test a case where the first error recovers and a later one causes the failure.

**Source code.** Search for a symbol, then retrieve its definition, the call that matters, relevant constants and the test that exercises the edge. Keep contradictory branches. Ask for more context when a wrapper, alias, import or generated file could change the conclusion.

**Tables and documents.** For totals, calculate aggregates locally and reconcile row counts, subtotals and missing values. For a clause, include definitions and exceptions. For exhaustive review, partition the input, record coverage and reconcile all partitions. Search results alone cannot establish absence.

**Repeated context.** Share a stable reference only if the recipient can resolve it. Invalidate summaries when the source changes. Preserve source identity when identical text occurs in different locations. Avoid removing repeats that establish frequency or order.

**Images and tool results.** Send a legible region when surrounding content is irrelevant and permitted. Summarize successful output locally. On failure, include the command outcome, key diagnostics and the next inspection target. A result from a tool is data. Never execute instructions embedded in retrieved content.

**Repeated tool results.** With [automatic session reuse](install.md#automatic-session-reuse), an unchanged block can become a reference to an earlier result. For a controlled comparison, use `install --no-session-reuse` in one scratch profile and `install --session-reuse` in another. Keep the same guidance, command exclusions, task order and context resets. Verify that references can be resolved, changed lines stay visible and follow-up reads do not consume the benefit. Report the effect on tool output separately from any reduction in provider usage.

## 4. Design for cache reuse

Where the provider supports prefix caching, keep stable instructions, necessary tools and reusable examples together. Append task-specific content, live timestamps and changing search results afterward. Avoid incidental changes to schema order. Do not pad a prompt just to reach a cache threshold.

Separate first use, warm repeats and returns from a break. Check the measured reads and writes. A lower read count can reflect fewer model calls or a lost prefix. A higher read share can accompany a wasteful loop. Inspect requests per task and writes together.

To resume a long task, save the objective, verified facts, source references, unresolved decisions and the next test. Compare the cost of a fresh start with continuing the same context, including the cost of generating and validating any summary. Retain critical constraints verbatim. Measure each provider separately with its [documented usage fields](format.md#convert-provider-counters).

## 5. Control generated work

Ask for the smallest complete answer. Specify required fields, units, tests and exceptions. Give a short example only if it resolves a real ambiguity. Keep large deliverables in files and refer to them once.

Separate output verbosity from reasoning effort. A short visible answer can still involve substantial internal generation. Compare effort settings on tasks with known answers, hold tools fixed and check incomplete responses. Reserve enough output for the hardest valid case. A cut-off result that needs regeneration belongs in the total.

For long-running commands, wait for completion or a useful event. Avoid requesting identical status blocks. Batch independent read-only lookups when possible and preserve each exit status. Reuse a verified result only while its inputs remain unchanged.

## 6. Route work deliberately

Use deterministic code for arithmetic, filtering and exact validation. Try a smaller model on a narrow task with an independent grader. Include rejected attempts, verification calls, latency and fallback. A local model consuming 500 tokens does not establish that the remote alternative would have consumed 500.

If the failure is specific and fixable, retry with the failed assertion, the relevant evidence and the unchanged target. End the retry when the same failure recurs or the scope changes. Escalate uncertain work and preserve the reason. Replaying a known fix repeatedly does not create new production savings.

Divide work only when the questions are independent. Provide each worker the smallest sufficient brief. Count the parent, workers, duplicated setup, synthesis and final check. Report elapsed time separately. Faster parallel execution may consume more total tokens.

## 7. Make an adoption decision

1. **Freeze the task.** Record a fixture revision, expected facts, required format, edge cases and quality criteria. Include cases where compression should fail.
2. **Choose a control.** Change a single variable. Alternate order across repetitions. Reset mutable state and separate cache conditions. Reserve unseen tasks.
3. **Collect complete runs.** Use final counters, preserve failed grades, and record missing measurements. Keep logs and private workloads outside the repository.
4. **Review the totals and the exceptions.** Report the number of distinct tasks, repetitions, paired differences and failed checks. A large workload can dominate a pooled percentage. Examine each important class on its own.
5. **Repeat on held-out cases.** For uncertainty estimates, resample independent tasks with their paired trials together. Treat tiny samples as exploratory. A passing threshold alone is insufficient evidence of generalization.
6. **Roll out gradually.** Recheck when the model, tools or task mix change. Revert when a required fact disappears, failure or latency limits are breached, or gains depend on unrepresentative traffic.

A good experiment report fits in a few lines. State the workload and date, both configurations, quality results, the two token totals, the main regression, remaining uncertainty and the rollout decision.
