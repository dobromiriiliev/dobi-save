// Synthetic cells only. No installation, child processes or network.
"use strict";
const assert = require("node:assert/strict");
const vm = require("node:vm");
const { preload, prepare, varint } = require("../token_harness/bridge.cjs");

function frame(...parts) {
  const b = Buffer.concat([Buffer.alloc(5), ...parts]);
  b.writeUInt32BE(b.length - 5, 1);
  return b;
}

function source(bytes) {
  return Buffer.concat([Buffer.of(34), varint(bytes.length), bytes]);
}

const original = Buffer.from("text('Code Mode 🌿');");
const before = Buffer.of(10, 1, 97, 17, 1, 2, 3, 4, 5, 6, 7, 8);
const after = Buffer.of(56, 100, 74, 1, 65, 85, 1, 2, 3, 4);
const valid = frame(before, source(original), after);
const prefix = preload(["skip-tool"], 100);
assert.deepEqual(prepare(valid, n => preload(["skip-tool"], n)),
  frame(before, source(Buffer.concat([prefix, original])), after));
const compressed = Buffer.from(valid);
compressed[0] = 1;
for (const unknown of [
  Buffer.alloc(0), compressed, valid.subarray(0, 13), frame(after),
  frame(source(Buffer.alloc(0))), frame(source(Buffer.from("#!node\n"))),
  frame(source(original), source(original)), frame(Buffer.of(34, 255)),
  frame(source(original), Buffer.of(0)), frame(Buffer.of(32, 1)),
  frame(source(original), Buffer.of(67)), frame(source(original), Buffer.of(58, 0))
]) assert.equal(prepare(unknown, prefix), unknown);

const body = Array.from({length:100}, (_, i) => "row #" + i + " sample").join("\n");
const changed = body.replace("row #56", "WARNING changed 56");
function cell(mem, result, budget = 10000) {
  const calls = [], prints = [];
  const promise = Promise.resolve(result);
  const ctx = {
    tools: {exec_command(args) { calls.push(args); return promise; }},
    load: key => structuredClone(mem.get(key)),
    store: (key,value) => mem.set(key, structuredClone(value)),
    text: value => { prints.push(value); }
  };
  vm.runInNewContext(preload(["skip-tool"], budget).toString(), ctx);
  return {ctx, prints, calls, promise};
}

async function read(mem, result, cmd = "cat file", budget, prior) {
  const {ctx, prints, calls, promise} = cell(mem, result, budget);
  for (const value of prior || []) ctx.text(value);
  const args = {cmd};
  const p = ctx.tools.exec_command(args);
  assert.equal(p, promise);
  const item = await p;
  assert.equal(item, result);
  ctx.text(item.output);
  assert.deepEqual(calls, [args]);
  assert.deepEqual(prints.slice(0,-1),prior||[]);
  return {out:prints.at(-1), ctx};
}

(async () => {
  const mem = new Map();
  const r = {exit_code:0, output:body};
  const a = await read(mem, r, undefined, undefined, ["earlier text"]);
  assert.equal(a.out, "[tuh:read 1]\n" + body);
  const b = await read(mem, {...r,output:changed});
  assert.match(b.out, /\[r1:1-56\]\nWARNING changed 56 sample/);
  assert.equal(b.ctx.tuh.recall(2), changed);
  assert.equal(b.ctx.tuh.view(1), body);
  assert.equal(b.ctx.tuh.source(2,57), "WARNING changed 56 sample");
  assert.equal(b.ctx.tuh.sourceSlice(2,57,1,7), "WARNING");
  assert.equal(b.ctx.tuh.slice(1,1,1,5), body.slice(0,5));
  assert.equal((await read(new Map(), r)).out, a.out);
  for (const extra of [
    {exit_code:1},{session_id:0},{timed_out:true},{interrupted:true},
    {output:"[tuh:read 1]\n"+body},{output:"\0".repeat(100)+body},
    {output:JSON.stringify({body})},{output:"diff --git a b\n"+body}
  ]) {
    const x = {...r,...extra};
    assert.equal((await read(mem,x)).out,x.output);
  }
  for (const cmd of ["cat file # token-use-harness:raw","/bin/skip-tool file"]) {
    assert.equal((await read(mem,r,cmd)).out,body);
  }
  assert.equal((await read(mem,r,undefined,50)).out,body);
  assert.equal((await read(mem,r,undefined,500,["🍎".repeat(250)])).out,body);
  const {ctx,prints} = cell(mem,r);
  const result = await ctx.tools.exec_command({cmd:"cat foo"});
  ctx.text(result.output.slice(0,-1));
  ctx.text(result);
  await ctx.tools.exec_command({cmd:"cat bar"});
  ctx.text(body);
  assert.deepEqual(prints,[body.slice(0,-1), r, body]);
  assert.throws(()=>ctx.tuh.recall(3),/unavailable/);
  ctx.tuh.clear();
  assert.throws(()=>ctx.tuh.recall(1),/unavailable/);
  assert.equal((await read(mem,r)).out, a.out);
  // Number ranges and same-display references only affect the final print.
  const repeated = body.replaceAll("\n", "\r\n") + "\r\n";
  const numbered = Array.from({length:70}, (_,i) => (1000+i) + ":x " + i).join("\r\n");
  const source = repeated + "WARNING visible\r\n" + repeated + numbered;
  const target = {...r, output:source};
  const fresh = new Map();
  const compact = await read(fresh, target);
  assert(compact.out.includes("[tuh:lines 1000-1069 width 0 :]"));
  assert(compact.out.includes("[here:"));
  assert(compact.out.includes("WARNING visible\r\n"));
  assert.equal(target.output, source);
  assert.equal(compact.ctx.tuh.recall(1), source);
  assert.equal((await read(fresh, target, "cat file # token-use-harness:raw")).out, source);
  assert.equal((await read(fresh, target, "/bin/skip-tool file")).out, source);
  assert.equal((await read(fresh, {...target, output:compact.out})).out, compact.out);
  // A balanced data stream stays raw even with braces and escapes in strings.
  const doc = JSON.stringify({body, name: "a ] }", list: [true, false, null]}, null, 2);
  for (const output of [doc, doc + "\n" + doc, JSON.stringify([body, true, false, null])]) {
    assert.equal((await read(fresh, {exit_code:0, output})).out, output);
  }
  const listing = Array.from({length:42}, (_,i) => "worker " + i + " rate " + (i+2)).join("\n");
  const mix = {exit_code:0, output:'{"flag":true}\n' + listing};
  const state = new Map();
  const mixed = await read(state, mix);
  assert(mixed.out.includes("[tuh:rows 42] worker # rate #"));
  assert.equal(mixed.ctx.tuh.rows(1,3,4), "worker 0 rate 2\nworker 1 rate 3");
  assert.equal(mixed.ctx.tuh.recall(1), mix.output);
  const again = await read(state, mix);
  assert(again.out.includes("[src1:1-43]"));
  assert.equal(again.ctx.tuh.source(1,1,43), mix.output);
  assert.equal((await read(state, mix, "cat x # token-use-harness:raw")).out, mix.output);
  assert.equal((await read(state, mix, "skip-tool x")).out, mix.output);
  vm.runInNewContext(preload([]).toString(), {});
  console.log("Automatic Code Mode display and gRPC frame checks passed");
})().catch(error => { console.error(error); process.exitCode=1; });
