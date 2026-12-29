"use strict";
const assert = require("node:assert/strict");
const vm = require("node:vm");
const {randomUUID} = require("node:crypto");
const {prepare, preload, sessionPrefix, varint} = require("../token_harness/bridge.cjs");

const skip = ["token-lens"], style = 1;
const cell = Buffer.from('tools.exec_command({cmd:"cat sample"}).then(r => text(r.output))');
const raw = "世界\n".repeat(60);
function frame(ids, budget = 8192, source = cell) {
  const payload = Buffer.concat([
    ...ids.map(id => Buffer.concat([Buffer.from([10]), varint(id.length), Buffer.from(id)])),
    Buffer.from([34]), varint(source.length), source, Buffer.from([56]), varint(budget)
  ]);
  const header = Buffer.alloc(5);
  header.writeUInt32BE(payload.length, 1);
  return Buffer.concat([header, payload]);
}

// Decode only the rewritten source. Rebuilding the frame verifies every
// protobuf field, including the source length and the trailing budget.
function script(prefix, ids, budget = 8192) {
  const buf = prepare(frame(ids, budget), prefix);
  let pos = 6 + ids.reduce((n,id) => n + 2 + id.length, 0);
  while (buf[pos++] & 128) {}
  const source = buf.subarray(pos, buf.length - 1 - varint(budget).length);
  assert(buf.equals(frame(ids, budget, source)));
  assert(source.subarray(-cell.length).equals(cell));
  return source;
}

async function run(source, memory = new Map()) {
  const printed = [];
  const ctx = {
    tools: {exec_command: async () => ({exit_code: 0, output: raw})},
    text: s => printed.push(s),
    load: k => structuredClone(memory.get(k)),
    store: (k,v) => memory.set(k, structuredClone(v))
  };
  await vm.runInNewContext(source.toString(), ctx);
  assert(ctx.tuh);
  assert.equal(printed.length, 1);
  return printed[0];
}

(async () => {
  process.env.DOBI_SAVE_DISPLAY = "adaptive";
  delete process.env.DOBI_SAVE_SESSION_RANKS;
  const prefix = sessionPrefix(skip, style);
  const ordinary = Buffer.concat([preload(skip,8192,style,true), cell]);
  const a = randomUUID(), b = randomUUID();
  const invalid = frame([a]).subarray(0,-1);
  invalid.writeUInt32BE(invalid.length - 5,1); // Truncated budget after valid UUID and source.
  assert.equal(prepare(invalid,prefix),invalid);
  for (const ids of [[], ["x".repeat(36)], [a,a], [a,b]]) {
    assert(script(prefix,ids).equals(ordinary));
  }
  if (!ordinary.includes("function makeCounter")) {
    assert(script(prefix,[a]).equals(ordinary));
    console.log("No verified rank file, checked ordinary prefix fallback only");
    return;
  }

  const cold = script(prefix,[a]), warm = script(prefix,[a]);
  assert(warm.length < cold.length / 2);
  const memory = new Map(), baseline = new Map();
  const expected = await run(ordinary,baseline);
  assert.equal(expected,"[tuh:repeat 60 times]\n世界\n[tuh:end]\n");
  assert.equal(await run(cold,memory),expected);
  assert.equal(await run(warm,memory),await run(ordinary,baseline));
  assert.equal(await run(script(prefix,[a],10),memory),raw);

  // Another session and a reconnected bridge must seed their own stores.
  for (const first of [script(prefix,[b]), script(sessionPrefix(skip,style),[a])]) {
    assert.equal(await run(first),expected);
  }
  const missing = new Map();
  assert.equal(await run(warm,missing),raw);
  assert.equal(missing.size,0);
  const corrupt = new Map(memory);
  let damaged = 0;
  for (const [key,value] of memory) {
    if (Array.isArray(value)) {
      corrupt.set(key,value.map(s => s + "!"));
      damaged++;
    }
  }
  assert(damaged > 0);
  const before = new Map(corrupt);
  assert.equal(await run(warm,corrupt),raw);
  assert.deepEqual(corrupt,before);
  process.env.DOBI_SAVE_SESSION_RANKS = "off";
  assert(script(sessionPrefix(skip,style),[a]).equals(ordinary));
  console.log("Session rank framing, adaptive parity, isolation and fallback passed");
})().catch(err => { console.error(err); process.exitCode = 1; });
