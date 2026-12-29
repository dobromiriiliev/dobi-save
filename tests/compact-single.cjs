"use strict";
const assert = require("node:assert/strict");
const createDisplay = require("../token_harness/display.js");
let saved, shown;
const show = createDisplay({
  load: () => saved,
  store: (_, value) => { saved = value; },
  text: value => { shown = value; }
}, "single", {style:11, adaptive:true, count:s=>s.length});
const prefix = "project/long/path/to/another/directory/with/repeated/text/";
// Vary separators so this fixture exercises the dictionary even with field packing.
const raw = ["alpha","bravo-x","charlie.txt","delta/ok"].map(x=>prefix+x).join("\n");
function check(body,id) {
  show("cat example",{output:body,exit_code:0});
  assert.equal(show.recall(id),body);
  assert.equal(show.canonical(shown),"[tuh:read "+id+"]\n"+show.view(id));
  assert.ok(shown.length<body.length);
}
check(raw,1);
assert.match(shown,/^\[read1 dict1\]/);
assert.equal(show.definition(1,"A"),prefix);
check(raw,2);
assert.match(shown,/\[\+r1:2-5\]/);
const other = raw.replace("alpha","zebra")+"\nWARNING "+prefix;
check(other,3);
assert.ok(shown.endsWith("WARNING "+prefix));
console.log("single dictionary and subsequent recall OK");
