# Faster first calls and focused questions in v0.32.0

The two changes are independent. Existing users need to refresh the relevant managed files to try them. The release does not change your login settings, accepted hooks or memory policy by itself.

## Starting a Bash worker

With `--adaptive --fast-hooks`, macOS can start the worker directly from the native client while the first request runs in a separate foreground Python process. The worker starts in a new session with standard streams connected to the null device, a small allowlist of environment variables and no inherited user file descriptors. The previous Python launcher handles unsupported systems and native launch failures. A worker verifies the public tokenizer data at startup when the installed index is present. This can add CPU and memory use for profiles that never need to score a second result.

The first request still pays for Python and, when needed, its own tokenizer. Short gaps can leave the second request waiting for initialization. Workers expire after 90 seconds of inactivity. Multiple fresh chats using a single profile can share a worker. Tokenizer data stays warm, while event text, token-count caches and session histories stay separate. [Requirements and rollback](speed-v031.md)

## Answering a focused setting question

With automatic lookup already enabled, a question such as “What is the retry queue color in worker.py?” can use the single source line `retry_queue_color = "amber-372"` without starting an Ollama ranking process. The regular chat model still receives the selected line and writes the answer. Dobi Save never executes the file.

This shortcut supports one matching multiword name and a short literal assignment in a Python file, a log, an .out file or a text file. It keeps the existing prompt eligibility, file ownership, sensitive content checks and output budget. Python assignments must be at module level. The shortcut declines repeated identifiers, diagnostics, omitted rows, unsupported formats and ambiguous questions. Normal selection can still use the existing Ollama ranker or cached IDs. Set `DOBI_SAVE_DIRECT=0` in the client environment for the earlier ranking behavior. Set `DOBI_SAVE_AUTO=0` to disable the automatic prompt lookup.

Automatic lookup can read an eligible local file before tool approval. Selected lines may reach the chat provider. Sensitive-data checks can miss secrets. Install only in suitable environments.

## Installing v0.32.0

Download the [release](https://github.com/dobromiriiliev/dobi-save/releases/tag/v0.32.0) and follow the [adaptive tokenizer setup](../README.md#adaptive-installation). Use a private profile and review the preview and changed commands before applying or trusting them.

```sh
python3 dobi-save.pyz install both --adaptive --fast-hooks --dry-run
python3 dobi-save.pyz install both --adaptive --fast-hooks
python3 dobi-save.pyz status both
```

Use [automatic lookup setup](../README.md#automatic-file-questions) separately to update the prompt hook with your preferred installed models. Restart both clients after updating. Codex fast display remains a separate choice and retains the previous compression tradeoff. The JavaScript adapter is unchanged in this build.

[Fresh session timings and limitations](../benchmarks/v0.32.0/Benchmark.md)
