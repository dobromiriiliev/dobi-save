# Dobi Save v0.22.0 · Replay of 3,869 commands

**v0.22.0 saved 1,475,606 displayed tokens (23.78%)** against the estimated baseline without Dobi Save or Dobi Token Lens. The upgrade from v0.21.0 accounts for **451,964 of those tokens (8.72% of the previous total)**. Both version runs used the same Token Lens exclusions and automatic Ollama setup.

| Sample | Commands | Results | Neither tool, est. | v0.21.0 | v0.22.0 | Saved vs neither | Saved vs v0.21.0 |
|:--|--:|--:|--:|--:|--:|--:|--:|
| **Combined** | 3,869 | 4,687 | 6,205,928 | 5,182,286 | 4,730,322 | 1,475,606 (23.78%) | 451,964 (8.72%) |
| Codex | 3,866 | 4,672 | 6,203,103 | 5,179,583 | 4,727,619 | 1,475,484 (23.79%) | 451,964 (8.73%) |
| Claude Code | 3 | 15 | 2,825 | 2,703 | 2,703 | 122 (4.32%) | 0 (0.00%) |

**One Codex session explains 99.89% of the upgrade.** Its 755 commands saved 451,445 more tokens than v0.21.0. On the remaining 3,114 commands the upgrade saved 519 (0.01%). Claude Code supplied just three Bash commands and twelve other results. Its 122-token saving was already present in v0.21.0.

## Why the improvement was concentrated

A frequently used Code Mode helper replaced spaces with a placeholder in shell output, then reversed that change before printing. The v0.21.0 adapter required identical strings, so it missed a large set of repeated displays. The new adapter checks the entire conversion and applies the ordinary display rules only to what the caller printed. The original JavaScript result stays intact. Earlier eligible displays can now supply references for later reads.

Of 380 matching conversions, 354 shortened and 26 passed through. Those 380 complete results, including metadata, fell from 771,644 to 346,781 tokens (55.06%). The largest percentage reduction on a single result was **98.65%**, from 3,340 tokens to 45. It used four checked references to text in the same session. That example had no upstream clipping.

## What each change contributed

| Comparison step | Displayed tokens | Additional tokens saved |
|:--|--:|--:|
| v0.21.0 with automatic Ollama and Lens | 5,182,286 | — |
| v0.22.0 with new numbered ranges and original strict display matching | 5,181,734 | 552 |
| v0.22.0 with verified space restoration and all later reuse | 4,730,322 | 451,412 |

The 451,412 consists of 424,863 on the converted results themselves and 26,549 on later, previously eligible reads. Across all 4,687 results, 585 shrank and 4,095 stayed the same. These effects depend on session history. The comparison enables shorter ranges first and counts each token once. Seven results grew by 109 tokens in total. All increases are included.

## What Ollama did

Granite 3.3 8B selected the short labels in both versions. A second, fixed lookup test in v0.22.0 recovered all five required numbers in both presentations. The repeated example took 393 local prompt tokens in full and 335 in compact form. This enabled [profile 11](local.md#repeated-lookups-in-v0220). The adapter then used deterministic formatting with no inference per command. The same fixed profile would produce the same counts. This test does not isolate an advantage from model reasoning.

The prompt hook had no eligible questions among 43 Codex inputs and one Claude Code input. **Automatic file lookup contributed zero historical savings.** In a separate local test, six new question forms and an existing control were submitted to each client’s isolated hook. v0.22.0 returned the requested original line on 7 of 7 cases per client. v0.21.0 returned it on the control only. No synthetic numbers enter the replay.

## How to interpret the counts

This development sample helped identify the optimization. It contains 4,687 linked results from 23 Codex sessions and one Claude Code session. The counts use `o200k_base` for visible text and result metadata in both clients. They exclude other chat content, images, cached input, local inference, future tool choices and downstream task performance. Billing and Claude’s tokenizer can differ.

The baseline restores verified unfiltered text within recorded output limits. Unrecoverable differences stay equal. Historical commands were never executed again. No transcripts went to Ollama. The Code Mode replay checked 23,708 references, reconstructed the displayed input and tested recall for all 2,431 compacted reads. The Claude Code replay ran the three Bash results through both hook versions with their preceding visible history.
