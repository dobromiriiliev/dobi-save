# Dobi Save v0.25.0 · Matched command replay

Of the 2,060,563 display tokens saved against raw output, v0.23.0 already saved 2,058,094. The net gain over v0.23.0 was 2,469 tokens (0.038%). Most of the improvement since v0.24.0 came from recovering previously missed savings.

| Codex display | Tokens | Saved vs raw | Reduction |
|---|---:|---:|---:|
| Without Dobi Save or Lens | 8,540,127 | 0 | 0% |
| v0.23.0 | 6,482,033 | 2,058,094 | 24.099% |
| v0.24.0 | 8,539,017 | 1,110 | 0.013% |
| v0.25.0 | 6,479,564 | 2,060,563 | 24.128% |

## Where it helped

* Against v0.24.0 the reduction was 2,059,453 tokens (24.118%).
* Against raw output, 5,235 commands shrank and 2,467 were unchanged. None expanded. Of the smaller displays, 5,220 used labeled reads and 15 used standalone repeat blocks.
* Against v0.23.0, 1,709 commands improved, 854 regressed and 5,139 tied. The wins saved 19,484 tokens and the regressions cost 17,015. Across 57 sessions, 32 improved, 17 regressed and eight tied.
* The strongest relative reduction was 5,263 to 11 tokens (99.79%, 478.45 times smaller). It reused 400 previously visible lines. The original text was verified against the cited range, including the final newline. v0.23.0 also achieved 11 tokens on that command.
* The largest absolute saving was 7,863 tokens on one result (8,640 to 777). The strongest proportional win over v0.23.0 was 185 to 22 (88.11%).
* The 2,385 outputs under 1,024 characters fell from 406,922 to 320,542 tokens. The 2,865 non-ASCII outputs fell from 4,766,699 to 3,701,195. These sets overlap. On non-ASCII text alone v0.23.0 used 690 fewer tokens.

## Scope and verification

The sample is the same 7,702 Codex results from 57 sessions on December 28, 2026, between 13:14:09.843 and 21:14:17.117 UTC. It excludes Lens calls and ambiguous outputs. The baseline holds commands and tool limits fixed. It reconstructs the captured text before display filtering. Of these, 2,399 paired literally, 217 after space decoding and 5,086 via recorded display markers. Marker pairings and recovered clipping can be imperfect.

The replay checked each session, command ordinal, original token count and observed display count against the prior run. It reused the earlier v0.23.0 and v0.24.0 measurements. The new adapter received mocked tool returns in recorded order with isolated session histories, style 11 and the original budgets. No historical commands ran. The replay checked the unchanged JavaScript result, exact recall of labeled outputs, reference bounds and expansion of repeat blocks. Independent tiktoken o200k_base counts determined the totals. This measures display text only. It cannot establish provider billing, answer quality, latency or whole-session token use. The same sample guided development, so these numbers need validation on new sessions.

## Claude Code

The 7,702 commands are all Codex. All six recorded Claude Code Bash results used Lens. Replaying them with the generated v0.25.0 hook preserved all 610 tokens, matching both older versions. A clean no-Lens baseline was unavailable. Separate isolated Bash hook checks covered small Unicode output and the three Lens exclusions in each client.

## Fresh-session checks with the corrected installer

Separate synthetic checks used the Codex desktop adapter and Claude Code with local Qwen4. A short Unicode log kept its final stop code and folded 35 identical lines. A repeat of the same 12-line file produced an 11-token source reference in Codex and a 12-token back-reference in Claude Code, measured with o200k_base. Codex confirmed exact recovery. A matching log read under the excluded name `token-lens` passed through. These checks establish integration behavior and are excluded from the replay totals.
