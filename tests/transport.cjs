"use strict";
const vm = require("node:vm");
const assert = require("node:assert/strict");
const {preload} = require("../token_harness/bridge.cjs");
const source = Array.from({length: 80}, (_, i) =>
  String(i + 301).padStart(6) + "\tqueue β " + (i * i)).join("\n");
const skips = ["lens-read", "read-excerpts", "token-lens"];
const pipe = "cat sample | tr ' ' '~'";

async function display({style = 11, body = source, marker = "~", command = pipe, budget = 8192,
                         data, transform = s => s, flags, twice, web, memory = new Map()} = {}) {
  const output = data ?? body.replaceAll(" ", marker);
  const result = {output, exit_code: 0, ...flags};
  const promise = Promise.resolve(result);
  const shown = [];
  const ctx = {
    tools: {exec_command: () => promise, web__run: async () => "page"},
    text: v => shown.push(v),
    store: (k, v) => memory.set(k, structuredClone(v)), load: k => structuredClone(memory.get(k))
  };
  vm.runInNewContext(preload(skips, budget, style).toString(), ctx);
  const first = ctx.tools.exec_command({cmd: command});
  assert.equal(first, promise);
  const raw = await first;
  if (twice) await ctx.tools.exec_command({cmd: command});
  if (web) await ctx.tools.web__run({});
  const value = transform(raw.output.replaceAll(marker, " "));
  ctx.text(value);
  assert.equal(raw, result);
  assert.equal(raw.output, output);
  assert.equal(shown.length, 1);
  return {out: shown[0], value, api: ctx.tuh, memory};
}
async function skip(options) {
  const {out, value, memory} = await display(options);
  assert.equal(out, value);
  assert.equal(memory.size, 0);
}
(async () => {
  const original = await display({style: 1, command: "cat sample", data: source});
  for (const style of [11, 12]) {
    for (const marker of ["~", "^", "_"]) {
      const options = {style, marker, command: 'cat sample | /usr/bin/tr " " "' + marker + '"'};
      const {out, api, memory} = await display(options);
      assert.match(out, /^\[read ?1/);
      assert.match(out, /\[tuh:L301-\d+ w6 tab\]/);
      assert.equal(api.recall(1), source);
      assert.equal(api.canonical(out), original.api.canonical(original.out));
      assert.equal(api.view(1), original.api.view(1));
      const second = await display({...options, memory});
      assert.match(second.out, /\[(?:src|\+?r)1:/);
      assert.equal(second.api.recall(2), source);
      assert.equal(second.api.recall(1), source);
    }
  }
  for (const style of [0, 1, 2, 3, 10, 13, "11", true]) await skip({style});
  for (const command of ["cat sample", "cat sample | tr 'x' '~'", pipe + " | cat",
                          "# token-use-harness:raw\n" + pipe,
                          ...skips.map(tool => "/usr/bin/" + tool + " a | tr ' ' '~'")])
    await skip({command});
  for (const flags of [{exit_code: 1}, {timed_out: true}, {interrupted: true}, {session_id: 10}])
    await skip({flags});
  for (const options of [
    {budget: 20}, {twice: true}, {web: true}, {body: source.slice(0, 120)},
    {transform: s => s.replace("queue", "other")}, {transform: s => s.slice(0, -1)},
    {data: source.replaceAll(" ", "~").replace("~", " ")},
    {body: "[tuh:lines 1-40 width 6 tab]\n" + source}, {body: "[read7]\n" + source},
    {body: JSON.stringify({source}, null, 2)}, {body: "diff --git a b\n" + source},
    {body: "Warning: truncated output\n" + source}
  ]) await skip(options);
  const converted = source.replaceAll(" ", "~");
  const mixed = await display({data: "standalone literal message\n" + converted});
  assert.match(mixed.out, /^\[read ?1/);
  assert.equal(mixed.api.recall(1), mixed.value);
  assert.equal(typeof mixed.api.definition, "function");
  for (const header of ["a message\n".repeat(9), "x ".repeat(257)+"\n", "ambiguous ~ here\n"])
    await skip({data:header+converted});
  const warning = "Warning: truncated output (original token count: 9876)\nTotal output lines: 800\n\n";
  const clipped = await display({data: warning + source.replaceAll(" ", "~") + "\n…77 tokens truncated…"});
  assert.ok(clipped.out.includes(warning) && clipped.out.includes("…77 tokens truncated…"));
  assert.equal(clipped.api.recall(1), clipped.value);
  console.log("Restored spaces, calibrated numbering, exclusions, clipping and exact recall passed");
})().catch(e => {console.error(e); process.exitCode = 1;});
