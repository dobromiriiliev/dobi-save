# Reproducing the 1,000-repair comparison

### Audit the published result without running models

Download this directory from [Dobi Save](https://github.com/dobromiriiliev/dobi-save) or clone the repository. From this directory, run `python3 summarize.py`. This needs only the Python standard library. It checks all four conditions against the manifest, verifies token sums and item counts, and recalculates the paired bootstrap intervals from the published tables. It does not execute answers. No subscription, model, sign-in or installation is needed for this step.

- [manifest.csv](manifest.csv) gives the task order and a SHA-256 digest over the canonical JSON of each prepared problem, including its tests and reference answer.
- [sessions.csv](sessions.csv) gives model, batch order, time in seconds, token counters, tool counts and tests passed. Input already includes cache reads. The hook count is the number of enabled trusted hooks reported at start for Codex and successful managed hook completions for Claude Code. These counts measure different things.
- [grades.csv](grades.csv) gives a grade and digest of each parsed expression. Digests let you compare identical answers without redistributing snippets. They cannot be used to reconstruct or independently grade the answers.
- [summary.json](summary.json) contains per-client totals and changes. In the paired results, `optimized_only` means only the Dobi Save expression passed. Changes are relative percentages except for `passed`, which uses percentage points. Local inference has zero metered API charges.

### How the tasks were built

The sources are [Google Research MBPP](https://github.com/google-research/google-research/tree/master/mbpp) and [OpenAI HumanEval](https://github.com/openai/human-eval). The downloader pins both revisions and file hashes. The suite combines all splits and is a new repair exercise. Scores are not comparable to either benchmark’s official completion scores. Both datasets are public and may appear in training data.

The generator shuffles 1,138 public problems with seed 3201000 and parses each solution. It tries up to three short expressions in returns, assignments, loop iterables and conditions, prioritizing expressions of 6–65 characters. For each, it replaces one expression with `__FIX__`. The reference must pass all supplied checks and the incomplete program must raise NameError under the same tests. Programs that cannot be parsed, are too long or have no eligible passing candidate are excluded. The selection yielded 1,113 candidates and 1,097 distinct masked sources. We took the first 1,000 distinct sources in shuffled order. Pilots used disjoint later batches. Distinct sources may still represent similar algorithms.

Each batch shows only the descriptions, incomplete sources, MBPP’s first example and the original HumanEval docstrings. The complete test harness is withheld. The model returns one expression per numbered problem. The scorer parses that expression as a single Python AST node, applies a restricted syntax policy and inserts it into the original function. Each fix runs separately. Passing means the program finished all supplied assertions. Missing, ambiguous, blocked or invalid expressions, test exceptions and timeouts count as failures. Passing a few tests does not establish general correctness. Public reference implementations are sometimes imperfect.

### Live rerun on a disposable Mac

**Running a new study uses your Codex quota and executes third-party and model-generated Python.** Review the scripts first. Use an isolated disposable environment without sensitive data. Run the scoring stage separately from online model access. The macOS guard preloads standard modules and applies a deny-by-default Seatbelt profile before executing code. It verifies file access is blocked. It sets a one-second CPU limit and the parent applies a three-second wall limit. Treat this as defense in depth. Do not remove the guard or run candidates directly. Python 3.13 and the macOS sandbox library are required. Use normal Python with assertions enabled.

1. Use the v0.32.0 [setup instructions](../../../docs/speed-v032.md) on the client machine. Use adaptive fast Bash hooks, fast Codex display and automatic prompt lookup. Review and trust only the exact managed Codex commands you intend to run. The runner expects the same generated hook IDs, file layout and trust positions as this study. Paths and generated hashes can differ between installations. Review any differences before adapting those checks. The runner does not change the user's trust settings.
2. Have the standard Codex app CLI, signed-in ChatGPT profile, Claude Code CLI and local Ollama models ready. Set `CODEX_APP_RUNTIME_CLI_PATH` to the unwrapped Codex executable if needed. Claude Code uses a local endpoint. No hosted Claude account is needed.
3. Create a private working directory. Copy the benchmark folder into it as `public`. Keep all generated data out of version control. Run these commands **from the working directory**, using the same interpreter throughout.

```sh
umask 077
python3 public/prepare.py
python3 public/problems.py
cp public/manifest.csv original.csv
python3 public/suite.py
cmp original.csv public/manifest.csv
```

Stop if the regenerated manifest differs. The client stage needs the prepared `private/valid.json` and scripts. Start `(cd private && python3 ../public/serve_local.py)` in another terminal. Wait for the endpoint file. The server binds to loopback, disables cloud access and preloads Qwen. It stops when a file named `private/stop` appears.

```sh
python3 public/run.py cx 0 100 > private/codex.log 2>&1 &
cx=$!
python3 public/retry.py > private/claude.log 2>&1 &
cl=$!
wait "$cx" && wait "$cl"
```

The runner skips existing result files for recovery. Claude Code timeouts are recorded and retried. We added this recovery loop after the first timeout. Optimized batch 97 reached the 150-second limit three times. The final recovery run allowed 600 seconds for both arms on that batch. The script applies this exception if restarted after the same three failures. Other deadlines are 150 seconds. Begin a new study in an empty workspace. Check both logs before proceeding. After Claude Code completes, run `touch private/stop`. Transfer only scripts and required benchmark data to the isolated grading environment.

```sh
python3 public/score.py
python3 public/export.py
python3 public/summarize.py > public/summary.json
```

The original grading worker checked completed files periodically during the study. Reproducing the workload can yield different answers, model latencies and cache hits even with an identical task order. A different model or version constitutes a new experiment.
