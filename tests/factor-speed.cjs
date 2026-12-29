"use strict";
const fs = require("node:fs");
const assert = require("node:assert/strict");
const source = fs.readFileSync(require.resolve("../token_harness/display.js"), "utf8")
  .replace("return show;", "return {collect, sortedWindows};");
const {collect,sortedWindows} = new Function("module",source +
  "\nreturn createDisplay({}, 'history');")({});
function check(rows) {
  const sorted = sortedWindows(rows, []);
  const sliced = sorted.map(s => s.slice(0,64));
  const expected = Array.from(collect(sliced,true));
  assert.deepEqual(Array.from(collect(sorted.slice(),true)),expected);
  collect(sorted,false);
  assert.deepEqual(Array.from(collect(sorted,true)),expected);
}
check([]);
for (let n = 60; n < 69; n++) {
  const head = " value = " + "x".repeat(n-13) + " 123";
  check(["45.67", "45.68", "45.67", "4", "5", "5", "💻", "💡", ""].map(s => head+s));
}
check(Array.from({length:650},(_,i) => " parameterName_" + "x".repeat(i%270) +
  " = 00123" + i%23 + " / nested:field".repeat(5)));
console.log("Shared prefix voting matches truncated windows");
