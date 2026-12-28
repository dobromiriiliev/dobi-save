# Adaptive display and checked arithmetic

## Persistent installation

Run `python3 dobi-save.pyz install both --adaptive` and check `python3 dobi-save.pyz status both`. Review changed Bash hooks and start new sessions. Update the [desktop adapter](../README.md#codex-code-mode) or run the Codex launcher. The default installer preserves your chosen mode on upgrade. Switch back with `--no-adaptive`. The Codex display adapter requires session reuse enabled.

The installed Bash hooks retain exclusions and the existing session reuse preference. For 1,024–65,536 ASCII characters they count whitespace-delimited word starts and compare with the complete JSON reply length plus eight. This is a conservative proxy, with no provider tokenizer guarantee. Both thresholds below must pass. Raw mode, errors and unsupported streams pass through. The Codex Bash hook skips nested exec events. Its display adapter handles them without a shell rewrite.

The [benchmark](../benchmarks/v0.24.0/Benchmark.md) used the display bridge alone for Codex and the tokenizer-based print launcher below for Claude Code. These isolated options intentionally omit other profile settings.

## Codex Code Mode

Use the supplied zipapp with the local Codex CLI, Node 20+ and matching native Code Mode host. See [launcher requirements](automatic.md). In an authenticated test profile without other filters run

```sh
DOBI_SAVE_DISPLAY=adaptive python3 /path/to/dobi-save.pyz codex
```

The desktop adapter in this source tree recognizes the same environment variable. Existing installed copies require a separate update. The live benchmark used this build's desktop bridge with an ephemeral app-server, no Bash hooks and the same native host as the current setup.

Only the final complete display of an eligible successful command can change. The adapter preserves the original promise, exit status and output seen by JavaScript. It skips errors, partial results, multi-command cells, configured exclusions and non-ASCII strings. It does not optimize web results in this mode. The original display budget still applies.

For ASCII outputs of 1,024–65,536 characters, the gate compares two conservative bounds for the o200k_base encoding. Each whitespace-separated word beginning with a letter or digit requires at least one token. Each ASCII byte of the entire candidate requires at most one token. Add eight tokens for margin. Require a gap of at least 96 tokens and 20% of the original lower bound. These bounds deliberately miss some possible savings. They do not predict full-session costs or other encodings.

The adapter recognizes consecutive identical blocks of one to sixteen lines. A repeat label states the total number of copies of the block before the end label. This form does not depend on prior history. Other compressed displays can use the existing session references. A candidate rejected by the gate never becomes a stored reference. Use tuh.rawText for exact output or add the token-use-harness:raw comment to a command. Set TOKEN_USE_HARNESS_RAW=1 with DOBI_SAVE_DISPLAY=adaptive before starting the adapter to bypass its display changes.

## Claude Code with a local model

In an isolated Claude Code environment already pointed to local Ollama, use a Python interpreter with the tokenizers package installed. Pass the matching local Hugging Face tokenizer JSON, not a model weights file. The command launches Claude Code in print mode with a single Bash post-hook and an empty setting-source list. It does not set the model provider. Choose your intended backend and permissions separately.

```sh
/path/to/python -I -B /path/to/dobi-save.pyz adaptive-claude /path/to/tokenizer.json -p 'What does adjust return for inputs 2, 5, 7 using cat example.py?'
```

For ordinary output the hook counts original and compacted text locally. It includes JSON framing in its conservative comparison and requires 96 tokens and 20% savings. Errors, ambiguous streams, raw requests, Lens commands and unavailable tokenizers pass through.

A separate accuracy feature can add a short context note even when filtering saves nothing. The launcher recognizes explicit lists of two to sixteen integers with one named function and one cat command. Only the filename, function name and integers enter the temporary hook command and may be visible in local process listings. The post-hook checks the matching successful Bash output. It does not open the project file, execute project code, read transcripts or call a model. It evaluates a limited syntax tree with bounded integer arithmetic, assignments, comparisons and branches. Unsupported cases receive no check. The model still writes the final answer. This feature only applies to the print-mode launcher, not arbitrary interactive sessions.

Use DOBI_SAVE_ADAPTIVE=0 to disable both features before launching. Avoid using the arithmetic helper on sensitive inputs. The usual chat provider can receive the tool results and checked values.
