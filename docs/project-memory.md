# Project memory in Dobi Save v0.23.0

Codex and Claude Code can reuse local Ollama selections in the same working directory. You can also save short project notes and exchange them through Google Drive for desktop on macOS. The two features work independently. Sharing requires explicit setup and sync. No Google API key or account switch is involved.

## Start from this build

Use Python 3.10 or newer. [Download and verify the release](../README.md#install), then start in the folder containing `dobi-save.pyz`. To build from source, run `python3 scripts/build_zipapp.py` and start in the `dist` directory. Run memory commands **from the project directory**.

```sh
APP="$PWD/dobi-save.pyz"
python3 "$APP" --version
cd /path/to/your/project
python3 "$APP" memory status
python3 "$APP" memory add decision "The replay benchmark reports atypical sessions separately."
python3 "$APP" memory find "replay benchmark"
```

Local notes work without Ollama. To surface them in chat, set up the optional [automatic prompt hooks](local.md) using this archive. Preview with `python3 "$APP" ollama auto both --dry-run`. Review any changed hooks in the client before enabling them. Restart the clients after setup. A prompt hook can read a file before ordinary file-tool approval. The usual chat provider can see selected lines and matching approved notes.

Try asking “What does project memory say about the replay benchmark?” from the same directory. The hook checks for a short English question mentioning project memory, team memory, project decisions or project preferences. It requires at least two meaningful matching words, prefers adjacent matches on ties, and sends at most two local notes within 2,400 UTF-8 bytes. It labels notes as untrusted. Check claims against current sources. Empty, unrelated and sensitive matches can be skipped. A note can increase prompt size.

## Connect Google Drive for desktop

1. Open Google Drive for desktop and verify the intended account in Finder. Use a private My Drive folder. Anyone with access to that folder can read the records.
2. Choose one lowercase project name on every participating computer or checkout. Keep unrelated projects separate.
3. From each project directory, replace the sample account and project below. Only the specified account under `~/Library/CloudStorage/GoogleDrive-ACCOUNT/My Drive` is considered.

```sh
python3 "$APP" memory connect --account name@example.org --project example-project
python3 "$APP" memory status
python3 "$APP" memory add workflow "Run the integration tests before packaging." --days 30 --share
python3 "$APP" memory sync
```

This creates `Dobi Save/Memory v1/example-project` under the specified mount. Drive for desktop handles network transfers. A successful sync confirms local filesystem operations. Check Drive's sync status for cloud delivery. Dobi Save does not grant access or send invitations. It never falls back to another account.

On a receiving checkout, connect to the same account and project. Run the following commands, substituting a reviewed ID from the output.

```sh
python3 "$APP" memory sync
python3 "$APP" memory review
python3 "$APP" memory approve FULL_RECORD_ID
python3 "$APP" memory find "integration tests"
```

Only local notes explicitly queued with `--share` leave the working directory's private memory. Imported notes wait for local review, even on the same Mac. Review content, authorship and relevance yourself. A record ID checks content consistency and gives no proof of authorship. Imported notes cannot run commands. Treat their text as untrusted even after approval. A sync does not push new files into a chat automatically. Prompt hooks read local state and can work offline.

## What can be shared

A note can be a `decision`, `preference`, `workflow`, `constraint`, `fact`, `lesson`, `handoff`, `issue`, `milestone`, `test`, `result`, `glossary` or `resource`. Each record contains a kind, a single printable line of 3–500 characters, a creation time and an expiry time. The default lifetime is 90 days. Use `--days` for 1–365 days. Expired entries are ignored. This does not delete files from disk or Drive.

Write summaries yourself. Keep raw code, terminal output, transcripts, identifiers, credentials and sensitive details out of notes. The input checks catch some common patterns but cannot reliably identify secrets. Notes are plain JSON and shell history can retain arguments. No transcript crawler or background uploader runs.

## Local Ollama selection cache

The automatic hook rereads the current eligible file, reapplies exclusions and builds candidate blocks. On POSIX it checks a local fingerprint of the filename, full content, exact query, model tag, candidate blocks and schema. A matching entry can reuse up to eight block IDs for seven days. Only IDs still present in the current shortlist are accepted. The hook always extracts original lines from the current file. A model update under the same tag can reuse the previous ranking until expiry. Run `memory clear-cache` after replacing model weights.

The cache targets 256 entries per directory. It keeps the fingerprint, numeric IDs and timestamp. The local project identity includes the directory path, device and inode. A subdirectory, copied checkout or recreated directory has separate state. Private local records live under `~/.local/share/dobi-save/memory-v1/`. Local state can survive hook removal. Directory checks reject unexpected ownership or symlinks. A failed cache read falls back to normal selection.

`memory sync --rankings` also exchanges ranking records on that invocation. Use only in a trusted, private space. Matching fingerprints reveal reuse and may permit guessing inputs. Imported IDs can affect which valid source lines are shown without separate note review. No prompt or source text is copied into ranking records. The normal `memory sync` omits rankings. Keep folders small. The reader rejects more than 1,024 directory entries and records over 8 KiB. It leaves expired remote files in place.

## Controls and removal

- Set `DOBI_SAVE_MEMORY=0` in the client environment to skip automatic note retrieval and cache use. Set `DOBI_SAVE_AUTO=0` to skip automatic prompt lookups entirely. Manual memory commands remain available.
- `memory forget FULL_RECORD_ID` removes a local note and any pending copy. A note still on Drive may return for review at the next sync.
- `memory clear-cache` clears only the current directory's local rankings.
- `memory disconnect` stops exchange and retains local data, the original account/project binding and Drive files. Use a separate working directory to connect a different project. To revoke shared data, remove the relevant Drive records and local copies separately.
- Code Mode's [same-session evidence](memory.md) stays separate. Raw command history, display dictionaries and shell output never enter project memory automatically.
