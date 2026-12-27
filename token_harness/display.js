// Optional Code Mode display adapter. Only pass final, visible results here.
// Supply a distinct storage scope per session. Never wrap a parser or a pipe.
function createDisplay({ load, store, text }, scope, options = {}) {
  if (typeof scope !== "string" || !scope) throw new Error("A session scope is required");
  const key = "tuh/display/v1/" + scope;
  const skips = new Set(options.skip || []);
  // Count raw and rendered text together, in UTF-16 code units.
  const maxReads = 320, limit = 2304 * 1024;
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
      if (key.length < 16 || /[\uD800-\uDBFF]$/.test(key) || alert.test(key)) continue;
      votes.set(key, (votes.get(key) || 0) + 1);
    }

    const gain = ([key, count]) => (key.length - 3) * count;
    const top = [...votes].sort((a,b) => gain(b) - gain(a)).slice(0,64);
    const defs = new Map();
    let header = "";
    for (const [key, count] of top) {
      const parts = pieces(key);
      if ((parts - 3) * count < 18) continue;
      const name = "@" + "ABCDEFGH"[defs.size] + ":";
      const label = "[tuh:literal " + name + " = " + key + "]\n";
      let copies = 0;
      const changed = rows.map((line,i) => {
        if (keep[i] || !line.includes(key)) return line;
        const chunks = line.split(key);
        copies += chunks.length - 1;
        return chunks.join(name);
      });
      if (copies < 2 || (parts - 3) * (copies - 1) < 18 ||
          (key.length - name.length) * copies - label.length < 60) continue;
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

  // Keep every numeric spelling. Only factor adjacent rows with identical
  // text between the numbers. Columns constant throughout stay in the label.
  const table = /^\[tuh:rows (\d+)\] /;
  function numericRows(lines) {
    const number = /[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?/g;
    function parse(line) {
      if (!line || line.includes("#") || protectedRow(line) || alias.test(line)) return null;
      const values = line.match(number);
      if (!values || values.length > 96) return null;
      return { values, parts: line.split(number) };
    }
    const out = [];
    for (let i = 0; i < lines.length;) {
      const first = parse(lines[i]);
      if (!first) { out.push(lines[i++]); continue; }
      const {parts, values} = first, group = [values];
      const fixed = values.map(() => true);
      const start = i++;
      while (i < lines.length && group.length < 96) {
        const row = parse(lines[i]);
        if (!row || row.parts.length !== parts.length ||
            row.parts.some((part,j) => part !== parts[j])) break;
        row.values.forEach((v,j) => { if (v !== values[j]) fixed[j] = false; });
        group.push(row.values);
        i++;
      }
      if (group.length >= 3 && fixed.includes(false)) {
        let pattern = parts[0];
        for (let j = 0; j < values.length; ++j) {
          pattern += (fixed[j] ? values[j] : "#") + parts[j+1];
        }
        const label = "[tuh:rows " + group.length + "] " + pattern;
        const rows = group.map(row => row.filter((v,j) => !fixed[j]).join("|"));
        const old = lines.slice(start,i).join("\n"), packed = [label,...rows].join("\n");
        if (old.length - packed.length >= 48 && pieces(old) - pieces(packed) >= 16) {
          out.push(label,...rows);
          continue;
        }
      }
      out.push(...lines.slice(start,i));
    }
    return out;
  }

  // Restore only self-contained literals. Keep one slot per displayed row
  // and leave all control lines in place so no match can traverse a reference.
  function literalRows(rows) {
    const defs = new Map(), expanded = new Set();
    // Do not amplify a malformed entry supplied by the backing store.
    let remaining = 65536;
    function debit(length) {
      if ((remaining -= length) < 0) throw Error("Invalid literal size");
    }
    for (let i = 0; i < rows.length; ++i) {
      const line = rows[i];
      const label = /^\[tuh:literal (@[A-H]:) = (.+)\]$/s.exec(line);
      const count = table.exec(line);
      if (label) defs.set(label[1], label[2]);
      else if (count) {
        const parts = line.slice(count[0].length).split("#");
        const size = Number(count[1]);
        const fixed = parts.reduce((n,part) => n + part.length, 0);
        if (size < 3 || size > 96 || parts.length < 2 || parts.length > 97 ||
            i + size >= rows.length) throw Error("Invalid row count");
        for (let n = size; n > 0; --n) {
          const fields = rows[++i].split("|");
          if (fields.length + 1 !== parts.length) throw Error("Invalid columns");
          debit(fixed + fields.reduce((n,value) => n + value.length, 0));
          rows[i] = parts.reduce((s,part,j) => s + fields[j-1] + part);
          expanded.add(i);
        }
      } else if (defs.size && alias.test(line) && !line.includes(marker)) {
        rows[i] = line.replace(/@[A-H]:/g, name => {
          const value = defs.get(name);
          if (!value) throw Error("Missing literal");
          debit(value.length);
          return value;
        });
        expanded.add(i);
      }
    }
    return expanded;
  }

  function abbreviate(lines, reads = null) {
    // Index only potential starting rows. Every match still compares
    // full strings including whitespace, and stops at a protected row.
    const out = [], index = new Map();
    const wanted = reads && new Set(lines);
    function remember(id, rows, j, expanded) {
      const row = rows[j];
      if ((wanted && !wanted.has(row)) || !row.trim() || protectedRow(row) || alias.test(row)) return;
      const found = index.get(row) || [];
      if (found.length < 12) found.push([id, rows, j, expanded]);
      index.set(row, found);
    }
    // Bound history scanning independently of the comparison budget.
    let scan = 98304;
    for (let i = (reads?.length || 0) - 1; i >= 0 && scan > 0; --i) {
      const { id, body } = reads[i];
      const rows = body.split("\n");
      const expanded = body.includes("[tuh:rows ") || body.includes("[tuh:literal ")
        ? literalRows(rows) : null;
      for (let j = 0; j < rows.length && scan-- > 0; ++j) remember(id, rows, j, expanded);
    }

    let budget = 120000;
    for (let i = 0; i < lines.length;) {
      const count = table.exec(lines[i]);
      if (count) {
        const end = i + 1 + Number(count[1]);
        out.push(...lines.slice(i,end));
        i = end;
        continue;
      }
      let best = null;
      if (budget > 0) {
        for (const [id, rows, j, expanded] of index.get(lines[i]) || []) {
          let n = 0, size = 0, literal = false;
          while (--budget > 0 && i+n < lines.length && lines[i+n] === rows[j+n]
                 && !protectedRow(lines[i+n]) && !alias.test(lines[i+n])) {
            if (expanded?.has(j+n)) literal = true;
            size += lines[i+n].length + 1;
            n++;
          }
          if (size < 48 || (best && n <= best.n)) continue;
          if (size < 160 && pieces(lines.slice(i, i+n).join("\n")) < 16) continue;
          best = { id, j, n, literal };
        }
      }
      if (best) {
        const where = best.id ? (best.literal ? "expand r" : "r") + best.id : "here";
        const end = best.n > 1 ? "-" + (best.j + best.n) : "";
        out.push("[tuh:" + where + ":" + (best.j+1) + end + "]");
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

  // Mixed commands may print a data sample followed by a listing or source.
  // Require multiple lines that cannot be part of JSON (including JSONL).
  // Never evaluate a report or walk its nested structure.
  function mixedReport(main) {
    if (!/^(?:\{\s*["']|\[\s*["'{\[(\d.-])/.test(main) ||
        /^(?:--- |@@ |diff --git |<\?xml|-----BEGIN )/m.test(main)) return false;
    let evidence = 0;
    for (const line of main.split("\n").slice(1)) {
      if (/^\s*(?:true|false|null|NaN|Infinity)\b/.test(line)) continue;
      const listing = /^(?:[-d][rwx-]{9}|\/[^/]|[0-9]+:[^/])/.test(line);
      const code = /^\s*(?:(?:if|for|return|def|import) |[A-Za-z_]\w*\s*=(?!=))/.test(line);
      const text = /^[A-Za-z_][\w.-]*[ \t(=:/]/.test(line);
      if ((listing || code || text) && ++evidence >= 2) return true;
    }
    return false;
  }

  // Balance punctuation and word count with the length of the text.
  function prefer(a, b) {
    const cost = value => 4 * pieces(value) + value.length;
    return cost(a) <= cost(b) ? a : b;
  }

  function localLayout(body) {
    const plain = body.split("\n"), packed = numericRows(plain);
    const out = abbreviate(packed);
    return packed.length === plain.length ? out : prefer(out, abbreviate(plain));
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
    const main = raw.replace(clipped, "").trimStart();
    if (/^[\[{]/.test(main) && !mixedReport(main)) return raw;
    if (/^(?:diff --git |--- |@@ |<\?xml|-----BEGIN )/.test(main)) return raw;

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
      // Resolve offsets separately for each layout. A phrase or column
      // substitution can break a longer repeated block in the same result.
      const factored = factor(reused, raw);
      shorter = localLayout(factored);
      if (factored !== reused) shorter = prefer(shorter, localLayout(reused));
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
  // Resolve the exact displayed offsets used by a citation. Do not follow
  // links recursively or confuse display offsets with raw source numbers.
  show.rows = (id, first, last = first) => {
    const rows = show.view(id).split("\n");
    if (!Number.isSafeInteger(first) || !Number.isSafeInteger(last) ||
        first < 1 || last < first || last > rows.length) throw new RangeError("Invalid rows");
    literalRows(rows);
    const result = rows.slice(first-1, last);
    if (result.some(row => row.includes(marker))) throw new RangeError("Contains a marker");
    return result.join("\n");
  };
  show.clear = () => store(key, null);
  return show;
}

if (typeof module !== "undefined") module.exports = createDisplay;
