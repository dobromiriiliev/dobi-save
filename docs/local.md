# Select evidence with a local Ollama model

Use `local` when a particular question matters more than reading the entire file. This optional command works from the shell in Codex or Claude Code. It prints original excerpts, line counts and explicit gaps. The automatic hooks never call a model. Keep the original file available for follow-up.

## Quick start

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
