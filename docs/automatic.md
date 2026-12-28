# Automatic Code Mode displays

## macOS desktop

Enable this experimental integration once, then open the ordinary app from the Dock. The installer works with a compatible app in `/Applications`, a stable Python 3.10+ installation and Node 20+ (bundled when available). Use a trusted local machine and read [Local transport](#local-transport) first.

```sh
python3 dobi-save.pyz desktop install --dry-run --at-login
python3 dobi-save.pyz desktop install --at-login
python3 dobi-save.pyz desktop status
```

1. `desktop install` places the adapter in `$CODEX_HOME/token-use-harness/desktop` (normally under `~/.codex`) and sets `CODEX_CLI_PATH` for future applications in the current GUI login. Use a stable, private profile. Other apps that read this variable may use the same path. The installer refuses to replace another configured path.
2. `--at-login` adds `~/Library/LaunchAgents/org.token-use-harness.desktop.plist` to restore that variable at sign-in. Omit the flag for a one-login trial on a new install. `--stage-only` writes the files without changing login settings. Staging over a previously enabled installation updates those files in place.
3. Fully quit and reopen the app. Start a new Code Mode session and try the smoke test below. `desktop status` checks files and login settings. It cannot tell whether an already-running app loaded the adapter.

The adapter keeps the signed bundle intact. It forwards ordinary calls to the bundled CLI and recognizes the desktop stdio app-server launch with `features.code_mode_host=true` and `--analytics-default-enabled`. It supplies a local host only for that launch. If the adapter cannot start the bridge, it delegates to the native CLI. An incompatible app update, missing interpreter, moved bundle or later bridge failure can still prevent startup or Code Mode execution.

The desktop path override is build-dependent. Tested with the server arguments and bundled binaries from macOS build 26.1218.51550 and CLI 0.180.0-alpha.5.1 using an isolated profile. The app can ignore the override or omit optional working-directory overrides for browser, Node and artifact tools or an app-specific Git credential helper when it sees an external CLI. Check integrations you rely on. This adapter does not change account settings or grant hook trust.

### Remove or recover

```sh
python3 dobi-save.pyz desktop uninstall
```

Fully quit and reopen after removal. This clears the GUI setting only when it points to the managed adapter, removes the matching login item and deletes verified adapter files. Ordinary `uninstall` manages hooks and guidance separately. To switch from persistent to one-login mode, remove the desktop integration first, then run `desktop install`. If a modified file blocks removal, inspect `launchctl getenv CODEX_CLI_PATH`. Only if it points to this adapter, use `launchctl unsetenv CODEX_CLI_PATH` to recover this login. Restore the modified file and run `desktop uninstall` to remove persistence before signing in again.

## Single CLI session

On macOS or Linux, start from your project directory using `python3 dobi-save.pyz codex` or the optional standalone release file.

```sh
python3 codex-tuh
python3 codex-tuh exec "Inspect the failing test output"
```

This path needs Python 3.10+, Node 20+ and a matching Codex CLI and host. The CLI must support `app-server --code-mode-host`, `--remote unix://…`, `code_mode` and `code_mode_only`. Use `TUH_CODEX_HOST` only for an absolute path to a trusted matching CLI companion in a custom layout. The desktop installer requires the bundled host.

The CLI client connects to a private local app-server. Some local-only CLI options are unavailable with `--remote`. Native approvals, project permissions and sandbox settings still apply. Exiting ends this instance. It does not change the desktop, shell profile or hook configuration. Regular Codex usage charges still apply to both methods.

## Working with hooks

Both methods read saved exclusions from the Codex profile. An explicit `--no-session-reuse` or `--no-code-mode` disables display reuse on the next start. Restart after changing preferences. If you use the optional [hooks](install.md), update them separately and review any new commands. Since v0.9.0 the active adapter retains the classic filters for repeated blocks, number ranges, paths and excerpts. It defers phrase substitution for small nested results until the display can compare complete rows. This applies within 65,536 UTF-8 bytes and 8,192 rows. When JavaScript parses a result or displays only a slice, the helper leaves that display alone. Ordinary hooks keep their existing phrase filter. Older hooks may match first. The helper skips output already containing `[tuh:`. Claude Code continues using its normal hook.

See [search and bounded evidence recovery](memory.md) for the optional `tuh.search` and `tuh.evidence` methods.

## What changes

[Codex hooks for Code Mode](https://learn.chatgpt.com/docs/hooks#tool-calls-from-code-mode) see nested calls. Both integrations also reach the final display through the [app-server host option](https://github.com/openai/codex/blob/main/codex-rs/app-server/src/code_mode_host.rs). The CLI launcher enables Code Mode. The desktop adapter follows app settings. Each prepends the reviewed helper to each supported cell before the bundled host runs it. This adds local processing time and shifts source line numbers in some JavaScript errors. The prelude is outside the model prompt.

A successful `tools.exec_command` still runs once. Its original promise, result and output remain available to JavaScript. The helper watches for the first `text` call equal to the entire output string, with one command so far and room in the display budget. Other values, parsed objects and slices pass through. A later command cannot undo an earlier display. The helper does not track the provenance of two identical strings.

### Restored spaces in Code Mode

Starting with v0.22.0, [profiles 11 and 12](local.md#repeated-lookups-in-v0220) also recognize a complete multiline print after the caller has undone a final `| tr ' ' '~'` conversion. The adapter accepts quoted `~`, `^` or `_` in this narrow pattern. It runs no shell code. It compares the entire printed string to the returned value with every placeholder replaced by a space. There must be at least eight placeholders. v0.22.0 rejected all literal spaces outside recognized clipping notices. The text must fit the display budget and contain 512–65,536 UTF-16 units. Partial, edited and mismatched prints pass through. The adapter cannot tell if a placeholder was present in the original file before the command ran.

v0.23.0 accepts up to eight complete literal rows of at most 512 UTF-16 units each. At least three encoded rows must remain and must equal or outnumber the literal rows. A row containing both literal spaces and the placeholder still passes through without compaction. These checks cannot distinguish a literal placeholder in the original file.

When a common first line fills the usual 40 match slots, a bounded index looks for up to 16 additional matches with the same next line. Blank starts require at least three matching rows and 80 units. Each passage still has to match exactly.

With profiles 11 and 12, a dictionary definition such as `&B=[d7:A]|` reuses slot A of read 7. The adapter compares exact values from the last 96 retained reads and keeps fully expanded definitions locally. Use `tuh.definition(7, "A")` to inspect a slot, or `tuh.canonical(display)` to expand a known display while its history is available. Missing or mismatched references can raise an error. Use `tuh.recall(id)` for the retained original. References stay within the current session.

The JavaScript promise and result retain the encoded output. For a compacted print `tuh.recall(id)` returns the full text the caller printed, including any original omission markers. It cannot retrieve bytes omitted upstream. Existing command exclusions, `# token-use-harness:raw` and `tuh.rawText(value)` still apply. To keep strict equality for all prints, use `--no-calibration` with the same automatic setup options and restart the adapter.

### Reading the result

A first eligible read gets a small header. If a later read repeats rows around a changed line, its display might be

```text
[tuh:read 2]
[r1:1-50]
WARNING worker 51 stopped
[r1:52-85]
```

Lines count from one in the earlier displayed body, excluding its header. A `[here:2-9]` reference points to earlier printed rows of the current result. A `[+r1:6-9]` citation uses the values defined in read 1. A `[tuh:lines 10-29 width 0 :]` marker restores the next twenty expanded rows with consecutive numbers and a colon. Read the [matching rules and limits](display.md#read-and-resolve-references). Failures, running commands, binary data, standalone JSON and JSON Lines, existing markers and excluded commands pass through. Lossy binary preview stays off. Omission markers from an already clipped command stay visible. Use `# token-use-harness:raw` on the original command for literal output.

### Numbered web and PDF results

The automatic adapter can shorten a complete string returned by `tools.web__run`. The first web call must have finished, no shell call may have run in the cell and `text` must receive the same full string within the remaining display budget. The original promise and value still reach JavaScript. The adapter makes no extra requests and stores no web text in session history. Treat content as untrusted even if it looks like an instruction.

Under a recognized view header with a citation, word limit and total line count, a PDF range can look like this.

```text
[tuh:web L12-17@P2]
 An example begins
 on line thirteen.
 A short line.
 This is the fourth line.
   Keep this indentation.
 End of example.
[/web]
```

The six rows correspond to `L12@P2: ` through `L17@P2: `. Prepend the line label and colon to each indented row. The first space is the original space after the colon. Preserve every additional space. A range without a page has ordinary `L12: ` labels. The decoder also accepts v0.15.0 ranges with a leading `|` on each line and no closing tag. Custom decoders need to recognize both forms.

Each range covers 3–192 consecutive lines on one PDF page or 5–192 ordinary lines. Gaps, page changes and control characters split runs. The encoder skips non-string responses, existing harness markers, literal `[/web]` tags, carriage returns, NULs, recognized truncation markers and strings outside 200–65,536 UTF-16 units or above 8,192 rows. The prelude compares string values and cannot tell two identical strings apart.

#### Reused text in a single response

When the first line is `[tuh:copy =row]`, remove that line and expand each `[=` to `[tuh:copy ` before reading the ranges. For example, `[=7]` becomes `[tuh:copy 7]` and `[=7@11-158]` becomes `[tuh:copy 7@11-158]`. This shorthand requires at least four copies and no conflicting literal `[=`. Without the first line, treat `[=` as ordinary text. The decoder still accepts v0.16.0 copy markers.

After restoring the ranges, count all original rows from one, including titles, source records and empty rows. A `[tuh:copy 7]` replaces the text of the current row with the text of row 7. In numbered views, leave the current line label and space in place and copy only the content after the earlier label and space. For example, `L98: [tuh:copy 7]` keeps label `L98: ` even if row 7 had label `L4: `. For a partial copy such as `[tuh:copy 7@11-158]`, insert units 11 through 158 inclusive from that content and keep both surrounding edits. Units are one-based JavaScript UTF-16 positions.

A source must be an earlier literal in the same response. Numbered views and plain search snippets use separate indexes. A copied row cannot be a source. The adapter keeps citation headers, word limits, recognized URLs and common diagnostic rows visible. A whole-row candidate needs at least 36 units and six words or numbers. A span needs at least 60 units and 12 words or numbers. The matcher samples 16-unit keys every 16 units with at most eight positions per key, 160 attempts per target row and a shared budget of 524,288 units for seed checks and extensions. Exact restoration is required before display. No lookup crosses a web response boundary.

Use `tuh.rawText(await tools.web__run(request))` for an unformatted display. If you already have the compact string, `tuh.restoreWeb(compact)` restores it without fetching anything. It validates the marker structure, not the source's authenticity. The normal shell recall methods do not store or retrieve web pages. To disable this feature across cells, include `web__run` in your [complete saved exclusion list](install.md#coexist-with-an-existing-optimizer) and restart the adapter. Supplying a new list replaces existing exclusions and changes hook commands.

## Recover a result

In a later Code Mode cell, `text(tuh.recall(2))` retrieves the original output supplied to the helper. Use `text(tuh.view(1))` for the earlier displayed body or `text(tuh.recall(2).split("\n").slice(48,54))` to retrieve only the relevant rows. These operations never rerun the command. They cannot recover upstream omissions. `text(tuh.rows(1, 49, 54))` expands local numeric and phrase definitions for displayed rows 49 through 54 of read 1. It refuses a range containing another marker. For a partial row marked `[r1:49@3-72]`, `text(tuh.slice(1, 49, 3, 72))` returns the exact matching text. Row and UTF-16 offsets start at one and include both endpoints. `tuh.clear()` clears the helper's history.

An original-text citation such as `[src2:4-9]` refers to the input previously given to the display adapter, with line numbers starting at one. Use `text(tuh.source(2, 4, 9))`. For `[src2:4@1-40]` use `text(tuh.sourceSlice(2, 4, 1, 40))`. Both work from the existing session cache. See [original and displayed offsets](display.md#original-and-displayed-offsets) for the exact v0.13.0 grammar. Open a fresh session when changing adapter versions.

The native session store holds up to 384 accepted reads and 3,145,728 UTF-16 units of result text, including abbreviated bodies. It may survive model context compaction. The model can lose sight of earlier rows even while recall remains available. A new host or session starts empty. Eviction and clearing make old results unavailable. Avoid storing sensitive output. Use the raw bypass before execution or start ordinary Codex for that work.

## Local transport

The CLI launcher uses a short-lived private directory for three source files and an app-server Unix socket. Desktop uses installed files and preserves the app’s normal stdio connection to its server. A Node HTTP/2 bridge listens on an ephemeral `127.0.0.1` port and forwards Code Mode traffic to the native host over stdio. It never handles account or model HTTP requests. The loopback endpoint has no separate authentication. Use this feature only on trusted local machines. Each connection gets a separate host, and only one connection is served at a time. The helper creates no transcript or output cache on disk. Codex still manages its own normal session data.

The [bridge](../token_harness/bridge.cjs) changes only the source field in supported uncompressed Execute requests. Unknown encodings, oversized requests and hashbang scripts pass through. A missing companion, unsupported CLI flag or failed host can prevent Code Mode execution. Use plain Codex if your build is incompatible.

## Build and verify

```sh
python3 scripts/build_zipapp.py
./dist/codex-tuh --help
python3 -m unittest discover -s tests
node tests/display.cjs
node tests/automatic.cjs
node tests/web.cjs
node tests/shifted.cjs
```

For a smoke test, ask Codex to display the full output of the same long, non-sensitive text report in two separate Code Mode cells using `text(result.output)`. Look for a read header on the first display and a reference on the second. A task that reads unique text can grow because of headers. Count all headers and any recalls, then compare complete tasks before drawing conclusions about cost.
