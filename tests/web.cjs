// Synthetic, offline Code Mode web results. No requests or host storage.
"use strict";
const assert = require("node:assert/strict");
const vm = require("node:vm");
const {preload} = require("../token_harness/bridge.cjs");
const header = "\ue200cite\ue202turn5view0\ue201 [wordlim: 200] Crawled: today; Content type: application/pdf; Source: open(...); Total lines: 320";
const intro = "Reference (https://example.org)\n" + header + "\n";
const rows = (n, first = 0, page = "") => Array.from({length:n}, (_, i) =>
  "L" + (i + first) + page + ": " + (i % 3 ? "  ✨: άβ | data " + i : "")).join("\n");
const html = intro + rows(10);
const pdf = intro + rows(6, 7, "@P4");
const mixed = html + "\n" + rows(14,25) + "\n\n" + pdf + "\n" + rows(7,13,"@P5") + "\n";
const params = Object.freeze({open: [{ref_id:"turn5view0"}]});
async function render(value, {skip=[], budget=50000, variant=""}={}) {
  const calls = [], prints = [];
  let storage = 0;
  const promise = Promise.resolve(value);
  const ctx = {
    tools: {web__run(...args) {calls.push(args); return promise;},
      exec_command: () => Promise.resolve({exit_code:0, output:"ok"})},
    load() {storage++;}, store() {storage++;},
    text: (...args) => prints.push(args)
  };
  vm.runInNewContext(preload(skip, budget).toString(), ctx);
  const request = ctx.tools.web__run(params);
  assert.equal(promise, request);
  if (variant === "reject") {
    await assert.rejects(request, /offline/);
    ctx.text(html);
    assert.deepEqual(prints, [[html]]);
    return;
  }
  const result = await request;
  assert.equal(result, value);
  if (variant === "multiple") await ctx.tools.web__run(params);
  if (variant === "mixed") await ctx.tools.exec_command({cmd:"echo ok"});
  if (variant === "slice") ctx.text(result.slice(0,-1));
  else if (variant === "raw") ctx.tuh.rawText(result);
  else if (variant === "extra") ctx.text(result, 42);
  else ctx.text(result);
  assert.equal(storage,0);
  assert.equal(calls.length, variant === "multiple" ? 2 : 1);
  for (const args of calls) {
    assert.equal(args.length,1);
    assert.equal(args[0],params);
  }
  assert.equal(prints.length, 1);
  if (variant === "extra") assert.equal(prints[0][1],42);
  return {out:prints[0][0], restore:ctx.tuh.restoreWeb};
}

(async () => {
  const {out,restore} = await render(mixed);
  assert(out.length < mixed.length);
  assert(out.startsWith(intro + "[tuh:web L0-9]\n| \n|   ✨: άβ | data 1"));
  assert(out.includes("[tuh:web L25-38]"));
  assert(out.includes(intro + "[tuh:web L7-12@P4]"));
  assert(out.includes("[tuh:web L13-19@P5]"));
  assert.equal(restore(out),mixed);
  const tricky = intro + rows(100) + "\nL100: \x02pdf\n" + rows(16,101);
  const folded = (await render(tricky)).out;
  assert(folded.includes("[tuh:web L0-95]"));
  assert(folded.includes("\nL100: \x02pdf\n[tuh:web L101-116]"));
  assert.equal(restore(folded),tricky);
  const badHeader = intro.replace("view0","search0");
  for (const value of [badHeader+rows(30),intro+rows(9),intro+rows(5,3,"@P0"),
    intro+rows(10,999999991),intro+rows(11,9).replace("L14:","L014:"),
    mixed+"\r",mixed+"\0",mixed+"[tuh:read 1]",mixed+"…10 tokens truncated…",
    mixed+"x".repeat(65536),mixed+"\n".repeat(8192),{text:mixed}]) {
    assert.equal((await render(value)).out,value);
  }
  for (const opts of [{budget:20},{skip:["web__run"]},{variant:"multiple"},
    {variant:"mixed"},{variant:"raw"},{variant:"extra"}]) {
    assert.equal((await render(mixed,opts)).out,mixed);
  }
  assert.equal((await render(mixed,{variant:"slice"})).out,mixed.slice(0,-1));
  await render(Promise.reject(Error("offline")),{variant:"reject"});
  for (const invalid of ["[tuh:web L5-3]", "[tuh:web L1-97]",
    "[tuh:web L1-10]\n| incomplete", "[tuh:web L2-3]\n| ok\nmissing"]) {
    assert.throws(()=>restore(invalid));
  }
  console.log("Web display, restoration and passthrough checks passed.");
})().catch(e => { console.error(e); process.exitCode = 1; });
