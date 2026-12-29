"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs"), path = require("node:path");
const file = require.resolve("../token_harness/bridge.cjs");
const mod = {};
new Function("require","module","__dirname",fs.readFileSync(file,"utf8")+
  "\nmodule.exports.budgetPrefix=budgetPrefix;")(require,mod,path.dirname(file));
const {budgetPrefix,preload} = mod.exports;
const skip = ["lens-read","token-lens","read-excerpts"];
for (const mode of ["compact","adaptive"]) {
  process.env.DOBI_SAVE_DISPLAY = mode;
  const prefix = budgetPrefix(skip,11);
  for (const b of [0,8192,10000,123456]) {
    const p = prefix(b), ref = preload(skip,b,11);
    assert.equal(p.length,ref.length);
    assert.ok((p.parts ? Buffer.concat(p.parts) : p).equals(ref));
  }
}
const s = preload([],10000,11,true).toString();
if (s.includes("function makeCounter")) {
  const ctx = {};
  require("node:vm").runInNewContext(s.replace("function size(word) {",
    "globalThis.testRank=rank;function size(word) {"),ctx);
  const dir = process.env.TIKTOKEN_CACHE_DIR || process.env.DATA_GYM_CACHE_DIR ||
    path.join(require("node:os").tmpdir(),"data-gym-cache");
  const data = fs.readFileSync(path.join(dir,"fb374d419588a4632f3f557e76b4b70aebbca790"),"utf8");
  const ranks = new Map();
  for (const row of data.trim().split("\n")) {
    const [key,n] = row.split(" ");
    const bytes = Buffer.from(key,"base64").toString("latin1");
    ranks.set(bytes,bytes.length===1 ? Infinity : Number(n));
  }
  assert.equal(ranks.size,199998);
  for (const [key,n] of ranks) {
    assert.equal(ctx.testRank(key),n);
    assert.equal(ctx.testRank(key+"\x00"),ranks.get(key+"\x00") ?? Infinity);
  }
  console.log("Verified 199998 entries and modified keys");
}
console.log("Budget prefix parity passed");
