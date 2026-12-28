# Reading compact shell output

[Install](install.md) · [Matcher](rabin-karp.md) · [Source](../token_harness/hook.py) · [Reconstruction tests](../tests/test_compaction.py)

Most markers refer to a single output field. Definitions expire at the end of that field. The `same as` marker points to an earlier displayed result in this session. The optional [JavaScript helper](display.md) uses separate read IDs.

To request literal output on a read-only lookup, use a command such as `cat build.log # token-use-harness:raw`. Use this for parsing, patches, exact citations or verification after client truncation. Never repeat a command with side effects just to see its output again.

## Session references

```text
[tuh:same as 2 results back, part 1 lines 1-40]
WARNING worker 41 stopped
[tuh:same as 2 results back, part 1 lines 42-80]
```

Count back two recorded tool results in the current session, skipping ordinary messages. Part 1 is the first output block after the Code Mode script status, the output body after a direct shell header, or the text of a Claude Code tool result. Lines are one-based and inclusive within that part. Copy the first 40 rows, keep the warning and then copy rows 42 through 80. The numbers refer to the earlier displayed text, which can differ from the original file. Only the matching text is reused. Both reads execute.

Matching starts at a nonblank row and compares whole lines including whitespace. A run must span at least 160 characters counting line separators. References cannot point through other markers. The hook leaves common diagnostic lines and recognized truncation boundaries in place. Concurrent calls and context changes may affect what is available. If the reference cannot be resolved, request a focused raw read from a safe source. [History limits, privacy and controls](install.md#automatic-session-reuse)

## Line ranges

```text
[tuh:lines 98-109 width 6 tab]
def total(items):
    value = 0
    for item in items:
        value += item
    return value

def average(items):
    if not items:
        return None
    return total(items) / len(items)

print(average([2, 4]))
```

The first row is line 98. The first blank row is line 103. The last row is line 109. Prefix each row with its decimal number, right-aligned with spaces to at least six characters, then a tab. Width zero means no padding. A literal `:` or `-` can take the place of `tab`. Keep every space after the separator.

The filter checks each prefix exactly. A gap, changed separator or unexpected padding breaks a run. Each marker covers 12–40 lines. Short tails retain their own numbers. No line numbers are inferred for unmarked rows.

With the [extended profile](local.md#repeated-lookups-in-v0220), `[tuh:L98-109 w6 tab]` carries the same first line, last line, width and delimiter as the long label above. Numbering and padding rules do not change. In Code Mode, `tuh.canonical(display)` expands the compact headers on a Dobi Save display. Use `tuh.recall(id)` for the original visible text.

## Paths inside messages

```text
[tuh:replace @P/ with /workspace/packages/parser/src/]
worker 1 opened @P/reader.py
worker 2 opened @P/writer.py
```

Remove the definition and replace every literal `@P/` in the remaining field with the specified directory, including the trailing slash. The filter skips this format if the field already contains the abbreviation. It considers directories of at least 24 characters appearing at least four times. For a simple list of paths, the original directory-prefix format may be shorter.

## Repeated excerpts

```text
[tuh:excerpt 1, 4 lines]
worker ready
queue empty
waiting
retry scheduled
WARNING queue changed
[tuh:repeat excerpt 1]
```

Keep the four literal rows. At the reference, insert the same four rows again. The warning keeps its original position. A four-line tuple indexes earlier candidates. Python compares the complete tuple keys, then the filter extends the match one exact row at a time. Excerpts contain 4–256 lines and at least 240 characters of row text. They never overlap or contain other markers. [Rabin–Karp](rabin-karp.md) still handles adjacent blocks.

## Repeated literals

```text
[tuh:literal @A: = 2026-01-20 11:22:33.444 region=west job-]
@A:7 ready
@A:8 delayed
@A:9 ready
```

Read the definitions at the beginning of the field. Remove each definition line and expand its three-character alias everywhere in the remaining text in a single pass. For example, the first row ends with `job-7 ready`. Up to eight labels (`@A:` through `@H:`) can coexist. They never refer to one another. Conflicting input, known warning terms inside a candidate, or a failed reconstruction prevent that substitution.

This fallback runs only when the existing formats keep the original. It sorts at most 8,192 word-aligned windows of up to 144 characters, then checks up to 64 candidates for exact repeats. A candidate must occur at least three times and clear a rough token-cost test. The hook independently reconstructs the source before returning any literal definitions.

## When a rewrite is worthwhile

These short illustrations show the syntax. Run `python3 -m token_harness demo` from a checkout for complete inputs that pass the size checks. The standalone formats skip fields shorter than 1,024 characters. All formats respect the [client guards](install.md#what-runs-automatically).

| Candidate | Minimum field size | Required reduction in UTF-8 bytes |
| --- | --- | --- |
| Original block, line, directory-prefix and progress formats | 4,096 bytes | 20% |
| Ranges, embedded paths or separated excerpts | 1,024 characters, at most 32,768 lines | Both 128 bytes and 5% |
| Literal fallback | 1,024 characters, at most 128 KiB and 32,768 lines | Both 128 bytes and 5% |
| Session references | 512–65,536 characters, at most 8,192 rows | Both 128 bytes and 5% beyond standalone filtering |

The filter first chooses a standalone result, considering literal substitution only when the other standalone formats fail. A session reference must improve on that result. If no candidate qualifies, the original passes through. This rule measures bytes. Tokenizers, downstream reads, truncated output and errors can change the effect on a real task. [Measure complete tasks](format.md) separately.
