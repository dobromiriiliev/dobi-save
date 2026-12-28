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

// Keep one high-value slice while leaving shorter shared substrings
// available to a dictionary. Resolve only what the display actually cited.
{
  let state, shown;
  const show = createDisplay({
    load: () => state, store: (_, next) => { state = next; }, text: x => { shown = x; }
  }, "hybrid");
  const rows = Array.from({length: 5}, (_, i) =>
    "topic-" + i + "." + ("section/path-" + i + "/").repeat(2) + "event" + String.fromCharCode(65+i));
  const big = Array.from({length:48}, (_, i) => i*33 + ":" + (i+101) + ";").join("");
  const first = ["first " + big + " ok", ...rows.map(row => "old " + row), "a".repeat(515)].join("\n");
  const last = ["other " + big + " ? ", ...rows.map((row,i) => String.fromCharCode(65+i) +
    " output/project/2026/logs/queue/start/capture/alpha/" + row + " (extra)"), "WARNING failed job 47"].join("\n");
  for (const output of [first, last]) show("cat sample", {output, exit_code:0});
  assert.match(shown, /\[tuh:dict 2\]/);
  assert.match(shown, /\[r1:1@/);
  assert(shown.endsWith("WARNING failed job 47"));
  assert.equal(show.recall(2), last);
  const head = shown.split("\n")[3].replace(/\[r1:1@(\d+)-(\d+)\]/, (_, a, b) =>
    show.slice(1, 1, Number(a), Number(b)));
  assert.equal(head + "\n" + show.rows(2, 4, 9), last);
}

console.log("Shifted slice checks passed. Synthetic body UTF-16 units:",
  revised.length + newest.length, "->", compact.length + rawSlice.length);
