# Recording and comparing runs

[Overview](../README.md) · [Optimization guide](guide.md)

## One record per arm

Use UTF-8 JSON Lines. Each nonempty line is a complete run for one task, repetition and strategy. The four token fields are disjoint. This example contains a single pair.

```jsonl
{"case":"a","trial":1,"arm":"baseline","passed":true,"requests":[{"id":"r1","fresh":90,"writes":30,"reads":50,"output":20}]}
{"case":"a","trial":1,"arm":"candidate","passed":true,"requests":[{"id":"r2","fresh":80,"writes":30,"reads":50,"output":20}]}
```

| Field | Contract |
| --- | --- |
| `case` | Opaque task label. Use 1–80 ASCII letters, digits, dashes or underscores. This field appears in reports. |
| `trial` | Nonnegative integer. Match repetitions between arms. |
| `arm` | Exactly one `baseline` and one `candidate` per case and trial. |
| `passed` | Boolean from a fixed grader covering all mandatory requirements. A failure in either arm blocks the comparison. |
| `requests` | List of all final request counters in this run. Include retries, graders that call a model, child calls and fallback. |
| `no_calls` | Optional boolean. Set true only with an empty list when you know the run used zero calls in the measured scope. Missing instrumentation is an error. |

Each request has a unique `id` in the same format as `case`, plus `fresh`, `writes`, `reads` and `output`. All counts and trial numbers must be integers from 0 through 2^53 − 1. The parser rejects extra fields. Assign an opaque ID once per underlying request and reuse it for duplicate events so that double counting is detectable. Avoid actual account or request identifiers.

Use one file per comparable workload and model configuration. Keep a separate local manifest of model version, decoding settings, environment, task revision, rubric, cache condition, timeout and sampling plan. The tool can validate the file structure. The experimenter must check the manifest and ensure no calls are missing.

## Convert provider counters

The Python helpers take a final **usage dictionary**. They return only an opaque ID and four counters. The example inputs below both represent 100 input tokens and 20 output tokens.

```python
from token_harness import openai, anthropic

a = openai("r1", {
    "input_tokens": 100,
    "input_tokens_details": {"cached_tokens": 60, "cache_write_tokens": 10},
    "output_tokens": 20,
    "output_tokens_details": {"reasoning_tokens": 12},
    "total_tokens": 120,
})
b = anthropic("r2", {
    "input_tokens": 30,
    "cache_read_input_tokens": 60,
    "cache_creation_input_tokens": 10,
    "output_tokens": 20,
})
assert a["fresh"] == b["fresh"] == 30
assert a["output"] == b["output"] == 20
```

- The [OpenAI Responses usage example](https://developers.openai.com/api/docs/guides/prompt-caching) includes cached input and separately reported writes inside input. The helper requires a cached count. If a schema omits the write field, all non-read input stays together in `fresh` and the separate write bucket is zero. Record this limitation. Supply the complete field when the API reports it.
- [Anthropic Messages](https://platform.claude.com/docs/en/build-with-claude/prompt-caching) uses distinct input, creation and read fields. The adapter requires all three. If a client strips counters, recover them from the original event before comparing.
- [Reasoning tokens](https://developers.openai.com/api/docs/guides/reasoning) can already be part of output. Never add a subtotal twice. Other clients can use `request(id, fresh=..., writes=..., reads=..., output=...)` after reconciling the schema.
- For streaming, keep the final cumulative reading once per request. For a session-wide counter, compute deltas only with known boundaries and reset behavior. Never merge a parent total containing children with the same child rows.

## Run an experiment in Python

[examples/paired.py](../examples/paired.py) shows the entire loop. Pass a mapping of case labels to immutable tasks and two trusted functions to `run_pairs`. Each function returns an answer and a list of final request dictionaries. The same grader receives the task and answer and must return a boolean. The harness alternates strategy order across tasks and trials. It does not isolate caches, reset external state, or impose a timeout.

Collect the generator once. Calling the strategies again may incur charges if you supply a live adapter. Store records in a private directory and reuse them for reporting.

```python
import json
from token_harness import compare, run_pairs
from examples.paired import baseline, candidate, grade

rows = list(run_pairs({"demo": (2, 3)}, baseline, candidate, grade, trials=2))
result = compare(rows, min_pairs=2, min_reduction=5)
print(json.dumps(result, indent=2))
```

When a task fails with known counters, record the failed check and the calls it used. If an interrupted run has unknown usage, stop the comparison and reconcile the source. A model-based grader must have its counters captured inside the strategy if included in scope. The separate grade function is intended for deterministic checks.

## Read the result

- `excluding_reads = fresh + writes + output`. `processed = excluding_reads + reads`.
- `reduction_pct` is 100 × (baseline total − candidate total) / baseline total. Positive means fewer tokens. A zero denominator yields null and blocks acceptance if selected.
- `details[].delta` is candidate minus baseline in tokens for the selected metric. Positive means more tokens. Each row also lists both pass flags.
- By default, a tie passes if there is at least one complete pair, every check passes, and the selected baseline exceeds zero. Set a meaningful positive `--min-reduction` for deployment decisions. `--min-pairs` counts repetitions as well as different tasks. Run separate checks when both metrics matter.
- Totals include failed runs. A blocked result remains useful for diagnosis. The CLI does not compute confidence bounds, provider pricing, latency, or plan usage.

## Local excerpt and probe

`excerpt` finds case-insensitive literal substrings. Repeat `--term` for OR. Adjacent windows merge, line numbers start at one and gaps are marked. The default radius is one line. The default limit is 4,096 UTF-8 bytes including labels. No match or an over-budget result exits with code 2. The CLI reads the entire named file into memory. Use a bounded UTF-8 text file.

`probe` checks each case-sensitive `--require` substring in the source and rendered excerpt. A missing source literal invalidates the fixture. A missing excerpt literal returns its one-based position in the list. Use distinctive phrases so labels and unrelated lines cannot satisfy a check. For custom measurements, call `probe(text, terms, required, selector=my_selector, measure=my_counter)` with two local functions. The selector takes text and terms and returns text. The counter takes text and returns its size in your chosen units. Record the tokenizer and version.

**Privacy.** Excerpt output includes source text. The tool does no redaction. Use approved inputs and avoid secrets in arguments, which may appear in history. Keep private material outside Git. Ignore rules are only a convenience.
