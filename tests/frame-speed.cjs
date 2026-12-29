"use strict";
const assert = require("node:assert/strict");
const {Writable} = require("node:stream");
const {pipeline} = require("node:stream/promises");
const {prepare,prepareParts,transform,varint} = require("../token_harness/bridge.cjs");

function frame(payload) {
  const h = Buffer.alloc(5);
  h.writeUInt32BE(payload.length, 1);
  return Buffer.concat([h,payload]);
}
function request(source) {
  return frame(Buffer.concat([Buffer.from([8,1,34]),varint(source.length),source,
    Buffer.from([56,42,77,1,2,3,4])]));
}
async function relay(chunks,prefix) {
  const seen = [];
  await pipeline(chunks,transform(prefix),new Writable({
    highWaterMark:1,
    write(chunk,enc,done) { seen.push(chunk); setImmediate(done); }
  }));
  return seen;
}
(async () => {
  const head = Buffer.alloc(3*1024*1024,65), tail = Buffer.from("!\n");
  const prefix = n => ({parts:[head,Buffer.from(String(n)),tail],length:head.length+4});
  const source = Buffer.from("text('β')");
  const buf = request(source), copy = Buffer.from(buf);
  const ref = request(Buffer.concat([head,Buffer.from("42"),tail,source]));
  assert(prepare(buf,prefix).equals(ref));
  const parts = prepareParts(buf,prefix);
  assert(parts.includes(head) && parts.includes(tail));
  assert(Buffer.concat(parts).equals(ref));
  assert(buf.equals(copy));
  for (const input of [[buf],Array.from(buf,b => Buffer.from([b]))]) {
    const out = await relay(input,prefix);
    assert(out.includes(head) && out.includes(tail));
    assert(Buffer.concat(out).equals(ref));
  }
  for (const n of [1,127,128,16383,16384]) {
    const text = Buffer.alloc(n,65), extra = Buffer.from("abc");
    assert(prepare(request(text),extra).equals(request(Buffer.concat([extra,text]))));
  }
  const compressed = Buffer.from(buf);
  compressed[0] = 1;
  for (const bad of [Buffer.alloc(0),compressed,buf.subarray(0,4),buf.subarray(0,-1),
    request(Buffer.from("#!")),Buffer.concat([buf,buf]),frame(Buffer.from([34,127,1])),
    frame(Buffer.from([34,1,65,34,1,66])),frame(Buffer.from([34,1,65,8,128]))]) {
    assert.equal(prepare(bad,prefix),bad);
    assert(Buffer.concat(await relay([bad],prefix)).equals(bad));
  }
  const large = request(Buffer.alloc(16*1024*1024,65));
  const overflow = [large.subarray(0,10),large.subarray(10,16*1024*1024),
    large.subarray(16*1024*1024,-1),large.subarray(-1)];
  assert(Buffer.concat(await relay(overflow,prefix)).equals(large));
  const count = 100;
  function elapsed(fn) {
    const start = performance.now();
    for (let i=0; i<count; ++i) fn(buf,prefix);
    return (performance.now()-start).toFixed(2);
  }
  console.log("Frame parity passed. 100 × 3 MiB contiguous",elapsed(prepare),
    "ms, scatter/gather preparation",elapsed(prepareParts),"ms");
})().catch(err => { console.error(err); process.exitCode=1; });
