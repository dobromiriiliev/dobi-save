"use strict";
const assert = require("node:assert/strict");
const createDisplay = require("../token_harness/display.js");
const data = new Map();
let shown = "";
const io = {
  load: key => data.get(key),
  store: (key, value) => data.set(key, JSON.parse(JSON.stringify(value))),
  text: value => { shown = value; }
};
const make = (scope = "one", binaryPreview = false) =>
  createDisplay(io, scope, {skip: ["log-slicer"], binaryPreview});
const cmd = "cat demo";
const result = output => ({exit_code: 0, output});
const long = Array.from({length: 80}, (_, i) => " α " + i + " ready  ").join("\n") + "\n";
const altered = long.replace(" α 39 ready  ", " α 39 changed \nWARNING important");
const show = make();
show(cmd, result(long));
assert.equal(shown, "[tuh:read 1]\n" + long);
make()(cmd, result(altered));
assert.match(shown, /same read 1 lines 1-39/);
assert.match(shown, /same read 1 lines 41-81/);
assert.match(shown, / α 39 changed \nWARNING important/);
assert.equal(show.recall(2), altered);
assert.equal(show.view(1), long);
assert.equal(show.view(2), shown.slice(shown.indexOf("\n") + 1));
show(cmd, result(altered));
assert.match(shown, /WARNING important/);
assert.doesNotMatch(shown, /same read 2 /);
make("two")(cmd, result(long));
assert.equal(shown, "[tuh:read 1]\n" + long);

for (const output of [long + "\0", long + "\r", "short", "  [" + long, "{" + long,
  "diff --git " + long, "--- " + long, "[tuh:lines 1-3]\n" + long, "\x1b" + long,
  "Warning: truncated output " + long, "z".repeat(65537), "\n".repeat(8193)]) {
  show(cmd, result(output));
  assert.equal(shown, output);
}
for (const meta of [{exit_code: 2}, {exit_code: null}, {session_id: 8}, {timed_out: true}, {interrupted: true}]) {
  show(cmd, {...result(long), ...meta});
  assert.equal(shown, long);
}
for (const raw of ["cat demo # token-use-harness:raw", "cat demo | /bin/log-slicer", ""]) {
  show(raw, result(long));
  assert.equal(shown, long);
}
const header = "Warning: truncated output (original token count: 536)\nTotal output lines: 192\n\n";
const clip = header + long + "…23 tokens truncated…\n" + long;
show(cmd, result(clip));
assert.ok(shown.includes(header));
assert.ok(shown.includes("…23 tokens truncated…"));
assert.ok(shown.includes("[tuh:same read"));
assert.equal(show.recall(4), clip);

const binary = "plain\n" + "\0a".repeat(900) + "\n\0tail\nWARNING \0problem\nkeep\n";
show(cmd, result(binary));
assert.equal(shown, binary);
const preview = make("preview", true);
preview(cmd, result(binary));
assert.ok(shown.includes("omitted original lines 2-3, recall 1"));
assert.ok(shown.endsWith("WARNING \0problem\nkeep\n"));
assert.equal(preview.recall(1), binary);
preview(cmd, result(long));
assert.ok(!shown.includes("same read"));
preview.clear();
assert.throws(() => preview.recall(1), RangeError);

const evict = make("eviction");
for (let i = 0; i < 33; i++) evict(cmd, result(long + i));
assert.throws(() => evict.recall(1), RangeError);
assert.equal(evict.recall(33), long + 32);
for (let i = 0; i < 8; i++) evict(cmd, result(String(i).repeat(65000)));
assert.throws(() => evict.recall(33), RangeError);
const reads = data.get("tuh/display/v1/eviction").reads;
assert.ok(reads.reduce((n, r) => n + r.raw.length + (r.view || "").length, 0) <= 384 * 1024);
const failed = createDisplay({...io, store: () => { throw Error("full"); }}, "full");
failed(cmd, result(long));
assert.equal(shown, long);
const dropped = createDisplay({...io, text: () => { throw Error("discarded"); }}, "hidden");
assert.throws(() => dropped(cmd, result(long)), /discarded/);
assert.throws(() => dropped.recall(1), RangeError);
show.clear();
assert.throws(() => show.recall(1), RangeError);
console.log("Display checks passed.");
