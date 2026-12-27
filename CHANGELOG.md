# Release history

## [0.3.0](https://github.com/dobromiriiliev/token-use-harness/releases/tag/v0.3.0)

- Detect adjacent repeated blocks of 2–64 lines using Rabin–Karp fingerprints and exact comparisons.
- Run `demo` without installation to see synthetic examples and a control with no reduction.
- Run `audit` on selected files with optional parallel workers and ordered JSON output.
- Use `--skip-command` to coexist with other output tools. Reinstalling now retains the guidance mode and exclusions. Use `--with-guidance` or `--clear-skips` to change them.
- [Upgrade instructions](docs/install.md#files-updates-and-removal) include hook review after a definition change.

## [0.2.0](https://github.com/dobromiriiliev/token-use-harness/releases/tag/v0.2.0)

- Added Codex and Claude Code support, a reversible installer, dry runs, local self-tests and a single-file Python download.
- Folded neighboring identical lines, repeated path prefixes and test progress.
- Included the offline evaluator for paired trials, normalized usage counters, excerpts and evidence checks.
