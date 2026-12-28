# Advanced Code Mode display helper

For the macOS desktop adapter and optional CLI launcher, see [Automatic Code Mode displays](automatic.md). It loads this helper and recognizes eligible displays without editing JavaScript.

[Automatic session reuse](install.md#automatic-session-reuse) already runs in supported Codex and Claude Code hooks with a normal installation. No wrapper is needed for that feature. Use the manual setup below only if you own the final Code Mode display and need wider coverage or explicit recall. It skips results the hooks already marked.

This optional function replaces a wrapper's final call to `text(result.output)`. It runs after command execution and after any parsing. It works even when the shell command is outside the adapter's allowlist. The original result object stays available to the caller. Installing the Python hooks does not start a cache.

Use this only for a sequence of related reads that the same session will actually display. Results must fit the remaining display budget. Bypass the helper for sensitive content, cross-user storage, exact citations and machine-readable output. Never send a command through a second time to retrieve a previous result.

## Optional shorter headers in v0.21.0

After [local calibration](local.md#shorter-result-labels-in-v0210), a display can start with `[read81]` or `[read81 dict3]`. A second supported style uses spaces before the numbers. The first number is the read ID and the second counts local phrase definitions. The first definition follows the combined header on the same line. A shell reference like `[tuh:back5 part2 L202-234]` points to lines 202–234 of part 2, five results back.

For an adapter display, `tuh.canonical(value)` restores the standard read and dictionary headers. Use it only with known adapter displays. It does not validate arbitrary text. `tuh.view(id)` and `tuh.recall(id)` retain their existing behavior, including eviction limits.

## Use the helper

Inspect the [source](../token_harness/display.js), or print the same file from the reviewed archive.

```sh
python3 dobi-save.pyz display-helper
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
[r4:6-23]
WARNING new result
```

Lines 6–23 refer to the previously displayed body of read 4, counting from one and excluding its header. Matching compares every character. A reference cannot point to another reference. Blank rows, whitespace and order survive expansion. Common diagnostic rows, client truncation metadata and the visible omission boundary remain in place. The helper does not reconstruct hidden parts of a truncated result.

- `text(show.view(4))` displays the cited body. `text(show.recall(8))` retrieves the current original output even if it contains references to an evicted read. Limit recalls to the rows needed. A full recall can outweigh a saving.
- `show.clear()` drops the namespace. Use it after context resets and at the end of a task. Start a fresh scope for unrelated work.
- Storage contains the original output and abbreviated bodies. The helper stores no command text separately, opens no files and sends no network requests. The supplied storage controls persistence. Keep it session-local. Each scope retains at most 384 accepted reads and 3,145,728 UTF-16 code units of result text. Evicted reads raise an explicit error. Never assume earlier messages remain in model context.
- The function passes through failed or unfinished results, raw requests, configured exclusions, existing markers, standalone JSON and JSON Lines, terminal controls, very short reads and results above 65,536 UTF-16 units or 8,192 lines. Outputs below 200 units pass through. From 200 through 511 units, a read needs a smaller display to enter history. A whole-row match must span 12 units including separators. Runs below 160 units need seven word, number or punctuation groups. A shorter text layout must save more than 24 units and more than eight estimated groups. The read header adds a cost even if no row repeats. Measure this on the whole session.

## Short citations and numeric rows

In v0.12.0, `[r4:6-23]` replaces the v0.11.0 form `[tuh:r4:6-23]`. A single row uses `[r4:6]`. Count from one after the read header. Definitions, column labels and other markers each occupy one displayed row.

For a partially changed line, `[r4:6@2-53]` copies units 2–53 from row 6 of displayed read 4. Keep the text on either side. The offsets are inclusive and start at one. They count UTF-16 code units, as in JavaScript. Use `text(tuh.slice(4, 6, 2, 53))` in automatic mode or `show.slice(4, 6, 2, 53)` in the manual helper. Slices require a direct source and at least 26 matching units and 14 estimated groups. They cannot split surrogate pairs, hide diagnostic rows or traverse references. The matcher considers up to 24 sources per 24-unit prefix or suffix and budgets 720,000 character comparisons. A result containing existing citation syntax passes through.

In v0.15.0 one line can contain several slices. For example, `[r4:6@2-53] revised [src5:3@1-80]` keeps the edit between two literal matches. Expand each marker once at its own position, using the indicated read and coordinate system. After a match, the adapter checks each remaining side independently to a depth of three levels, at most seven slices in total. Extra slices must reduce estimated cost.

The matcher checks shifted text when neither edge supplies a useful span or when a substantially longer match may exist. It fingerprints 16-unit substrings and keeps the rightmost minimum over each 16-hash window. It inspects at most 1,048,576 candidate history units for the interior index and stores up to 32,768 positions across at most 8,192 distinct hashes. It tries up to twelve candidates per hash and 96 per segment. Each proposed seed and both extensions are checked against the original characters. The extra comparison budget of 960,000 units is shared across the display. A hash collision cannot authorize a citation. Limits can cause missed matches.

For numbered listings the adapter compares matching complete original rows against matching the number-stripped bodies. Use [session search](memory.md) to retrieve selected evidence without printing a full read.

### Original and displayed offsets

In v0.13.0 a previous read can supply a match directly from its original text. If read 4 showed an earlier reference in place of its first ten lines, line 6 in the original can differ from line 6 in the display. Use the marker to choose the right lookup.

| Marker | What it copies | Automatic lookup |
| --- | --- | --- |
| `[r4:6-8]` | Plain displayed lines 6 through 8 | `tuh.rows(4, 6, 8)` |
| `[+r4:6-8]` | Displayed lines after local definitions are expanded | `tuh.rows(4, 6, 8)` |
| `[src4:6-8]` | Original lines 6 through 8 | `tuh.source(4, 6, 8)` |
| `[r4:6@2-53]` | Part of a displayed line | `tuh.slice(4, 6, 2, 53)` |
| `[src4:6@2-53]` | Part of an original line | `tuh.sourceSlice(4, 6, 2, 53)` |

For a single original row, `[src4:6]` corresponds to `tuh.source(4, 6)`. Replace `tuh` with `show` for the manual helper. The original is the exact string previously supplied to the adapter in this session, including any upstream omissions. It is already stored for `recall`. Neither lookup executes a command or follows a nested reference. A missing read, invalid range or split surrogate pair raises a range error. Binary previews cannot supply original rows.

Custom decoders should also update local definitions. The display adapter now uses two-character names such as `&A`, `%A`, `@A` and `~A`. Read exactly two characters, then resume at the following character. Pre-existing labels disable that particular substitution. The v0.13.0 adapter uses a fresh storage namespace so old definitions are never decoded with the new syntax. The Python hooks retain their existing format.

### Numeric rows

A shortened example shows how a numeric table works.

```text
[tuh:rows 3] worker # latency=# ms
07|+1.020
08|-0.03
09|1e-04
```

Substitute each row's values from left to right for the `#` slots, splitting on `|`. Preserve spelling, spaces and line endings. The first row becomes `worker 07 latency=+1.020 ms`. A group needs 3–96 adjacent rows with identical text between the numbers. Constant columns remain in the label. A literal `#`, diagnostic, marker or alias prevents packing that line. The helper compares alternate layouts, including plain rows, before selecting one.

`[+r4:6-8]` uses rows 6–8 of displayed read 4 after substituting that read's local phrases and numeric values. Keep the physical offsets of the displayed body. `text(show.rows(4, 6, 8))` or `text(tuh.rows(4, 6, 8))` retrieves just those rows. This lookup refuses invalid offsets or a range containing a control marker. It never follows other references. Use `recall` for original source numbering.

When other lines separate matching measurements, the helper can define up to 16 patterns, `~A` through `~P`. A pattern requires at least three matching rows. Each occurrence stays in its original position. For example, the first value row below expands to `worker 07 latency=+1.020 ms`. The warning remains visible. If any pattern name already appears in the raw text, this transformation is disabled.

```text
[tuh:template ~A = worker # latency=# ms]
~A07|+1.020
WARNING worker 08 slow
~A08|+5.040
~A09|1e-04
```

A command can print a data sample and then a listing, a log or source code. The adapter looks for at least two lines distinguishable from JSON data after a supported opening. It leaves pure JSON and JSON Lines untouched. JavaScript receives the original result. If another consumer needs exact visible text, request `# token-use-harness:raw`.

## Repetitions and line numbers in one display

`[here:2-18]` copies rows 2 through 18 of this same displayed body. Count from one after the read header, including any definitions and range markers. Each source row must be plain text and precede the marker. These local references exclude markers, diagnostics and aliases. The matcher scans at most 131,072 displayed rows and 131,072 original rows. It considers up to 40 locations per starting row and budgets 200,000 row comparisons per pass.

For a source listing the helper may replace a run of 12 to 96 consecutive prefixes with one range. If the first label is at least 1,000, nine consecutive rows suffice. For example, `[tuh:lines 98-109 width 4 tab]` describes twelve rows. To restore the text, follow these steps.

1. Record the local phrase definitions. Replace citations with their source rows, expanding local values for `+r` citations. Restore numeric tables and scattered patterns, then remove their labels. Keep the original offsets throughout.
2. Expand local aliases once and remove the definition lines.
3. For each range, remove the marker and prefix the next rows with the consecutive decimal numbers. Pad on the left with spaces up to the stated minimum width, then append the delimiter. `tab` and `space` represent one tab and one space respectively. The other delimiters are `:` and `-`. Keep all remaining indentation.

A gap, inconsistent padding, a delimiter change or a protected diagnostic ends a range. The helper preserves CRLF line endings on the source rows, compares carriage returns literally and bypasses a bare carriage return. For exact output, use `show.recall(id)`.

## Local phrase definitions

In v0.20.0 the display helper compares whole rows, matching slices of earlier rows and a mix of both. Keeping only the strongest slice references can leave repeated text on other rows available for a shorter phrase dictionary. The helper estimates the cost of each display, including its definitions. Actual tokenizer counts can go up on individual results. This only changes displayed text. JavaScript still receives the original tool result, and `recall` can retrieve the original read.

After matching complete rows against earlier reads, the helper can shorten repeated phrases still visible in this display. A line such as `[tuh:literal %A = packages/core/src/worker/]` defines `%A` only for the current result. Replace each alias once with its definition. Count definition lines when reading line numbers, excluding only the read header. Only `+r` citations can use earlier aliased rows. The helper always skips the definitions themselves. It leaves common diagnostic rows, references and truncation markers alone.

In v0.18.0 a display with two to sixteen definitions shares one header. For example,

```text
[tuh:dict 2] &A=packages/worker/|
&B= status: |
&A42&Bcomplete
```

The data row expands to `packages/worker/42 status: complete`. Read exactly the declared number of definition rows, including the first. Split after the two-character name and its equals sign. Only the **final** pipe on each row is a terminator. Every earlier pipe, equals sign and space belongs to the value. The first data row above is displayed row 3. Definition rows never supply references. Expand only the declared two-character names, in a single pass.

The helper chooses one prefix per dictionary, trying `&`, then `%`, then `@` when existing data would collide. Names run from A through P. Existing `@` pairs in that range disable phrase substitution. A single definition keeps the earlier `[tuh:literal …]` form. Old histories retain their eight-letter alphabet.

v0.17.0 uses `%A` through `%H` when available. If the original contains any of those pairs, including in a URL escape, the helper keeps the earlier `@A` through `@H` form. An existing `@A` through `@H` or `@P/` disables phrase substitution. Expand only the prefix declared in that display.

The dictionary tries word starts and up to 4,096 extra positions around punctuation, separators, spaces, case changes and transitions between letters and digits. It compares shared prefixes across variants, recounts nonoverlapping uses after each substitution and charges for definitions and aliases. When adjacent lines recur as a block, the helper also tries leaving those rows available for `[here:…]` references. It compares the estimated cost of the resulting layouts.

The helper compares up to 8,192 windows of 256 UTF-16 units, tries up to 256 phrases per pass and accepts up to sixteen definitions in v0.18.0. When the first pass produces a dictionary, it also tries 64-unit windows. Each phrase needs at least seven units and two occurrences. Expansion must reproduce the input to the dictionary exactly. Automatic mode keeps lossy binary previews off.

## Optional binary preview

Only set `binaryPreview: true` when you want a **lossy display**. For a result with at least 64 NUL characters, the helper can replace NUL-bearing rows with an explicit omission marker and a recall ID. A row can contain meaningful text alongside binary data. Other rows and recognized diagnostics remain visible. For the full supplied result use `show.recall(id)` before eviction. Binary previews never become reference sources. Hooks keep their original binary bypass.

## Test without profiles

Run `node tests/display.cjs`. This uses synthetic text and in-memory storage. For a real evaluation, include all reference labels, any extra setup or model calls, retrievals and failures. Compare the same workload with the helper disabled.
