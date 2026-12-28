"use strict";
const vm = require("node:vm");
const assert = require("node:assert/strict");
const {preload} = require("../token_harness/bridge.cjs");

async function run(style, body, cmd = "cat file", mem = new Map(), budget = 8192) {
  const result = {output: body, exit_code:0};
  const shown = [];
  const ctx = {
    tools:{exec_command:async () => result}, text:x=>shown.push(x),
    store:(k,v)=>mem.set(k, structuredClone(v)), load:k=>structuredClone(mem.get(k))
  };
  vm.runInNewContext(preload(["read-excerpts"], budget, style).toString(), ctx);
  const r = await ctx.tools.exec_command({cmd});
  assert.equal(r, result);
  assert.equal(r.output, body);
  ctx.text(r.output);
  assert.equal(shown.length,1);
  return {out:shown[0], api:ctx.tuh};
}
(async () => {
  const body = Array.from({length:100}, (_,i) => "row #" + i + " sample").join("\n");
  const source = Array.from({length:45}, (_,i) =>
    String.fromCharCode(65+i%26) + i + " package/compilation/incremental/scheduler/primary/" + String.fromCharCode(65+i%21) +
    " <run:dispatch queue paused for warmup in this environment> " + (3*i)).join("\n");
  const base = await run(0, source);
  assert.match(base.out, /^\[tuh:read 1\]\n\[tuh:dict /);
  for (const style of [1,2]) {
    const plain = await run(style, body);
    assert.equal(plain.out, (style===1?"[read1]":"[read 1]")+"\n"+body);
    const mem = new Map();
    const {out, api} = await run(style, source, "cat source", mem);
    assert.equal(api.canonical(out), base.out);
    assert.equal(api.canonical(base.out), base.out);
    assert.equal(api.view(1), base.api.view(1));
    assert.equal(api.recall(1),source);
    assert.equal(api.source(1,2),source.split("\n")[1]);
    const next = await run(0, source, "cat source", mem);
    assert.match(next.out, /\[(?:src|\+?r)1:/);
    assert.equal(next.api.recall(2),source);
    assert.equal((await run(style,out)).out, out);
    for (const cmd of ["read-excerpts a b", "cat input # token-use-harness:raw"])
      assert.equal((await run(style,source,cmd)).out,source);
    assert.equal((await run(style,source,"cat input",new Map(),50)).out,source);
  }
  for (const invalid of [true, {}, "1", "2);throw Error()", -1, 3])
    assert.equal((await run(invalid,source)).out,base.out);
  console.log("Calibrated labels, raw output, canonical form and mixed-history recall passed");
})().catch(e=>{console.error(e);process.exitCode=1;});
