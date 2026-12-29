"use strict";
const assert = require("node:assert/strict");
const {preload} = require("../token_harness/bridge.cjs");
const src = preload([],10000,11,true).toString()
  .replace("automatic(global,", "global.count = ((...args) => args.at(-1))(global,");
const counter = code => {const g={}; new Function("globalThis",code)(g);return g.count;};
const fast = counter(src);
if (!fast) {
  console.log("ASCII count tests require the local rank cache");
  return;
}
const slow = counter(src.replace("? unicode : ascii;", "? unicode : unicode;"));
let seed = 3;
for (let i=0;i<2000;i++) {
  const text=Array.from({length:1+i%120},()=>String.fromCharCode(
    ((seed=(Math.imul(seed,1664525)+1013904223)>>>0)>>>16)&127)).join("");
  const input=text+" don't 1234567 I'll  HALFtime\r\n"+(i%4===0?"β":"");
  assert.equal(fast(input),slow(input));
}
console.log("2,000 mixed ASCII, Unicode and numeric counts agree");
