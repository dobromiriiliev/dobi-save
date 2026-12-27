# Automatic token optimization

[Home](../README.md) · [Filter source](../token_harness/hook.py) · [Installer source](../token_harness/installer.py) · [Measure results](guide.md)

## Set up once

Use a current local Codex or Claude Code client with command hooks enabled and Python 3.10 or newer. Run the installer as the account that runs the client. Close sessions that might edit your settings during installation.

**With uv and Git**, this command installs both integrations from the tagged source.

```sh
uvx --from git+https://github.com/dobromiriiliev/token-use-harness@v0.3.0 token-use-harness install
```

**With just Python**, download [token-use-harness.pyz](https://github.com/dobromiriiliev/token-use-harness/releases/download/v0.3.0/token-use-harness.pyz) from [the release](https://github.com/dobromiriiliev/token-use-harness/releases/tag/v0.3.0). Open a terminal in that folder. Windows users with the Python launcher can replace `python3` with `py -3`.

```sh
python3 token-use-harness.pyz install --dry-run
python3 token-use-harness.pyz install
python3 token-use-harness.pyz status
```

**From a checkout**, substitute `python3 -m token_harness` from the repository root. All three methods use the same commands. Keep the Python interpreter available. The checkout and download can be moved or deleted once installed.

| Goal | Arguments to the installer |
| --- | --- |
| Install for both clients across projects | `install` |
| Only Codex | `install codex` |
| Only Claude Code | `install claude` |
| Preview paths without changing files | `install --dry-run` |
| Install just the filter, removing any previous guidance block | `install --hooks-only` |
| Verify a single client locally | `status claude` or `status codex` |
| Preview removal | `uninstall --dry-run` |
| Remove one client | `uninstall codex` or `uninstall claude` |
| Remove both | `uninstall` |

## Coexist with an existing optimizer

Use `install --hooks-only` to leave your existing instructions in charge. This also removes any previously installed harness guidance. Use `--with-guidance` to add it later. A plain reinstall retains the previous mode.

To avoid filtering an already reduced result, supply the names of the tools you already use. Replace both sample names with yours.

```sh
python3 token-use-harness.pyz install --hooks-only --skip-command log-slicer --skip-command narrow-search
```

The list is local to each selected profile. A new list replaces the old list. An upgrade with no list preserves the old one. Use `install --clear-skips` to remove all exclusions. Names are stored in the hook command and state file, so use only non-sensitive executable names. Up to 32 simple names are accepted. Use a basename such as `log-slicer` instead of its path.

The hook checks names in the command text before inspecting results. A match anywhere, including a pipeline, path or quoted mention, conservatively leaves output alone. Aliases that expand later are invisible to the hook, so include alias names too. Commands containing the raw marker and results already containing `[tuh:` also pass through. Other hooks can still see the original output.

## Activate and verify

1. **Codex** — Start a new session and open `/hooks` or **Settings → Hooks**. Inspect the user-level `PostToolUse` command for `^Bash$`. Check that it launches your Python and the intended `token-use-harness/hook.py`. Trust it if you agree. Codex skips untrusted hooks. A changed definition needs another review. See [Codex hook review](https://learn.chatgpt.com/docs/hooks#review-and-trust-hooks).
2. **Claude Code** — Open a new session. Use `/hooks` to check the user-level `PostToolUse` entry for Bash. Review changes if prompted. Keep any applicable organizational restrictions in place. See [Claude Code hooks](https://code.claude.com/docs/en/hooks).
3. Run `status` with the same client selection. It checks local files against the installed definition, verifies the filter matches this release and tests it with a synthetic log using the current Python. It never runs command strings from your settings. Check the client UI separately for trust, policy restrictions and competing hooks.

### See it work in a session

In a scratch directory, run this in a terminal to make a synthetic log. The exclusive create mode protects an existing file of the same name.

```sh
python3 -c "open('harness-demo.log','x').write('worker waiting for the next item\n'*300+'failed item 17\n')"
```

Ask the client to run `cat harness-demo.log` with its Bash tool and quote the model-visible result, including any `[tuh:...]` markers. Look for `[tuh:line x300]` followed by `failed item 17`. Codex can also show a status notice. The terminal panel may still display the original output. Compare with `cat harness-demo.log # token-use-harness:raw` in a shell that supports comments. Delete the demo log when finished.

## What runs automatically

**Before a lookup**, the default installation gives the agent short instructions to narrow searches, reuse verified information and expand when evidence is missing. Following these instructions depends on the model and on higher-priority directions. Use `--hooks-only` if you already have equivalent instructions or want to avoid the extra prompt text.

**After a supported Bash command**, a separate local Python process reads one hook event from standard input. It never executes the command, changes permissions, reads a transcript, saves logs or contacts a service. It can see the command and output in that event. The client still handles tool results according to its own retention and processing rules.

| Input pattern | Model-facing representation |
| --- | --- |
| Adjacent identical blocks of 2–64 lines | [Rabin–Karp matching](rabin-karp.md) with exact verification. The next stated number of lines repeats the stated total number of times |
| Many identical neighboring lines | One line with the total count, including the displayed copy |
| Five or more adjacent paths sharing a long directory | The prefix once, then the ordered suffixes. Prepend the prefix to each of the stated number of lines |
| A line of at least 64 test dots with optional percentage | The dot count plus the original percentage |
| Distinct errors, warnings, blank separators and summaries | Kept in order. Identical adjacent copies can carry a count |

The filter considers UTF-8 text fields of at least 4,096 bytes and keeps a rewrite only when packing saves at least 20% of that field before client formatting. It skips input events over 2 MiB, detected terminal control sequences, common JSON and patch patterns, and already marked text. These checks are heuristic. For exact source, machine-readable text, literal whitespace, exit status or line numbering, use the raw marker on the original command. Avoid repeating commands with side effects.

- **Codex** uses [PostToolUse result replacement](https://learn.chatgpt.com/docs/hooks#posttooluse). A hook may be labeled “Stopped” while the model continues with the compact result. When the event contains plain text without reliable exit metadata, only simple `cat`, `head`, `tail`, `ls`, `rg`, `grep`, `egrep`, `fgrep`, `tree`, `fd` and `git ls-files` lookups qualify. Pipelines and compound commands pass through. A structured replacement retains the metadata supplied. Replacements over 7,000 UTF-8 bytes pass through. Nested code-mode tools can receive the original data.
- **Claude Code** uses [updatedToolOutput](https://code.claude.com/docs/en/hooks#posttooluse-decision-control). It processes stdout and stderr separately, preserving the surrounding result fields. Failed calls that return only a string pass through.
- **Both** leave other tools, model settings, approval behavior and original files alone. Existing client truncation and limits still apply. The filter does not redact secrets. Treat command output as untrusted data.

## Files, updates and removal

| Client | Profile directory | Edited JSON | Optional guidance |
| --- | --- | --- | --- |
| Codex | `$CODEX_HOME` or `~/.codex` | `hooks.json` | Active global `AGENTS.md` or nonempty `AGENTS.override.md` |
| Claude Code | `$CLAUDE_CONFIG_DIR` or `~/.claude` | `settings.json` | Global `CLAUDE.md` |

The installer respects [Codex instruction precedence](https://learn.chatgpt.com/docs/agent-configuration/agents-md) and uses [Claude Code user memory](https://code.claude.com/docs/en/memory). It adds one matcher, merges existing JSON keys and preserves other hooks. JSON formatting may change. The marked guidance is appended. Each selected profile also gets a standalone `token-use-harness/hook.py` and a `token-use-harness/state.json` recording the interpreter, file hash and information needed for removal. No project files or trust records are written.

Run `install` again with the desired flags to refresh the interpreter or upgrade using a newer release. Run `uninstall` with the same profile directories to remove the managed files and entries. Start a new session after changes. Settings added outside the managed entries are kept. Empty profile directories can remain.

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

The local self-test uses 300 copies of the waiting line shown in the demo and one failure line, with no trailing newline. In versions 0.2.0 and 0.3.0 the Codex text falls from 9,914 bytes to 109 bytes, including its status notice. With the o200k_base encoding from tiktoken 0.14.0 that is 2,104 tokens before and 28 after. The separate default guidance adds 78 tokens under the same encoding. Real client formatting, caching, model tokenizers and tool mix vary. The Claude Code sample shrinks to 63 bytes. These figures describe a deliberately repetitive fixture and exclude the rest of the conversation.

### Build from source

To build the single-file download from the tagged source, run the following from the repository root. The archive contains only Python source, an entry point and the MIT license.

```sh
python3 -m unittest discover -s tests
python3 scripts/build_zipapp.py
python3 dist/token-use-harness.pyz install --dry-run
```
