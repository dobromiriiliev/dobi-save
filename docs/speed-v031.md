# Choosing a faster local filter

Version 0.31.0 has two independent switches. Both are off until you choose them. The default retains full adaptive scoring when adaptive mode is enabled. Neither option accelerates inference, remote queues, or the underlying shell command.

## Direct Bash hooks in Codex and Claude Code

Use the [v0.31.0 release archive](https://github.com/dobromiriiliev/dobi-save/releases/tag/v0.31.0). A compiler at `/usr/bin/cc` and a private hook folder with mode 0700 are required. Tested on macOS with Python 3.13. Linux is supported by the transport but has not been benchmarked here. A long custom profile path may exceed the Unix socket limit.

```sh
python3 dobi-save.pyz install both --adaptive --fast-hooks --dry-run
python3 dobi-save.pyz install both --adaptive --fast-hooks
python3 dobi-save.pyz status both
```

The preview may compile a disposable client in a temporary directory. Review the generated PostToolUse commands in both clients. Approve only the exact commands you reviewed. Start fresh sessions. Existing command exclusions carry forward.

The installer builds the small native transport in [native_client.py](../token_harness/native_client.py). On the first request or a missing worker it runs the isolated Python filter on the original input and starts a separate worker. Cold calls can take longer. Later requests connect through a Unix socket owned by the user in the private hook directory. The worker exits after 90 seconds idle. No network service or login item is created. Each profile has its own worker. Concurrent calls can queue. A failed exchange after input has been consumed leaves the original output visible.

Only the verified public tokenizer lookup is cached across calls. Each event gets fresh token counting state. The worker can process different sessions in the same profile. Data passes through process memory and Python may retain allocated memory. No request log, transcript cache or vector database is created. The standard hook's current-session transcript and opt-out rules still apply. Changes to the tokenizer cache environment may require waiting for an idle restart.

## Native Codex Code Mode

The speed profile trades compression coverage for lower local latency. Use it when waiting on repeated local displays matters more than minimizing context. Keep full adaptive scoring for expensive, token-limited work. On this replay the fast profile left substantially more text visible.

```sh
python3 dobi-save.pyz install codex --adaptive --fast-display
python3 dobi-save.pyz codex
```

For an already enabled macOS desktop adapter, refresh it with `python3 dobi-save.pyz desktop install --stage-only` and fully quit and reopen Codex. See the [desktop setup](../README.md#codex-code-mode) for first use. Combine both options with `install both --adaptive --fast-hooks --fast-display`. Alternatively set `DOBI_SAVE_FAST=1` for one adaptive CLI launch, or `DOBI_SAVE_FAST=0` to force full scoring.

The fast bridge injects a small observer instead of the vocabulary and full search over candidate layouts. It accepts a final, complete, successful output. It checks repeated adjacent prefixes, runs of numbered lines, and matches against the latest eligible read. It preserves the original promise and JavaScript result. It keeps a bounded short history in the native session, including sources for recent citations. Reads can be evicted sooner. Literal references to `tuh` select the full helper API. Use explicit `tuh.recall(id)` and `tuh.source(id, first, last)` calls. Computed property access may only expose `rawText`. Partial or transformed displays can pass through unchanged. The speed profile uses conservative thresholds and does not guarantee a token decrease on every possible input.

## Turn off the two options

```sh
python3 dobi-save.pyz install both --adaptive --no-fast-hooks --no-fast-display
```

Review changed hook commands again. Restart the clients and let an existing worker exit at idle. The existing Ollama, memory, and Lens integrations are independent of these switches.
