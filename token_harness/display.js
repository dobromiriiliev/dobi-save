// Optional Code Mode display adapter. Only pass final, visible results here.
// Supply a distinct storage scope per session. Never wrap a parser or a pipe.
// Only the injected tokenizer opts in. Caller-supplied counters keep
// their original argument list, receiver and evaluation order.
const boundedCounts = new WeakMap();

// ASCII equivalents of the two window-start expressions in sortedWindows.
// A character may contribute to both scans, including duplicate votes.
const space = 1, punctuation = 2, beforeText = 4, beforeLetter = 8;
const lower = 16, upper = 32, digit = 64, separator = 128, letter = lower | upper;
const windowFlags = new Uint8Array(128);
for (const [kind, chars] of [
  [space, " \t\r\n\v\f"], [separator, ":=({[\"',;"], [punctuation, ",:;{}()[]\"'"],
  [beforeText, "|/\\\x60*%#&!?~<>^$@"], [beforeLetter, "._>+]-"],
  [lower, "abcdefghijklmnopqrstuvwxyz"], [upper, "ABCDEFGHIJKLMNOPQRSTUVWXYZ"], [digit, "0123456789"]
]) {
  for (const c of chars) windowFlags[c.charCodeAt(0)] |= kind;
}
function createDisplay({ load, store, text }, scope, options = {}) {
  if (typeof scope !== "string" || !scope) throw new Error("A session scope is required");
  const key = "tuh/display/v2/" + scope;
  const countBelow = boundedCounts.get(options.count);
  function priceBelow(value, best) {
    return countBelow ? countBelow(value, best) : options.count(value);
  }
  function cheaper(candidate, baseline) {
    if (!countBelow) return options.count(candidate) < options.count(baseline);
    const best = options.count(baseline);
    return countBelow(candidate, best) < best;
  }
  function firstWins(a, b) {
    return countBelow ? !cheaper(b, a) : options.count(a) <= options.count(b);
  }
  const skips = new Set([...(options.skip || []), "read-excerpts", "lens-read", "token-lens"]);
  // Count raw and rendered text together, in UTF-16 code units.
  const maxReads = 384, limit = 3072 * 1024;
  const alert = /\b(?:errors?|warn(?:ings?)?|failed|failure|fatal|traceback|panic|denied)\b/i;
  const marker = "[tuh:";
  const isCite = /\[(?:\+?r\d+|src\d+|here):\d/;
  const initial = () => ({ next: 1, reads: [] });

  // Avoid trading a short, cheap phrase for a long marker. This is a
  // bounded density estimate, not a substitute for a model tokenizer.
  const pieces = value => (value.match(/[A-Za-z]+|[0-9]{1,3}|[^\sA-Za-z0-9]/gu) || []).length;
  const alphabet = "ABCDEFGHIJKLMNOP";
  const alias = /@[A-P]/;
  const template = /^~[A-P]/;
  const numbers = /[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?/g;
  const protectedRow = row => isCite.test(row) || row.includes(marker) || template.test(row) || alert.test(row) ||
    /^(?:Warning: truncated output|Total output lines:)/.test(row) ||
    /…[0-9]+ tokens truncated…/.test(row);

  // White-space and punctuation must match exactly across the run.
  // The existing row decoder accepts literal fields, including leading zeroes.
  function fieldRows(body, raw) {
    const lines = body.split("\n"), out = [];
    const groups = new Map();
    const fields = /[^\x00-\x7f]/.test(body) ? /[\p{L}\p{M}\p{N}_]+/gu : /[a-zA-Z0-9_]+/g;
    function parse(line, i) {
      if (line.length < 12 || line.length > 2048 || /[#\r]/.test(line) ||
          protectedRow(line) || alias.test(line)) return null;
      const values = line.match(fields);
      if (!values || values.length > 64) return null;
      const shape = line.replace(fields, "#");
      if (!groups.has(shape)) groups.set(shape, []);
      groups.get(shape).push({i,values});
      return {values, shape};
    }
    let next = parse(lines[0],0);
    for (let i = 0; i < lines.length;) {
      const first = next, start = i++;
      next = i < lines.length && parse(lines[i],i);
      if (!first || !next || first.shape !== next.shape) { out.push(lines[start]); continue; }
      const rows = [first.values];
      while (next && first.shape === next.shape && rows.length < 96) {
        rows.push(next.values);
        next = ++i < lines.length && parse(lines[i],i);
      }
      if (rows.length >= 3) {
        const variable = first.values.map((v,j) => rows.some(row => row[j] !== v));
        const parts = first.shape.split("#");
        const pattern = first.values.reduce((a,v,j) => a + (variable[j] ? "#" : v) + parts[j+1],parts[0]);
        if (pattern.includes("#") && pattern.length >= 10) {
          const values = rows.map(row => row.filter((_,j) => variable[j]).join("|"));
          const group = ["[tuh:rows " + rows.length + "] " + pattern, ...values];
          if (cheaper(group.join("\n"), lines.slice(start,i).join("\n"))) {
            out.push(...group);
            continue;
          }
        }
      }
      out.push(...lines.slice(start,i));
    }
    const consecutive = out.length === lines.length ? body : abbreviate(out);
    // Reuse the parsed columns across gaps. Place definitions before the
    // rows so a reader can expand each occurrence in one pass.
    if (/~[A-P]/.test(raw)) return consecutive;
    const scattered = templates(body,lines,groups,true);
    if (scattered === body) return consecutive;
    const packed = abbreviate(scattered.split("\n"));
    return prefer(consecutive, packed);
  }

  // The priced pass uses exactly the same wide windows as the first pass.
  // This map belongs to one staged adaptive display.
  const frequencies = new Map();
  const scored = new Map();
  function sortedWindows(rows, keep) {
    const windows = [];
    const width = 256;
    // Try the separator itself as well as the field after it. This catches
    // recurring syntax around a changing value in code or a structured log.
    // Bound extra starts separately so dense rows cannot starve later rows.
    const boundary = /(?:(?<=[|/\\])(?=\S)|(?=\s\S)|(?=[,:;{}()\[\]"'])|(?<=[\x60*%#&!?~<>^$@])(?=\S)|(?<=[._>+\]\-])(?=\p{L})|(?<=\p{Ll})(?=\p{Lu})|(?<=\d)(?=\p{L})|(?<=\p{L})(?=\d))/gu;
    let fields = 4096;
    for (let i = 0; i < rows.length && windows.length < 8192; i++) {
      const line = rows[i];
      if (keep[i] || line.length < 7) continue;
      // Keep primary starts ahead of extra fields when the budget fills.
      // Very long lines can hit the cap early, so avoid a full ASCII probe.
      if (line.length <= 8192 && !/[^\x00-\x7f]/.test(line)) {
        windows.push(line.slice(0, width)); // Indentation or first nonspace.
        const last = line.length - 7;
        let prev = windowFlags[line.charCodeAt(0)];
        for (let j = 1; j <= last && windows.length < 8192; j++) {
          const cur = windowFlags[line.charCodeAt(j)];
          if ((prev & (space | separator)) && !(cur & space)) windows.push(line.slice(j, j + width));
          prev = cur;
        }
        prev = 0;
        for (let j = 0; fields && j <= last && windows.length < 8192; j++) {
          const cur = windowFlags[line.charCodeAt(j)];
          if ((cur & punctuation) || ((prev & beforeText) && !(cur & space)) ||
              ((cur & space) && !(windowFlags[line.charCodeAt(j+1)] & space)) ||
              ((prev & (beforeLetter | digit)) && (cur & letter)) ||
              ((prev & lower) && (cur & upper)) || ((prev & letter) && (cur & digit))) {
            windows.push(line.slice(j, j + width));
            fields--;
          }
          prev = cur;
        }
        continue;
      }
      // Include leading indentation as part of a repeated code prefix.
      if (/^\s/.test(line)) windows.push(line.slice(0, width));
      for (const {index} of line.matchAll(/(?:^|(?<=[\s:=({\["',;]))(?=\S)/g)) {
        if (line.length - index < 7 || windows.length === 8192) break;
        windows.push(line.slice(index, index + width));
      }
      if (fields) {
        for (const {index} of line.matchAll(boundary)) {
          if (line.length - index < 7 || windows.length === 8192) break;
          windows.push(line.slice(index, index + width));
          if (--fields === 0) break;
        }
      }
    }
    return windows.sort();
  }

  function collect(sorted, narrow) {
    // Truncation preserves lexicographic order and all duplicate votes.
    // Narrow windows have the exact same start positions and budgets.
    const width = narrow ? 64 : 256;
    const windows = sorted;
    // Cutting sorted windows to a common width preserves order. Reuse
    // adjacent prefix lengths from the full pass, without slicing again.
    const cached = sorted.prefix;
    const prefix = sorted.prefix ??= new Uint16Array(windows.length);
    // All windows sharing a prefix are contiguous. Close each prefix at
    // the end of its interval, counting duplicates AND longer variants.
    const votes = new Map(), stack = [];
    for (let i = 1; i <= windows.length; i++) {
      const a = windows[i-1], b = windows[i] || "";
      let n;
      if (!narrow || !cached) {
        n = 0;
        if (a === b) n = a.length;
        else while (n < a.length && a[n] === b[n]) n++;
        prefix[i-1] = n;
        n = Math.min(n,width);
      } else n = Math.min(width,prefix[i-1]);
      let first = i - 1;
      while (stack.length && stack[stack.length-1].n > n) {
        const entry = stack.pop();
        first = entry.first;
        let key = a.slice(0,entry.n);
        if (entry.trim) key = key.replace(/[^\x00-\x7f]/.test(key) ? /[\p{L}\p{N}_]+$/u : /[A-Za-z0-9_]+$/, "");
        // A shared prefix may end midway through a numeric field. Keep
        // its sign and digits together, including leading zeroes.
        if (entry.n < width && /\d/.test(a[entry.n])) key = key.replace(/[-+]?[.\d]*$/, "");
        // Keep shared padding, including a trailing space before a field.
        // Never include the CR of a CRLF line ending in the definition.
        key = key.replace(/\r$/, "");
        // Keep mantissas and exponents legible when the value changes.
        if (/^[eE][+-]\d/.test(key) || /[+-]\.$/.test(key)) continue;
        if (key.length < 7 || !key.trim() || /[\uD800-\uDBFF]$/.test(key) || alert.test(key)) continue;
        votes.set(key, Math.max(votes.get(key) || 0, i - first));
      }
      if (n >= 7 && (!stack.length || stack[stack.length-1].n < n)) {
        // Try a literal prefix on the wide pass and whole words on the
        // narrow pass. Never clip a candidate at an arbitrary window edge.
        stack.push({n, first, trim: (narrow && a !== b) || n === width});
      }
    }

    return votes;
  }

  // Factor repeated phrases only after cross-read matching. A definition
  // belongs to this display alone. It never covers a warning or a reference.
  function factor(body, raw, narrow = false, reserved = null, priced = false, sorted = null) {
    if (body.length < (priced ? 96 : 512) || alias.test(raw)) return body;
    const rows = body.split("\n");
    const keep = rows.map((row, i) => reserved?.has(i) || protectedRow(row));
    const reusable = !narrow && !reserved && options.adaptive === false && options.count;
    let votes = reusable && frequencies.get(body);
    if (!votes) {
      sorted ??= sortedWindows(rows,keep);
      votes = collect(sorted,narrow);
      if (reusable && !priced && frequencies.size < 6) frequencies.set(body,votes);
    }
    const label = (name, key) => "[tuh:literal " + name + " = " + key + "]\n";
    const choices = [];
    // A compact entry costs a few delimiters plus its share of the
    // preamble. Charge long words, mixed-case boundaries and indentation
    // that a simple count of punctuation and word runs misses.
    const aliasCost = 1.5, headerCost = 6;
    for (const [key, count] of votes) {
      const units = (key.length - 2) * count - label("@A", key).length;
      if (units < (priced ? -8 : 8)) continue;
      // Identical literal keys occur in wide, narrow and priced passes.
      // Only the vote count changes. Bound this cache to one display.
      let score = scored.get(key);
      if (!score) {
        const cost = pieces(key) - (key.match(/[^\x00-\x7f]/.test(key) ? /[^\s\p{L}\p{N}]{2}/gu : /[^\sA-Za-z0-9]{2}/g) || []).length;
        score = {
          perCopy: cost - aliasCost + (key.match(/[a-z]{9,}|[a-z][A-Z]| {4,}/g) || []).length,
          overhead: cost + headerCost
        };
        if (scored.size < 8192) scored.set(key,score);
      }
      const {perCopy,overhead} = score;
      const net = perCopy * count - overhead;
      if ((net > 0 && units >= 8) || (priced && units >= -8 && count >= 2)) {
        choices.push({key, perCopy, overhead, gain: narrow ? units : 24 * net + units});
      }
    }
    const top = choices.sort((a,b) => b.gain - a.gain).slice(0,256);
    if (priced) {
      // Rank the bounded shortlist by tokenizer cost. Recheck each edit
      // in context since punctuation can merge with surrounding tokens.
      for (const c of top) {
        const cost = options.count(c.key);
        c.gain = (cost - 1) * votes.get(c.key) - cost - 3;
      }
      top.sort((a,b) => b.gain - a.gain);
      top.length = Math.min(64, top.length);
    }
    let work = 96000;
    const defs = new Map();
    let header = "";
    for (const {key, perCopy, overhead} of top) {
      const name = "@" + alphabet[defs.size];
      const definition = label(name, key);
      // Recount disjoint matches after earlier substitutions. Never nest
      // definitions, nor commit a candidate that no longer pays for itself.
      const edits = [];
      let copies = 0;
      for (let i = 0; i < rows.length; i++) {
        if (keep[i] || !rows[i].includes(key)) continue;
        const chunks = rows[i].split(key);
        copies += chunks.length - 1;
        edits.push([i, chunks.join(name)]);
      }
      if (copies < 2 || (!priced && (perCopy * copies <= overhead ||
          (key.length - name.length) * copies - definition.length < 8))) continue;
      if (priced) {
        if ((work -= edits.reduce((n,[i]) => n + rows[i].length,0)) < 0) break;
        const prefix = /&[A-P]/.test(raw) ? "@" : "&";
        const charge = str => options.count(str.replace(/@[A-P]/g, t => prefix + t[1]));
        const saved = edits.reduce((n,[i,line]) => n + charge(rows[i]) - charge(line),0);
        if (saved <= charge(name + "=" + key + "|\n")) continue;
      }
      defs.set(name, key);
      header += definition;
      for (const [i,line] of edits) rows[i] = line;
      if (defs.size === alphabet.length) break;
    }
    if (!header) return body;
    const out = rows.join("\n");
    // Reject overlapping aliases or an ambiguous boundary.
    if (out.replace(/@[A-P]/g, name => defs.get(name)) !== body) return body;
    const result = header + out;
    // Long candidates can crowd out a shorter, more frequent phrase.
    if (!narrow && !priced) {
      return prefer(result, factor(body, raw, true, reserved, false, sorted));
    }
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
      // Longer labels repay the range header in fewer rows.
      if (run.length < (start >= 1000 ? 9 : 12)) {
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
    let localAlias;
    // Normalize the compact preamble to the original control rows before
    // indexing. A definition must never be used as evidence or as a slice.
    const compact = rows[0].startsWith("[tuh:dict ");
    if (compact) {
      const lead = /^\[tuh:dict ([1-9]|1[0-6])\] /.exec(rows[0]);
      if (!lead || rows.length <= Number(lead[1])) throw Error("Invalid dictionary");
      rows[0] = rows[0].slice(lead[0].length);
      for (let i = 0; i < Number(lead[1]); ++i) {
        const entry = /^([@%&][A-P])=(.+)\|$/s.exec(rows[i]);
        if (!entry || entry[1][1] !== alphabet[i]) throw Error("Invalid definition");
        rows[i] = "[tuh:literal " + entry[1] + " = " + entry[2] + "]";
      }
    }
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
      const label = /^\[tuh:literal ([@%&][A-P]) = (.+)\]$/s.exec(line);
      const count = table.exec(line);
      const spec = /^\[tuh:template (~[A-P]) = (.+)\]$/s.exec(line);
      if (label) {
        const name = label[1];
        if (!localAlias) {
          // In pre-v0.18.0 views %I or @J may be literal data.
          localAlias = new RegExp(name[0] + (compact ? "[A-P]" : "[A-H]"), "g");
        }
        if (!name.match(localAlias) || defs.has(name)) throw Error("Invalid literal");
        defs.set(name, label[2]);
      } else if (count) {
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
      } else if (defs.size && !line.includes(marker)) {
        let used = false;
        rows[i] = line.replace(localAlias, name => {
          used = true;
          const value = defs.get(name);
          if (!value) throw Error("Missing literal");
          debit(value.length);
          return value;
        });
        if (used) expanded.add(i);
      }
    }
    return expanded;
  }

  // A slice cites a contiguous part of one earlier plain row. Keep the
  // changed text inline. Limit both candidates and compared characters.
  function slices(lines) {
    const wanted = new Map(), interior = new Map();
    const minSpan = 26;
    const eligible = line => line.length >= minSpan && !protectedRow(line) && !alias.test(line);
    function keys(line) {
      return [line.trimStart().slice(0,24), line.trimEnd().slice(-24)];
    }

    // Winnow Gear-style hashes of 16 UTF-16 units. Shifting twice per
    // unit forgets the preceding text after 16 steps. Select the rightmost
    // minimum per 16-hash window, even when offsets differ between reads.
    // Allocate only when a complete window exists. A bucket is 1 for a
    // query seed and 2 once history has a candidate. Collisions only add
    // probes. Matching still requires the full key and exact comparisons.
    let ring, seeds;
    function anchors(line, visit, filter = 0) {
      if (line.length < 31) return;
      if (!ring) {
        ring = new Uint32Array(16);
        seeds = new Uint8Array(65536);
      }
      let hash = 0, at = -1, min;
      for (let i = 0; i < line.length; i++) {
        hash = ((hash << 2) + Math.imul(line.charCodeAt(i), 0x9e3779b1)) >>> 0;
        ring[i & 15] = hash;
        if (i < 30) continue;
        if (at <= i - 16) {
          min = hash;
          at = i;
          for (let j = i-1; j > i-16; j--) {
            if (ring[j & 15] < min) { min = ring[j & 15]; at = j; }
          }
        } else if (hash <= min) {
          min = hash;
          at = i;
        } else continue;
        if (filter && seeds[min & 65535] < filter) continue;
        if (visit(min, at-15) === false) break;
      }
    }
    for (const line of lines) {
      if (!eligible(line)) continue;
      for (const k of keys(line)) if (k.length === 24) wanted.set(k, []);
      if (interior.size < 8192) anchors(line, hash => {
        seeds[hash & 65535] = 1;
        interior.set(hash, null);
        return interior.size < 8192;
      });
    }
    // Separate limits keep noisy or repetitive interiors from starving
    // the prefix/suffix and whole-row paths. Prefer recent history.
    const maxSeeds = 32768;
    let scan = 1048576, slots = maxSeeds;
    const edges = {left:720000}, shifted = {left:960000};
    // Negative hits stay valid for the current slice search. Still charge
    // every eligible row against the scan limit, including repeated misses.
    const misses = new Set();
    function save(id, row, j, expanded, source) {
      if (!wanted.size || row.length < minSpan || expanded?.has(j)) return;
      const index = slots && row.length <= scan;
      if (misses.has(row)) {
        if (index) scan -= row.length;
        return;
      }
      const first = wanted.get(row.trimStart().slice(0,24));
      const last = wanted.get(row.trimEnd().slice(-24));
      if (!index && !first && !last) return;
      if (!eligible(row)) return;
      const hit = {id, row, j, source};
      if (first && first.length < 24) first.push(hit);
      if (last && last.length < 24) last.push(hit);
      if (!index) return;
      scan -= row.length;
      if (row.length < 31 || !interior.size) return;
      let matched = false;
      anchors(row, (hash, b) => {
        let list = interior.get(hash);
        if (list === null) {
          interior.set(hash, list = []);
          seeds[hash & 65535] = 2;
        }
        if (list && list.length < 12 && list[list.length-1]?.hit !== hit) {
          matched = true;
          list.push({hit, b});
          return --slots > 0;
        }
      }, 1);
      if (!matched && !first && !last && misses.size < 8192) misses.add(row);
    }
    function shorten(line, depth = 0) {
      if (!wanted.size || !eligible(line)) return line;
      let best = null;
      function consider({id, row, j, source}, a, b, budget, n = 0) {
        // Hashes only propose offsets. Check the seed and both extensions
        // literally, never following another citation or splitting a pair.
        if (n && ((budget.left -= n) < 0 || line.slice(a,a+n) !== row.slice(b,b+n))) return;
        while (a && b && --budget.left > 0 && line[a-1] === row[b-1]) { a--; b--; n++; }
        while (a+n < line.length && b+n < row.length && --budget.left > 0 && line[a+n] === row[b+n]) n++;
        if (/[\uDC00-\uDFFF]/.test(line[a])) { a++; b++; n--; }
        if (/[\uD800-\uDBFF]/.test(line[a+n-1])) n--;
        if (n < minSpan || (best && n <= best.n) || /[\uDC00-\uDFFF]/.test(line[a]) ||
            /[\uD800-\uDBFF]/.test(line[a+n-1]) || pieces(line.slice(a,a+n)) < 14) return;
        const extent = options.count && !b && n === row.length ? "" : "@" + (b+1) + "-" + (b+n);
        best = {a, n, label: (source ? "[src" : "[r") + id + ":" + (j+1) + extent + "]"};
      }
      if (edges.left > 0) for (const [side, key] of keys(line).entries()) {
        for (const hit of wanted.get(key) || []) {
          const a = side ? line.trimEnd().length : line.length - line.trimStart().length;
          const b = side ? hit.row.trimEnd().length : hit.row.length - hit.row.trimStart().length;
          consider(hit, a, b, edges);
        }
      }
      if ((!best || best.n + minSpan < line.length) && slots < maxSeeds && shifted.left > 0) {
        let tries = 96;
        anchors(line, (hash, a) => {
          if (best && a >= best.a && a+16 <= best.a+best.n) return;
          for (const {hit,b} of interior.get(hash) || []) {
            consider(hit, a, b, shifted, 16);
            if (--tries <= 0 || shifted.left <= 0) return false;
          }
        }, 2);
      }
      if (!best) return line;
      // Search the two disjoint remainders independently. Three levels
      // permit at most seven literal spans per row, all against original
      // history and sharing the same comparison limits. Never index labels.
      const left = line.slice(0, best.a), right = line.slice(best.a + best.n);
      if (depth === 2) return left + best.label + right;
      const cut = part => {
        if (part.length < 42) return part;
        const next = shorten(part, depth + 1);
        return pieces(next) + 4 < pieces(part) ? next : part;
      };
      return cut(left) + best.label + cut(right);
    }
    return {save, shorten};
  }

  function abbreviate(lines, reads = null) {
    // Index only potential starting rows. Every full-row match compares
    // full strings including whitespace, and stops at a protected row.
    const out = [], index = new Map();
    const wanted = reads && new Set(lines);
    const clips = reads && slices(lines);
    // A common first row can fill all 40 slots ahead of a much longer
    // match. Keep a separate bounded index of requested adjacent pairs.
    const pairs = new Map();
    if (reads) for (let i = 0; i+1 < lines.length; i++) {
      if (protectedRow(lines[i]) || protectedRow(lines[i+1])) continue;
      let next = pairs.get(lines[i]);
      if (!next) pairs.set(lines[i], next = new Map());
      if (!next.has(lines[i+1])) next.set(lines[i+1], []);
    }
    function remember(id, rows, j, expanded, source = false) {
      const row = rows[j];
      clips?.save(id, row, j, expanded, source);
      if ((wanted && !wanted.has(row)) || protectedRow(row) || alias.test(row)) return;
      const found = index.get(row) || [];
      if (reads && (!row.trim() || found.length >= 40)) {
        const hits = pairs.get(row)?.get(rows[j+1]);
        if (hits && hits.length < 16) hits.push({id, rows, j, expanded, source});
      }
      if (!row.trim()) return;
      if (found.length < 40) found.push({id, rows, j, expanded, source});
      index.set(row, found);
    }
    // Bound history scanning independently of the comparison budget.
    let scan = 131072, rawScan = 131072;
    for (let i = (reads?.length || 0) - 1; i >= 0 && scan > 0; --i) {
      const { id, body, original } = reads[i];
      const rows = body.split("\n");
      const expanded = body.startsWith("[tuh:dict ") || body.includes("[tuh:template ") || body.includes("[tuh:rows ") || body.includes("[tuh:literal ")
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
        const normal = index.get(lines[i]) || [];
        const extra = pairs.get(lines[i])?.get(lines[i+1]);
        for (const {id, rows, j, expanded, source} of extra?.length ? normal.concat(extra) : normal) {
          let n = 0, size = 0, literal = false;
          while (--budget > 0 && i+n < lines.length && lines[i+n] === rows[j+n]
                 && !protectedRow(lines[i+n]) && !alias.test(lines[i+n])) {
            if (expanded?.has(j+n)) literal = true;
            size += lines[i+n].length + 1;
            n++;
          }
          if (size < 12 || (best && n < best.n)) continue;
          // Avoid swallowing a useful start on the following row when
          // merely two blank/short rows match.
          if (!lines[i].trim() && (n < 3 || size < 80)) continue;
          // For equal spans, prefer visible text to an original-only range.
          if (best && n === best.n && (source || !best.source)) continue;
          if (size < 160 && pieces(lines.slice(i, i+n).join("\n")) < 7) continue;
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
    return [out.join("\n"), out.map(line => clips.shorten(line)).join("\n")];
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

  // Balance length with an estimate of token count. Most of the first
  // five % aliases fit in one piece. Layout still uses @ until finalized.
  function prefer(a, b) {
    if (options.count) return firstWins(a, b) ? a : b;
    const cost = value => 4 * (pieces(value) - (value.match(/[^\s\p{L}\p{N}]{2}|@[A-E]/gu) || []).length) + value.length;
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
    return templates(body,lines,groups,false);
  }

  function templates(body, lines, groups, mixed) {
    const choices = [];
    for (const [key, group] of groups) {
      if (group.length < 3) continue;
      if (mixed && group.at(-1).i - group[0].i === group.length - 1) continue;
      const parts = key.split("#");
      const fixed = group[0].values.map((val, j) => group.every(r => r.values[j] === val));
      let pattern = parts[0];
      for (let j = 0; j < fixed.length; ++j) {
        pattern += (fixed[j] ? group[0].values[j] : "#") + parts[j+1];
      }
      if (!pattern.includes("#")) continue;
      const rows = group.map(r => r.values.filter((v,j) => !fixed[j]).join("|"));
      const old = group.map(r => lines[r.i]).join("\n"), packed = rows.join("\n~A");
      const gain = mixed ? options.count(old) - options.count("[tuh:template ~A = " + pattern + "]\n~A" + packed)
                         : pieces(old) - pieces(packed) - pieces(pattern) - 12;
      if (gain >= 7 && old.length > packed.length + pattern.length + 40) {
        choices.push({pattern, rows, group, gain});
      }
    }
    if (!choices.length) return body;
    const labels = [];
    choices.sort((a, b) => b.gain - a.gain);
    for (const {pattern, rows, group} of choices.slice(0,16)) {
      const name = "~" + alphabet[labels.length];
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

  // A short dictionary entry can prevent [here:...] from citing a much
  // larger repeated block. Mark both occurrences of exact adjacent pairs
  // and try leaving them literal. Keep offsets local to each candidate.
  function repeatedPairs(source) {
    const rows = source.split("\n"), first = new Map(), reserved = new Set();
    for (let i = 1; i < rows.length; i++) {
      if (protectedRow(rows[i-1]) || protectedRow(rows[i])) continue;
      const key = rows[i-1] + "\n" + rows[i];
      if (key.length < 12) continue;
      const j = first.get(key);
      if (j === undefined) first.set(key, i);
      else if (i - j >= 2) {
        reserved.add(j-1).add(j).add(i-1).add(i);
      }
    }
    return reserved;
  }

  // The order of substitutions matters. Evaluate each candidate with
  // its own row offsets and charge definition headers before selecting.
  function layout(body, raw) {
    function bestLocal(source) {
      const factored = factor(source, raw);
      const result = localLayout(factored);
      if (factored === source) return result;
      const best = prefer(result, localLayout(source));
      const pairs = repeatedPairs(source);
      if (pairs.size < 4) return best;
      const partial = factor(source, raw, false, pairs);
      return partial === source || partial === factored ? best : prefer(best, localLayout(partial));
    }
    const normal = bestLocal(body);
    const scattered = scatter(body, raw);
    return scattered === body ? normal : prefer(normal, bestLocal(scattered));
  }

  // Keep one row per definition. This preserves [here:...] offsets and
  // avoids counting a fresh copy of the same long label on every row.
  // The final pipe makes trailing spaces visible. All earlier pipes are data.
  function dictionary(body, raw, single = false) {
    const rows = body.split("\n"), labels = [];
    for (const row of rows) {
      const m = /^\[tuh:literal (@[A-P]) = (.+)\]$/s.exec(row);
      if (!m) break;
      labels.push(m[1] + "=" + m[2] + "|");
    }
    if (labels.length >= 2 || (single && labels.length === 1)) {
      labels[0] = "[tuh:dict " + labels.length + "] " + labels[0];
      rows.splice(0, labels.length, ...labels);
      body = rows.join("\n");
      if (!/&[A-P]/.test(raw)) return body.replace(/@([A-P])/g, "&$1");
    }
    // Legacy single definitions retain the earlier spelling. Never interpret
    // existing escapes, source annotations or diagnostics as aliases.
    return /%[A-P]/.test(raw) ? body : body.replace(/@([A-P])/g, "%$1");
  }

  // Reuse definitions by exact value, even when the alias moved to
  // another slot. Keep expanded definitions in the bounded canonical
  // view. Never chain through a compact display or reuse across scopes.
  const dictLink = /^\[d([1-9]\d*):([A-P])\]$/;
  function entries(body) {
    const lead = /^\[tuh:dict (\d+)\] /.exec(body || "");
    if (!lead || +lead[1] > 16) return [];
    return body.slice(lead[0].length).split("\n", +lead[1]).map((row, i) => {
      const m = /^([@%&])([A-P])=(.+)\|$/.exec(row);
      if (!m || m[2] !== alphabet[i] || dictLink.test(m[3])) throw Error("Invalid dictionary slot");
      return m[3];
    });
  }
  function linkDictionary(body, history, n) {
    const rows = body.split("\n"), seen = new Map();
    for (let j = history.length - 1; j >= Math.max(0, history.length - 96); j--) {
      const r = history[j];
      if (!r.body.startsWith("[tuh:dict ")) continue;
      entries(r.body).forEach((v,i) => {
        if (v.length >= 14 && !seen.has(v)) seen.set(v, "[d" + r.id + ":" + alphabet[i] + "]");
      });
    }
    for (let i = 0; i < n; i++) {
      const value = rows[i].slice(3,-1), ref = seen.get(value);
      if (ref && ref.length + 5 < value.length && pieces(value) >= 8) {
        rows[i] = rows[i].slice(0,3) + ref + "|";
      }
    }
    return rows.join("\n");
  }

  function format(command, result) {
    const raw = result.output;
    if (typeof command !== "string" || !command || result.exit_code !== 0 ||
        result.session_id != null || result.timed_out || result.interrupted ||
        command.includes("token-use-harness:raw") ||
        (command.match(/[^\x00-\x7f]/.test(command) ? /[\p{L}\p{N}_.+-]+/gu : /[A-Za-z0-9_.+-]+/g) || []).some(s => skips.has(s)) ||
        raw.length < (options.count ? 64 : 200) || raw.length > 65536 || /\[d[1-9]\d*:[A-P]\]/.test(raw) || raw.includes(marker) || /^\[read ?\d+(?: dict ?\d+)?\]/.test(raw) || isCite.test(raw) ||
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
      id: r.id, body: r.sourceOnly ? "" : r.view || r.raw,
      original: r.sourceOnly || r.view ? r.raw : null
    }));
    function render(view) {
      if ([1, 2, 11, 12].includes(options.style)) {
        const space = options.style % 10 === 1 ? "" : " ";
        const shown = options.style >= 11 && view
          ? view.replace(/^\[tuh:lines (\d+-\d+) width (\d+) (tab|space|:|-)\]$/gm,
                         "[tuh:L$1 w$2 $3]") : view;
        const head = "[read" + space + id;
        const dict = view && /^\[tuh:dict (\d+)\] /.exec(view);
        if (dict) {
          const body = shown.slice(dict[0].length);
          return head + " dict" + space + dict[1] + "] " +
            (options.style >= 11 ? linkDictionary(body, history, +dict[1]) : body);
        }
        return head + "]\n" + (shown || raw);
      }
      return "[tuh:read " + id + "]\n" + (view || raw);
    }
    // Local memoization only. Never retain a command across display calls.
    const layouts = new Map();
    function cachedLayout(body) {
      if (!layouts.has(body)) layouts.set(body,layout(body,raw));
      const view = layouts.get(body);
      if (view.startsWith("[tuh:literal ")) finalists.add(view);
      return view;
    }
    let shorter;
    const alternatives = new Set();
    const finalists = new Set();
    if (binary) {
      shorter = preview(lines, id);
    } else {
      // Number packing changes row keys. A literal listing can recover
      // longer spans directly from a previous original, with fewer markers.
      const packed = packNumbers(lines);
      function best(rows) {
        const [whole, sliced] = abbreviate(rows, history);
        if (options.count && options.style >= 11) {
          alternatives.add(sliced);
          alternatives.add(whole);
        }
        const slicedView = cachedLayout(sliced);
        if (whole === sliced) return slicedView;
        const winner = prefer(slicedView, cachedLayout(whole));
        // A marginal slice can keep the rest of its row out of a local
        // dictionary. Try one hybrid using the strongest slices only.
        // Both candidates have identical row counts until layout runs.
        const edits = sliced.split("\n"), original = whole.split("\n");
        let retained = false, reverted = false;
        for (let i = 0; i < edits.length; ++i) {
          if (edits[i] === original[i]) continue;
          if (pieces(edits[i]) + 9 < pieces(original[i])) retained = true;
          else {
            reverted = true;
            edits[i] = original[i];
          }
        }
        return retained && reverted ? prefer(winner, cachedLayout(edits.join("\n"))) : winner;
      }
      shorter = best(packed);
      if (options.count && history.length) {
        // A partial cross-read match can displace a much cheaper local template.
        shorter = prefer(shorter, cachedLayout(packed.join("\n")));
      }
      if (history.length && packed.length !== lines.length) shorter = prefer(shorter, best(lines));
    }
    function pricedDictionary(body) {
      const standard = dictionary(body, raw);
      if (!alternatives.size || !standard.startsWith("[tuh:literal ")) return standard;
      const compact = dictionary(body, raw, true);
      return firstWins(render(compact), render(standard)) ? compact : standard;
    }
    if (!binary && shorter.startsWith("[tuh:literal ")) shorter = pricedDictionary(shorter);
    // Compare compact dictionaries after paying for the definitions.
    // Try literal and cross-read forms without changing reference offsets.
    if (alternatives.size) {
      alternatives.add(raw);
      let cost = options.count(render(shorter));
      // A candidate with several long definitions may be cheapest once
      // those definitions resolve to links in the actual rendered header.
      for (const layout of finalists) {
        const candidate = pricedDictionary(layout);
        if (candidate === shorter) continue;
        const price = priceBelow(render(candidate), cost);
        if (price < cost) { shorter = candidate; cost = price; }
      }
      for (const body of alternatives) {
        if (body.length >= 128 && body.includes("\n")) {
          const tableView = fieldRows(body, raw);
          if (tableView !== body) {
            const price = priceBelow(render(tableView), cost);
            if (price < cost) { shorter = tableView; cost = price; }
          }
        }
        const result = factor(body, raw, false, null, true);
        if (result === body) continue;
        const candidate = pricedDictionary(localLayout(result));
        const next = priceBelow(render(candidate), cost);
        if (next < cost) { shorter = candidate; cost = next; }
      }
    }
    // A different alias prefix can merge with adjoining punctuation.
    // Only substitute a namespace absent from the entire original read.
    if (alternatives.size && /^\[tuh:dict \d+\] &[A-P]=/.test(shorter) && !/%[A-P]/.test(raw)) {
      const other = shorter.replace(/&([A-P])/g, "%$1");
      if (cheaper(render(other), render(shorter))) shorter = other;
    }
    const rendered = render(shorter);
    const worthwhile = options.count ? cheaper(rendered, raw) :
      shorter.length + 24 < raw.length && (binary || pieces(shorter) + 8 < pieces(raw));
    const view = worthwhile ? shorter : null;
    if (binary && !view) return raw;
    if (!view && !options.count && raw.length < 512) return raw;
    reads.push({ id, raw, view, binary });
    store(key, { next: id + 1, reads, snapshot: snapshotId() });
    // Only the outgoing labels change. Store the canonical body so all
    // rows, slices, searches and old/new citations have the same offsets.
    return view ? rendered : render(null);
  }

  // o200k_base never joins two whitespace-separated alphanumeric
  // words in one pre-token. Each contributes at least one token.
  // Every ASCII byte costs at most one token, including display labels.
  function repeatedBlocks(raw) {
    if (raw.includes("[tuh:repeat") || raw.includes("[tuh:end]")) return raw;
    const rows = raw.split("\n"), result = [];
    for (let i = 0; i < rows.length;) {
      let best = 0, width, count;
      for (let w = 1; w <= 16 && i + w * 3 <= rows.length; ++w) {
        if (rows[i] !== rows[i+w]) continue;
        let end = i + w;
        while (end < rows.length && rows[end] === rows[end-w]) end++;
        const n = Math.floor((end-i)/w);
        if (n >= 3 && (n-1)*w > best) {
          width = w; count = n; best = (n-1)*w;
        }
      }
      if (!best) { result.push(rows[i++]); continue; }
      result.push("[tuh:repeat " + count + " times]", ...rows.slice(i,i+width), "[tuh:end]");
      i += count * width;
    }
    return result.join("\n");
  }

  function profitable(raw, rendered) {
    if (raw.length < 1024 || raw === rendered ||
        /[^\x00-\x7f]/.test(raw) || /[^\x00-\x7f]/.test(rendered)) return false;
    const lower = (raw.match(/(?:^|\s)[a-zA-Z0-9]+/g) || []).length;
    const upper = rendered.length + 8;
    return lower - upper >= 96 && upper * 5 <= lower * 4;
  }

  function show(command, result) {
    if (!result || typeof result.output !== "string") throw new TypeError("Expected a shell result");
    let output, visible;
    try {
      if (!options.adaptive) output = format(command, result);
      else {
        // Stage the new read. A rejected label must never be cited later.
        let pending;
        output = result.output;
        if (output.length >= (options.count ? 64 : 1024) && output.length <= 65536) {
          const candidate = createDisplay({
            load, store: (k, value) => { pending = [k, value]; },
            text: view => {
              if (!pending) return;
              const blocks = repeatedBlocks(result.output);
              // Compare final rendered strings, including labels. Only commit
              // a reference when its exact source was actually displayed.
              if (options.count) {
                let best = options.count(result.output);
                if (blocks !== result.output) {
                  const n = priceBelow(blocks, best);
                  if (n < best) { best = n; output = blocks; }
                }
                if (priceBelow(view, best) < best) {
                  store(...pending);
                  output = view;
                } else if (output === result.output && output.length >= 200) {
                  // Save only the literal text after the display succeeds.
                  // No label was shown. Allow src ranges, never view references.
                  const last = pending[1].reads.at(-1);
                  last.view = null;
                  last.sourceOnly = true;
                  visible = pending;
                }
              } else if (blocks.length < view.length && profitable(result.output, blocks)) {
                output = blocks;
              } else if (profitable(result.output, view)) {
                store(...pending);
                output = view;
              }
            }
          }, scope, {...options, adaptive: false});
          candidate(command, result);
        }
      }
    }
    catch { output = result.output; } // Storage unavailable. Print the original.
    try { text(output); }
    catch (error) {
      // Never use a failed display as evidence for a subsequent reference.
      if (output !== result.output) store(key, null);
      throw error;
    }
    if (visible) {
      try { store(...visible); } catch {} // No reference was promised.
    }
  }
  function find(id) {
    const read = (load(key) || initial()).reads.find(r => r.id === id);
    if (!read) throw new RangeError("Read unavailable or evicted");
    return read;
  }
  // For consumers that also understand v0.20 headers. Only pass a known
  // Dobi Save display here. This does not authenticate arbitrary text.
  show.definition = (id, slot) => {
    if (typeof slot !== "string" || !/^[A-P]$/.test(slot)) throw Error("Invalid dictionary slot");
    const value = entries(find(id).view)[alphabet.indexOf(slot)];
    if (value === undefined) throw Error("Missing definition");
    return value;
  };
  show.canonical = value => {
    if (typeof value !== "string") throw new TypeError("Expected display text");
    const expanded = value.replace(/^\[read( ?)([1-9]\d*)(?: dict\1([1-9]|1[0-6])\] |\]\n)/,
      (_, space, id, n) => "[tuh:read " + id + "]\n" + (n ? "[tuh:dict " + n + "] " : ""));
    if (expanded === value) return value;
    let body = expanded;
    const head = /^\[tuh:read (\d+)\]\n\[tuh:dict (\d+)\] /.exec(body);
    if (head && /\[d[1-9]\d*:[A-P]\]/.test(body)) {
      const rows = body.slice(head[0].length).split("\n");
      const current = entries(find(+head[1]).view);
      if (current.length !== +head[2]) throw Error("Dictionary changed");
      for (let i = 0; i < current.length; i++) {
        const ref = dictLink.exec(rows[i].slice(3,-1));
        if (!ref) continue;
        if (+ref[1] >= +head[1] || show.definition(+ref[1],ref[2]) !== current[i])
          throw Error("Stale dictionary reference");
        rows[i] = rows[i].slice(0,3) + current[i] + "|";
      }
      body = head[0] + rows.join("\n");
    }
    return body.replace(/^\[tuh:L(\d+-\d+) w(\d+) (tab|space|:|-)\]$/gm,
                            "[tuh:lines $1 width $2 $3]");
  };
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
  // IDs restart after clear. Bind portable search hits to this particular
  // history revision as well. This is a freshness tag, not an access token.
  function snapshotId() {
    return Date.now().toString(36) + "-" + Math.random().toString(36).slice(2);
  }
  function bounded(value, min, max) {
    if (!Number.isSafeInteger(value) || value < min || value > max) {
      throw new RangeError("Invalid evidence range or budget");
    }
  }
  function searchable(read) {
    return !read.binary && !read.raw.startsWith("Warning: truncated output") &&
      !/…[0-9]+ tokens truncated…/.test(read.raw);
  }

  // Search raw rows only. The existing history cap bounds total scan work.
  // Stop at the first over-budget match to avoid silently preferring older facts.
  show.search = (needle, {id, limit = 8, budget = 2048} = {}) => {
    if (typeof needle !== "string" || !needle.length || needle.length > 1024 ||
        /[\r\n\0]/.test(needle)) throw new TypeError("Expected a single-line literal");
    bounded(limit, 1, 64);
    bounded(budget, 1, 65536);
    const saved = load(key) || initial();
    const reads = id === undefined ? saved.reads : saved.reads.filter(r => r.id === id);
    if (id !== undefined && !reads.length) throw new RangeError("Read unavailable or evicted");
    const result = {latest: saved.next - 1, hits: [], omitted: false, excluded: 0,
      evicted: (saved.reads[0]?.id || 1) > 1};
    for (let i = reads.length - 1; i >= 0; --i) {
      const read = reads[i];
      if (!searchable(read)) { ++result.excluded; continue; }
      if (!read.raw.includes(needle)) continue;
      const rows = read.raw.split("\n");
      for (let j = 0; j < rows.length; ++j) {
        const text = rows[j];
        if (!text.includes(needle)) continue;
        if (result.hits.length === limit || text.length > budget) {
          result.omitted = true;
          return result;
        }
        if (!saved.snapshot) { // Upgrade a retained v2 history on its first match.
          saved.snapshot = snapshotId();
          store(key, saved);
        }
        result.hits.push({id: read.id, row: j + 1, text, snapshot: saved.snapshot});
        budget -= text.length;
      }
    }
    return result;
  };

  // Never expand a reference against a changed history, even after ID reuse.
  show.evidence = (hit, {before = 0, after = 0, budget = 4096} = {}) => {
    bounded(before, 0, 64);
    bounded(after, 0, 64);
    bounded(budget, 1, 65536);
    const saved = load(key);
    if (!saved?.snapshot || saved.snapshot !== hit?.snapshot) {
      throw new RangeError("Stale evidence, search again");
    }
    const read = saved.reads.find(r => r.id === hit.id);
    if (!read || !searchable(read)) throw new RangeError("Read unavailable or evicted");
    const rows = read.raw.split("\n");
    bounded(hit.row, 1, rows.length);
    if (rows[hit.row - 1] !== hit.text) throw new RangeError("Evidence mismatch");
    const span = rows.slice(Math.max(0, hit.row - 1 - before), hit.row + after).join("\n");
    if (span.length > budget) throw new RangeError("Evidence exceeds budget");
    return span;
  };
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
