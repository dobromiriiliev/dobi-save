# Find a Python symbol and follow its inputs

Run `dobi-save retrieve SYMBOL FILE [FILE ...]` for a first look at selected UTF-8 Python files. It runs on demand, parses files locally and doesn't execute code, open imported modules, scan directories or write an index. Supply regular files directly. Directory inputs and final symlinks are rejected. The byte limit applies to output. The command reads the selected files in full.

## Try a synthetic checkout

With Dobi Save installed, use an empty scratch directory. This creates two files with a small checkout flow and 100 unrelated assignments.

```sh
python3 - <<'PY'
from pathlib import Path

Path("costs.py").write_text(
    "def total(items):\n    subtotal = sum(items)\n    return subtotal\n"
    + "unrelated = 1000\n" * 100
)
Path("checkout.py").write_text(
    "from costs import total\ndef checkout(cart):\n"
    "    lines = prepare(cart)\n    due = total(lines)\n    return due\n"
)
PY
dobi-save retrieve total checkout.py costs.py --limit-bytes 400
```

The two inputs total 1,872 bytes with LF endings. The 367-byte result below preserves the caller, the definition, the assignment feeding the call and the statement using its result. This measures one synthetic output in bytes. Model token savings and patch accuracy require separate measurements.

```text
[costs.py:1-1 definition]
def total(items):
[checkout.py:4-4 call]
    due = total(lines)
[checkout.py:1-1 import]
from costs import total
[costs.py:3-3 return]
    return subtotal
[costs.py:2-2 consumer]
    subtotal = sum(items)
[checkout.py:2-2 scope]
def checkout(cart):
[checkout.py:3-3 input]
    lines = prepare(cart)
[checkout.py:5-5 consumer]
    return due
```

## How to read a result

- Search for one case-sensitive identifier. Definitions rank first, followed by calls, bindings, uses and imports. Comments and string contents cannot seed a match. Input order breaks ties.
- The command follows up to three links from matches, breadth first. Labels describe the first link used to reach a related snippet, such as a containing function, return statement, caller, callee, input or consumer.
- Headers give the path and inclusive one-based line range. Each block preserves physical source lines, including indentation and original line endings. An unterminated final line gets a separator newline. Compound statements normally contribute just their headers.
- The default 4,096 UTF-8 bytes include headers and separators. Overlapping ranges and blocks too large for the remaining space are skipped. No identifier match or no room for any direct match is an error. Increase `--limit-bytes` or open the cited range to check missing context.

Treat the links as hints. The graph uses the last binding seen in a scope and links call names to a unique matching definition among the selected files. It can miss aliases or misidentify dynamic calls, shadowing, branches and nested scopes. Verify a change against the original files.

## Research adaptations

[RepoFuse](https://arxiv.org/abs/2402.14323) motivates combining lexical and structural evidence under a cap. [DraCo](https://aclanthology.org/2024.acl-long.431/) informed the local binding links, and [LocAgent](https://aclanthology.org/2025.acl-long.426/) informed bounded graph traversal. [Agent Retrieval Bench](https://arxiv.org/abs/2607.24882) inspired checking whether required context fits after charging for file headers and testing absent queries. These are lightweight static heuristics. The example uses neither the papers' trained models nor their benchmark scores.
