"use strict";
const assert = require("node:assert/strict");
const vm = require("node:vm");
const {preload} = require("../token_harness/bridge.cjs");

// Capture the actual injected counter without exporting tokenizer internals.
function counter(budget, adaptive) {
  const source = preload([], budget, 11, adaptive).toString();
  const ctx = {};
  vm.runInNewContext(source.replace("automatic(global,",
    "global.count = ((...args) => args.at(-1))(global,"), ctx);
  return ctx.count;
}

assert.equal(counter(10000,false),null);
const count=counter(10000,true);
if (count===null) {
  assert.equal(counter(8192,true),null);
  console.log("Missing vocabulary fallback OK. Offline count tests require the o200k_base cache.");
} else {
  // Independent o200k_base counts from tiktoken.encode_ordinary.
  const cases = [
    ["",0], ["é",1], ["abc123🧪 好",6], ["%23 ftp://example.org/a/%20\n",10],
    ["\r\n",1], ["λ = Δ * 5\n",7], ["\0",1], ["進捗確認 完了",6], ["🙂💻🚀",5],
    ["e\u0301",2], ["𐐷罕見\tΩ",9], ["@@ -3 +4 @@\n",7], ["\x7f",1],
    ["短いテスト".repeat(16),64]
  ];
  for (const fn of [count,counter(8192,true)]) {
    for (const [s,n] of cases) assert.equal(fn(s),n);
    for (const [s,n] of cases) assert.equal(fn(s),n);
    for (let i=0;i<600;i++) assert.equal(fn(String(i)),1);
    for (let i=0;i<8;i++) assert.equal(fn("λ = Δ * 5\n".repeat(4000)+i),28001);
    assert.throws(()=>fn("x".repeat(2049)),/oversized piece/);
    assert.equal(fn("abc"),1);
    assert.throws(()=>fn("\udc00"),/URI malformed/);
    assert.equal(fn("123456"),2);
    for (const [s,n] of cases) assert.equal(fn(s),n);
  }
  console.log("Offline counts, repeated budgets, cache eviction and failed scans OK");
}
