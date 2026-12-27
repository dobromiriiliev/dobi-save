# Advanced Code Mode display helper

For the macOS desktop adapter and optional CLI launcher, see [Automatic Code Mode displays](automatic.md). It loads this helper and recognizes eligible displays without editing JavaScript.

[Automatic session reuse](install.md#automatic-session-reuse) already runs in supported Codex and Claude Code hooks with a normal installation. No wrapper is needed for that feature. Use the manual setup below only if you own the final Code Mode display and need wider coverage or explicit recall. It skips results the hooks already marked.

This optional function replaces a wrapper's final call to `text(result.output)`. It runs after command execution and after any parsing. It works even when the shell command is outside the adapter's allowlist. The original result object stays available to the caller. Installing the Python hooks does not start a cache.

Use this only for a sequence of related reads that the same session will actually display. Results must fit the remaining display budget. Bypass the helper for sensitive content, cross-user storage, exact citations and machine-readable output. Never send a command through a second time to retrieve a previous result.

## Use the helper

Inspect the [source](../token_harness/display.js), or print the same file from the reviewed archive.

```sh
python3 token-use-harness.pyz display-helper
```

In a Code Mode wrapper, include the reviewed `createDisplay` function once and call it with the session's `load`, `store` and `text` functions. For a Node wrapper, `require("./token_harness/display.js")` returns the same factory. Use a fresh scope for each session. Supply the same command exclusions you gave the hooks. The JavaScript helper never reads a shell profile.

```js
const show = createDisplay({load, store, text}, "example-session-1", {
  skip: ["log-slicer", "shorten"]
});
const cmd = "cat logs/build.log";
const result = await tools.exec_command({cmd, yield_time_ms: 30000});
if (result.session_id != null) text(result);
else show(cmd, result);
```

Keep the normal handling of running commands and metadata. Call `show` only where the wrapper would have printed the complete output field. When a command needs exact stdout in JavaScript, request `# token-use-harness:raw` before execution so the shell pre-hook also bypasses it. The helper cannot recover bytes already removed by an upstream filter or client.

Supply the reviewed function directly in the wrapper. Keep its code separate from stored results. Never evaluate stored text or any command output.

## Read and resolve references

```text
[tuh:read 8]
[tuh:same read 4 lines 6-23]
WARNING new result
```

Lines 6–23 refer to the previously displayed body of read 4, counting from one and excluding its header. Matching compares every character. A reference cannot point to another reference. Blank rows, whitespace and order survive expansion. Common diagnostic rows, client truncation metadata and the visible omission boundary remain in place. The helper does not reconstruct hidden parts of a truncated result.

- `text(show.view(4))` displays the cited body. `text(show.recall(8))` retrieves the current original output even if it contains references to an evicted read. Limit recalls to the rows needed. A full recall can outweigh a saving.
- `show.clear()` drops the namespace. Use it after context resets and at the end of a task. Start a fresh scope for unrelated work.
- Storage contains the original output and abbreviated bodies. The helper stores no command text separately, opens no files and sends no network requests. The supplied storage controls persistence. Keep it session-local. Each scope retains at most 256 accepted reads and 1,572,864 UTF-16 code units of result text. Evicted reads raise an explicit error. Never assume earlier messages remain in model context.
- The function passes through failed or unfinished results, raw requests, configured exclusions, existing markers, detected structured text, terminal controls, very short reads and results above 65,536 UTF-16 units or 8,192 lines. Only complete matching rows can form a reference. The row run must span at least 48 units including row separators. Runs below 160 units need at least 16 word, number or punctuation groups to justify a reference. This estimate can differ from actual tokens. The candidate body must save more than 64 units. The read header adds a cost even if no row repeats. Measure this on the whole session.

## Repetitions and line numbers in one display

`[tuh:same here lines 2-18]` copies rows 2 through 18 of this same displayed body. Count from one after the read header, including any definitions and range markers. Each source row must be plain text and precede the marker. A reference can never include another marker, a diagnostic or an alias. The matcher scans at most 98,304 rows of history, considers up to twelve locations per starting row and budgets 120,000 comparisons per pass.

For a source listing the helper may replace a run of 12 to 96 consecutive prefixes with one range. For example, `[tuh:lines 98-109 width 4 tab]` describes twelve rows. To restore the text, follow these steps.

1. Record the local phrase definitions. Replace references with the indicated plain rows of the original **displayed** bodies. Keep the original offsets throughout.
2. Expand local aliases once and remove the definition lines.
3. For each range, remove the marker and prefix the next rows with the consecutive decimal numbers. Pad on the left with spaces up to the stated minimum width, then append the delimiter. `tab` and `space` represent one tab and one space respectively. The other delimiters are `:` and `-`. Keep all remaining indentation.

A gap, inconsistent padding, a delimiter change or a protected diagnostic ends a range. The helper preserves CRLF line endings on the source rows, compares carriage returns literally and bypasses a bare carriage return. For exact output, use `show.recall(id)`.

## Local phrase definitions

After matching complete rows against earlier reads, the helper can shorten repeated phrases still visible in this display. A line such as `[tuh:literal @A: = packages/core/src/worker/]` defines `@A:` only for the current result. Replace each alias once with its definition. Count definition lines when reading line numbers, excluding only the read header. The helper never cites a definition or an aliased row from an earlier read. It leaves common diagnostic rows, references and truncation markers alone.

The helper compares at most 8,192 windows of 144 units, tries at most 48 phrases and accepts up to eight definitions. Each phrase needs at least three occurrences and must pass size, density and exact reconstruction checks. Existing alias syntax disables substitution. The automatic mode keeps lossy binary previews off.

## Optional binary preview

Only set `binaryPreview: true` when you want a **lossy display**. For a result with at least 64 NUL characters, the helper can replace NUL-bearing rows with an explicit omission marker and a recall ID. A row can contain meaningful text alongside binary data. Other rows and recognized diagnostics remain visible. For the full supplied result use `show.recall(id)` before eviction. Binary previews never become reference sources. Hooks keep their original binary bypass.

## Test without profiles

Run `node tests/display.cjs`. This uses synthetic text and in-memory storage. For a real evaluation, include all reference labels, any extra setup or model calls, retrievals and failures. Compare the same workload with the helper disabled.
