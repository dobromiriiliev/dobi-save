# Dobi Save v0.18.0 benchmarks

[Home](../README.md) · [Previous replay](benchmark-v0.17.0.md) · [Ollama guide](local.md) · [How to compare runs](format.md)

Two experiments measure different stages of the workflow. The first replays displayed results from real sessions. The second asks local models to select source lines for four specific questions. Both count displayed text with `o200k_base`. Neither measures provider billing, cache effects or total inference. Their percentages cannot be combined.

## Replay of 166 commands

The fixed ten-minute sample after a client restart covers six Codex sessions and one Claude Code session. It contains 214 results. A tool result can contain several commands or none. Unchanged outputs, failures, status text, display markers and non-shell tools stay in the denominator. The existing excerpt tool was Dobi Token Lens. No Ollama calls contributed to this comparison.

| Client | Commands | Results | Neither tool, estimated | Lens only, estimated | v0.17.0 + Lens, recorded | v0.18.0 + Lens, replay |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Codex | 163 | 199 | 300,056 | 298,730 | 249,231 | 245,425 |
| Claude Code | 3 | 15 | 2,825 | 2,825 | 2,717 | 2,717 |
| **Total** | **166** | **214** | **302,881** | **301,555** | **251,948** | **248,142** |

- Against neither tool, the combination saved **54,739 displayed tokens (18.07%)**. Codex saved 54,631 (18.21%) and Claude Code saved 108 (3.82%).
- Against Lens alone, v0.18.0 saved **53,413 tokens (17.71%)**. Four verified Lens adjustments accounted for 1,326 tokens. Ten other Lens invocations got no extra credit.
- Against recorded v0.17.0, the upgrade saved **3,806 tokens (1.51%)**. All of that gain came from Codex. Five Codex sessions improved and one tied. The Claude Code hook was unchanged. Three Bash calls are too few to characterize a typical Claude Code session.

### Where the change helped

The [display adapter](display.md#local-phrase-definitions) now shares a short header across repeated phrases, preserves common indentation and can define up to sixteen aliases. Across all results, 94 improved by a combined 3,956 tokens, 108 tied and 12 grew by a combined 150 tokens. The largest regression was 58 tokens.

| Highlight | Before | After | Reduction |
| --- | ---: | ---: | ---: |
| Largest relative improvement for one result vs neither tool | 3,278 | 768 | 76.57% |
| Largest relative improvement for one result vs v0.17.0 | 860 | 643 | 25.23% |
| Best complete session vs neither tool | 83,404 | 60,144 | 27.89% |

The first row already used 771 tokens on v0.17.0. Only three additional tokens came from the upgrade.

### Method and limitations

The native Code Mode host replayed inert result strings without reissuing historical commands or web requests. The v0.17.0 package reproduced all 131 marked displays. One shared setup read, excluded from totals, allowed two overlapping histories to be tested independently. Both versions passed original-text recall and independent decoding for all 132 replay inputs. The host resolved 820 earlier-read citations for v0.17.0 and 817 for v0.18.0. All three Claude Code Bash calls were rechecked.

The baseline preserves native clipping in 26 marked displays. It assumes the same agent decisions, output limits and sequence of tools. The sample guided tuning. Only aggregate results are public because the original sessions contain private material. For an independent comparison, run [paired trials](../README.md#measure-token-use-offline) with your own tasks and success checks.

## Four focused source questions

The selector read one original source file per question. Both existing Lens entry points were evaluated separately on the same files. They gave equal token counts. The automatic selector used a 4,096-byte output budget, including markers. Each method retained the required source line in all four cases.

| File | Model | Full file | Token Lens | Local excerpt | Elapsed |
| --- | --- | ---: | ---: | ---: | ---: |
| `budget.py` | Granite 3.3 8B | 2,329 | 948 | 192 | 2.53 s |
| `code_mode.py` | Granite 3.3 8B | 3,674 | 354 | 266 | 2.42 s |
| `local.py` | Qwen 4 | 2,843 | 1,096 | 391 | 2.21 s |
| `retrieve.py` | Qwen 4 | 1,753 | 980 | 515 | 2.21 s |
| **Total** | | **10,599** | **3,378** | **1,364** | **9.37 s** |

The excerpt saved **2,014 tokens (59.62%)** against Token Lens and **9,235 (87.13%)** against full reads. This development sample was used for model selection. It tests retrieval of known lines, not correctness of a complete answer. The time includes temporary server startup and shutdown on one Apple silicon machine with 128 GiB of memory. Times and selections vary with model revision, hardware and cache state.

The original instruction block added 83 tokens when loaded. Counting that block once for each of four separate sessions plus representative command strings reduced the estimated advantage over Lens to 47.61% for Codex and 47.73% for Claude Code. The public installer writes machine-specific paths, so instruction cost varies. Sessions without relevant lookups can still pay that cost.

### Reproduce the lookup test

The [four questions, targets and original measurements](benchmarks/v0.18.0-lookups.csv) refer to files at [revision 1f1dd8f](https://github.com/dobromiriiliev/dobi-save/tree/1f1dd8f/token_harness). Use a full Git clone with that revision available. Install the [automatic lookup models](../README.md#automatic-model-selection). The script does not require hooks, user guidance, Token Lens or private session data.

```sh
python3 scripts/check_lookups.py
```

This prints byte counts and checks the selected model and required line. To count tokens, install the optional `tiktoken` package in a separate environment and run `python3 scripts/check_lookups.py --tokens`. Add `--app /path/to/dobi-save.pyz` to test a downloaded build. The script reads the fixed source revision with Git, counts a full read for a miss and exits nonzero if a target fails. The Lens column is a recorded control.

### Additional checks

In a separate synthetic log test DeepSeek R1 8B selected 810 of 3,438 displayed tokens and preserved the retry destination. As a primary Codex agent, that model gave an incorrect destination. Qwen 4 answered correctly and is the default chat model. In a restricted Codex shell the lookup used the labeled text fallback. Claude Code ran a Qwen chat and a DeepSeek lookup with an explicitly permitted command. The two post-hooks and five native Code Mode host sessions left the five marked excerpts untouched.
