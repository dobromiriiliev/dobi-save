// Synthetic display observations only. No shell, profiles or network.
"use strict";
const assert = require("node:assert/strict");
const vm = require("node:vm");
const createDisplay = require("../token_harness/display.js");
const { preload } = require("../token_harness/bridge.cjs");
const memory = new Map();
const io = {
  load: key => structuredClone(memory.get(key)),
  store: (key, value) => memory.set(key, structuredClone(value)),
  text() {}
};
const display = scope => createDisplay(io, scope, {binaryPreview: true});
const add = (show, output) => show("cat fixture", {exit_code: 0, output});
const show = display("automatic");
const raw = Array.from({length:1001}, (_, i) => "worker " + i + " returned").join("\n");
const rows = raw.split("\n");
for (const i of [0, 500, 1000]) rows[i] = "  ticket=" + i + " 🙂 approved only in staging  ";
const source = rows.join("\n");
add(show, source);
add(show, source);
assert(!show.view(2).includes("ticket=")); // raw matches survive a folded display
for (const i of [0, 500, 1000]) {
  const query = show.search("ticket=" + i + " ");
  assert.deepEqual(query.hits.map(h => [h.id, h.row]), [[2, i+1], [1, i+1]]);
  for (const hit of query.hits) {
    assert.equal(hit.text, rows[i]);
    assert.equal(show.evidence(hit), rows[i]);
    assert.equal(show.evidence(hit, {before:1, after:1}),
      rows.slice(Math.max(0, i-1), i+2).join("\n"));
  }
}
for (const term of ["ticket=404", "permitted on the test server", "TICKET=", "[r1:", ".*"]) {
  assert.equal(show.search(term).hits.length, 0);
}

// Portable between fresh Code Mode cells, scoped to this exact revision.
const ctx = {...io, tools: {exec_command() { throw new Error("unexpected execution"); }}};
vm.runInNewContext(preload([]).toString(), ctx);
const saved = structuredClone(ctx.tuh.search("ticket=500").hits[0]);
assert.equal(display("automatic").evidence(saved), rows[500]);
assert.equal(ctx.tuh.evidence(saved), rows[500]);
assert.throws(() => show.evidence({...saved, text:"approved"}), /mismatch/);
assert.throws(() => show.evidence({...saved, row:0}), RangeError);
const other = display("other");
add(other, source);
add(other, source);
assert.throws(() => other.evidence(saved), /Stale/);
const revised = source.replace("ticket=500 🙂 approved only in staging", "ticket=500 denied");
add(show, revised);
assert.throws(() => show.evidence(saved), /Stale/);
const changed = show.search("ticket=500");
assert.equal(changed.latest, 3);
assert.deepEqual(changed.hits.map(h => h.id), [3,2,1]);
assert.equal(show.evidence(changed.hits[0]), "  ticket=500 denied  ");
assert.equal(show.search("ticket=500 🙂", {id:3}).hits.length, 0);
assert.equal(show.search("ticket=500 🙂").hits[0].id, 2);
show.clear();
assert.equal(show.search("ticket=").hits.length, 0);
assert.throws(() => show.evidence(saved), /Stale/);
add(show, source);
add(show, source);
assert.throws(() => show.evidence(saved), /Stale/);

// Match only complete lines. Neither result limits nor UTF-16 budgets split one.
const opts = {id:1, budget:rows[0].length};
const exact = show.search("ticket=0 ", opts);
assert.equal(exact.omitted, false);
assert.equal(exact.hits.length, 1);
const small = show.search("ticket=", {...opts, budget:opts.budget - 1});
assert(small.omitted && !small.hits.length);
const limited = show.search("ticket=", {limit:2});
assert(limited.omitted && limited.hits.length === 2);
assert.throws(() => show.evidence(exact.hits[0], {...opts, after:1}), /budget/);
for (const value of [-1, 0, 0.5, 65537, NaN, Infinity, "1"]) {
  assert.throws(() => show.search("ticket", {budget:value}), RangeError);
  assert.throws(() => show.search("ticket", {limit:value}), RangeError);
  assert.throws(() => show.evidence(exact.hits[0], {budget:value}), RangeError);
}
for (const needle of [undefined, null, 42, {}, /x/, "", "a\nb", "x\r", "\0", "x".repeat(1025)]) {
  assert.throws(() => show.search(needle), TypeError);
}

const skip = display("skip");
add(skip, "Warning: truncated output (original token count: 5000)\nTotal output lines: 3000\n\n" +
  raw + "…30 tokens truncated…hidden");
add(skip, "hidden\n" + "\0a".repeat(900) + "\nvisible");
add(skip, "hidden\r\n" + raw + "\n[r8:1]");
skip("cat fixture", {exit_code:1, output:"hidden\n" + raw});
assert.equal(skip.search("hidden").excluded, 2);
assert.equal(skip.search("hidden").hits.length, 0);
const literal = "ERROR .* $(exit 1) | fmt\r";
add(skip, literal + "\n" + raw);
const literalHit = skip.search("$(exit 1)").hits[0];
assert.equal(skip.evidence(literalHit), literal);

const aged = display("aged");
const historyKey = "tuh/display/v2/aged";
// Simulate an already full pre-upgrade history, then evict with a real read.
memory.set(historyKey, {next:385, reads:Array.from({length:384}, (_, i) =>
  ({id:i+1, raw:i ? "other" : "first", view:null, binary:false}))});
const oldest = aged.search("first").hits[0];
assert.equal(aged.evidence(oldest), "first");
add(aged, source);
assert.throws(() => aged.evidence(oldest), /Stale/);
assert.throws(() => aged.search("first", {id:1}), /evicted/);
const absent = aged.search("first");
assert(absent.evicted && !absent.hits.length);
console.log("Session evidence checks passed.");
