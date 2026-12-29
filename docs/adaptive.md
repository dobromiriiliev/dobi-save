# Adaptive display and checked arithmetic

## Persistent installation

Use the [corrected v0.25.0 installer](../README.md#install). Run `python3 dobi-save.pyz install both --adaptive` and check `python3 dobi-save.pyz status both`. Review changed Bash hooks and start new sessions. Update the [desktop adapter](../README.md#codex-code-mode) or run the Codex launcher. The default installer preserves your chosen mode on upgrade. Switch back with `--no-adaptive`. The Codex display adapter requires session reuse enabled.

### Offline tokenizer cache for v0.25.0

Install tiktoken in a Python environment and run this once to fetch the public o200k_base ranks.

```sh
python3 -m pip install tiktoken
python3 -c "import tiktoken; tiktoken.get_encoding('o200k_base')"
```

The default temporary cache can be cleared by the OS. For persistent storage set TIKTOKEN_CACHE_DIR to the same absolute directory for setup and both clients. The bridge and isolated hooks verify the file digest locally. They never download a vocabulary. The bridge includes about 3 MB of rank data per adaptive preload, which adds local processing overhead. The Bash hooks read the ranks only when there is a candidate. Without verified ranks those hooks pass through and Code Mode retains the conservative v0.24.0 ASCII fallback.

The installed Bash hooks use o200k_base as a common metric, including for Claude Code where actual provider tokenization may differ. The separate Claude print launcher accepts a model tokenizer. For 64–65,536 characters the hooks compare the original against eligible local packings and visible session matches, including the serialized reply cost. Errors, raw mode and unsupported streams pass through. Nested Codex reads are left to the display adapter. Built-in Lens exclusions cover lens-read, read-excerpts and token-lens.

The [benchmark](../benchmarks/v0.24.0/Benchmark.md) used the display bridge alone for Codex and the tokenizer-based print launcher below for Claude Code. These isolated options intentionally omit other profile settings.

## Codex Code Mode

Use the supplied zipapp with the local Codex CLI, Node 20+ and matching native Code Mode host. See [launcher requirements](automatic.md). In an authenticated test profile without other filters run

```sh
DOBI_SAVE_DISPLAY=adaptive python3 /path/to/dobi-save.pyz codex
```

The desktop adapter in this source tree recognizes the same environment variable. Existing installed copies require a separate update. The live benchmark used this build's desktop bridge with an ephemeral app-server, no Bash hooks and the same native host as the current setup.

Only the final complete display of an eligible successful command can change. The adapter preserves the original promise, exit status and output seen by JavaScript. It skips errors, partial results, multi-command cells, and configured exclusions. It does not optimize web results in this mode. The original display budget still applies.

With verified ranks the adapter counts ordinary o200k_base tokens on eligible Unicode displays from 64 to 65,536 UTF-16 units. It compares raw, exact repeat blocks and labeled session layouts, including their headers. Raw wins a tie. Very long individual pieces and unsupported data can pass through. Budget checks still apply.

The adapter recognizes consecutive identical blocks of one to sixteen lines. A repeat label states the total number of copies of the block before the end label. This form does not depend on prior history. Other compressed displays can use the existing session references. A rejected layout is discarded. A successfully printed literal result of at least 200 units may seed source-only references in this session. Resolve [srcN:A-B] with tuh.source(N,A,B) or retrieve the original via tuh.recall(N). History is bounded. Use tuh.rawText for exact output or add the token-use-harness:raw comment to a command. Set TOKEN_USE_HARNESS_RAW=1 with DOBI_SAVE_DISPLAY=adaptive before starting the adapter to bypass its display changes.

## Claude Code with a local model

In an isolated Claude Code environment already pointed to local Ollama, use a Python interpreter with the tokenizers package installed. Pass the matching local Hugging Face tokenizer JSON, not a model weights file. The command launches Claude Code in print mode with a single Bash post-hook and an empty setting-source list. It does not set the model provider. Choose your intended backend and permissions separately.

```sh
/path/to/python -I -B /path/to/dobi-save.pyz adaptive-claude /path/to/tokenizer.json -p 'What does adjust return for inputs 2, 5, 7 using cat example.py?'
```

For ordinary output the hook counts original and compacted text locally. It includes JSON framing in its conservative comparison and requires a strict reduction. Errors, ambiguous streams, raw requests, Lens commands and unavailable tokenizers pass through.

A separate accuracy feature can add a short context note even when filtering saves nothing. The launcher recognizes explicit lists of two to sixteen integers with one named function and one cat command. Only the filename, function name and integers enter the temporary hook command and may be visible in local process listings. The post-hook checks the matching successful Bash output. It does not open the project file, execute project code, read transcripts or call a model. It evaluates a limited syntax tree with bounded integer arithmetic, assignments, comparisons and branches. Unsupported cases receive no check. The model still writes the final answer. This feature only applies to the print-mode launcher, not arbitrary interactive sessions.

Use DOBI_SAVE_ADAPTIVE=0 to disable both features before launching. Avoid using the arithmetic helper on sensitive inputs. The usual chat provider can receive the tool results and checked values.
