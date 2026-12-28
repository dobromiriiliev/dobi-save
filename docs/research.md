# Research behind Dobi Save

These 40 papers inform ten design questions. The links lead to public papers. The table distinguishes shipped behavior, experiments you can run and work that needs a model, a provider or a separate evaluation. Dobi Save does not distribute training data or change the model’s reasoning effort.

## What changes in v0.14.0

| Research question | Local implementation | Limit |
| --- | --- | --- |
| Which tool observations can be shortened? | [Automatic references](display.md) replace repeated text. [Focus](focus.md) extracts selected background paragraphs on request. | Automatic mode leaves failures and protected rows visible. It cannot edit prior messages. |
| Which parts of an input matter? | [Focus](focus.md) scores whole paragraphs against a query and reserves space for pinned evidence. | Selection is lossy. A trained classifier or language model would require a different runtime. |
| Which code should I read first? | [Retrieve](retrieve.md) follows name, caller, binding and dependency links inside explicitly chosen Python files. | Static links are hints. No repository-wide indexing or generated completions. |
| Can I recover old observations cheaply? | [Search and evidence](memory.md) find recent literal rows and expand a small verified range. | Bounded session history can expire. Recheck the source for current facts. |
| Can an edit leave an exact interior match? | [Shifted slices](display.md) use window fingerprints to find candidates, then compare text exactly. | The bounded index can miss matches. No training corpus is modified. |
| Which recurring fields pay for a dictionary? | [Local aliases](display.md) compare shared prefixes and charge for definitions and disjoint uses. | The cost heuristic is approximate. Recovery keeps original spelling. |
| How much effort does each task need? | [Budget](budget.md) selects measured policies for task groups and checks held-out outcomes when supplied. | The command makes recommendations. It does not train a router or set model parameters. |
| Will a shorter input disrupt the cache? | [Prefix diagnostics](budget.md) compare ordered module labels and record cache writes and reads separately. | Only provider measurements show real cache hits. Dobi Save cannot change the server cache. |
| Can a small detail be found after many turns? | [Memory tests](../tests/memory.cjs) cover position, changed facts, qualifiers, omissions, expiry and literal misses. | Exact retrieval tests cannot establish model comprehension. |
| Is the task still solved at lower total cost? | [Paired trials](budget.md) include retries, failed runs, retrieval calls and optional weights. [Replay](benchmark-v0.21.0.md) checks restoration. | A display replay cannot establish engineering task success or actual bills. |

## Reading list

### Tool outputs

- 01 · [The Complexity Trap](https://arxiv.org/abs/2508.21433) (2025)
- 02 · [Squeez](https://arxiv.org/abs/2604.04979) (2026)
- 03 · [Transparent Context Compaction](https://arxiv.org/abs/2610.20116) (2026)
- 04 · [Token Reduction Is Not Cost Reduction](https://arxiv.org/abs/2607.12161) (2026)

### Prompt compression

- 05 · [LLMLingua](https://arxiv.org/abs/2310.05736) (2023)
- 06 · [Selective Context](https://arxiv.org/abs/2310.06201) (2023)
- 07 · [LLMLingua-2](https://arxiv.org/abs/2403.12968) (2024)
- 08 · [RECOMP](https://arxiv.org/abs/2310.04408) (2023)

### Repository retrieval

- 09 · [RepoFuse](https://arxiv.org/abs/2402.14323) (2024)
- 10 · [Dataflow-Guided Retrieval](https://aclanthology.org/2024.acl-long.431/) (2024)
- 11 · [LocAgent](https://aclanthology.org/2025.acl-long.426/) (2025)
- 12 · [Agent Retrieval Bench](https://arxiv.org/abs/2607.24882) (2026)

### Agent memory

- 13 · [DTOC](https://arxiv.org/abs/2609.26121) (2026)
- 14 · [Compact-Bench](https://arxiv.org/abs/2610.31710) (2026)
- 15 · [Forget Freely, Grep Later](https://arxiv.org/abs/2611.25123) (2026)
- 16 · [Folio](https://arxiv.org/abs/2611.16627) (2026)

### Exact deduplication

- 17 · [A Low-bandwidth Network File System](https://pdos.csail.mit.edu/papers/lbfs:sosp01/lbfs.pdf) (2001)
- 18 · [Winnowing](https://theory.stanford.edu/~aiken/publications/papers/sigmod03.pdf) (2003)
- 19 · [FastCDC](https://www.usenix.org/conference/atc16/technical-sessions/presentation/xia) (2016)
- 20 · [Deduplicating Training Data](https://aclanthology.org/2022.acl-long.577/) (2022)

### Structured logs

- 21 · [Logzip](https://arxiv.org/abs/1910.00409) (2019)
- 22 · [CLP](https://www.usenix.org/conference/osdi21/presentation/rodrigues) (2021)
- 23 · [Dictionary Encoding](https://arxiv.org/abs/2604.13066) (2026)
- 24 · [Notation Matters](https://arxiv.org/abs/2605.29676) (2026)

### Token budgets

- 25 · [Token-Budget-Aware Reasoning](https://aclanthology.org/2025.findings-acl.1274/) (2025)
- 26 · [ARES](https://arxiv.org/abs/2603.07915) (2026)
- 27 · [Prompt-Induced Waste](https://arxiv.org/abs/2608.01347) (2026)
- 28 · [Economics of Reasoning Effort](https://arxiv.org/abs/2610.34491) (2026)

### Prefix caching

- 29 · [Prompt Cache](https://mlsys.org/2024/papers/9fba8863-9d47-5415-a1ec-7634370b9746) (2024)
- 30 · [SGLang](https://proceedings.neurips.cc/paper_files/paper/2024/hash/724be4472168f31ba1c9ac630f15dec8-Abstract-Conference.html) (2024)
- 31 · [Don’t Break the Cache](https://arxiv.org/abs/2601.06007) (2026)
- 32 · [Context Has a Price](https://arxiv.org/abs/2611.22238) (2026)

### Long-context quality

- 33 · [Evidence Retention](https://arxiv.org/abs/2612.22551) (2026)
- 34 · [KEEP-Bench](https://arxiv.org/abs/2610.26827) (2026)
- 35 · [NoLiMa](https://arxiv.org/abs/2502.05167) (2025)
- 36 · [Lost in the Middle](https://aclanthology.org/2024.tacl-1.9/) (2024)

### Agent evaluation

- 37 · [SWE-bench](https://arxiv.org/abs/2310.06770) (2024)
- 38 · [LoPace](https://arxiv.org/abs/2602.13266) (2026)
- 39 · [Anchored Context Distillation](https://arxiv.org/abs/2609.31430) (2026)
- 40 · [Six Pitfalls](https://arxiv.org/abs/2612.15434) (2026)
