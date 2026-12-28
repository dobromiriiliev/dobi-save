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
const long = Array.from({length: 80}, (_, i) => " α #" + i + " ready  ").join("\n") + "\n";
const altered = long.replace(" α #39 ready  ", " α 39 changed \nWARNING important");
const show = make();
show(cmd, result(long));
assert.equal(shown, "[tuh:read 1]\n" + long);
make()(cmd, result(altered));
assert.match(shown, /\[r1:1-39/);
assert.match(shown, /\[r1:41-81/);
assert.match(shown, / α 39 changed \nWARNING important/);
assert.equal(show.recall(2), altered);
assert.equal(show.view(1), long);
assert.equal(show.view(2), shown.slice(shown.indexOf("\n") + 1));
show(cmd, result(altered));
assert.match(shown, /WARNING important/);
assert.doesNotMatch(shown, /\[r2:/);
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
assert.ok(/\[\+?r\d+:/.test(shown));
assert.equal(show.recall(4), clip);

const binary = "plain\n" + "\0a".repeat(900) + "\n\0tail\nWARNING \0problem\nkeep\n";
show(cmd, result(binary));
assert.equal(shown, binary);
const preview = make("preview", true);
preview(cmd, result(binary));
assert.ok(shown.includes("omitted original lines 2-3, recall 1"));
assert.ok(shown.endsWith("WARNING \0problem\nkeep\n"));
assert.equal(preview.recall(1), binary);
assert.throws(() => preview.source(1,1), RangeError);
preview(cmd, result(long));
assert.ok(!/\[\+?r\d+:/.test(shown));
preview.clear();
assert.throws(() => preview.recall(1), RangeError);

const evict = make("eviction");
for (let i = 0; i < 384; i++) evict(cmd, result(long + i));
assert.equal(evict.recall(1), long + 0);
evict(cmd, result(long + 384));
assert.throws(() => evict.recall(1), RangeError);
assert.throws(() => evict.source(1,1), RangeError);
assert.equal(evict.recall(385), long + 384);
for (let i = 0; i < 53; i++) evict(cmd, result(String.fromCharCode(97 + i).repeat(65000)));
assert.throws(() => evict.recall(385), RangeError);
const reads = data.get("tuh/display/v2/eviction").reads;
assert.ok(reads.reduce((n, r) => n + r.raw.length + (r.view || "").length, 0) <= 3072 * 1024);

// Independently decode the rows for each visible body. Keep offsets stable.
// Control lines are never valid sources. Use only visible definitions.
function decodeRows(lines) {
  const defs = new Map(), patterns = new Map(), rows = lines.slice();
  const dict = /^\[tuh:dict (\d+)\] /.exec(lines[0]);
  if (dict) {
    lines = lines.slice();
    const count = Number(dict[1]);
    assert(count >= 2 && count <= 16);
    lines[0] = lines[0].slice(dict[0].length);
    for (let i=0; i<count; ++i) {
      const [, key, value] = /^([@%&][A-P])=(.+)\|$/s.exec(lines[i]);
      assert.equal(key[1], String.fromCharCode(65+i));
      lines[i] = "[tuh:literal " + key + " = " + value + "]";
    }
  }
  for (let i = 0; i < lines.length; ++i) {
    const label = /^\[tuh:literal ([@%&][A-P]) = (.+)\]$/s.exec(lines[i]);
    const table = /^\[tuh:rows (\d+)\] (.*)$/s.exec(lines[i]);
    const pattern = /^\[tuh:template (~[A-P]) = (.*)\]$/s.exec(lines[i]);
    if (pattern) {
      assert(!patterns.has(pattern[1]));
      patterns.set(pattern[1], pattern[2]);
    } else if (patterns.has(lines[i].slice(0,2))) {
      const cells = lines[i].slice(2).split("|");
      rows[i] = patterns.get(lines[i].slice(0,2)).replace(/#/g, () => {
        assert(cells.length);
        return cells.shift();
      });
      assert.equal(cells.length,0);
    } else if (label) {
      assert.equal(i, defs.size);
      assert(!defs.has(label[1]));
      defs.set(label[1], label[2]);
    } else if (table) {
      const size = Number(table[1]);
      assert(size >= 3 && size <= 96);
      for (let n = 0; n < size; ++n) {
        const values = lines[++i].split("|");
        assert(values.every(v => /^[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$/.test(v)));
        rows[i] = table[2].replace(/#/g, () => {
          assert(values.length);
          return values.shift();
        });
        assert.equal(values.length, 0);
      }
    } else if (defs.size && !lines[i].includes("[tuh:")) {
      rows[i] = lines[i].replace(new RegExp(defs.keys().next().value[0] + "[A-P]", "g"), name => {
        assert(defs.has(name));
        return defs.get(name);
      });
    }
  }
  return rows;
}

function expand(show, display) {
  const [header, ...lines] = display.split("\n");
  const id = Number(/^\[tuh:read (\d+)\]$/.exec(header)[1]);
  const decoded = decodeRows(lines), out = [];
  const entries = Number(/^\[tuh:dict (\d+)\] /.exec(lines[0])?.[1] || 0);
  for (const [offset, line] of lines.entries()) {
    if (offset < entries) continue;
    const ref = /^\[(?:(\+)?r(\d+)|here):(\d+)(?:-(\d+))?\]$/.exec(line);
    const range = /^\[tuh:lines (\d+)-(\d+) width (\d+) (tab|space|:|-)\]$/.exec(line);
    if (/^\[tuh:(?:template |literal |rows )/.test(line)) continue;
    const slice = /\[(r|src)(\d+):(\d+)@(\d+)-(\d+)\]/.exec(line);
    if (slice) {
      const raw = slice[1] === "src";
      const [source, row, first, last] = slice.slice(2).map(Number);
      assert(source < id);
      const prior = (raw ? show.recall(source) : show.view(source)).split("\n")[row-1];
      assert(!prior.includes("[tuh:") && !/\[(?:\+?r\d+|src\d+|here):/.test(prior));
      assert(first >= 1 && last <= prior.length && last >= first);
      const value = prior.substring(first-1, last);
      assert.equal(value, (raw ? show.sourceSlice : show.slice)(source, row, first, last));
      out.push(line.replace(slice[0], () => value));
      continue;
    }
    const original = /^\[src(\d+):(\d+)(?:-(\d+))?\]$/.exec(line);
    if (original) {
      const r = Number(original[1]), a = Number(original[2]), end = Number(original[3] || original[2]);
      assert(r > 0 && r < id && a >= 1 && end >= a);
      const rows = show.recall(r).split("\n").slice(a-1,end);
      assert.equal(rows.length, end-a+1);
      assert(!rows.some(row => /\[tuh:|\[(?:\+?r\d+|src\d+|here):|\b(?:warning|error)\b/i.test(row)));
      assert.equal(rows.join("\n"), show.source(r, a, end));
      out.push(...rows);
      continue;
    }
    if (ref) {
      const source = Number(ref[2]), from = Number(ref[3]), to = Number(ref[4] || ref[3]);
      const local = !ref[2];
      assert(local ? to <= offset : source > 0 && source < id);
      assert(from >= 1 && to >= from);
      const body = local ? lines : show.view(source).split("\n");
      const rows = decodeRows(body).slice(from-1,to);
      assert.equal(rows.length, to - from + 1);
      assert.equal(Boolean(ref[1]), rows.some((v,j) => v !== body[from-1+j]));
      assert(!rows.some(s => /@(?:[A-H]):|\[tuh:|\[(?:\+?r\d+|src\d+|here):\d/.test(s)));
      if (!local) assert.equal(show.rows(source,from,to),rows.join("\n"));
      out.push(...rows);
    } else if (range) {
      out.push(range);
    } else {
      assert(!line.includes("[tuh:"));
      out.push(decoded[offset]);
    }
  }
  const expanded = [];
  for (let i = 0; i < out.length; ++i) {
    if (typeof out[i] === "string") {
      expanded.push(out[i]);
      continue;
    }
    const [, first, last, width, sep] = out[i];
    assert(last - first >= (Number(first) >= 1000 ? 8 : 11) && last - first < 96);
    const separator = sep === "tab" ? "\t" : sep === "space" ? " " : sep;
    for (let n = Number(first); n <= Number(last); ++n) {
      assert.equal(typeof out[++i], "string");
      expanded.push(String(n).padStart(Number(width)) + separator + out[i]);
    }
  }
  return expanded.join("\n");
}

const dictSample = Array.from({length: 65}, (_, i) =>
  "    run_queue | very_long_worker_group: " + i + " task/resources/subfolder/" + String.fromCharCode(65+i%20) + " (" + i*i + ")   "
).join("\r\n");
for (const [flag, prefix] of [["", "&"], ["&B", "%"], ["&J %P", "@"]]) {
  const test = make("dict" + prefix);
  const alert = "WARNING " + flag + " task/resources/subfolder/";
  const raw = dictSample + "\r\n" + alert;
  test(cmd, result(raw));
  assert(shown.includes("[tuh:dict 2] " + prefix + "A=    run_queue | very_long_worker_group: |\n"));
  assert(shown.endsWith(alert));
  assert.equal(expand(test, shown), raw);
  assert.throws(() => test.rows(1, 2), RangeError);
  assert.throws(() => test.slice(1, 1, 1, 2), RangeError);
  assert.equal(test.rows(1, 3, 67), dictSample + "\r");
  test(cmd, result(raw));
  assert(shown.includes("[+r1:3-67]"));
  assert.equal(expand(test, shown), raw);
}
const multiWords = "orchard telescope quasar asteroid gallery freedom sailor polygon terrace gutter canyon mermaid origin sunbeam climate engine".split(" ");
const repeatedFields = Array.from({length:320}, (_,i) => {
  const word = multiWords[i%16];
  return word + "/" + word + "://" + word + "#" + (30*i) + String.fromCharCode(97+i%20);
}).join("\n");
const fullDict = make("sixteen");
fullDict(cmd, result(repeatedFields));
assert(shown.includes("[tuh:dict 16] &A="));
assert(shown.includes("\n&P="));
assert.equal(expand(fullDict, shown), repeatedFields);
assert.equal(fullDict.rows(1, 17, 336), repeatedFields);
assert.throws(() => fullDict.rows(1, 16), RangeError);

const legacyPercent = make("legacyPercent");
data.set("tuh/display/v2/legacyPercent", {next: 2, reads: [{
  id: 1, raw: "abc %I", view: "[tuh:literal %A = abc]\n%A %I"
}]});
assert.equal(legacyPercent.rows(1, 2), "abc %I");

const hybrid = make("hybrid");
const phrase = "packages/runners/src/queue/jobs/archive/reports/v1/tasks/worker/queue/";
const rows = Array.from({length:50}, (_, i) => phrase + "#" + i + " ready").join("\n");
const warn = "ERROR " + phrase + "42 offline";
const plain = Array.from({length:60}, (_, i) => "unique row #" + i + " β").join("\n");
const combined = plain + "\n" + rows + "\n" + warn + "\n";
hybrid(cmd, result(plain));
hybrid(cmd, result(combined));
assert.match(shown, /\[tuh:literal %A = /);
// The repeated prefix in read 1 now earns a local definition.
assert.match(shown, /\[\+r1:2-61\]/);
assert.equal(hybrid.rows(1, 2, 61), plain);
assert(shown.endsWith(warn + "\n"));
assert.equal(expand(hybrid, shown), combined);
assert.equal(hybrid.recall(2), combined);
hybrid(cmd, result(combined));
assert.equal(expand(hybrid, shown), combined);
assert(!shown.includes("[r2:"));
const collision = make("collision");
collision(cmd, result(rows + "\n@A: already in use"));
assert(!shown.includes("[tuh:literal"));
assert(shown.endsWith("@A: already in use"));
collision(cmd, result(rows + "\n@Apple"));
assert(!shown.includes("[tuh:literal"));
assert.equal(expand(collision,shown), rows + "\n@Apple");
const dense = make("dense");
const short = "ok/part/17|local/row/23|".repeat(4) + "ok/part";
const cheap = "q".repeat(100);
dense(cmd, result(short + "\n" + "x".repeat(555) + "\n" + cheap));
dense(cmd, result(short + "\n" + "y".repeat(555) + "\n" + cheap));
assert(shown.includes("[r1:1]"));
assert(shown.endsWith(cheap));

// Dense, shorter rows repay a whole-row citation. A cheap row stays visible.
const brief = make("brief");
const briefTokens = "a:01/f:03?g=4";
brief(cmd, result(briefTokens + "\n" + "a".repeat(520) + "\n" + phrase));
const briefRepeat = briefTokens + "\n" + "b".repeat(520) + "\n" + phrase;
brief(cmd, result(briefRepeat));
assert(shown.includes("[r1:1]"));
assert.equal(expand(brief, shown),briefRepeat);
// Four-digit labels can repay a range header with only nine source rows.
const shortList = make("four-digit");
const briefListing = Array.from({length:16}, (_,i) => Array.from({length:9}, (_,j) =>
  (3000+i*20+j) + ":" + String.fromCharCode(65+i) + " " + String.fromCharCode(97+j)).join("\n")).join("\n");
shortList(cmd, result(briefListing));
assert(shown.includes("[tuh:lines 3000-3008 width 0 :]"));
assert.equal(expand(shortList,shown),briefListing);

// Cross the former read cap, then reuse early material without touching
// other scopes. A read after a reset must stand on its own.
const aged = make("history");
aged(cmd, result(long));
for (let i = 0; i < 80; i++) aged(cmd, result("item " + i + "x".repeat(620)));
aged(cmd, result(altered));
assert.match(shown, /\[r1:1-39/);
assert.equal(expand(aged, shown), altered);
aged.clear();
aged(cmd, result(altered));
assert(!/\[\+?r\d+:/.test(shown));
assert.equal(expand(aged, shown), altered);

// Mixed line endings, a blank row, an unchanged diagnostic and an in-body
// repeat. The second read can only cite plain rows of the first.
const windows = make("windows");
const crlf = long.replaceAll("\n", "\r\n");
const repeated = crlf + "\r\nWARNING check this\r\n" + crlf + "done\n";
windows(cmd, result(repeated));
assert.match(shown, /\[here:1-80\]/);
assert(shown.includes("WARNING check this\r\n"));
assert.equal(expand(windows, shown), repeated);
assert.equal(windows.recall(1), repeated);
windows(cmd, result(repeated));
assert(shown.includes("[r1:"));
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
  // The second read can cite both original spans including the numbers.
  assert(shown.includes("[src1:1-52]\n 1002" + sep + "WARNING changed\r\n[src1:54-145]"));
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
  (1000 + i) + ": " + phrase + "#" + i).join("\n") + "\n";
const rich = many + plain + "\n" + warn + "\n" + plain;
layered(cmd, result(rich));
for (const label of ["[tuh:literal", "[tuh:lines 1000-1095 width 0 :", "[here:"]) {
  assert(shown.includes(label));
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

// A table must preserve signs, leading zeros, exponents, CRLF, spaces and
// constant fields. A literal # or a diagnostic ends a run. Table cells
// continue to work as sources without using any hidden command output.
const metrics = make("metrics");
const points = Array.from({length: 43}, (_,i) =>
  "pid=07  sample=" + String(i).padStart(3,"0") + " rate=-." + (i+1) +
  "E+03, drift=+" + i + ".00   ");
const measured = points.join("\r\n") + "\r\n";
metrics(cmd, result(measured));
assert.match(shown, /\[tuh:rows 43\] pid=07  sample=# rate=#, drift=#   \r\n/);
assert.equal(expand(metrics, shown), measured);
assert.equal(metrics.rows(1,2),points[0] + "\r");
for (const args of [[1,0], [1,1], [1,2,1], [1,1.1], [1,2,46]]) {
  assert.throws(() => metrics.rows(...args),RangeError);
}
const diff = measured.replace(points[11], "WARNING important value")
  .replace(points[32], "sample=# this stays visible");
metrics(cmd,result(diff));
assert.match(shown, /\[\+r1:2-12\]\nWARNING important value\r\n/);
assert(shown.includes("sample=# this stays visible\r\n"));
assert.equal(expand(metrics,shown), diff);
assert.equal(metrics.recall(2), diff);
metrics(cmd,result(measured));
assert(!shown.includes("+r2:"));
assert.equal(expand(metrics,shown), measured);
const marked = make("reserved");
const hashes = points.map(row => row + "#").join("\n");
marked(cmd,result(hashes));
assert(!shown.includes("[tuh:rows "));
assert.equal(expand(marked,shown),hashes);
const aliasPair = make("pair");
const densePath = "repo@[v2]/" + "old-name/project/exact.path/".repeat(4);
const pair = "begin " + densePath + " here\n" + long + "other " + densePath + " end\n";
aliasPair(cmd,result(pair));
assert(shown.includes("[tuh:literal "));
assert.equal(expand(aliasPair,shown),pair);
aliasPair(cmd,result(pair));
assert(shown.includes("[+r1:"));
assert.equal(expand(aliasPair,shown),pair);
const documents = make("documents");
const structured = JSON.stringify({rows: points, text: 'quoted " ] }', values:[true, false, null]},null,2);
const jsonl = points.map(line => JSON.stringify({line})).join("\n");
for (const doc of [structured, jsonl, structured.slice(0,-2), structured + "\nonly one line",
  structured + "\n--- a/src\nx = 1\ny = 2", "[config]\nkey = 1\nname = two\n" + long]) {
  documents(cmd,result(doc));
  assert.equal(shown,doc);
}
const mixed = structured.slice(0,100) + "\nfile notes\n" + measured;
documents(cmd,result(mixed));
assert.equal(expand(documents,shown),mixed);
assert.equal(documents.recall(1), mixed);
documents.clear();
assert.throws(() => documents.rows(1,1),RangeError);

// A repeated prefix and suffix can be reused independently, including
// an astral character. Each slice points directly to a plain source.
const edits = make("edits");
const section = "🌎/" + Array.from({length:34}, (_,i) => "dir-" + (13*i+1)).join("/") + "/";
const suffix = section.replaceAll("dir-", "item-");
const original = section + "old\nold " + suffix + "\n" + "x".repeat(550);
const revised = section + "new\nnew " + suffix + "\nWARNING " + section + "new";
edits(cmd, result(original));
assert.equal(expand(edits, shown), original);
edits(cmd, result(revised));
assert.equal(expand(edits, shown), revised);
assert.equal(edits.recall(2), revised);
assert(shown.includes("WARNING " + section + "new"));
assert(shown.includes("[r1:1@1-" + section.length + "]new"));
assert(shown.includes("new[r1:2@4-" + (4+suffix.length) + "]"));
assert.equal(edits.slice(1,1,1,2), "🌎");
for (const args of [[1,1,1,1], [1,1,2,3], [1,1,0,2], [1,1,1,9e5],
                    [1,1,3,2], [1,1,3,3.5], [2,1,1,5], [2,2,1,2]]) {
  assert.throws(() => edits.slice(...args), RangeError);
}
edits(cmd,result(revised));
assert.equal(expand(edits, shown), revised);
assert(!shown.includes("[r2:"));
assert.match(shown, /\[src2:1-2\]/);
assert.equal(edits.source(2,1,2), section + "new\nnew " + suffix);
assert.equal(edits.sourceSlice(2,1,1,2), "🌎");
assert.throws(() => edits.sourceSlice(2,1,2,3), RangeError);
assert.throws(() => edits.source(2,1,4), RangeError);
assert.throws(() => edits.source(2,0), RangeError);
assert.throws(() => edits.source(2,2,1), RangeError);
assert.throws(() => edits.source(2,1.5), RangeError);
edits(cmd,result(section + "newer\n" + "x".repeat(555)));
assert.match(shown, /\[src3:1@1-\d+\]er/);
assert.equal(expand(edits,shown), section + "newer\n" + "x".repeat(555));
edits.clear();
assert.throws(() => edits.source(2,1), RangeError);
for (const collision of ["[src1:3]", " [src3:2@5-30]", "[here:1]", "[+r7:2-3]", "literal [r5:9@2-99] end"]) {
  edits(cmd,result(revised + "\n" + collision));
  assert.equal(shown, revised + "\n" + collision);
}

// A run need not be contiguous. Keep repeated samples separate from
// unrelated headings, warnings and a row with a literal hole character.
const series = make("series");
const scattered = points.map((row,i) => row + "\r\n" + "WARNING id=" + i).join("\r\n") +
  "\r\n# unchanged\r\n@B: ordinary text\n";
series(cmd, result(scattered));
assert.match(shown, /\[tuh:template ~A = pid=07  sample=# rate=#, drift=#   \r\]/);
assert(shown.includes("~A000|-.1E+03|+0.00\nWARNING id=0\r\n"));
assert.equal(series.rows(1,2),points[0] + "\r");
assert.equal(expand(series,shown),scattered);
assert.equal(series.recall(1),scattered);
series(cmd, result(scattered));
assert.equal(expand(series,shown),scattered);
const reserved = make("reserved-pattern");
reserved(cmd, result(scattered + "~A:000|-.1E+03|+0.00"));
assert(!shown.includes("[tuh:template "));
assert.equal(expand(reserved,shown),scattered + "~A:000|-.1E+03|+0.00");

// A small display needs a net win before it can claim a read ID.
const compact = make("small");
const snippet = section + "old";
compact(cmd, result(snippet));
assert.equal(shown, snippet);
assert.throws(() => compact.recall(1),RangeError);
compact(cmd, result(original));
compact(cmd, result(snippet));
assert.equal(expand(compact,shown), snippet);
assert.equal(compact.recall(2),snippet);
// Deterministic mixed layouts. Exercise the full phrase dictionary,
// CRLF, numbered rows, interleaved numeric columns and Unicode edits.
for (let n = 0; n < 18; n++) {
  const f = make("composite" + n);
  const paths = Array.from({length:12}, (_,i) =>
    String.fromCharCode(65+i) + "/data/" + ("ref_id_" + i + "/test-zone/").repeat(5));
  const base = Array.from({length:105}, (_,i) => {
    const which = (i * 7 + n) % 12;
    if (i % 15 === 0) return "ERROR " + paths[which] + "keep";
    if (i % 7 === 0) return "ready " + (i + n) + ".0 delta=" + i + "E-02 status=1";
    return paths[which] + String.fromCodePoint(0x1f600 + i % 3) + " value " + i;
  });
  for (let k = 0; k < 4; k++) {
    const input = base.map((line,i) => {
      const value = k && i % (k+3) === 0 ? line + " > " + k : line;
      return n % 3 === 0 ? (1000 + i) + ":" + value : value;
    }).join(n % 2 ? "\r\n" : "\n");
    f(cmd,result(input));
    assert.equal(expand(f,shown),input);
    assert.equal(f.recall(k+1),input);
    assert(shown.includes("ERROR " + paths[n % 12] + "keep"));
  }
}

// Older alias syntax must never be decoded in the new namespace.
data.set("tuh/display/v1/legacy", {next: 2, reads: [{id: 1, raw: long, view: "@A:literal"}]});
const legacy = make("legacy");
assert.throws(() => legacy.source(1,1), RangeError);
legacy(cmd,result(long));
assert.equal(shown,"[tuh:read 1]\n" + long);

const failed = createDisplay({...io, store: () => { throw Error("full"); }}, "full");
failed(cmd, result(long));
assert.equal(shown, long);
const dropped = createDisplay({...io, text: () => { throw Error("discarded"); }}, "hidden");
assert.throws(() => dropped(cmd, result(long)), /discarded/);
assert.throws(() => dropped.recall(1), RangeError);
show.clear();
assert.throws(() => show.recall(1), RangeError);
console.log("Display checks passed.");
