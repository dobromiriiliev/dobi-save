# Release history

## 0.34.0 basic

This repository now holds the basic edition of Dobi Save: the Bash filter for Codex and Claude Code with `install`, `uninstall`, `status`, `demo` and `audit`.

- The adaptive filter, the fast worker, Code Mode displays, automatic lookups, local models, routing, project memory, budgets and comparisons moved to the full edition, which comes with the paid plan of [Dobi Learn](https://dobilearn.com/save).
- A command of the full edition says where to find it.
- The basic edition leaves settings of the full edition alone and says so.

The entries below describe earlier versions, which held those features.

## [0.32.0](https://github.com/dobromiriiliev/dobi-save/releases/tag/v0.32.0)

- Start the macOS worker alongside the foreground hook. Prime verified public ranks before the next scoring request.
- Return a single matching literal assignment on eligible automatic file questions. Keep normal ranking for other questions.
- [Speed controls](docs/speed-v032.md) and [fresh-session benchmark](benchmarks/v0.32.0/Benchmark.md).

## [0.31.0](https://github.com/dobromiriiliev/dobi-save/releases/tag/v0.31.0)

- Add optional short-lived, profile-local workers for adaptive Bash hooks with cold fallback.
- Add an optional low-latency Code Mode display with reduced compression coverage.
- Keep regular scoring and permissions unchanged by default. See [speed settings](docs/speed-v031.md).


## 0.30.0 (included in v0.31.0)

Adaptive Codex sessions reuse tokenizer data. Persistent JavaScript hosts can compile the adapter once. Both clients gain faster local filtering and a verified optional index. The offline MCP meter compares and exports selected tool definitions. [Details](docs/speed-v030.md)

## [0.29.0](https://github.com/dobromiriiliev/dobi-save/releases/tag/v0.29.0)

Dobi Save v0.29.0 reduces local processing time for Codex and Claude Code. The adaptive Code Mode preload shrank 23.14%. The bridge writes separate frame parts, the display adapter reuses phrase scores and Python hooks load fewer dependencies on startup.

Compared with the local v0.28.0 build, Codex took 10.23% less display time on 4,847 commands and Claude Code took 17.27% less hook time on 100 historical Bash results. In-memory framing ran 24.01× faster by summed time. That isolated measurement excludes transport, tool execution and generation.

Download `dobi-save.pyz` and `SHA256SUMS` and verify the checksum. Refresh the Bash hooks and any enabled automatic lookup or desktop integration. Review new hook commands in each client and restart both clients. [Speed benchmark](benchmarks/v0.29.0/Benchmark.md)

## [0.26.0](https://github.com/dobromiriiliev/dobi-save/releases/tag/v0.26.0)

Adaptive Codex Code Mode scores repeated phrases in context, tries shorter outputs, compacts single definitions, shortens whole-line references and compares rendered dictionary costs. The shared Bash hooks are unchanged. Refresh the desktop adapter and reopen Codex to enable the changes.

On 1,136 Codex commands the new display used 577,670 tokens, down 21.07% from baseline and 1.03% from v0.25.0. These are display counts only. No paired Claude Code sample was available. [Matched replay](benchmarks/v0.26.0/Benchmark.md)

## [0.25.0](https://github.com/dobromiriiliev/dobi-save/releases/tag/v0.25.0)

The cache-fix assets pass the tokenizer directory to isolated Codex bridges. Use these assets when installing v0.25.0. The original tag and checksums are preserved.

Adaptive output selection adds offline token counting, Unicode and short-output support, visible session reuse, token-based selection across candidate formats and permanent Lens exclusions. See the [matched replay](benchmarks/v0.25.0/Benchmark.md).

## [0.24.0](https://github.com/dobromiriiliev/dobi-save/releases/tag/v0.24.0)

Dobi Save v0.24.0 adds adaptive output filtering in Codex Code Mode and Claude Code. JavaScript keeps the original shell result. The display can fold exact repeated blocks when the estimated saving reaches both 96 tokens and 20%. A separate Claude Code print launcher checks supported integer examples locally.

[Download the zipapp](https://github.com/dobromiriiliev/dobi-save/releases/download/v0.24.0/dobi-save.pyz) and verify it against SHA256SUMS. Preview with `python3 dobi-save.pyz install both --adaptive --dry-run`. Remove the dry-run flag to apply. Refresh the desktop adapter or use the bundled Codex launcher. Review changed hooks in a fresh session.

The [60-session comparison](https://github.com/dobromiriiliev/dobi-save/blob/v0.24.0/benchmarks/v0.24.0/Benchmark.md) measured 5.55% fewer total tokens in Codex and 13.77% fewer in Claude Code with local Qwen4 relative to clean profiles. All 60 answers matched. The test used isolated adaptive profiles and five fixed tasks. The standard installation retains more configuration. Results vary with workload, model and cache state.

[Installation and limitations](https://github.com/dobromiriiliev/dobi-save/blob/v0.24.0/docs/adaptive.md)

## [0.23.0](https://github.com/dobromiriiliev/dobi-save/releases/tag/v0.23.0)

- Recognize restored Code Mode displays with a few complete literal lines. Search for adjacent rows when common or blank lines hide a longer match.
- Reuse exact dictionary definitions from earlier reads. Resolve a slot with `tuh.definition` and restore the full visible source with `tuh.recall`.
- Trim redundant automatic Ollama excerpts while keeping pinned diagnostics and source anchors. Recheck the current source before reusing a previous selection.
- Add [project notes and optional Google Drive for desktop sync](docs/project-memory.md) for Codex and Claude Code. Review imported notes locally before use.
- The [paired replay](docs/benchmark-v0.23.0.md) saved another 28,880 displayed tokens across all sessions and 2,086 outside X2. File and memory lookups did not trigger on the historical prompts.
- Refresh the adapter and optional prompt hook from this build to enable these features. Review changed commands before trusting them. Bash hooks keep their existing behavior.

## [0.22.0](https://github.com/dobromiriiliev/dobi-save/releases/tag/v0.22.0)

- Extend automatic lookups in Codex and Claude Code to explicit line anchors, stack locations, short explanations and additional setup or failure questions. The same file limits and sensitive-data checks apply.
- Let Ollama compare two fixed examples of a repeated read after the label test at setup. Require both answers and at least four local prompt tokens saved. Preserve the first label choice if the second check fails.
- Use the validated profile for compact line ranges in both clients. In Codex Code Mode, accept one additional display form after checking every character of the space conversion. Keep the original JavaScript result, references, output limits and existing tool exclusions.
- [Replay 3,869 commands](docs/benchmark-v0.22.0.md) with 451,964 fewer displayed tokens than v0.21.0. One Codex session accounts for 99.89% of that gain. Test the new questions separately on synthetic files.
- To update, preview the Bash hook installation, refresh the Codex adapter if used, then rerun `ollama auto` with the same model options. Review changed hook commands in the client before enabling them. A fresh client process loads the new adapter. Prompt hooks can read a file before normal file-tool approval.

## [0.21.0](https://github.com/dobromiriiliev/dobi-save/releases/tag/v0.21.0)

- Add [automatic lookups](docs/local.md#automatic-prompt-lookups) for a named line, project test instructions and specific build or test failures. Failure questions can read the working directory’s `build.log` or `test.log` before file-tool approval. Skip suspicious assignments and already shortened displays.
- Let local Ollama test shorter result labels on fixed examples during setup. Preserve read IDs, references and original output. Opt out with `--no-calibration`.
- Update the shared Bash filter, Codex adapter and prompt hook. Review all three changed Codex commands, including the pre-hook that depends on the shared filter.
- [Replay 2,828 commands](docs/benchmark-v0.21.0.md) with 8,957 fewer displayed tokens than v0.20.0. All of the improvement came from the shorter labels. No recorded prompt triggered file selection.

## [0.20.0](https://github.com/dobromiriiliev/dobi-save/releases/tag/v0.20.0)

- Expand [automatic lookups](docs/local.md#automatic-prompt-lookups) in Codex and Claude Code to accept more filename positions, punctuation, source languages and documentation. A narrow set of project setup questions can read the current directory’s `README.md` without a filename. Review the changed prompt hook before enabling it.
- Exclude ambiguous code lines from both local ranking and chat excerpts. Preserve leading diagnostics and consider the continuation of a definition within the source budget.
- Compare mixed [slice and phrase references](docs/display.md#local-phrase-definitions) in the Codex Code Mode display helper. Keep original tool output available to JavaScript.
- [Replay 1,666 commands](docs/benchmark-v0.20.0.md) with 16.69% fewer displayed tokens against the estimated baseline. The 1,068-token gain over v0.19.0 came entirely from Code Mode.

### Included from the v0.19.0 preview

- Add [automatic file questions](docs/local.md#automatic-prompt-lookups) for Codex and Claude Code. An optional user prompt hook uses local Ollama to rank original source lines for a focused question about one project file.
- Preview and configure one or both clients with `ollama auto`. Check the installation with `ollama auto-status`, pause via `DOBI_SAVE_AUTO=0` and remove with `ollama auto-remove`.
- Keep Bash filters and Code Mode behavior unchanged. Update the helper instructions to avoid a second lookup when automatic evidence is sufficient.

## [0.18.0](https://github.com/dobromiriiliev/dobi-save/releases/tag/v0.18.0)

- Share [phrase definitions](docs/display.md#local-phrase-definitions) across one compact header, include leading whitespace and score repeated code and long identifiers. Expand up to sixteen aliases while retaining earlier display histories.
- Add [local Ollama selection](docs/local.md) with explicit omissions, required lines and a bounded list of source blocks. Run it on demand in either client.
- Add `ollama setup`, `ollama status` and `ollama remove` for one or both user profiles. Use a single local model or automatic routing. Preview changes with `--dry-run`.
- Use `chat codex` or `chat claude` for a temporary local model session. The default chat model is Qwen 4.
- Save 3,806 displayed tokens (1.51%) over v0.17.0 in a [166-command replay](docs/benchmark-v0.18.0.md). Separately, four local lookups returned 59.62% fewer tokens than the existing excerpt tool while retaining all four required lines.
- Preserve existing hooks, raw mode, tool exclusions and session storage limits.

## [0.17.0](https://github.com/dobromiriiliev/dobi-save/releases/tag/v0.17.0)

- Shorten repeated fields in [shell displays](docs/display.md#local-phrase-definitions) and compare layouts that preserve larger repeated blocks. Custom decoders should expand only the declared `%` or `@` aliases.
- Combine more [web and PDF line ranges](docs/automatic.md#numbered-web-and-pdf-results) and reuse shorter passages in one response. The optional `[tuh:copy =row]` legend enables shorter references. The decoder still reads older formats.
- Save 18,656 displayed tokens (0.47%) over v0.16.0 in a [2,764-command Codex replay](docs/benchmark-v0.17.0.md). Shell results contributed 10,736 tokens and web results contributed 7,920.
- Keep the Python hooks, Claude Code behavior, exclusions, raw mode and session storage limits unchanged.

## [0.16.0](https://github.com/dobromiriiliev/dobi-save/releases/tag/v0.16.0)

- Reuse complete rows and exact passages within one [web response](docs/automatic.md#numbered-web-and-pdf-results) and delimit quoted ranges once. `tuh.restoreWeb` accepts the previous leading-bar format. Custom decoders need to handle the new ranges and copy markers. No web text goes into the session store.
- Improve matching of [short dense rows, shifted text and mixed identifiers](docs/display.md). Keep the same session storage limits, Python hooks, Claude Code behavior, exclusions and raw controls.
- Save 39,805 displayed tokens (1.04%) over v0.15.0 across all tools on a [2,537-command Codex replay](docs/benchmark-v0.16.0.md). The subset of results with commands saved 7,276 tokens (0.29%).

## [0.15.0](https://github.com/dobromiriiliev/dobi-save/releases/tag/v0.15.0)

- Combine several exact matches within a changed line, reuse shorter dense rows and recognize more repeated fields in [Codex displays](docs/display.md). Custom decoders must process every slice in each row.
- Fold consecutive [web and PDF line labels](docs/automatic.md#numbered-web-and-pdf-results) in full Code Mode displays. Keep source headers, word limits and every line of content. Add `tuh.restoreWeb` for expansion. The Python hooks, Claude Code behavior and session storage limits are unchanged.
- Save 56,127 displayed tokens (1.64%) over v0.14.0 in a [2,116-command development replay](docs/benchmark-v0.15.0.md). Shell results accounted for 8,498 of those tokens. Separate web results supplied the remaining 47,629.

## [0.14.0](https://github.com/dobromiriiliev/dobi-save/releases/tag/v0.14.0)

- Match shifted spans, share repeating log fields and compare numbered listings with their original rows in [Codex Code Mode](docs/display.md).
- Recover selected evidence using [session search](docs/memory.md). Add offline [Python retrieval](docs/retrieve.md), [paragraph selection](docs/focus.md) and [budget evaluation](docs/budget.md). The Python hooks and raw mode are unchanged.
- Save 6,871 additional displayed tokens (0.48%) over v0.13.0 in the [1,339-command replay](docs/benchmark-v0.14.0.md). See the [research notes](docs/research.md) for the scope of each technique.

## [0.13.0](https://github.com/dobromiriiliev/dobi-save/releases/tag/v0.13.0)

- Rename Token Use Harness to Dobi Save. The `dobi-save` command and `dobi-save.pyz` download use existing profiles. The previous command and download name remain available.

- Reuse rows and slices from earlier original display inputs with `tuh.source` and `tuh.sourceSlice`. This avoids chains of references without increasing the retained history limit.
- Compare more candidate matches, shorten the local labels and retry narrow phrase searches earlier. Custom decoders should review [original and displayed offsets](docs/display.md#original-and-displayed-offsets). The Python hooks and command exclusions are unchanged.
- Save 31,541 additional displayed tokens (2.16%) over v0.12.0 in the [1,339-command Codex replay](docs/benchmark-v0.13.0.md). The additional search took about 5.5 ms per display in a local timing test.

## [0.12.0](https://github.com/dobromiriiliev/dobi-save/releases/tag/v0.12.0)

- Cite exact parts of previous rows with `[r4:6@2-53]` and retrieve them with `tuh.slice(4, 6, 2, 53)`. Custom decoders should review the [new citation syntax](docs/display.md#read-and-resolve-references).
- Share numeric patterns across separated measurements and compare phrase layouts when the dictionary fills.
- Reuse shorter reads and retain up to 384 reads and 3,145,728 UTF-16 units per scope. Python hooks and existing exclusions are unchanged.
- Save 25,942 additional displayed tokens (1.92%) over v0.11.0 in the [1,174-command Codex replay](docs/benchmark-v0.12.0.md).

## [0.11.0](https://github.com/dobromiriiliev/dobi-save/releases/tag/v0.11.0)

- Recognize data samples followed by plain text or code while preserving standalone JSON and JSON Lines.
- Group numeric rows with exact spelling, try repeated phrases with two or more copies, and choose the smaller estimated display before printing.
- Use shorter Code Mode citations and retrieve expanded rows with `tuh.rows(id, first, last)`. Review the [v0.11.0 marker syntax](https://github.com/dobromiriiliev/dobi-save/blob/v0.11.0/docs/display.md#read-and-resolve-references) before using a custom decoder.
- Retain up to 320 reads and 2,359,296 UTF-16 code units per scope. Python hooks, command arguments and existing exclusions are unchanged.
- Save 51,924 additional displayed tokens (4.62%) over v0.10.0 on an [847-command Codex replay](docs/benchmark-v0.11.0.md).

## [0.10.0](https://github.com/dobromiriiliev/dobi-save/releases/tag/v0.10.0)

- Keep more eligible Code Mode reads in the session, up to 256 reads and 1,572,864 UTF-16 units of raw and rendered text together. Index only candidate rows from the current display.
- Reuse repeated blocks within the current display. Reconstruct consecutive line numbers from explicit ranges and preserve Windows line endings.
- Keep warnings visible, compare complete rows, and forbid references to aliases or other references. [Read the marker guide](docs/display.md#read-and-resolve-references).
- Leave Python hooks, client settings, exclusions and direct Claude Code behavior unchanged.
- Save 61,384 additional displayed tokens (6.24%) over v0.9.0 in a [622-command Codex replay](docs/benchmark-v0.10.0.md). The combined reduction with a separate local filter was 21.87% with history retained and 11.55% with history cleared at each compaction.

## [0.9.0](https://github.com/dobromiriiliev/dobi-save/releases/tag/v0.9.0)

- Combine classic output filters with cross-read matching and local phrase definitions in [Code Mode](docs/automatic.md). Keep the direct Codex and Claude Code paths unchanged.
- Allow shorter, dense matches and retain up to 64 accepted reads within the existing session text limit. Keep earlier definitions and aliased rows out of future references.
- Test exact recovery, warnings, exclusions, eviction and the boundary between nested and ordinary calls.
- Measure 13,017 fewer displayed tokens than v0.8.0 in a [350-command Codex replay](docs/benchmark-v0.9.0.md). Upgrade the desktop adapter and hooks separately and review both changed Codex commands.

## [0.8.0](https://github.com/dobromiriiliev/dobi-save/releases/tag/v0.8.0)

- Enable [automatic Code Mode displays](docs/automatic.md) in compatible macOS desktop builds. Use `desktop install --at-login` once, then launch normally. The opt-in installer manages a login-wide CLI override and a removable login item. Use `desktop status` or `desktop uninstall` to check or reverse it.
- Run a single CLI session on macOS or Linux with `codex-tuh` or `token-use-harness codex`. Retrieve original results with `tuh.recall(id)`.
- Keep single-result filters in the Codex pre-hook and delegate cross-read matching to the active JavaScript helper. Respect saved exclusions and opt-outs. Review updated Codex hook commands before trusting them.
- Test display handling, process cleanup, configuration conflicts and rollback. The desktop adapter uses experimental interfaces and a local loopback bridge. Review [the compatibility notes](docs/automatic.md#macos-desktop) before installation.

## [0.7.0](https://github.com/dobromiriiliev/dobi-save/releases/tag/v0.7.0)

- Enable [automatic session reuse](docs/install.md#automatic-session-reuse) in Codex and Claude Code. Compare exact rows against a bounded portion of the current local transcript. Use `install --no-session-reuse` to disable transcript access. The hook writes no separate history.
- Install the Codex Code Mode pre-hook by default on POSIX with Bash or zsh. It requests `allow` for a filtered version of selected nested reads. Use `install codex --no-code-mode` to keep the adapter disabled on upgrade. Check both hook definitions in `/hooks` before trusting them.

- Recognize tightly constrained leading setup, more literal file lists, disk usage summaries and column ranges in the Codex pre-hook.
- Use up to eight exact field-local literals as a fallback for changing rows in the shared Python filter. Check the inverse before emitting a replacement.
- Ship a separate [JavaScript display helper](docs/display.md) for custom Code Mode wrappers with explicit storage, recall and an optional lossy binary preview. The installer leaves binary previews off.

## [0.6.0](https://github.com/dobromiriiliev/dobi-save/releases/tag/v0.6.0)

- Expand the optional [Codex Code Mode adapter](docs/install.md#supported-code-mode-lookups) to cover numbered source, print-only ranges, counts and selected read pipelines.
- Validate all stages before rewriting a lookup. Recognize limited path patterns, directory changes, literal thread settings and lists of reads. Leave unknown stages untouched.
- Test the new forms and failure cases on Bash and zsh, including raw output, exclusions, exit status, stderr and both pipefail settings.
- Run `install codex` to upgrade an existing adapter and review the changed pre-hook. The output filter, post-hooks and Claude Code integration are unchanged from v0.5.0.

## [0.5.0](https://github.com/dobromiriiliev/dobi-save/releases/tag/v0.5.0)

- Preserve the text of numbered lines while recording contiguous ranges, padding and separators.
- Abbreviate one repeated directory per field and reference exact repeated passages separated by other text.
- Compare independent formats by UTF-8 size, keep the original thresholds for existing formats and retain raw mode and exclusions.
- Add three synthetic demo cases, [marker documentation](docs/markers.md) and independent reconstruction tests.
- Upgrade with `install`, then review each changed Codex hook. The shared filter changed. Code Mode still recognizes the same commands.

## [0.4.0](https://github.com/dobromiriiliev/dobi-save/releases/tag/v0.4.0)

- Add an [opt-in Code Mode adapter](docs/install.md#codex-code-mode) for Codex on Bash and zsh. Nested JavaScript now receives compact stdout on supported lookups.
- Keep the original direct Bash and Claude Code filters. Preserve exclusions, original stream bytes on fallback and the exit status of a failed read.
- Use `install codex --code-mode` to enable, `status codex` to check, and `install codex --no-code-mode` to remove just the adapter. Review the new pre-hook separately in Codex.
- Cover real shell pipelines, raw mode, unsupported command shapes, adapter ownership, upgrades and uninstall in the test suite.

## [0.3.0](https://github.com/dobromiriiliev/dobi-save/releases/tag/v0.3.0)

- Detect adjacent repeated blocks of 2–64 lines using Rabin–Karp fingerprints and exact comparisons.
- Run `demo` without installation to see synthetic examples and a control with no reduction.
- Run `audit` on selected files with optional parallel workers and ordered JSON output.
- Use `--skip-command` to coexist with other output tools. Reinstalling now retains the guidance mode and exclusions. Use `--with-guidance` or `--clear-skips` to change them.
- [Upgrade instructions](docs/install.md#files-updates-and-removal) include hook review after a definition change.

## [0.2.0](https://github.com/dobromiriiliev/dobi-save/releases/tag/v0.2.0)

- Added Codex and Claude Code support, a reversible installer, dry runs, local self-tests and a single-file Python download.
- Folded neighboring identical lines, repeated path prefixes and test progress.
- Included the offline evaluator for paired trials, normalized usage counters, excerpts and evidence checks.
