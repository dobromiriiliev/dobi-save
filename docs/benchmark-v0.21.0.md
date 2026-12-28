# Dobi Save v0.21.0 on 2,828 recorded commands

**754,884 fewer displayed tokens (16.86%)** versus the estimated baseline without Dobi Save or Dobi Token Lens. The upgrade saved **8,957 tokens (0.24%)** compared with v0.20.0. Both version columns include Lens and automatic Ollama. Shorter references account for the entire difference between versions.

| Sample | Commands | Results | Neither tool, est. | v0.20.0 | v0.21.0 | Saved vs neither | Saved vs v0.20.0 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Codex | 2,825 | 3,408 | 4,474,410 | 3,728,591 | 3,719,648 | 754,762 (16.87%) | 8,943 (0.24%) |
| Claude Code | 3 | 15 | 2,825 | 2,717 | 2,703 | 122 (4.32%) | 14 (0.52%) |
| **Combined** | 2,828 | 3,423 | 4,477,235 | 3,731,308 | 3,722,351 | 754,884 (16.86%) | 8,957 (0.24%) |

The sample covers 12 Codex sessions and one Claude Code session. Some results include multiple shell commands. Others contain only text from other tools. All 15 Claude Code results count toward the totals, but only three were Bash commands. One of the three Bash results changed. That sample is too small to estimate typical Claude Code savings.

- **Best percentage on a complete result** was 97.64%. A Codex read repeated 72 visible lines. The estimated baseline was 1,015 tokens, v0.20.0 used 27 and v0.21.0 used 24. The three-token improvement was 11.11% of the previous display.
- **Largest absolute reduction on one result** was 7,357 tokens, from 8,660 to 1,303 in both versions.
- **Best session by percentage** saved 180,850 tokens (26.94%) over 365 commands, including 1,710 saved by this upgrade.
- **With Lens retained in the baseline**, the estimated total was 4,421,378 tokens. Dobi Save v0.21.0 saved 699,027 (15.81%) relative to that comparison.

## Why automatic file lookup saved zero

The prompt hook fires when a user submits a request. The assistant chooses tools later. Across 32 Codex inputs and one Claude Code input, two were structured approvals, 22 contained a rule that skips automatic selection and nine lacked a supported question form. No ordinary input named a supported file. Neither version qualified any input. The selector therefore receives **zero savings credit**.

Of the 2,825 Codex commands, 2,581 contained text resembling a supported filename, including script contents. Of those, 2,116 were outside explicit raw-mode and Lens exclusions. A filename in a command does not establish that the command read a file or that a shorter excerpt would preserve the task. The hook never scans later commands or transcripts for context.

## Where the 8,957 additional tokens came from

At setup, local Granite 3.3 8B received three fixed, synthetic presentations of the same data. It recovered all seven target numbers with the original format (184 local prompt tokens) and the selected compact format (162). A third format (169) failed the extraction check. The local token counts decide which format to use. They are separate from the replay counts below.

| Display change | Results | Fewer tokens each | Total saved |
| --- | ---: | ---: | ---: |
| Codex read and dictionary in one header | 852 | 8 | 6,816 |
| Codex read ID alone | 709 | 3 | 2,127 |
| Claude Code references to earlier lines | 1 | 14 across the result | 14 |
| Unchanged | 1,861 | 0 | 0 |

In total, 1,562 results shrank and none grew. The renderer uses the chosen format without sending command output to Ollama. A fixed implementation of the same labels would yield the same token count. This experiment measures the effect of that format. It cannot establish that calibration beats a hard-coded choice or that a hosted model understands every compressed reference.

## Automatic file lookup checks

These tests used new synthetic files, separately from the replay. The same four questions ran against each client’s v0.20.0 and v0.21.0 prompt hook commands with actual local Ollama. Each fixture had 220 lines and a unique answer. Both clients returned the answer for **4 of 4** new cases on v0.21.0 and **0 of 4** on v0.20.0. The existing named-log lookup still worked for both versions. All disabled controls returned no context.

| New question type | File | Model | Full text | v0.21.0 inserted context |
| --- | --- | --- | ---: | ---: |
| Why did the build fail? | `build.log` | `deepseek-r1:8b` | 3,081 | 259 |
| Why are the tests failing? | `test.log` | `deepseek-r1:8b` | 3,080 | 258 |
| How do I run the tests for this project? | `README.md` | `qwen4:latest` | 3,081 | 173 |
| Which scheduler handles the queue in bridge.ts:148? | `bridge.ts` | `granite3.3:8b` | 3,079 | 264 |
| **Per client** | | | **12,321** | **954** |

The four inserted contexts, including warnings and metadata, used **92.26% less text than four hypothetical full-file reads**. The old hook skipped those questions and inserted zero tokens. If the assistant still reads the files, the new contexts add overhead. The numbers in the table come from direct hook tests on synthetic files. They establish that the target line reached the hook response. They do not establish that the assistant skipped another tool or answered correctly.

### Fresh client sessions

After installation, five questions ran in each client, first with automatic lookup enabled and then disabled. Each new CLI process used a disposable project with a unique answer. The four new cases above and one named log question used the installed user hooks and local Ollama.

In **10 of 10 enabled sessions**, the first request containing the question also included the expected line, selector name and automatic lookup header. All **10 disabled controls** omitted them. A temporary loopback endpoint checked for those fields before any answer or follow-up tool call. It retained only the checks. No recorded commands or transcripts were used as fixtures. These tests establish that the evidence reached the client’s request. A client can still ask for more context.

Four further CLI sessions used local Qwen 4 to answer the build-failure and source-line questions in both clients. The unique value appeared in all four answers. Codex made no follow-up calls. Claude Code made one additional file read on the build question and none on the source-line question. These are small local checks. They do not establish performance with hosted models.

## Method and limits

- The comparison holds the recorded work fixed. It counts displayed text and result metadata with `o200k_base` for both clients. It excludes other chat traffic, images, caching, local inference and billing. The Claude tokenizer can differ. This workload informed development, so the figures are in-sample.
- The baseline without Dobi Save or Dobi Token Lens reconstructs raw text where verifiable. It expands 77 matched Lens lookups in 73 results within the recorded output limits, adding 55,857 tokens. Nine web results and three numbered outputs contribute another 9,372. Unverifiable output stays equal. The counterfactual cannot predict changes in tool choice.
- The native Codex Code Mode host processed 3,688 displays including overlapping histories. The count includes each of 1,561 marked reads once. Restoring each display and its references reproduced the original output. Restoring the traditional headers matched the prior v0.20.0 token count on each read. Two v0.21.0 replays produced identical counts.
- For Claude Code, the comparison expanded earlier references and passed the three restored Bash outputs to each hook using the corresponding visible history. The old hook reproduced the recording. Expanding the new references recovered the same original text.
- No historical shell command was executed again. No private transcript was passed to Ollama. No synthetic result or hypothetical avoided read contributes to the historical totals.

[Previous replay](benchmark-v0.20.0.md) · [Ollama setup](local.md) · [Home](../README.md)
