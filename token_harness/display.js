// Optional Code Mode display adapter. Only pass final, visible results here.
// Supply a distinct storage scope per session. Never wrap a parser or a pipe.
function createDisplay({ load, store, text }, scope, options = {}) {
  if (typeof scope !== "string" || !scope) throw new Error("A session scope is required");
  const key = "tuh/display/v1/" + scope;
  const skips = new Set(options.skip || []);
  // Count raw and rendered text together, in UTF-16 code units.
  const maxReads = 256, limit = 1536 * 1024;
  const alert = /\b(?:errors?|warn(?:ings?)?|failed|failure|fatal|traceback|panic|denied)\b/i;
  const marker = "[tuh:";
  const initial = () => ({ next: 1, reads: [] });

  // Avoid trading a short, cheap phrase for a long marker. This is a
  // bounded density estimate, not a substitute for a model tokenizer.
  const pieces = value => (value.match(/[A-Za-z]+|[0-9]{1,3}|[^\sA-Za-z0-9]/gu) || []).length;
  const alias = /@[A-H]:/;
  const protectedRow = row => row.includes(marker) || alert.test(row) ||
    /^(?:Warning: truncated output|Total output lines:)/.test(row) ||
    /…[0-9]+ tokens truncated…/.test(row);

  // Factor repeated phrases only after cross-read matching. A definition
  // belongs to this display alone. It never covers a warning or a reference.
  function factor(body, raw) {
    if (body.length < 512 || alias.test(raw) || raw.includes("@P/")) return body;
    const rows = body.split("\n");
    const keep = rows.map(protectedRow);
    const windows = [];
    // Limit both discovery and replacement work on large or adversarial logs.
    for (let i = 0; i < rows.length && windows.length < 8192; i++) {
      const line = rows[i];
      if (keep[i]) continue;
      for (const {index} of line.matchAll(/(?:^|(?<=[\s:=({\["',;]))(?=\S)/g)) {
        if (line.length - index < 16 || windows.length === 8192) break;
        windows.push(line.slice(index, index + 144));
      }
    }
    windows.sort();
    const votes = new Map();
    for (let i = 1; i < windows.length; i++) {
      const a = windows[i-1], b = windows[i];
      if (a.slice(0,16) !== b.slice(0,16)) continue;
      let n = 16;
      while (n < a.length && a[n] === b[n]) n++;
      let key = a.slice(0,n);
      if (n < a.length || n < b.length || n === 144) {
        key = key.replace(/[\p{L}\p{N}_]+$/u, "");
      }
      key = key.trimEnd();
      if (key.length < 16 || /[\]@]|[\uD800-\uDBFF]$/.test(key) || alert.test(key)) continue;
      votes.set(key, (votes.get(key) || 0) + 1);
    }

    const gain = ([key, count]) => (key.length - 3) * count;
    const top = [...votes].sort((a,b) => gain(b) - gain(a)).slice(0,48);
    const defs = new Map();
    let header = "";
    for (const [key, count] of top) {
      if (count < 2) continue;
      const parts = pieces(key);
      if ((parts - 3) * count < 30) continue;
      const name = "@" + "ABCDEFGH"[defs.size] + ":";
      const label = "[tuh:literal " + name + " = " + key + "]\n";
      let copies = 0;
      const changed = rows.map((line,i) => {
        if (keep[i] || !line.includes(key)) return line;
        const chunks = line.split(key);
        copies += chunks.length - 1;
        return chunks.join(name);
      });
      if (copies < 3 || (parts - 3) * (copies - 1) < 30 ||
          (key.length - name.length) * copies - label.length < 96) continue;
      defs.set(name, key);
      header += label;
      for (let i = 0; i < rows.length; i++) rows[i] = changed[i];
      if (defs.size === 8) break;
    }
    if (!header) return body;
    const out = rows.join("\n");
    // Reject overlapping aliases or an ambiguous boundary.
    if (out.replace(/@[A-H]:/g, name => defs.get(name)) !== body) return body;
    return header + out;
  }

  // A range describes consecutive source rows after expanding references
  // and aliases. Never infer missing numbers or normalize indentation.
  function packNumbers(lines) {
    const out = [];
    for (let i = 0; i < lines.length;) {
      const match = /^( {0,12})([1-9][0-9]{0,8})([\t: -])/.exec(lines[i]);
      if (!match || protectedRow(lines[i])) {
        out.push(lines[i++]);
        continue;
      }
      const start = Number(match[2]), sep = match[3];
      const width = match[1] ? match[1].length + match[2].length : 0;
      const run = [];
      while (i < lines.length && run.length < 96) {
        const prefix = String(start + run.length).padStart(width) + sep;
        if (!lines[i].startsWith(prefix) || protectedRow(lines[i])) break;
        run.push(lines[i++].slice(prefix.length));
      }
      if (run.length < 12) {
        out.push(...lines.slice(i - run.length, i));
        continue;
      }
      const delimiter = sep === "\t" ? "tab" : sep === " " ? "space" : sep;
      out.push("[tuh:lines " + start + "-" + (start + run.length - 1) +
               " width " + width + " " + delimiter + "]", ...run);
    }
    return out;
  }

  function abbreviate(lines, reads = null) {
    // Index only potential starting rows. Every match still compares
    // full strings including whitespace, and stops at a protected row.
    const out = [], index = new Map();
    const wanted = reads && new Set(lines);
    function remember(id, rows, j) {
      const row = rows[j];
      if ((wanted && !wanted.has(row)) || !row.trim() || protectedRow(row) || alias.test(row)) return;
      const found = index.get(row) || [];
      if (found.length < 12) found.push([id, rows, j]);
      index.set(row, found);
    }
    // Bound history scanning independently of the comparison budget.
    let scan = 98304;
    for (let i = (reads?.length || 0) - 1; i >= 0 && scan > 0; --i) {
      const { id, body } = reads[i];
      const rows = body.split("\n");
      for (let j = 0; j < rows.length && scan-- > 0; ++j) remember(id, rows, j);
    }

    let budget = 120000;
    for (let i = 0; i < lines.length;) {
      let best = null;
      if (budget > 0) {
        for (const [id, rows, j] of index.get(lines[i]) || []) {
          let n = 0, size = 0;
          while (--budget > 0 && i+n < lines.length && lines[i+n] === rows[j+n]
                 && !protectedRow(lines[i+n]) && !alias.test(lines[i+n])) {
            size += lines[i+n].length + 1;
            n++;
          }
          if (size < 48 || (best && n <= best.n)) continue;
          if (size < 160 && pieces(lines.slice(i, i+n).join("\n")) < 16) continue;
          best = { id, j, n };
        }
      }
      if (best) {
        const where = best.id ? "read " + best.id : "here";
        out.push("[tuh:same " + where + " lines " + (best.j+1) + "-" + (best.j+best.n) + "]");
        i += best.n;
      } else {
        out.push(lines[i++]);
        // When matching within one display, only earlier printed rows
        // can become sources. Inserted markers still count in offsets.
        if (!reads) remember(null, out, out.length - 1);
      }
    }
    return out.join("\n");
  }

  function preview(lines, id) {
    const out = [];
    for (let i = 0; i < lines.length;) {
      if (lines[i].includes("\0") && !alert.test(lines[i])) {
        const start = i++;
        while (i < lines.length && lines[i].includes("\0") && !alert.test(lines[i])) i++;
        out.push("[tuh:binary preview, omitted original lines " + (start+1) + "-" + i +
                 ", recall " + id + "]");
      } else {
        out.push(lines[i++]);
      }
    }
    return out.join("\n");
  }

  function format(command, result) {
    const raw = result.output;
    if (typeof command !== "string" || !command || result.exit_code !== 0 ||
        result.session_id != null || result.timed_out || result.interrupted ||
        command.includes("token-use-harness:raw") ||
        (command.match(/[\p{L}\p{N}_.+-]+/gu) || []).some(s => skips.has(s)) ||
        raw.length < 512 || raw.length > 65536 || raw.includes(marker) ||
        /\n(?:diff --git |@@ )/.test(raw)) return raw;

    // A clipped Code Mode display is already shorter than shell stdout.
    // Keep the header and omission marker, and never claim the unseen rows.
    const clipped = /^Warning: truncated output \(original token count: \d+\)\nTotal output lines: \d+\n\n/;
    if (raw.startsWith("Warning: truncated output") &&
        (!clipped.test(raw) || !/…\d+ tokens truncated…/.test(raw))) return raw;
    if (/^\s*(?:[{\[]|diff --git |--- |@@ |<\?xml|-----BEGIN )/.test(raw.replace(clipped, ""))) return raw;

    const binary = raw.includes("\0");
    if (binary) {
      if (clipped.test(raw) || options.binaryPreview !== true || (raw.match(/\0/g) || []).length < 64) return raw;
    } else if (/[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]|\r(?!\n)/.test(raw)) return raw;
    // Keep the CR on a CRLF row. A bare CR is still a terminal control.
    const lines = raw.split("\n");
    if (lines.length > 8192) return raw;
    const saved = load(key) || initial();
    const id = saved.next;
    if (!Number.isSafeInteger(id) || id <= 0 || !Array.isArray(saved.reads)) return raw;
    const reads = saved.reads.slice(1 - maxReads);
    // Leave room for the current result and its displayed representation.
    let size = reads.reduce((n, r) => n + r.raw.length + (r.view || "").length, 0);
    while (size + 2 * raw.length > limit) {
      const first = reads.shift();
      size -= first.raw.length + (first.view || "").length;
    }
    const history = reads.filter(r => !r.binary).map(r => ({ id: r.id, body: r.view || r.raw }));
    let shorter;
    if (binary) {
      shorter = preview(lines, id);
    } else {
      const reused = abbreviate(packNumbers(lines), history);
      // Finalize definitions before choosing same-display line offsets.
      shorter = abbreviate(factor(reused, raw).split("\n"));
    }
    const view = shorter.length + 64 < raw.length ? shorter : null;
    if (binary && !view) return raw;
    reads.push({ id, raw, view, binary });
    store(key, { next: id + 1, reads });
    return "[tuh:read " + id + "]\n" + (view || raw);
  }

  function show(command, result) {
    if (!result || typeof result.output !== "string") throw new TypeError("Expected a shell result");
    let output;
    try { output = format(command, result); }
    catch { output = result.output; } // Storage unavailable. Print the original.
    try { text(output); }
    catch (error) {
      // Never use a failed display as evidence for a subsequent reference.
      if (output !== result.output) store(key, null);
      throw error;
    }
  }
  function find(id) {
    const read = (load(key) || initial()).reads.find(r => r.id === id);
    if (!read) throw new RangeError("Read unavailable or evicted");
    return read;
  }
  show.recall = id => find(id).raw;
  show.view = id => {
    const read = find(id);
    return read.view || read.raw;
  };
  show.clear = () => store(key, null);
  return show;
}

if (typeof module !== "undefined") module.exports = createDisplay;
