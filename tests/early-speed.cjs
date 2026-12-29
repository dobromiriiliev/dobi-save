"use strict";
const assert = require("node:assert/strict");
const vm = require("node:vm");
const {preload} = require("../token_harness/bridge.cjs");
const source = preload([],10000,11,true).toString();
const ctx = {visits:0};
vm.runInNewContext(source.replace("automatic(global,",
  "global.count = ((...args) => args.at(-1))(global,")
  .replace("function size(word) {","function size(word) { globalThis.visits++;")
  .replace("})(globalThis);", "global.scans=boundedCounts; global.display=createDisplay;})(globalThis);"),ctx);
const {count, scans, display} = ctx;
function show(counter, rows) {
  const out = [], mem = new Map();
  const run = display({load:k=>mem.get(k),store:(k,v)=>mem.set(k,v),
    text:s=>out.push(s)}, "test", {count:counter,style:11,adaptive:true});
  for (const output of rows) run("cat sample",{output,exit_code:0});
  return [out,JSON.stringify([...mem.values()].map(({reads})=>reads))];
}
const raw = "exact baseline and candidate count\n".repeat(80);
let calls = 0, invalid = false;
const tie = function(value) {
  calls++;
  if (arguments.length !== 1 || this.count !== tie || typeof value !== "string") invalid = true;
  return 1;
};
assert.deepEqual(show(tie,[raw])[0],[raw]);
assert.ok(calls > 1 && !invalid);
assert.equal(typeof show(null,[raw])[0][0],"string");
if (count === null) {
  console.log("External and null counters OK. No local vocabulary for early stop tests.");
} else {
  const scan = scans.get(count);
  const s = "first" + " second".repeat(200);
  assert.equal(scan(s,1),Infinity);
  assert.equal(ctx.visits,1);
  assert.equal(count(s),201);
  const visits = ctx.visits;
  assert.equal(scan(s,1),201);
  assert.equal(ctx.visits,visits);
  assert.equal(scan("test",1),1);
  assert.equal(scan("",0),0);
  for (const prefix of ["x\n","x\n"+"a b c\n".repeat(500)]) {
    for (const tail of ["\ud800","\udc00","a".repeat(2049),"é".repeat(1025),"好".repeat(683)]) {
      const problem = tail.length === 1 ? /URI malformed/ : /oversized piece/;
      assert.throws(()=>scan(prefix+tail,1),problem);
      assert.throws(()=>count(prefix+tail),problem);
      assert.equal(count("123456"),2);
    }
    for (const tail of ["a".repeat(2048),"好".repeat(682),"🧪".repeat(512)]) {
      assert.equal(scan(prefix+tail,1),Infinity);
      assert.ok(count(prefix+tail)>1);
    }
  }
  const rows = [raw,raw, "progress 🧪 Привет\r\n".repeat(20),
    Array.from({length:90},(_,i)=>"progress item "+i+" done in "+(i+5)+" seconds").join("\n"),
    "start\n"+"end\n".repeat(60)+"x".repeat(2049), raw+"\ud800"];
  assert.deepEqual(show(count,rows),show(s=>count(s),rows));
  console.log("Early stops, cache, failure tails, external counts and display parity OK");
}
