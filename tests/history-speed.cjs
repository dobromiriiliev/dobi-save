"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");

// Exercise the slice matcher before any whole-display size comparisons.
// Expose the remaining budgets in the test only, without changing its API.
function matcher(path) {
  const code = fs.readFileSync(path,"utf8")
    .replace("return show;", "return slices;")
    .replace("return {save, shorten};",
      "return {save, shorten, stats: () => [scan,slots,edges.left,shifted.left]};");
  let filters = 0;
  class Screen extends Uint8Array {
    constructor(n) { super(n); if (n === 65536) filters++; }
  }
  const slices = new Function("module","Uint8Array",code +
    "\nreturn createDisplay({}, 'history');")({}, Screen);
  return {slices, filters: () => filters};
}
const current = matcher(require.resolve("../token_harness/display.js"));
const baseline = process.argv[2] && matcher(process.argv[2]);
function check(lines, rows) {
  function run({slices}) {
    const index = slices(lines);
    rows.forEach((row,j) => index.save(7,row,j,null,j === 0));
    return {views:lines.map(line => index.shorten(line)), budgets:index.stats()};
  }
  const result = run(current);
  if (baseline) assert.deepEqual(result,run(baseline));
  return result;
}

// Short rows still support both edges and charge every eligible history row.
for (let n = 25; n <= 30; n++) {
  const line = "!+-/".repeat(8).slice(0,n);
  for (const [row,start] of [[line+"?",1],["?"+line,2]]) {
    const {views,budgets} = check([line],[row]);
    assert.equal(views[0], n === 25 ? line : `[src7:1@${start}-${start+n-1}]`);
    assert.equal(budgets[0],1048576 - (n === 25 ? 0 : row.length));
  }
}
assert.equal(current.filters(),0);

// Rightmost minima repeat for a constant row. Each row contributes only
// its first offset and only the first twelve rows can consume a slot.
const repeated = "!".repeat(100);
const result = check([repeated],Array(16).fill(repeated));
assert.equal(current.filters(),1);
assert.equal(result.budgets[1],32768-12);
assert.equal(result.views[0],"[src7:1@1-100]");

let seed = 456;
const sample = n => Array.from({length:n},() =>
  String.fromCharCode(945+((seed=Math.imul(seed,16807)>>>0)%31))).join("");
for (const n of [31,32,128]) {
  const word = sample(n);
  const lines = Array.from({length:32},(_,i) => "~".repeat(i+1)+word+"?");
  const {views} = check(lines,["<"+word+">","|"+word+"|"]);
  assert.deepEqual(views,lines.map(line => line.replace(word,`[src7:1@2-${n+1}]`)));
}

// Duplicate misses must still consume the scan budget before older hits.
const word = sample(120), line = "👀"+word+"?";
const exhausted = check([line],[...Array(256).fill(".".repeat(4096)),"<"+word+">"]);
assert.equal(exhausted.budgets[0],0);
assert.equal(exhausted.views[0],line);

// Force collisions, the query index cap, and exhaustion of both the slot
// and comparison budgets. Compare visible offsets and work to a prior build
// when passed its display.js path.
const collision = "x"+".4".repeat(1000)+"?";
assert.equal(check([collision],["y"+"-8".repeat(1000)+"!"]).views[0],collision);
const large = sample(90000);
const capped = check(["?"+large+"!"],Array(12).fill("<"+large+">"));
assert.equal(capped.budgets[1],0);
const shifted = check(Array(1000).fill("?"+word+"!"),Array(12).fill("<"+word+">"));
assert(shifted.budgets[3] <= 0);
console.log("History edge, shifted candidate, collision and budget checks passed");
