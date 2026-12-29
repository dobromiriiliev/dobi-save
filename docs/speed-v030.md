# Faster display and smaller MCP catalogs

## Two ways to run the adapter

The desktop and CLI bridge recognize a valid session UUID in the [Code Mode Execute protocol](https://github.com/openai/codex/blob/main/codex-rs/code-mode-protocol/src/grpc/codex.code_mode.v1.proto). In adaptive mode the first cell stores 256 blocks of public, verified o200k_base vocabulary data under a random key in that session. Each later cell retrieves the groups it needs. The bridge still injects a script into every native cell. It keeps at most 256 session counters per connection and refreshes the vocabulary every 32 admitted calls.

The bridge treats successful completion as a cache hint. A failed or canceled initial request leaves new requests on the full path. A missing or damaged group causes scoring to fall back to literal output. A partial store failure can reduce savings until the next refresh. The per-group checksum detects accidental damage. It is not authentication against hostile code within the same session. Never share a session across trust boundaries. Stored values are data only. The adapter never evaluates stored text, resubmits commands or replaces the original tool promise.

Set `DOBI_SAVE_SESSION_RANKS=off` in the environment of the launching process before starting a new bridge to use self-contained adaptive cells. Use the existing raw mode to bypass all display processing. Unrecognized session layouts retain the previous self-contained behavior.

A persistent JavaScript embedder can compile the trusted installed sources once and call the returned function for every fresh context.

```js
const {compileAdapter} = require("./token_harness/bridge.cjs");
const install = compileAdapter(["lens-read", "read-excerpts", "token-lens"], 11, true);
// Supply fresh tool bindings and scope load/store to the correct session.
install(contextForThisCell, 10000);
```

Only use trusted host objects here. This API is not a sandbox. The native Codex host creates a fresh JavaScript context and cannot share this callable across cells.

## Local hooks

An adaptive installation with the verified tokenizer cache can create a 4,294,814-byte index beside each Python hook. The original vocabulary remains mandatory. An absent or invalid companion falls back to the verified dictionary. Uninstall removes only an owned index that still passes verification. Ollama imports are delayed for skipped prompts. Existing approval and exclusion rules still apply.

## Measure and export an MCP subset

Save a complete local MCP tools/list response as JSON, either a result object or a JSON-RPC response. The meter reads up to 2 MiB. It reports tool names, costs and description lint flags without printing schema text. It uses the offline o200k_base counter when available and labels a byte-only fallback.

```sh
python3 dobi-save.pyz mcp-meter tools.json --top 7
python3 dobi-save.pyz mcp-meter tools.json --keep search_files --keep read_file_content --export selected.json
```

Export requires a complete catalog and explicit tool names. It writes a new private file containing the selected definitions, including their original descriptions, schemas and metadata. Keep the source and export private. A custom host can load the subset for discovery and retain the complete catalog for later requests. Always enforce access and write approvals at the server. This command does not edit Codex, Claude Code or the connected server. A reduced catalog saves context only if the host actually sends fewer definitions.

## Verify the fast paths

Run `lean -DwarningAsError=true proofs/PairCache.lean` and `lean -DwarningAsError=true proofs/ThreePieces.lean` with Lean 4.37.1. The first checks the byte-pair cache encoding and collision guards. The second checks the last three-piece merge shortcut when the entire word is absent. These are proofs of the stated models. Runtime tests separately check the JavaScript, vocabulary and display behavior. Lean is a development tool and adds no runtime dependency.

[Benchmark and methodology](../benchmarks/v0.30.0/Benchmark.md)
