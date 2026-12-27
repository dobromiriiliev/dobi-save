# Select background paragraphs

Use `focus` only for disposable prose that you can reread. It is an optional, lossy first read. Keep prompts, contracts, code and authoritative instructions separate. Neither hook calls it.

```sh
dobi-save focus notes.txt --query "queue depth" --keep "east cluster" --limit-bytes 800
```

Supply a plain UTF-8 text file up to 2 MiB and 8,192 paragraphs. The query accepts up to 64 distinct words. Search uses whole words, ignoring case. A plan for `queue depth` favors paragraphs containing both words over paragraphs containing one. Less common words break ties, then file order. Up to 128 ranked candidates compete for space. Identical unprotected paragraphs need one copy.

The selector keeps whole paragraphs and marks skipped line ranges. It counts UTF-8 bytes, including the omission markers. Output stays in source order. If the entire file fits it is returned unchanged after validation. The command reports an error if the query misses, a pin is absent, the protected content exceeds the budget or no matching paragraph fits. Increase the limit or read the full source when that happens.

Pin important phrases with repeated `--keep` flags, up to 64. Pins are exact and case sensitive. Each must occur within a paragraph. The selector automatically reserves space for fenced code, common diagnostic words, numbers, quotes, identifier punctuation and some English constraint words. These heuristics can miss a requirement or a relationship across paragraphs. They do not guarantee that every fact survives.

This deterministic selection adapts the extractive and budget ideas in [papers 02 and 05–08](research.md). It uses no model or learned scoring. See [the tests](../tests/test_focus.py) for Unicode, line endings, missing evidence and small budgets.
