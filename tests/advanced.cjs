"use strict";
const assert = require("node:assert/strict");
const createDisplay = require("../token_harness/display.js");

function setup(style, scope = "one", storage = new Map()) {
  let shown;
  const show = createDisplay({
    load: k => structuredClone(storage.get(k)),
    store: (k,v) => storage.set(k,structuredClone(v)),
    text: v => {shown = v;}
  }, scope, {style});
  const print = output => {
    show("cat synthetic", {output, exit_code: 0});
    return shown;
  };
  return {show, print, storage};
}

const body = j => Array.from({length:42}, (_,i) =>
  String.fromCharCode(65+(j*6+i)%26)+(j*350+i)+" package/compilation/incremental/scheduler/primary/"+
  String.fromCharCode(65+(i+j*7)%21)+" <run:dispatch queue paused for warmup in this environment> "+(3*i+137*j)
).join("\n");
for (const style of [11,12]) {
  const {show, print, storage} = setup(style);
  const first = print(body(0));
  assert.match(first, /dict ?2\]/);
  const second = print(body(1));
  assert.match(second, /\[d1:A\]/);
  assert.ok(first.includes(show.definition(1,"B")));
  assert.equal(show.canonical(second), "[tuh:read 2]\n"+show.view(2));
  assert.equal(show.recall(2), body(1));
  assert.throws(() => show.canonical(second.replace("[d1:A]", "[d2:A]")));
  assert.throws(() => show.canonical(second.replace("[d1:A]", "[d1:B]")));
  assert.throws(() => show.definition(1,"Q"));
  assert.throws(() => show.definition(1,"P"));
  assert.doesNotMatch(setup(style,"two",storage).print(body(2)), /\[d1:/);
  const reserved = "[d1:A]\n" + body(3);
  assert.equal(print(reserved),reserved);
  show.clear();
  assert.throws(() => show.canonical(second));
}
const legacy = setup(1);
legacy.print(body(0));
assert.doesNotMatch(legacy.print(body(1)), /\[d1:/);
const lines = Array.from({length:12},(_,j) =>
  "part " + (j*71) + ": "+("word"+j+" ").repeat(8)).join("\n");
const blank = setup(11);
blank.print("\n"+lines);
const second = blank.print("\n"+lines+"\nnew ending");
assert.match(second, /\[(?:src|\+?r)1:1-13\]/);
assert.equal(blank.show.recall(2),"\n"+lines+"\nnew ending");
const common = setup(11);
const x = "same";
const prefix = Array.from({length:50},(_,i)=>x+"\n"+String(i)).join("\n");
common.print(prefix+"\n"+x+"\n"+lines);
const result = common.print(x+"\n"+lines+"\nERROR preserve this");
assert.match(result, /\[(?:src|\+?r)1:101-113\]/);
assert.ok(result.includes("ERROR preserve this"));
assert.equal(common.show.recall(2),x+"\n"+lines+"\nERROR preserve this");
console.log("Shared definitions, exact recovery, blank and saturated starts passed");
