"use strict";
const assert = require("node:assert/strict");
const createDisplay = require("../token_harness/display.js");

function render(raw, exit_code = 0) {
  let saved, shown;
  const show = createDisplay({
    load: () => saved,
    store: (_, value) => { saved = value; },
    text: value => { shown = value; }
  }, "dictionary");
  show("cat synthetic", {output: raw, exit_code});
  return {show, shown};
}

// Check both public row recovery and an independent single-pass decoder.
// Count the read marker, definitions and newlines against the savings.
function verify(raw) {
  const {show, shown} = render(raw);
  const lines = shown.split("\n");
  assert.equal(lines.shift(), "[tuh:read 1]");
  const defs = new Map();
  while (lines[0]?.startsWith("[tuh:literal ")) {
    const [, name, value] = /^\[tuh:literal ([@%][A-H]) = (.+)\]$/u.exec(lines.shift());
    assert(!defs.has(name));
    assert.doesNotMatch(value, /@[A-H]|\[tuh:/);
    defs.set(name, value);
  }
  assert(defs.size >= 1 && defs.size <= 8);
  const restored = lines.join("\n").replace(defs.has("%A") ? /%[A-H]/g : /@[A-H]/g, name => {
    assert(defs.has(name));
    return defs.get(name);
  });
  assert.equal(restored, raw);
  assert.equal(show.rows(1, defs.size + 1, defs.size + lines.length), raw);
  assert.equal(show.recall(1), raw);
  assert(shown.length < raw.length / 2);
  return {defs, shown};
}

// Four variants have a much more frequent common prefix. Replacing each
// variant separately would pay for the same directory tree four times.
const path = "pkg/trace/source-v2/modules/net/proxy/bulk/snapshot/";
const rows = Array.from({length:48}, (_,i) =>
  "job" + i + "|" + path + ["north","south","east","west"][i % 4] + "#" + i);
const warning = "FAILED job42|" + path + "east#42";
rows.splice(20, 0, warning);
const mixed = rows.join("\r\n") + "\r\n";
const {defs, shown} = verify(mixed);
assert.equal(defs.size, 1);
assert.equal(defs.get("%A"), path);
assert(shown.includes("\r\n" + warning + "\r\n"));
assert.equal(render(mixed).shown, shown);

// Natural percent escapes require the older alphabet. Resolve only the
// declared alphabet and never interpret a percent sign in a diagnostic.
for (const token of ["%A", "%H", "http://example.invalid/a%AB", "WARNING %D"]) {
  const input = mixed + token;
  const fallback = verify(input);
  assert(fallback.defs.has("@A"));
  assert(fallback.shown.endsWith(token));
}
const coded = Array.from({length:60}, (_,i) =>
  "tag#" + i + ',"queue":{"state":"running","job":' + (50+i) + "}").join("\n");
assert(verify(coded).defs.has("%A"));
// Internal field boundaries, disjoint matches on one line and Unicode.
const shared = "route/Δ🌎/project/core/plugins/linux/packed/report.";
verify(Array.from({length:50}, (_,i) =>
  "user" + i + "/" + shared + i + "#|" + shared + (i+1)).join("\n"));
verify("res alpha abc delta beta eta 123 foo=".repeat(1700));

// Literal collisions, insufficient net gain and failed commands.
for (const token of ["@Apple", "@H", "@P/"]) {
  assert.doesNotMatch(render(mixed + token).shown, /\[tuh:literal /);
}
const cheap = Array.from({length:20}, (_,i) =>
  "session" + i + "|longalphabeticwordwithoutdelimiters#" + i).join("\n");
assert.doesNotMatch(render(cheap).shown, /\[tuh:literal /);
assert.equal(render(mixed, 1).shown, mixed);
console.log("Dictionary checks passed.");
