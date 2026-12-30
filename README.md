# Dobi Save, basic edition

**Shorter terminal output for Codex and Claude Code.** Dobi Save replaces repeated log lines with one copy and a count, and lines that were already shown in the same session with a reference. New diagnostics stay visible. The filter runs on your own computer with Python 3.10 or newer. It needs no model, no account and no API key.

This repository holds the basic edition: the Bash filter and the commands that install and remove it. The full edition comes with the paid plan of [Dobi Learn](https://dobilearn.com/save).

| | Basic, here | Full, with Dobi Learn |
| --- | --- | --- |
| Filter for repeated Bash output in Codex and Claude Code | yes | yes |
| `install`, `uninstall`, `status`, `demo`, `audit` | yes | yes |
| One-step `setup` that finds your coding tools | | yes |
| Adaptive filter and the fast local worker | | yes |
| Fast prompt gate and automatic file lookups | | yes |
| Shorter Code Mode displays in the Codex app | | yes |
| Local models, routing and project memory | | yes |
| Token budgets, paired comparisons and the MCP meter | | yes |

## Try it without installing

```sh
python3 dobi-save.pyz demo
```

## Install

Download `dobi-save.pyz` and `SHA256SUMS` from the [latest release](https://github.com/dobromiriiliev/dobi-save/releases/latest) into the same folder and check the file before you run it.

```sh
grep '  dobi-save.pyz$' SHA256SUMS | shasum -a 256 -c -
python3 dobi-save.pyz install both --dry-run
python3 dobi-save.pyz install both
python3 dobi-save.pyz status both
```

Use `codex` or `claude` in place of `both` for one of them. Start a new session afterwards. In Codex, open `/hooks` and trust the new hook. On Windows, use `py -3` in place of `python3`.

The installer adds one PostToolUse entry for Bash to each client and keeps a copy of the filter in a folder named `token-use-harness` inside the client's settings folder. It changes nothing else, and it refuses to touch an entry that somebody edited.

| Option | What it does |
| --- | --- |
| `--dry-run` | Shows the changes and writes nothing. |
| `--with-guidance`, `--hooks-only` | Adds or removes a short note for the model about the shortened output. |
| `--no-session-reuse` | Shortens only inside one result, not across the session. |
| `--skip-command NAME` | Leaves the output of commands with this name alone. Repeat it for a list. `--clear-skips` empties the list. |

## Measure your own logs

```sh
python3 dobi-save.pyz audit build.log test.log
```

It prints the size of each file before and after the filter, in UTF-8 bytes. Nothing leaves your computer.

## Remove it

```sh
python3 dobi-save.pyz uninstall both
```

Settings made by the full edition are removed with the full edition.

## Earlier versions

Versions up to 0.32.0 held more features under the same MIT license. Since 0.34.0 those features are developed in the full edition. [Release notes](CHANGELOG.md) · [MIT](LICENSE)
