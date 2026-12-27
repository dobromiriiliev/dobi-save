# Select a recorded reasoning budget

Use `budget` to choose among effort levels, output caps or prompt variants you already measured. It reads local counters, makes no calls and changes no settings.

## Try synthetic data

From the source directory, run the following commands with [the sample runs](../examples/runs.jsonl).

```sh
python3 -m token_harness budget examples/runs.jsonl
python3 -m token_harness budget examples/runs.jsonl --weights 10 12 1 40 --json
```

Both choose `candidate`. Across two pairs, it uses 1,400 tokens excluding cache reads versus 1,700 for `baseline`. Total processed falls from 5,700 to 3,600. The second command tests hypothetical weights in the order fresh, writes, reads, output. Choose integers in the same units, with at least one positive. Weighted totals describe a scenario and make no billing claim.

## Collect comparable trials

Start with [paired JSONL](format.md). For this command, `arm` may be any opaque label such as `low`, `medium`, or `high`. Pass `--baseline high` if that was the reference. Match all arms within each group on every case and trial. Keep model, task, grading and harness fixed except for the factor under test. Counterbalance execution order, isolate caches, record cache settings and include failed attempts. Omit no requests. Unknown usage invalidates the experiment.

Optional extensions for this command only include the following.

- Add `"group":"lookup"` to every run for a case to select separately for a task family or step type identifiable before execution. Default is `all`.
- A request may have one `kind` of `retry`, `retrieval`, `other` or `untagged` (default). Classify a repeated retrieval once. Retry and retrieval units are subsets of total units. Missing tags limit attribution. Local search charges and other unmetered work are outside scope.
- A request may have `"modules":["rules","tools","turn1"]`, a nonempty ordered list of opaque IDs for exact content versions. Never include the text. JSON diagnostics sum shared leading modules across adjacent annotated requests in the same run. A break means the previous sequence ceased to be a prefix. Unchanged modules at the same positions after divergence suggest reviewing whether a dynamic field could move later without altering semantics. A gap in annotations resets comparison. Only the measured read counter indicates cache use.

## Interpret the choice

The default requires strictly fewer tokens excluding reads and no increase in total processed tokens. Explicit weights replace both checks with a strict reduction in the weighted sum. Each group needs at least two pairs by default (`--min-pairs`). Every reference and selected arm run must pass. The smallest eligible sum wins, with ties broken by processed tokens then arm name. JSON shows paired gains and losses, plus total units including failures divided by successes (`null` for no successes).

Use `--holdout validation.jsonl` to repeat the checks on disjoint case IDs in the same groups. Include each selected arm and its reference, with globally distinct request IDs. Failure blocks that choice without choosing a different arm. Without a holdout, results describe only the calibration cases. Repeat on another suite before adopting a policy. Exit codes are 0 for an improvement in every group, 1 for a blocked group and 2 for invalid input.

## Research basis

- Grouped empirical selection adapts the budget and routing ideas in [TALE](https://aclanthology.org/2025.findings-acl.1274/) and [ARES](https://arxiv.org/abs/2603.07915). It requires measured alternatives and does no router training or inference control.
- Matched outcomes and full trajectories follow [Token Reduction Is Not Cost Reduction](https://arxiv.org/abs/2607.12161), [Prompt-Induced Waste](https://arxiv.org/abs/2608.01347), [What Effort Level Should I Choose?](https://arxiv.org/abs/2610.34491) and [Six Pitfalls](https://arxiv.org/abs/2612.15434).
- Module and prefix diagnostics draw on [Prompt Cache](https://mlsys.org/2024/papers/9fba8863-9d47-5415-a1ec-7634370b9746), [SGLang](https://proceedings.neurips.cc/paper_files/paper/2024/hash/724be4472168f31ba1c9ac630f15dec8-Abstract-Conference.html) and [Don’t Break the Cache](https://arxiv.org/abs/2601.06007). Provider caches remain untouched. [Context Has a Price](https://arxiv.org/abs/2611.22238) motivates rerunning comparisons with different cache weights.
