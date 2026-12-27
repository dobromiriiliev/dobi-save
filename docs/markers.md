# Reading compact shell output

[Install](install.md) · [Matcher](rabin-karp.md) · [Source](../token_harness/hook.py) · [Reconstruction tests](../tests/test_compaction.py)

A marker describes text in the same field of the same tool result. Each definition expires at the end of that field. Standard output and standard error have separate definitions. No earlier conversation or disk cache is needed.

To request literal output on a read-only lookup, use a command such as `cat build.log # token-use-harness:raw`. Use this for parsing, patches, exact citations or verification after client truncation. Never repeat a command with side effects just to see its output again.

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

## When a rewrite is worthwhile

These short illustrations show the syntax. Run `python3 -m token_harness demo` from a checkout for complete inputs that pass the size checks. All formats skip fields shorter than 1,024 characters and respect the [client guards](install.md#what-runs-automatically).

| Candidate | Minimum field size | Required reduction in UTF-8 bytes |
| --- | --- | --- |
| Original block, line, directory-prefix and progress formats | 4,096 bytes | 20% |
| Ranges, embedded paths or separated excerpts | 1,024 characters, at most 32,768 lines | Both 128 bytes and 5% |

The filter compares independent candidates and keeps the smallest qualifying field. If none qualify, it returns the original. This rule measures bytes. Tokenizers, downstream reads, truncated output and errors can change the effect on a real task. [Measure complete tasks](format.md) separately.
