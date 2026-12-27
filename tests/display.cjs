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
for (let i = 0; i < 256; i++) evict(cmd, result(long + i));
assert.equal(evict.recall(1), long + 0);
evict(cmd, result(long + 256));
assert.throws(() => evict.recall(1), RangeError);
assert.equal(evict.recall(257), long + 256);
for (let i = 0; i < 26; i++) evict(cmd, result(String.fromCharCode(65 + i).repeat(65000)));
assert.throws(() => evict.recall(257), RangeError);
const reads = data.get("tuh/display/v1/eviction").reads;
assert.ok(reads.reduce((n, r) => n + r.raw.length + (r.view || "").length, 0) <= 1536 * 1024);

// Validate expansion using only markers and the actual visible bodies.
// Definitions are local. A reference cannot refer to another reference,
// a literal definition, or a row containing an alias.
function expand(show, display) {
  const [header, ...lines] = display.split("\n");
  const id = Number(/^\[tuh:read (\d+)\]$/.exec(header)[1]);
  const defs = new Map(), out = [];
  for (const [offset, line] of lines.entries()) {
    const label = /^\[tuh:literal (@[A-H]:) = (.+)\]$/.exec(line);
    const ref = /^\[tuh:same (?:read (\d+)|here) lines (\d+)-(\d+)\]$/.exec(line);
    const range = /^\[tuh:lines (\d+)-(\d+) width (\d+) (tab|space|:|-)\]$/.exec(line);
    if (label) {
      assert.equal(out.length, 0);
      assert(!defs.has(label[1]));
      defs.set(label[1], label[2]);
    } else if (ref) {
      const [, source, from, to] = ref.map(Number);
      const local = ref[1] === undefined;
      assert(local ? to <= offset : source > 0 && source < id);
      assert(from >= 1 && to >= from);
      const rows = (local ? lines : show.view(source).split("\n")).slice(from-1,to);
      assert.equal(rows.length, to - from + 1);
      assert(!rows.some(s => /@(?:[A-H]):|\[tuh:/.test(s)));
      out.push(...rows);
    } else if (range) {
      out.push(range);
    } else {
      assert(!line.includes("[tuh:"));
      out.push(defs.size ? line.replace(/@[A-H]:/g, name => {
        assert(defs.has(name));
        return defs.get(name);
      }) : line);
    }
  }
  const expanded = [];
  for (let i = 0; i < out.length; ++i) {
    if (typeof out[i] === "string") {
      expanded.push(out[i]);
      continue;
    }
    const [, first, last, width, sep] = out[i];
    assert(last - first >= 11 && last - first < 96);
    const separator = sep === "tab" ? "\t" : sep === "space" ? " " : sep;
    for (let n = Number(first); n <= Number(last); ++n) {
      assert.equal(typeof out[++i], "string");
      expanded.push(String(n).padStart(Number(width)) + separator + out[i]);
    }
  }
  return expanded.join("\n");
}

const hybrid = make("hybrid");
const phrase = "packages/runners/src/queue/jobs/archive/reports/v1/tasks/worker/queue/";
const rows = Array.from({length:50}, (_, i) => phrase + i + " ready").join("\n");
const warn = "ERROR " + phrase + "42 offline";
const plain = Array.from({length:60}, (_, i) => "unique row " + i + " β").join("\n");
const combined = plain + "\n" + rows + "\n" + warn + "\n";
hybrid(cmd, result(plain));
hybrid(cmd, result(combined));
assert.match(shown, /\[tuh:literal @A: = /);
assert.match(shown, /\[tuh:same read 1 lines /);
assert(shown.endsWith(warn + "\n"));
assert.equal(expand(hybrid, shown), combined);
assert.equal(hybrid.recall(2), combined);
hybrid(cmd, result(combined));
assert.equal(expand(hybrid, shown), combined);
assert(!shown.includes("same read 2 "));
const collision = make("collision");
collision(cmd, result(rows + "\n@A: already in use"));
assert(!shown.includes("[tuh:literal"));
assert(shown.endsWith("@A: already in use"));
const dense = make("dense");
const short = "ok/part/17|local/row/23|".repeat(4) + "ok/part";
const cheap = "q".repeat(100);
dense(cmd, result(short + "\n" + "x".repeat(555) + "\n" + cheap));
dense(cmd, result(short + "\n" + "y".repeat(555) + "\n" + cheap));
assert(shown.includes("[tuh:same read 1 lines 1-1]"));
assert(shown.endsWith(cheap));

// Cross the former read cap, then reuse early material without touching
// other scopes. A read after a reset must stand on its own.
const aged = make("history");
aged(cmd, result(long));
for (let i = 0; i < 80; i++) aged(cmd, result("item " + i + "x".repeat(620)));
aged(cmd, result(altered));
assert.match(shown, /same read 1 lines 1-39/);
assert.equal(expand(aged, shown), altered);
aged.clear();
aged(cmd, result(altered));
assert(!shown.includes("same read"));
assert.equal(expand(aged, shown), altered);

// Mixed line endings, a blank row, an unchanged diagnostic and an in-body
// repeat. The second read can only cite plain rows of the first.
const windows = make("windows");
const crlf = long.replaceAll("\n", "\r\n");
const repeated = crlf + "\r\nWARNING check this\r\n" + crlf + "done\n";
windows(cmd, result(repeated));
assert.match(shown, /\[tuh:same here lines 1-80\]/);
assert(shown.includes("WARNING check this\r\n"));
assert.equal(expand(windows, shown), repeated);
assert.equal(windows.recall(1), repeated);
windows(cmd, result(repeated));
assert(shown.includes("same read 1"));
assert.equal(expand(windows, shown), repeated);
for (const unsafe of ["\rprogress", "\r\r\n", "\u001b[31m"]) {
  windows(cmd, result(crlf + unsafe));
  assert.equal(shown, crlf + unsafe);
}

// Ranges must preserve padding across a digit boundary. A diagnostic,
// gap, different separator or inconsistent padding breaks a run.
for (const sep of ["\t", " ", ":", "-"]) {
  const numbered = make("numbers" + sep);
  const row = n => n === 1002 ? "WARNING changed" : "item " + n + "  β";
  const field = Array.from({length:144}, (_, i) => row(950 + i));
  const list = field.map((item,i) =>
    String(950 + i).padStart(5) + sep + item).join("\r\n") + "\r\n";
  numbered(cmd, result(list));
  assert(shown.includes("[tuh:lines 950-1001 width 5 "));
  assert(shown.includes(" 1002" + sep + "WARNING changed\r\n"));
  assert.equal(expand(numbered, shown), list);
  numbered(cmd, result(list));
  assert(shown.includes("[tuh:same read 1 lines "));
  assert.equal(expand(numbered, shown), list);
  assert.equal(numbered.recall(2), list);
}
const uneven = make("uneven");
const sparse = Array.from({length:120}, (_,i) =>
  String(10 + i + Math.floor(i/10)) + ":value").join("\n");
uneven(cmd, result(sparse));
assert(!shown.includes("[tuh:lines"));
assert.equal(expand(uneven, shown), sparse);
const layered = make("layered");
const many = Array.from({length:205}, (_,i) =>
  (1000 + i) + ": " + phrase + i).join("\n") + "\n";
const rich = many + plain + "\n" + warn + "\n" + plain;
layered(cmd, result(rich));
for (const label of ["literal", "lines 1000-1095 width 0 :", "same here lines"]) {
  assert(shown.includes("[tuh:" + label));
}
assert.equal(expand(layered, shown), rich);
layered(cmd, result(rich));
assert.equal(expand(layered, shown), rich);

// Vary content independently of the recorded workload.
for (let n = 0; n < 48; n++) {
  const mixed = make("generated" + n);
  const repeat = "a/" + ("β🍁config_" + n + "/row:").repeat(5);
  const field = Array.from({length:45}, (_,i) =>
    (i % 7 === 0 ? "WARNING " : "") + repeat + i + " :: " + (n+i)).join("\n");
  mixed(cmd, result(plain));
  const read = field + "\n" + plain + "\n" + (n % 2 ? field : "") + "\n";
  mixed(cmd, result(read));
  assert.equal(expand(mixed, shown), read);
  assert.equal(mixed.recall(2), read);
}

const failed = createDisplay({...io, store: () => { throw Error("full"); }}, "full");
failed(cmd, result(long));
assert.equal(shown, long);
const dropped = createDisplay({...io, text: () => { throw Error("discarded"); }}, "hidden");
assert.throws(() => dropped(cmd, result(long)), /discarded/);
assert.throws(() => dropped.recall(1), RangeError);
show.clear();
assert.throws(() => show.recall(1), RangeError);
console.log("Display checks passed.");
