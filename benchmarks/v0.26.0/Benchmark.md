# Dobi Save v0.26.0 · Codex Code Mode

The upgrade saved 5,985 more display tokens than v0.25.0 (1.03%) and 6,467 more than v0.23.0 (1.11%). The most improved command by percentage went from 89 to 58 tokens (34.83%). The largest absolute upgrade saved 202 tokens on another command. The best overall compression, 1,125 to 48 tokens, was already present in both older versions.

| Output shape | Commands | Baseline | v0.23 | v0.25 | v0.26 | Extra saved vs v0.25 | Saved vs baseline |
|---|---:|---:|---:|---:|---:|---:|---:|
| All | 1136 | 731,831 | 584,137 | 583,655 | 577,670 | 5,985 | 21.07% |
| Columns | 461 | 365,046 | 291,272 | 291,855 | 289,247 | 2,608 | 20.76% |
| Text | 494 | 289,033 | 231,010 | 230,031 | 227,317 | 2,714 | 21.35% |
| Numbered | 81 | 27,784 | 18,668 | 18,707 | 18,222 | 485 | 34.42% |
| Paths | 38 | 10,249 | 7,325 | 7,287 | 7,199 | 88 | 29.76% |
| JSON-like | 62 | 39,719 | 35,862 | 35,775 | 35,685 | 90 | 10.16% |

## Where v0.25 left savings

Of 583,655 remaining tokens, 432,762 came from 805 outputs already shortened with references or dictionaries. Improving these saved 5,454 tokens net. Another 531 came from 43 of the 320 previously unchanged outputs. The 11 repeat-only outputs stayed level. Overall 494 improved, 600 tied and 42 grew by 111 tokens combined (maximum 8). Changing earlier displays changes later references. No output exceeded baseline.

v0.25 skipped phrase dictionaries below 512 characters and used approximate scoring to shortlist text. v0.26 tries an additional bounded pass from 96 characters, prices phrases in context, tries short dictionary headers for single entries and compares complete displays including links. Inline references to whole lines can omit redundant character offsets. Extra scoring can cost CPU. The changes apply to adaptive Codex Code Mode with cached tokenizer data. Claude Code was unchanged.

## Scope and checks

Local in-sample replay across 51 Codex sessions from Dec 28, 2026 15:36:14 to Dec 29 02:09:04.933 Eastern. No comparable Claude Code commands. Reconstructed the display without either Dobi tool from 853 captured displays and 283 literal results. Excluded 444 Lens mentions, 198 unmatched records, 123 grouped commands, 79 empty outputs, 43 already filtered and one other lookup. This is a matched display baseline, not a fresh machine run.

Used o200k_base on the final displayed string with session history isolated and commands in order. No commands re-executed. Prior baseline, observed and both released version counts matched per command. Checked original return identity, exact recall, canonical display recovery for v0.26, reference bounds and repeat expansion. All 196 Python tests and 11 JavaScript suites passed. No measurement of billing, whole conversation usage, latency or answer quality.

Output shape is a heuristic based on opening brackets, numbered rows, repeated spaces and slash density. Only aggregate results are published.
