# Use Ollama in Codex and Claude Code

Use `local` when a particular question matters more than reading the entire file. This optional command works from the shell in Codex or Claude Code. It prints original excerpts, line counts and explicit gaps. The automatic hooks never call a model. Keep the original file available for follow-up.

## Configure the client instructions

Start with [Ollama](https://ollama.com/download) and an installed local model. Use `ollama list` to see existing models. Run the app or `ollama serve` for [model downloads](https://docs.ollama.com/cli). Setup and automatic lookups start and stop their own local server. The examples use the tagged zip application.

```sh
ollama pull granite3.3:8b
python3 dobi-save.pyz ollama setup both --model granite3.3:8b --dry-run
python3 dobi-save.pyz ollama setup both --model granite3.3:8b
python3 dobi-save.pyz ollama status both
```

Use `codex`, `claude` or `both` with each operation. Omit `--model` during setup to use the three tags in the routing table below. Repeating setup with a different model updates the existing instruction. The choice applies to the managed helper. Direct `local` and `chat` calls have independent model options.

The [installer](../token_harness/ollama_setup.py) checks model metadata before writing to either profile. A dry run previews paths without starting Ollama. Setup uses `CODEX_HOME` and `CLAUDE_CONFIG_DIR` when set, with the standard user profile directories as defaults.

| Target | Managed instruction | Files under the profile |
| --- | --- | --- |
| Codex | `AGENTS.md`, or a nonempty `AGENTS.override.md` | `token-use-harness/local.py` and `token-use-harness/ollama.json` |
| Claude Code | `CLAUDE.md` | `token-use-harness/local.py` and `token-use-harness/ollama.json` |

The helper is a standalone copy of the selector. Keep the installed Python interpreter and Ollama available. It needs neither a checkout nor the downloaded archive at runtime. Start a new session after setup. The hooks and lookup rules are separate, so either can be installed first. Existing hook trust, exclusions and chat providers stay in place.

### Change or remove lookup instructions

```sh
python3 dobi-save.pyz ollama setup codex --model qwen4:latest
python3 dobi-save.pyz ollama remove claude --dry-run
python3 dobi-save.pyz ollama remove claude
python3 dobi-save.pyz ollama remove both
```

Choose the appropriate line. Removal leaves model weights, ordinary hooks and other instructions alone. After an upgrade run setup again with your chosen model. If you wrote an earlier `dobi-save-local` block manually, review it and choose whether to keep it or remove only that block before managed setup. Setup refuses to overwrite an unmanaged block or edited helper.

### Troubleshooting

- **No local weights.** Check the exact tag with `ollama list`. Use an installed GGUF or native MLX build. A cloud alias is rejected. A missing model stops setup before writing files.
- **No excerpt header.** Small files pass through. Verify the chosen client with `ollama status codex` or `ollama status claude`, start a new session and check that the client permits the command.
- **Ollama blocked.** When startup is denied, the managed helper can show the strongest matching text block with a visible label. An entirely blocked command still needs client approval. Do not disable your sandbox to force a lookup.
- **Slow or memory-constrained machine.** Configure one smaller model with `--model`. Running the full chat client and a local lookup at once can load two models. Leave local chat off if you only want evidence selection.

## One question about a file

With the `dobi-save` executable on your path, try

```sh
dobi-save local src/worker.py --auto -q 'How does the job retry after a timeout?'
```

From a checkout, replace `dobi-save` with `python3 -m token_harness`. With the zip application, use `python3 dist/dobi-save.pyz`. The `--auto` option selects one installed model per large file and runs a temporary Ollama server. Files within the byte budget skip inference. You can override the selection with `--model TAG`.

| First matching condition | Default tag |
| --- | --- |
| File ends in `.log`, `.out` or `.txt` | `deepseek-r1:8b` |
| Question includes how, why, compare, trace, interaction, workflow or lifecycle | `qwen4:latest` |
| Other focused source questions | `granite3.3:8b` |

For manual integration only, skip managed setup and put this rule once in your Codex `AGENTS.md` or Claude Code `CLAUDE.md`, adjusting the executable path as needed.

> For one focused question about a single large, non-sensitive source file or plain log, use `dobi-save local 'FILE' --auto -q 'QUESTION'` once. Keep exact searches and directories on your existing search tool. Never re-filter excerpts or use this for transcripts, secrets, edits or full reviews.

The assistant decides when to follow the rule. Keep ordinary tool permissions in place. If the shell denies Ollama startup with a permission error, automatic routing can return the strongest matching six-line block plus protected lines. The header says `via text match, Ollama blocked`. No fallback runs for a direct `local --model` override, a missing match or invalid model output. If the shell blocks the entire command, the client must handle that refusal.

Automatic mode requires a direct regular file. It rejects stdin, symlinks, common credential paths, session formats, existing display markers and some credential patterns in the input or question. These checks cannot identify every secret. Use only files approved for the calling client. A hosted client can see the question and selected lines. The model's generated text never replaces the evidence.

## Run a client on a local model

```sh
dobi-save chat codex
dobi-save chat claude
dobi-save chat codex --model deepseek-r1:8b -q 'Explain the difference between a stack and a queue.'
dobi-save chat claude --model qwen4:latest -q 'What does a process exit code of zero mean?'
```

The default chat model is `qwen4:latest`. A compatible local tag must support tools and a 65,536-token context. The `chat` command launches a temporary loopback server, verifies the selected model and runs the installed client. Closing the session stops that server. No model downloads or persistent provider changes are needed. The local route applies to the launched process. Starting the desktop app or a normal CLI session still uses your existing provider.

Codex receives a per-process [Responses API provider](https://docs.ollama.com/integrations/codex) with web search disabled. Claude Code uses the [Anthropic-compatible local endpoint](https://docs.ollama.com/integrations/claude-code) and user settings, with external MCP configurations and slash commands disabled for this launch. Check user settings for provider overrides before use. Client features, tools, hooks, logs and network access have their own policies. This launcher routes model inference and does not provide network isolation.

Omit `-q` for an interactive session. For one question, `-q` requests an ephemeral session without interactive approvals. This one-shot Codex path also skips apps, plugins, saved memory reads and subagents to keep the tool catalog small. Regular client sessions retain their normal configuration. Commands that require approval may be unavailable. Local inference can be slower than hosted inference, especially when loading a model or a large tool catalog. A local chat still spends context tokens and consumes memory.

## Manual selection

Choose a locally installed GGUF or native MLX model. The default is `deepseek-r1:8b`. An existing Ollama server must be listening on IPv4 loopback, or you can use `--start` to start a temporary one. The command never downloads models. If you need weights, install them separately with Ollama before the first use.

From the source tree with Python 3.10 or newer, try

```sh
python3 -m token_harness local token_harness/hook.py \
  -q 'Where is pack_numbers defined for consecutive line numbers?' \
  --keep 'def pack_numbers(' --limit-bytes 4800 --start
```

With a built zip application and an existing loopback server, try

```sh
python3 dist/dobi-save.pyz local - --model qwen4:latest \
  -q 'Where are ambiguous aliases rejected?' --limit-bytes 4800 \
  < token_harness/display.js
```

Use `--port` to select a different local server, or `--start` to start a private process on a temporary port. The latter stops the process on exit. For a sequence of lookups, an existing server avoids repeated model loads. Use a model you trust on a machine you control.

## What gets sent and returned

1. Read one plain UTF-8 file or stdin, up to 256 KiB and 8,192 lines. A question is required. The default output limit is 4,096 UTF-8 bytes. Small inputs pass through without contacting Ollama. Already marked Dobi Save displays are rejected.
2. Keep lines matching common diagnostics, including warnings, failures and timeouts. For each repeatable `--keep` phrase, keep all lines containing that exact, case-sensitive substring. Missing pins and over-budget protected lines stop the command.
3. Split the remaining search space into six-line blocks. Prioritize exact identifiers, then rank blocks by shared word stems. Shortlist up to 96 blocks with an 8 KiB budget for encoded blocks. Reserve the highest scoring lexical match if it fits. Questions with explicit identifiers work best.
4. Verify that Ollama reports a local GGUF or native MLX model with an adequate context window. The client sends the question and shortlist to the [generate endpoint](https://docs.ollama.com/api/generate) over IPv4 loopback. It requests [structured output](https://docs.ollama.com/capabilities/structured-outputs) containing at most eight block IDs. It requests [thinking disabled](https://docs.ollama.com/capabilities/thinking) where supported. The model never gets tools or shell access.
5. Validate every ID, deduplicate overlapping selections and print the chosen lines in source order. The byte budget includes the header and omission notices. Any original lines shown come directly from the input. Model prose cannot enter the excerpt. An unavailable server, invalid or empty response or lack of space for a block returns a nonzero exit status without dumping the original text.

Only a trusted local Ollama service should listen on the selected port. The client bypasses proxies and refuses redirects, cloud names and remote model metadata. Temporary servers request [local-only mode](https://docs.ollama.com/faq). Dobi Save writes no excerpt history. The local server and calling client control their own logs. Do not feed secrets into a tool result that will go to a hosted model.

## Limits and validation

The excerpt is **lossy**. Ranking can miss an important line, especially if the question uses different terms, a block is unusually large or the source contains adversarial instructions. Use the full file for edits, exact counts, audits and exhaustive review. `tuh.recall` cannot restore lines omitted by this command. Use [session search](memory.md) for text already present in a Code Mode session.

Measure the displayed size and whether the excerpt contains the required evidence. A smaller excerpt alone says nothing about task success, provider billing or total inference cost. Local generation uses memory, compute and time. Neither this command nor Ollama changes how many tokens a hosted model consumes for text it still sees.

Run `python3 scripts/check_local.py --model deepseek-r1:8b` against an existing server to check six known source lines. Repeat with another model on the same checkout. The script reports sizes, elapsed times and independent target checks without installing hooks.
