# Automatic token optimization

Dobi Save was previously called Token Use Harness. Use one copy of `dobi-save.pyz` or install the `dobi-save` package from GitHub. Both read the same profile. For an existing hooks-only setup, repeat `install --hooks-only`. Keep the existing profile directories in place. The old command and archive name are compatibility aliases. Run `python3 dobi-save.pyz --version` to check the download.

[Home](../README.md) · [Filter source](../token_harness/hook.py) · [Installer source](../token_harness/installer.py) · [Measure results](guide.md)

## Set up once

Use a current local Codex or Claude Code client with command hooks enabled and Python 3.10 or newer. Run the installer as the account that runs the client. Close sessions that might edit your settings during installation.

**With uv and Git**, this command installs both integrations from the tagged source.

```sh
uvx --from git+https://github.com/dobromiriiliev/dobi-save@v0.23.0 dobi-save install
```

**With just Python**, download [dobi-save.pyz](https://github.com/dobromiriiliev/dobi-save/releases/download/v0.23.0/dobi-save.pyz) from [the release](https://github.com/dobromiriiliev/dobi-save/releases/tag/v0.23.0). Open a terminal in that folder. Windows users with the Python launcher can replace `python3` with `py -3`.

```sh
python3 dobi-save.pyz install --dry-run
python3 dobi-save.pyz install
python3 dobi-save.pyz status
```

**From a checkout**, substitute `python3 -m token_harness` from the repository root. All three methods use the same commands. Keep the Python interpreter available. The checkout and download can be moved or deleted once installed.

| Goal | Arguments to the installer |
| --- | --- |
| Install for both clients across projects | `install` |
| Avoid transcript access and keep results self-contained | `install --no-session-reuse` |
| Restore reuse after opting out | `install --session-reuse` |
| Leave nested Codex commands untouched | `install codex --no-code-mode` |
| Only Codex | `install codex` |
| Only Claude Code | `install claude` |
| Preview paths without changing files | `install --dry-run` |
| Install just the filter, removing any previous guidance block | `install --hooks-only` |
| Verify a single client locally | `status claude` or `status codex` |
| Preview removal | `uninstall --dry-run` |
| Remove one client | `uninstall codex` or `uninstall claude` |
| Remove the optional desktop override and login item | `desktop uninstall` |
| Remove both Bash hook installations | `uninstall` |

## Optional Ollama setup

For an [upgrade to v0.23.0](../README.md#installing-from-source-or-upgrading), refresh your existing Bash hooks and run `ollama auto` again with your preferred model options if automatic lookup is enabled. Refresh the desktop adapter separately if you use it. For an upgrade from v0.22.0 with the same options, review the changed prompt hook in both clients. Bash hook commands are unchanged. See [Google Drive for desktop and project memory](project-memory.md) for optional note exchange.

Optional [automatic prompt lookups](local.md#automatic-prompt-lookups) can read one named file, including a line such as `bridge.ts:148`. Certain setup or failure questions can read the working directory’s `README.md`, `build.log` or `test.log` before file-tool approval. Read the privacy and calibration notes before enabling this feature. The command `ollama auto-remove both` removes this feature separately. Shell hook removal leaves it enabled.

The ordinary hook installer never starts a model. To configure single-file selection alongside it, [install Ollama](https://ollama.com/download) and choose one locally available tag. Replace the example tag if needed.

```sh
ollama pull granite3.3:8b
python3 dobi-save.pyz ollama setup both --model granite3.3:8b
python3 dobi-save.pyz ollama status both
```

Use `codex` or `claude` to target one client. Remove the lookup integration with `python3 dobi-save.pyz ollama remove both`. Hook uninstall and desktop uninstall are separate. [Model routing, local chat and troubleshooting](local.md)

## Automatic session reuse

`install` enables reuse for both clients, including `--hooks-only` installations. Each eligible read still runs once. The hook compares complete rows against earlier result text in this session. It keeps changes and common diagnostic rows visible. If a shorter representation qualifies, the client sees [line references](markers.md#session-references). Results without matches incur no label. Reinstalling preserves explicit v0.7.0 opt-outs. To disable reuse for just one client, run `install claude --no-session-reuse` or `install codex --no-session-reuse`.

### Verify two reads

In a scratch directory, create this synthetic file once from a terminal.

```sh
python3 -c "open('sample-rows.log','x').writelines(f'entry {i} {i*i} {i*i*i}\n' for i in range(80))"
```

Ask the client to run `cat sample-rows.log` and show the result. In a **separate turn** ask for the same Bash lookup again. The second result can be a single `[tuh:same as 1 result back, part 1 lines 1-80]`. A literal read with `cat sample-rows.log # token-use-harness:raw` should show the rows. Remove the sample when finished. A missing marker is normal if the client has not yet written the first result or a wrapper displayed only part of it.

### Scope and privacy

- The hook uses the session identifier and transcript path supplied by the client. It checks the profile location and filename and rejects symlinks, hard links and files owned by another user where ownership is available. Codex uses dated rollout files below `sessions/`. Claude Code uses session files below `projects/`. No history directory is searched. The nested pipe receives only a validated rollout basename.
- Reading a transcript can bring private chat records into local process memory. Only recognized earlier tool-result text is indexed for matches. The hook does not index prompts, private reasoning, raw execution events or hidden JavaScript values. It writes no cache, edits no transcript and makes no network requests. Client storage and retention still apply. Use `--no-session-reuse` to prevent transcript reads.
- The scan looks back at most 16 MiB, 32 result records and 393,216 candidate characters. It stops at recognized compaction, rollback or session boundaries. Concurrent calls, subagents, disabled history, delayed writes, sandbox restrictions and unsupported client formats can limit coverage. Missing, incomplete or inaccessible records fall back to single-result filtering. A transcript cannot guarantee that every row remains in model context.
- When exact evidence matters, use the raw marker on the original command. If an earlier read falls out of context, request just the needed lines from a safe source. Never repeat side effects to recover text. Hook references add no stored recall copy. The optional JavaScript helper has a separate, bounded session store.
- The separate [JavaScript display helper](display.md) can work on final Code Mode displays, including commands that the pre-hook skips. It requires an explicit wrapper and session storage. Its savings can differ considerably from the hooks. Count follow-up reads and evaluate the whole task before making a token or cost claim.

## Automatic JavaScript displays

On compatible macOS builds, run `python3 dobi-save.pyz desktop install --at-login` once, fully quit the app and open it normally. This opt-in changes the login-wide `CODEX_CLI_PATH` and adds a removable login item. Read [setup, limits and recovery](automatic.md) first. Keep the same profile for removal. Upgrade desktop files with the same desktop command. Run `desktop uninstall` to remove this integration separately from the hooks.

For one CLI session on macOS or Linux, run `python3 dobi-save.pyz codex`. Both paths need Node 20+ and a matching Code Mode host. Neither automatically trusts hooks.


## Codex Code Mode

A script that calls `tools.exec_command` can receive the original output even when the normal Bash hook says “Stopped”. The [Codex hook contract](https://learn.chatgpt.com/docs/hooks#tool-calls-from-code-mode) distinguishes nested promises from direct tool results. The [adapter](../token_harness/code_mode.py) moves filtering to stdout before that promise resolves. JavaScript can still read the result object, including the exit code.

On POSIX with `SHELL` set to Bash or zsh, a normal install or upgrade configures this adapter automatically. Earlier versions did not save a disabled preference, so use `--no-code-mode` during upgrade to keep an older post-hook-only setup. To restore the adapter after opting out, run the following.

```sh
python3 dobi-save.pyz install codex --code-mode --dry-run
python3 dobi-save.pyz install codex --code-mode
python3 dobi-save.pyz status codex
```

Start a new session. In `/hooks`, review both user Bash entries. The new `PreToolUse` entry runs `code_mode.py pre` and the original `PostToolUse` entry runs `hook.py codex`. No trust decisions are made by the installer. The local status check exercises the adapter on synthetic input. Use the [session test](#see-it-work-in-a-session) to check actual delivery.

### What the adapter changes

- The adapter recognizes nested shell IDs of the form `exec-<UUID>` observed in Codex CLI 0.180.0-alpha.5.1. Unknown IDs, direct shell calls and other tools pass through this hook. Client formats can change.
- For selected reads, it returns [a PreToolUse input rewrite](https://learn.chatgpt.com/docs/hooks#pretooluse) with `permissionDecision: "allow"`. Codex executes the read group once, piping its stdout to an isolated Python filter. The outer pipeline propagates failures. The read group retains the original pipefail setting. Stderr stays separate from the filter and may arrive ahead of buffered stdout. Review the rewritten command and any other pre-hooks before trusting it.
- The adapter validates the [entire command list](#supported-code-mode-lookups) before accepting a rewrite. Unknown syntax anywhere leaves the entire command untouched. Use normal shell security controls. This check assumes trusted shell configuration, directory hooks, commands and executable search paths.
- The same text filters and command exclusions apply. The pipe bypasses the ordinary plain-text lookup rule so a result is packed once. Non-UTF-8, streams above 2 MiB and streams still open after the half-second collection window pass through. Every Bash event incurs a pre-hook process startup. Each selected lookup starts an additional filter. Piping may change terminal-sensitive formatting.
- **For exact text or code that parses output**, append `# token-use-harness:raw` to the lookup before running it. The adapter cannot inspect the JavaScript consumer. Use `--no-code-mode` if scripts depend on exact shell output without a raw marker. It does not turn Code Mode on in Codex.

Run `python3 dobi-save.pyz install codex --no-code-mode` to remove only the adapter. Ordinary reinstalls preserve the selection and exclusion list. Use an installer at least as new as your installed version.

### Supported Code Mode lookups

The adapter can filter the first seven examples in this checkout. The last one opts out. A short or nonrepetitive result still passes through unchanged.

| Read | Example |
| --- | --- |
| Show numbered excerpts | `nl -ba main.py \| sed -n '1,80p;150,180p'` |
| Print a range directly | `sed -n '120,$p' main.py` |
| Inspect a directory | `cd src && cat main.py; wc -l tests/*.py` |
| Count duplicate lines | `cat logs/{one,two} \| sort \| uniq -c` |
| Read a bounded search result | `rg -n 'retry' src \| head -n 40` |
| Inspect selected columns | `set -e; umask 077; cat src/{one,two}.txt \| cut -c1-80` |
| Inspect directory sizes | `du -sh src tests` |
| Request exact output | `nl -ba main.py \| sed -n '1,80p' # token-use-harness:raw` |

- **Commands.** The adapter recognizes selected forms of `cat`, `head`, `tail`, `ls`, `rg`, `grep`, `egrep`, `fgrep`, `wc`, `nl` and `sed`. The only accepted `sed` program is `-n` with up to 32 print addresses or ranges. File edits, additional options, script files and other operations are excluded.
- **Lists.** Use up to 16 stages including pipeline stages, plus the bounded setup described below. Separate complete reads with a semicolon, `&&` or a newline. Each pipeline can have up to three filters. Supported forms include numeric `head` and `tail`, print-only `sed`, simple grep patterns, numbering, counting, plain `sort` and `uniq` with optional `-c`. The filter sees the final stdout of the group. Intermediate programs receive the original bytes.
- **Paths.** The adapter accepts literal paths, limited double-quoted paths under `$HOME` and `$PWD`, and one optional home-relative path binding. Some reads allow one wildcard component below a fixed directory or 2–16 literal siblings in braces. Bare globs, recursive globs, brace ranges and shell substitutions pass through without a rewrite.
- **Setup.** A lookup can include a literal `cd`, `pwd`, `date` or `date -u`. Supported performance settings include `PYTHONDONTWRITEBYTECODE=1` and positive, one-to-three-digit thread counts for OpenBLAS, MKL, OpenMP, NumExpr, BLIS, Rayon and Accelerate. General environment changes, sourced scripts, redirects, background jobs and unknown programs are excluded.
- **Additional setup in v0.7.0.** The read can start with `set -e`, `set -eu` or `set -ue`, followed by optional `umask 077`. Up to eight leading path exports can each bind up to eight distinct short uppercase names to double-quoted absolute paths or paths below a known directory. For example, `export X="/tmp/logs"; export Y="$X/build"; cat "$Y/report"`. Certain shell variables are reserved. Only zsh accepts the single `:h` parent modifier in a braced reference. No setup stage can stand alone.
- **New reads.** Single brace lists under a directory may have a literal suffix. The adapter accepts `du` with a summary flag, plain `head` and `tail` in pipelines, and one bounded `cut -c1-80` or `cut -b1-80` style range in a pipeline.
- **Upgrade.** Run `install` to retain guidance mode and exclusions. Review both changed Codex entries when the adapter is enabled. The shared post-hook also changes for Claude Code.

## Coexist with an existing optimizer

Use `install --hooks-only` to leave your existing instructions in charge. This also removes any previously installed harness guidance. Use `--with-guidance` to add it later. A plain reinstall retains the previous mode.

To avoid filtering an already reduced result, supply the names of the tools you already use. Replace both sample names with yours.

```sh
python3 dobi-save.pyz install --hooks-only --skip-command log-slicer --skip-command narrow-search
```

The list is local to each selected profile. A new list replaces the old list. An upgrade with no list preserves the old one. Use `install --clear-skips` to remove all exclusions. Names are stored in the hook command and state file, so use only non-sensitive executable names. Up to 32 simple names are accepted. Use a basename such as `log-slicer` instead of its path.

The hook checks names in the command text before inspecting results. A match anywhere, including a pipeline, path or quoted mention, conservatively leaves output alone. Aliases that expand later are invisible to the hook, so include alias names too. Commands containing the raw marker and results already containing `[tuh:` also pass through. Other hooks can still see the original output.

## Activate and verify

1. **Codex** — Start a new session and open `/hooks` or **Settings → Hooks**. Inspect the user-level `PostToolUse` command for `^Bash$` and any `PreToolUse` adapter. Verify the interpreter and paths to `hook.py` and `code_mode.py`. Trust it if you agree. Codex skips untrusted hooks. A changed definition needs another review. See [Codex hook review](https://learn.chatgpt.com/docs/hooks#review-and-trust-hooks).
2. **Claude Code** — Open a new session. Use `/hooks` to check the user-level `PostToolUse` entry for Bash. Review changes if prompted. Keep any applicable organizational restrictions in place. See [Claude Code hooks](https://code.claude.com/docs/en/hooks).
3. Run `status` with the same client selection. It checks local files against the installed definition, verifies the filter matches this release and tests it with a synthetic log using the current Python. It never runs command strings from your settings. Check the client UI separately for trust, policy restrictions and competing hooks.

### See it work in a session

In a scratch directory, run this in a terminal to make a synthetic log. The exclusive create mode protects an existing file of the same name.

```sh
python3 -c "open('harness-demo.log','x').write('worker waiting for the next item\n'*300+'failed item 17\n')"
```

Ask the client to run `cat harness-demo.log` with its Bash tool and quote the model-visible result, including any `[tuh:...]` markers. Look for `[tuh:line x300]` followed by `failed item 17`. Codex can also show a status notice. The terminal panel may still display the original output. Compare with `cat harness-demo.log # token-use-harness:raw` in a shell that supports comments. For Code Mode, ask the agent to use the following JavaScript and check that only the first lookup has a count marker. Both should return exit code zero. Delete the demo log when finished.

```js
for (const cmd of ["cat harness-demo.log", "cat harness-demo.log # token-use-harness:raw"]) {
  const result = await tools.exec_command({ cmd })
  text([result.exit_code, result.output.includes("[tuh:line x300]")])
}
```

## What runs automatically

**Before a lookup**, the default installation gives the agent short instructions to narrow searches, reuse verified information and expand when evidence is missing. Following these instructions depends on the model and on higher-priority directions. Use `--hooks-only` if you already have equivalent instructions or want to avoid the extra prompt text.

**After a supported Bash command**, a separate local Python process reads one hook event from standard input. For selected nested Code Mode calls, the pre-hook instead requests an input rewrite and a pipe filters stdout. Both paths support [session reuse](#automatic-session-reuse). The client executes the command and controls storage of tool results.

| Input pattern | Model-facing representation |
| --- | --- |
| Adjacent identical blocks of 2–64 lines | [Rabin–Karp matching](rabin-karp.md) with exact verification. The next stated number of lines repeats the stated total number of times |
| Many identical neighboring lines | One line with the total count, including the displayed copy |
| Five or more adjacent paths sharing a long directory | The prefix once, then the ordered suffixes. Prepend the prefix to each of the stated number of lines |
| A line of at least 64 test dots with optional percentage | The dot count plus the original percentage |
| Consecutive tab, colon or dash line numbers | An inclusive range every 12–40 lines with the padding width and separator. Source text stays in order |
| A repeated directory inside messages | A single definition followed by text using the local abbreviation `@P/` |
| Two identical excerpts separated by other text | A numbered excerpt, the intervening text and a reference to that excerpt |
| Repeated phrases in otherwise different lines | Up to eight literal definitions in the same output field |
| Exact rows visible in a recent result | A reference to the prior result, part and inclusive line range |
| Distinct errors, warnings, blank separators and summaries | Kept in order. Identical adjacent copies can carry a count |

Single-result filters skip fields shorter than 1,024 characters. Session reuse accepts 512–65,536 characters and at most 8,192 rows. The original formats need at least 4,096 bytes and save at least 20%. The [new formats](markers.md) require a reduction of at least 128 bytes and 5% of the field. All byte counts use UTF-8 before client formatting. It skips input events over 2 MiB, detected terminal control sequences, common JSON and patch patterns, and already marked text. These checks are heuristic. For exact source, machine-readable text, literal whitespace, exit status or line numbering, use the raw marker on the original command. Avoid repeating commands with side effects.

- **Codex** uses [PostToolUse result replacement](https://learn.chatgpt.com/docs/hooks#posttooluse). A hook may be labeled “Stopped” while the model continues with the compact result. When the event contains plain text without reliable exit metadata, only simple `cat`, `head`, `tail`, `ls`, `rg`, `grep`, `egrep`, `fgrep`, `tree`, `fd` and `git ls-files` lookups qualify. Pipelines and compound commands pass through. A structured replacement retains the metadata supplied. Replacements over 7,000 UTF-8 bytes pass through. Nested Code Mode tools can receive the original data unless the [adapter](#codex-code-mode) handles the lookup first.
- **Claude Code** uses [updatedToolOutput](https://code.claude.com/docs/en/hooks#posttooluse-decision-control). It processes stdout and stderr separately, preserving the surrounding result fields. Failed calls that return only a string pass through.
- **Both** leave other tools, model settings and original files alone. Existing client truncation and limits still apply. The filter does not redact secrets. Treat command output as untrusted data.

## Files, updates and removal

| Client | Profile directory | Edited JSON | Optional guidance |
| --- | --- | --- | --- |
| Codex | `$CODEX_HOME` or `~/.codex` | `hooks.json` | Active global `AGENTS.md` or nonempty `AGENTS.override.md` |
| Claude Code | `$CLAUDE_CONFIG_DIR` or `~/.claude` | `settings.json` | Global `CLAUDE.md` |

The installer respects [Codex instruction precedence](https://learn.chatgpt.com/docs/agent-configuration/agents-md) and uses [Claude Code user memory](https://code.claude.com/docs/en/memory). It adds one Bash post-hook per client, merges existing JSON keys and preserves other hooks. The Code Mode integration also installs `token-use-harness/code_mode.py` and a separate Bash pre-hook in Codex. JSON formatting may change. The marked guidance is appended. Each selected profile also gets a standalone `token-use-harness/hook.py` and a `token-use-harness/state.json` recording the interpreter, file hash and information needed for removal. No project files or trust records are written.

Run `install` again with the desired flags to refresh the interpreter or upgrade using a newer release. Both Codex hook commands carry a version identifier for the shared filter. After a filter change, check each configured hook in `/hooks` and trust it only after review. Run `uninstall` with the same profile directories to remove managed hook files and entries. Run the separate desktop uninstall command if you enabled the GUI override. Start a new session after changes. Settings added outside the managed entries are kept. Empty profile directories can remain.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| Missing in the client | Check the target profile and environment variables, restart, check `/hooks` and update the client. Policy restrictions or `disableAllHooks` can prevent execution. |
| Local test passes but no marker appears | Use the synthetic example with a plain Bash call. Short logs, unique text, other tools and unsupported event shapes pass through. Check for other result-replacing hooks. |
| Python moved or was removed | Re-run `install` with a stable Python interpreter and review the changed hook. |
| Installer refuses a file | Check JSON syntax, duplicate keys, symlinks and hand edits. Restore the managed block or hook definition from the same version before retrying. Keep your own rules outside the markers. |
| No net savings | Try `--hooks-only` or remove the integration. Track complete tasks including retries, output quality and elapsed time. |

## Evaluate and build

Run the same representative tasks with and without the integration. Record actual provider usage, verify answers against the same criteria and compare matched runs with [the offline evaluator](format.md). A compressed log is a byte measurement. Tokenization, extra guidance, startup time and follow-up work can change the net result.

### A reproducible size check

The local self-test uses 300 copies of the waiting line shown in the demo and one failure line, with no trailing newline. With the standard direct Codex hook the text falls from 9,914 bytes to 109 bytes, including its status notice. With the o200k_base encoding from tiktoken 0.14.0 that is 2,104 tokens before and 28 after. The separate default guidance adds 78 tokens under the same encoding. Real client formatting, caching, model tokenizers and tool mix vary. The Claude Code sample shrinks to 63 bytes. These figures describe a deliberately repetitive fixture and exclude the rest of the conversation.

### Build from source

To build the single-file download from the tagged source, run the following from the repository root. The archive contains Python source, the JavaScript display helper, an entry point and the MIT license.

```sh
python3 -m unittest discover -s tests
python3 scripts/build_zipapp.py
python3 dist/dobi-save.pyz install --dry-run
```
