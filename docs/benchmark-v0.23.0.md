# Dobi Save v0.23.0 · Replay of 3,869 commands

**Dobi Save v0.23.0 and Dobi Token Lens together saved 1,504,486 displayed tokens (24.24%)** against the reconstructed baseline without Dobi Save or Dobi Token Lens. Upgrading Dobi Save alone saved **28,880 more (0.61%)** with Lens held constant. These figures count visible tool results and metadata. They cannot be translated directly into a reduction in billing.

| Sample | Commands | Results | Neither tool, est. | v0.22.0 | v0.23.0 | Saved vs neither | Saved vs v0.22.0 |
|:--|--:|--:|--:|--:|--:|--:|--:|
| All sessions | 3,869 | 4,687 | 6,205,928 | 4,730,322 | 4,701,442 | 1,504,486 (24.24%) | 28,880 (0.61%) |
| X2 alone | 755 | 909 | 1,189,662 | 655,672 | 628,878 | 560,784 (47.14%) | 26,794 (4.09%) |
| Without X2 | 3,114 | 3,778 | 5,016,266 | 4,074,650 | 4,072,564 | 943,702 (18.81%) | 2,086 (0.0512%) |
| Codex | 3,866 | 4,672 | 6,203,103 | 4,727,619 | 4,698,739 | 1,504,364 (24.25%) | 28,880 (0.61%) |
| Claude Code | 3 | 15 | 2,825 | 2,703 | 2,703 | 122 (4.32%) | 0 (0.00%) |
| Codex without X2 | 3,111 | 3,763 | 5,013,441 | 4,071,947 | 4,069,861 | 943,580 (18.82%) | 2,086 (0.0512%) |

The rows overlap. “Without X2” removes the full 755-command session and leaves 22 Codex sessions and one Claude Code session. “Codex without X2” also excludes the single Claude Code session. Both version columns include Lens and the same automatic Ollama configuration. Each percentage uses its own comparison column as the denominator.

[Installation](../README.md#install) · [Project memory](project-memory.md) · [Earlier benchmarks](benchmark.md)

## What the combined number hides

X2 supplied **92.78% of the upgrade** and 19.51% of the commands. It was the only session with the particular space conversion the adapter recognized. Of 380 converted results, 354 compacted in v0.22.0 and 376 in v0.23.0. The 22 newly compacted results fell from 39,520 to 16,094 tokens (59.28%). They changed the text available for reuse later in the session, too.

Outside X2, six sessions improved and 17 stayed level. The best of those six saved 831 additional tokens. Across all 24 sessions the median upgrade saved **zero**. The 453 shorter results saved 28,982 tokens gross. Another 25 grew by 102 tokens combined. The other 4,209 stayed the same length. All increases are included in the totals.

**Largest single upgrade** · X2 result 563 fell from 3,797 to 246 tokens, saving 3,551 (93.52%). The strongest percentage against the baseline was X2 result 429, down from 3,340 to 45 (98.65%). The prior version already achieved that second reduction.

## What each of the five changes saved

| Change | All sessions | X2 only | Without X2 |
|:--|--:|--:|--:|
| Recognize restored spaces alongside whole literal rows | 25,680 | 25,680 | 0 |
| Recover longer passages after common or blank lines | 663 | 422 | 241 |
| Reuse exact dictionary definitions across reads | 2,537 | 692 | 1,845 |
| Trim redundant automatic Ollama excerpts | 0 | 0 | 0 |
| Reuse project selections and approved notes | 0 | 0 | 0 |
| **Net additional tokens saved** | **28,880** | **26,794** | **2,086** |

These are sequential effects. We first ran v0.23.0's recognition logic against the earlier display implementation, including X2's later history. That reduced the total from 4,730,322 to 4,704,642. With the new passage matches and expanded dictionary values, the count fell to 4,703,979. Replacing those values with 314 checked references produced the final 4,701,442. The stored views keep definitions expanded. Counting the same headers with literal values isolates the cost of those references. The middle step includes any interactions with the matching rules. Outside X2, dictionary reuse contributed **88.45%** of the added savings.

## Automatic Ollama and project memory

None of 43 historical Codex prompts or the one Claude Code prompt triggered a file lookup or a memory query. Both features therefore contributed **zero** to this replay. All incremental command savings came from deterministic Code Mode formatting. Claude Code's three Bash commands and twelve other results showed the same counts in both versions. That sample is too small to estimate typical Claude Code performance.

We separately tested both clients' isolated prompt hooks on seven synthetic 220-line files per version, with Ollama running locally. Each round used a new set of target values. Each client found all seven original lines in both versions in both rounds. Codex processed each new fixture first and Claude Code could reuse its local choices for the same working directory. These are separate hook processes without live conversations.

| Synthetic round | v0.22.0 per client | v0.23.0 per client | Reduction |
|:--|--:|--:|--:|
| Initial build | 1,963 | 1,315 | 33.01% |
| Final build | 1,871 | 1,313 | 29.82% |

We counted the entire injected context including instructions and excerpt markers. Excerpts add tokens unless they prevent a later read. A cached selection can avoid local inference while returning the same number of tokens. Neither effect is counted as a historical saving. In a separate Drive for desktop check, both staged prompt hooks returned the same reviewed facts from two local working directories. The test verified mounted files on one Mac. Cloud completion and retrieval on a second device were outside the test.

## Method and limits

- The frozen sample covers December 28, 2026, from 02:44:22 to 08:14:09.843 EST. The same development data informed the changes. A fresh independent workload would give a better estimate of future performance.
- Each unique completed command is counted once. Some results contain several calls and others contain none. The earlier inventory excluded 24 inherited result copies, two inherited prompts and 128 unlinked records without commands. Session aliases carry over from v0.22.0.
- The baseline restores only verifiable earlier text within the captured output limits. It includes a net 63,426 tokens restored for Lens and 10,496 for other verifiable transformations. Irrecoverable text stays equal in all arms. We used the same frozen results for all three conditions.
- The native Code Mode host used inert replies with the recorded output limits. The replay checked each conversion and exclusion and used stand-in commands with the matching suffix. It never ran historical shell commands or sent private transcripts to Ollama. We rebuilt parallel histories with 6,175 display operations across 37 batches and counted 2,457 distinct affected results once. Every affected v0.22.0 count matched the frozen comparison in a second replay. Other Codex results kept the verified v0.22.0 values because their processing did not change. Six additional numbered bodies were checked against both Bash filters. The three Claude Code Bash results ran through both hooks with prior visible context.
- All 2,453 compacted v0.23.0 reads passed exact recall. We checked 23,856 passage references plus the 314 dictionary references. These checks verify visible text recovery. They do not test downstream answer quality or whether a model always interprets a compact reference correctly.
- Both clients use the same `o200k_base` count for comparability, including result metadata and displayed markers. Claude's own token counts can differ. Other chat text, images, cache pricing, model output, local inference and later choices are outside the comparison.
