"use strict";
const assert = require("node:assert/strict");
const createDisplay = require("../token_harness/display.js");

function run() {
  let data, shown;
  const show = createDisplay({
    load: () => data,
    store: (_, value) => { data = value; },
    text: value => { shown = value; }
  }, "shifted");
  return input => {
    show("cat demo", {output:input, exit_code:0});
    const read = /^\[tuh:read (\d+)\]\n/.exec(shown);
    if (!read) {
      assert.equal(shown, input);
      return shown;
    }
    const id = Number(read[1]), view = shown.slice(read[0].length);
    assert.equal(show.recall(id), input);
    assert.equal(show.view(id), view);
    // Rebuild independently from the visible offsets. A correct raw cache
    // alone cannot establish that citations point to the right text.
    const rebuilt = view.replace(/\[(r|src)(\d+):(\d+)@(\d+)-(\d+)\]/g,
      (_, type, ref, row, first, last) => {
        assert(Number(ref) < id);
        const resolve = type === "src" ? show.sourceSlice : show.slice;
        return resolve(...[ref,row,first,last].map(Number));
      });
    assert.equal(rebuilt, input);
    return view;
  };
}

const first = Array.from({length:54},(_,i) => "α/" + i*7 + ":✨;").join("");
const second = Array.from({length:44},(_,i) => "β*" + i*5 + "☀|").join("");
const pad = "\n" + "z".repeat(512);
const write = run();
write("old🌟" + first + "😀tail" + pad);
// Shared low surrogate on the left and high surrogate on the right.
// Both differing code points must survive outside the reference.
const lead = "next" + String.fromCodePoint(0x1f71f);
const revised = lead + first + "😁new" + second + "#\r\n";
const compact = write(revised);
assert.equal(compact, lead + "[r1:1@6-" + (first.length+5) + "]😁new" + second + "#\r\n");
const newest = "edits~" + second + "?";
const rawSlice = write(newest);
assert.match(rawSlice, /^edits~\[src2:1@\d+-\d+\]\?$/);
assert(compact.length + rawSlice.length < (revised.length + newest.length) / 2);

// Two independently shifted spans, separated by a new literal edit.
const mix = run();
mix("old " + first + " tail\nother " + second + " end" + pad);
const split = mix("prefix-" + first + "-edited-" + second + "-suffix");
assert.match(split, /^prefix-\[r1:1@\d+-\d+\]-edited-\[r1:2@\d+-\d+\]-suffix$/);

// Different shifts, repeated seeds, and row positions.
for (let shift = 1; shift <= 32; shift++) {
  const output = run();
  output("preamble\nleft<" + first + ">end" + pad);
  const prefix = "x".repeat(shift);
  assert.equal(output(prefix + first + "!"), prefix + "[r1:2@6-" + (5+first.length) + "]!");
}
for (const guard of ["WARNING ", "fatal ", "text @B "]) {
  const output = run();
  output(guard + "before" + first + "after" + pad);
  const unguarded = "new" + first + "?";
  assert.equal(output(unguarded), unguarded);
  const guarded = run();
  guarded("before" + first + "after" + pad);
  assert.equal(guarded(guard + unguarded), guard + unguarded);
}

// With two bits shifted per unit, increasing one character by one and
// decreasing the next by four yields the same rolling hash after the pair.
// No 16-unit seed is identical. A collision must never become a citation.
const noisy = run();
noisy("before/" + "-8".repeat(30000) + "/old");
const collision = "after+" + ".4".repeat(30000) + "+new";
assert.equal(noisy(collision), collision);
const dense = run();
dense("before/" + "-+".repeat(30000) + "/old");
assert(dense("after+" + "-+".repeat(30000) + "=new").length < 100);

console.log("Shifted slice checks passed. Synthetic body UTF-16 units:",
  revised.length + newest.length, "->", compact.length + rawSlice.length);
