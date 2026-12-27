// Optional Code Mode display adapter. Only pass final, visible results here.
// Supply a distinct storage scope per session. Never wrap a parser or a pipe.
function createDisplay({ load, store, text }, scope, options = {}) {
  if (typeof scope !== "string" || !scope) throw new Error("A session scope is required");
  const key = "tuh/display/v2/" + scope;
  const skips = new Set(options.skip || []);
  // Count raw and rendered text together, in UTF-16 code units.
  const maxReads = 384, limit = 3072 * 1024;
  const alert = /\b(?:errors?|warn(?:ings?)?|failed|failure|fatal|traceback|panic|denied)\b/i;
  const marker = "[tuh:";
  const isCite = /\[(?:\+?r\d+|src\d+|here):\d/;
  const initial = () => ({ next: 1, reads: [] });

  // Avoid trading a short, cheap phrase for a long marker. This is a
  // bounded density estimate, not a substitute for a model tokenizer.
  const pieces = value => (value.match(/[A-Za-z]+|[0-9]{1,3}|[^\sA-Za-z0-9]/gu) || []).length;
  const alias = /@[A-H]/;
  const template = /^~[A-P]/;
  const numbers = /[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?/g;
  const protectedRow = row => isCite.test(row) || row.includes(marker) || template.test(row) || alert.test(row) ||
    /^(?:Warning: truncated output|Total output lines:)/.test(row) ||
    /…[0-9]+ tokens truncated…/.test(row);

  // Factor repeated phrases only after cross-read matching. A definition
  // belongs to this display alone. It never covers a warning or a reference.
  function factor(body, raw, narrow = false) {
    if (body.length < 512 || alias.test(raw) || raw.includes("@P/")) return body;
    const rows = body.split("\n");
    const keep = rows.map(protectedRow);
    const windows = [];
    const width = narrow ? 144 : 768;
    // Limit both discovery and replacement work on large or adversarial logs.
    for (let i = 0; i < rows.length && windows.length < 8192; i++) {
      const line = rows[i];
      if (keep[i]) continue;
      for (const {index} of line.matchAll(/(?:^|(?<=[\s:=({\["',;]))(?=\S)/g)) {
        if (line.length - index < 9 || windows.length === 8192) break;
        windows.push(line.slice(index, index + width));
      }
    }
    windows.sort();
    const votes = new Map();
    for (let i = 1; i < windows.length; i++) {
      const a = windows[i-1], b = windows[i];
      if (a.slice(0,9) !== b.slice(0,9)) continue;
      let n = 9;
      while (n < a.length && a[n] === b[n]) n++;
      let key = a.slice(0,n);
      if (n < a.length || n < b.length || n === width) {
        key = key.replace(/[\p{L}\p{N}_]+$/u, "");
      }
      key = key.trimEnd();
      if (key.length < 9 || /[\uD800-\uDBFF]$/.test(key) || alert.test(key)) continue;
      votes.set(key, (votes.get(key) || 0) + 1);
    }

    const gain = ([key, count]) => narrow ? (key.length - 3) * count : (pieces(key) - 3) * count * 4 + key.length * count;
    const top = [...votes].map(pair => [...pair, gain(pair)])
      .sort((a, b) => b[2] - a[2]).slice(0, 96);
    const defs = new Map();
    let header = "";
    for (const [key, count] of top) {
      const parts = pieces(key);
      if ((parts - 3) * count < 9) continue;
      const name = "@" + "ABCDEFGH"[defs.size];
      const label = "[tuh:literal " + name + " = " + key + "]\n";
      let copies = 0;
      const changed = rows.map((line,i) => {
        if (keep[i] || !line.includes(key)) return line;
        const chunks = line.split(key);
        copies += chunks.length - 1;
        return chunks.join(name);
      });
      if (copies < 2 || (parts - 3) * (copies - 1) < 9 ||
          (key.length - name.length) * copies - label.length < 18) continue;
      defs.set(name, key);
      header += label;
      for (let i = 0; i < rows.length; i++) rows[i] = changed[i];
      if (defs.size === 8) break;
    }
    if (!header) return body;
    const out = rows.join("\n");
    // Reject overlapping aliases or an ambiguous boundary.
    if (out.replace(/@[A-H]/g, name => defs.get(name)) !== body) return body;
    const result = header + out;
    // Long candidates can crowd out a shorter, more frequent phrase.
    if (!narrow && defs.size >= 2) return prefer(result, factor(body, raw, true));
    return result;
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
    function parse(line) {
      if (!line || line.includes("#") || protectedRow(line) || alias.test(line)) return null;
      const values = line.match(numbers);
      if (!values || values.length > 96) return null;
      return { values, parts: line.split(numbers) };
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
    const defs = new Map(), patterns = new Map(), expanded = new Set();
    // Do not amplify a malformed entry supplied by the backing store.
    let remaining = 65536;
    function debit(length) {
      if ((remaining -= length) < 0) throw Error("Invalid literal size");
    }
    function columns(pattern) {
      const parts = pattern.split("#");
      if (parts.length < 2 || parts.length > 97) throw Error("Invalid columns");
      return { parts, fixed: pattern.length - parts.length + 1 };
    }
    function fill(i, spec, values) {
      const fields = values.split("|");
      if (!spec || fields.length + 1 !== spec.parts.length) throw Error("Invalid values");
      debit(spec.fixed + values.length - fields.length + 1);
      rows[i] = spec.parts.reduce((s, part, j) => s + fields[j-1] + part);
      expanded.add(i);
    }
    for (let i = 0; i < rows.length; ++i) {
      const line = rows[i];
      const label = /^\[tuh:literal (@[A-H]) = (.+)\]$/s.exec(line);
      const count = table.exec(line);
      const spec = /^\[tuh:template (~[A-P]) = (.+)\]$/s.exec(line);
      if (label) defs.set(label[1], label[2]);
      else if (count) {
        const size = Number(count[1]);
        const pattern = columns(line.slice(count[0].length));
        if (size < 3 || size > 96 || i + size >= rows.length) throw Error("Invalid row count");
        for (let n = size; n > 0; --n) {
          ++i;
          fill(i, pattern, rows[i]);
        }
      } else if (spec) {
        patterns.set(spec[1], columns(spec[2]));
      } else if (patterns.size && template.test(line)) {
        fill(i, patterns.get(line.slice(0,2)), line.slice(2));
      } else if (defs.size && alias.test(line) && !line.includes(marker)) {
        rows[i] = line.replace(/@[A-H]/g, name => {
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

  // A slice cites a contiguous part of one earlier plain row. Keep the
  // changed text inline. Limit both candidates and compared characters.
  function slices(lines) {
    const wanted = new Map();
    const eligible = line => line.length >= 32 && !protectedRow(line) && !alias.test(line);
    function keys(line) {
      return [line.trimStart().slice(0,24), line.trimEnd().slice(-24)];
    }
    for (const line of lines) {
      if (eligible(line)) for (const k of keys(line)) if (k.length === 24) wanted.set(k, []);
    }
    let budget = 480000;
    function save(id, row, j, expanded, source) {
      if (!wanted.size || row.length < 32 || expanded?.has(j)) return;
      for (const key of keys(row)) {
        const list = wanted.get(key);
        if (list && list.length < 24 && eligible(row)) list.push({id, row, j, source});
      }
    }
    function shorten(line) {
      if (!wanted.size || !eligible(line) || budget <= 0) return line;
      const tags = keys(line);
      let best = null;
      for (const [side, key] of tags.entries()) {
        for (const {id, row, j, source} of wanted.get(key) || []) {
          let a = side ? line.trimEnd().length : line.length - line.trimStart().length;
          let b = side ? row.trimEnd().length : row.length - row.trimStart().length;
          let n = 0;
          while (a && b && --budget > 0 && line[a-1] === row[b-1]) { a--; b--; }
          while (a+n < line.length && b+n < row.length && --budget > 0 && line[a+n] === row[b+n]) n++;
          if (n < 32 || (best && n <= best.n) || /[\uDC00-\uDFFF]/.test(line[a]) ||
              /[\uD800-\uDBFF]/.test(line[a+n-1])) continue;
          if (pieces(line.slice(a,a+n)) < 15) continue;
          best = {a, n, label: (source ? "[src" : "[r") + id + ":" + (j+1) + "@" + (b+1) + "-" + (b+n) + "]"};
        }
      }
      if (!best) return line;
      return line.slice(0,best.a) + best.label + line.slice(best.a + best.n);
    }
    return {save, shorten};
  }

  function abbreviate(lines, reads = null) {
    // Index only potential starting rows. Every full-row match compares
    // full strings including whitespace, and stops at a protected row.
    const out = [], index = new Map();
    const wanted = reads && new Set(lines);
    const clips = reads && slices(lines);
    function remember(id, rows, j, expanded, source = false) {
      const row = rows[j];
      clips?.save(id, row, j, expanded, source);
      if ((wanted && !wanted.has(row)) || !row.trim() || protectedRow(row) || alias.test(row)) return;
      const found = index.get(row) || [];
      if (found.length < 40) found.push({id, rows, j, expanded, source});
      index.set(row, found);
    }
    // Bound history scanning independently of the comparison budget.
    let scan = 98304, rawScan = 98304;
    for (let i = (reads?.length || 0) - 1; i >= 0 && scan > 0; --i) {
      const { id, body, original } = reads[i];
      const rows = body.split("\n");
      const expanded = body.includes("[tuh:template ") || body.includes("[tuh:rows ") || body.includes("[tuh:literal ")
        ? literalRows(rows) : null;
      for (let j = 0; j < rows.length && scan-- > 0; ++j) remember(id, rows, j, expanded);
      // A compressed view can separate adjacent lines or hide a matching
      // prefix. Index the same read's cached input separately. This never
      // follows another marker or consults unseen output from a command.
      if (original && rawScan > 0) {
        const source = original.split("\n");
        for (let j = 0; j < source.length && rawScan-- > 0; ++j) {
          remember(id, source, j, null, true);
        }
      }
    }

    let budget = 200000;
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
        for (const {id, rows, j, expanded, source} of index.get(lines[i]) || []) {
          let n = 0, size = 0, literal = false;
          while (--budget > 0 && i+n < lines.length && lines[i+n] === rows[j+n]
                 && !protectedRow(lines[i+n]) && !alias.test(lines[i+n])) {
            if (expanded?.has(j+n)) literal = true;
            size += lines[i+n].length + 1;
            n++;
          }
          if (size < 26 || (best && n < best.n)) continue;
          // For equal spans, prefer visible text to an original-only range.
          if (best && n === best.n && (source || !best.source)) continue;
          if (size < 160 && pieces(lines.slice(i, i+n).join("\n")) < 11) continue;
          best = { id, j, n, literal, source };
        }
      }
      if (best) {
        const prefix = best.source ? "src" : best.literal ? "+r" : "r";
        const where = best.id ? prefix + best.id : "here";
        const end = best.n > 1 ? "-" + (best.j + best.n) : "";
        out.push("[" + where + ":" + (best.j+1) + end + "]");
        i += best.n;
      } else {
        out.push(lines[i++]);
        // When matching within one display, only earlier printed rows
        // can become sources. Inserted markers still count in offsets.
        if (!reads) remember(null, out, out.length - 1);
      }
    }
    if (!reads) return out.join("\n");
    return [out.join("\n"), out.map(clips.shorten).join("\n")];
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

  // Fit one definition to matching rows that need not be adjacent.
  function scatter(body, raw) {
    if (/~[A-P]/.test(raw)) return body;
    const lines = body.split("\n"), groups = new Map();
    for (let i = 0; i < lines.length; i++) {
      const line = lines[i];
      if (line.length < 10 || line.includes("#") || protectedRow(line) || alias.test(line)) continue;
      const values = line.match(numbers);
      if (!values || values.length > 96) continue;
      const key = line.replace(numbers, "#");
      if (!groups.has(key)) groups.set(key, []);
      groups.get(key).push({i, values});
    }
    const choices = [];
    for (const [key, group] of groups) {
      if (group.length < 3) continue;
      const parts = key.split("#");
      const fixed = group[0].values.map((val, j) => group.every(r => r.values[j] === val));
      let pattern = parts[0];
      for (let j = 0; j < fixed.length; ++j) {
        pattern += (fixed[j] ? group[0].values[j] : "#") + parts[j+1];
      }
      if (!pattern.includes("#")) continue;
      const rows = group.map(r => r.values.filter((v,j) => !fixed[j]).join("|"));
      const old = group.map(r => lines[r.i]).join("\n"), packed = rows.join("\n~A");
      const gain = pieces(old) - pieces(packed) - pieces(pattern) - 12;
      if (gain >= 6 && old.length > packed.length + pattern.length + 40) {
        choices.push({pattern, rows, group, gain});
      }
    }
    if (!choices.length) return body;
    const labels = [];
    choices.sort((a, b) => b.gain - a.gain);
    for (const {pattern, rows, group} of choices.slice(0,16)) {
      const name = "~" + "ABCDEFGHIJKLMNOP"[labels.length];
      labels.push("[tuh:template " + name + " = " + pattern + "]");
      group.forEach((r,j) => {lines[r.i] = name + rows[j];});
    }
    return labels.concat(lines).join("\n");
  }

  function localLayout(body) {
    const plain = body.split("\n"), packed = numericRows(plain);
    const out = abbreviate(packed);
    return packed.length === plain.length ? out : prefer(out, abbreviate(plain));
  }

  // The order of substitutions matters. Evaluate each candidate with
  // its own row offsets and charge definition headers before selecting.
  function layout(body, raw) {
    function bestLocal(source) {
      const factored = factor(source, raw);
      const result = localLayout(factored);
      return factored === source ? result : prefer(result, localLayout(source));
    }
    const normal = bestLocal(body);
    const scattered = scatter(body, raw);
    return scattered === body ? normal : prefer(normal, bestLocal(scattered));
  }

  function format(command, result) {
    const raw = result.output;
    if (typeof command !== "string" || !command || result.exit_code !== 0 ||
        result.session_id != null || result.timed_out || result.interrupted ||
        command.includes("token-use-harness:raw") ||
        (command.match(/[\p{L}\p{N}_.+-]+/gu) || []).some(s => skips.has(s)) ||
        raw.length < 200 || raw.length > 65536 || raw.includes(marker) || isCite.test(raw) ||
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
    const history = reads.filter(r => !r.binary).map(r => ({
      id: r.id, body: r.view || r.raw, original: r.view ? r.raw : null
    }));
    let shorter;
    if (binary) {
      shorter = preview(lines, id);
    } else {
      const [whole, sliced] = abbreviate(packNumbers(lines), history);
      shorter = layout(sliced, raw);
      if (whole !== sliced) shorter = prefer(shorter, layout(whole, raw));
    }
    const view = shorter.length + 30 < raw.length &&
      (binary || pieces(shorter) + 9 < pieces(raw)) ? shorter : null;
    if (binary && !view) return raw;
    if (!view && raw.length < 512) return raw;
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
  function range(id, first, last, source) {
    const read = find(id);
    if (source && read.binary) throw new RangeError("Binary preview");
    const rows = (source ? read.raw : read.view || read.raw).split("\n");
    if (!Number.isSafeInteger(first) || !Number.isSafeInteger(last) ||
        first < 1 || last < first || last > rows.length) throw new RangeError("Invalid rows");
    if (!source) literalRows(rows);
    const result = rows.slice(first-1, last);
    if (result.some(row => row.includes(marker) || isCite.test(row))) throw new RangeError("Contains a marker");
    return result.join("\n");
  }
  show.rows = (id, first, last = first) => range(id, first, last, false);
  show.source = (id, first, last = first) => range(id, first, last, true);
  show.clear = () => store(key, null);
  // Same one-based inclusive convention as rows, using JS string offsets.
  function slice(line, first, last) {
    if (!Number.isSafeInteger(first) || !Number.isSafeInteger(last) ||
        first < 1 || last < first || last > line.length ||
        /[\uDC00-\uDFFF]/.test(line[first-1]) || /[\uD800-\uDBFF]/.test(line[last-1])) {
      throw new RangeError("Invalid slice");
    }
    return line.slice(first-1, last);
  }
  show.slice = (id, row, first, last) => slice(show.rows(id, row), first, last);
  show.sourceSlice = (id, row, first, last) => slice(show.source(id, row), first, last);
  return show;
}

if (typeof module !== "undefined") module.exports = createDisplay;
