// Complete web results only. Resolve copies within this one response, never
// through session memory. Row numbers count the original lines, including
// source records and blank rows, after expanding any numbered ranges.
const webView = /^\ue200cite\ue202turn\d+view\d+\ue201 \[wordlim: \d+\].*; Total lines: \d+$/;
const webCard = /^\ue200cite\ue202turn\d+(?:search|academia|news)\d+\ue201 \[wordlim: \d+\]/;
const webLine = /^L(0|[1-9]\d{0,8})(@P\d{1,9})?: /;
const webProtected = /[\ue000-\uf8ff]|\[wordlim:|:\/\/|www\.|(?:source|content type|crawled|published):|\b(?:errors?|warn(?:ings?)?|failed|failure|denied|fatal|traceback|panic)\b/i;
const webControls = /[\x00-\x08\x0b-\x1f\x7f]/;

function webIndex() {
  // Sample earlier rows at a fixed stride. A matching seed proposes a
  // location only. Compare the strings themselves in both directions.
  const exact = new Map(), index = new Map();
  let budget = 524288;
  return function shorten(content, number, section) {
    const key = section + content;
    if (exact.has(key)) return "[tuh:copy " + exact.get(key) + "]";
    let best = null, tries = 160;
    for (let a = 0; a + 16 <= content.length && budget > 0 && tries > 0; a++) {
      const list = index.get(section + content.slice(a, a+16));
      if (!list) continue;
      for (const {source, row, b} of list) {
        if (--tries < 0 || (budget -= 16) < 0) break;
        let x = a, y = b, size = 16;
        while (x && y && --budget > 0 && content[x-1] === source[y-1]) { --x; --y; ++size; }
        while (x+size < content.length && y+size < source.length && --budget > 0 &&
               content[x+size] === source[y+size]) ++size;
        if (/[\uDC00-\uDFFF]/.test(content[x])) { ++x; ++y; --size; }
        if (/[\uD800-\uDBFF]/.test(content[x+size-1])) --size;
        if (size >= 60 && (!best || size > best.size)) best = {row, x, y, size};
      }
      // Skip seeds already covered by this candidate.
      if (best) a = Math.max(a, best.x + best.size - 16);
    }
    if (best) {
      const {row, x, y, size} = best;
      if ((content.slice(x,x+size).match(/[\p{L}\p{N}]+/gu) || []).length >= 12) {
        return content.slice(0,x) + "[tuh:copy " + row + "@" + (y+1) + "-" + (y+size) +
          "]" + content.slice(x+size);
      }
    }
    exact.set(key, number);
    for (let b = 0; b + 16 <= content.length; b += 16) {
      const seed = section + content.slice(b,b+16);
      if (!index.has(seed)) index.set(seed, []);
      const list = index.get(seed);
      if (list.length < 8) list.push({source:content, row:number, b});
    }
    return content;
  };
}

function expandWebCopy(content, section, sources) {
  const m = /\[tuh:copy ([1-9]\d{0,3})(?:@([1-9]\d{0,4})-([1-9]\d{0,4}))?\]/.exec(content);
  const source = m && sources.get(+m[1]);
  if (!source || source.section !== section) throw Error("Invalid web copy");
  if (!m[2]) {
    if (m[0] !== content) throw Error("Invalid web row");
    return source.content;
  }
  const first = +m[2]-1, end = +m[3], text = source.content;
  if (end - first < 60 || end > text.length || /[\uDC00-\uDFFF]/.test(text[first]) ||
      /[\uD800-\uDBFF]/.test(text[end-1])) throw Error("Invalid web span");
  const result = content.slice(0,m.index) + text.slice(first,end) + content.slice(m.index+m[0].length);
  if (result.includes("[tuh:")) throw Error("Ambiguous web span");
  return result;
}

function webCopies(rows, restore) {
  const sources = new Map(), shorten = restore ? null : webIndex();
  let section = "", length = rows.length - 1;
  for (let i = 0; i < rows.length; i++) {
    const row = rows[i];
    length += row.length;
    if (row.startsWith("\ue200")) {
      if (restore && row.includes("[tuh:copy")) throw Error("Invalid web header");
      section = webView.test(row) ? "view" : webCard.test(row) ? "card" : "";
      continue;
    }
    const label = webLine.exec(row)?.[0] || "";
    const content = row.slice(label.length);
    const eligible = label ? section === "view" : section === "card" && !rows[i+1]?.startsWith("\ue200");
    if (restore && content.includes("[tuh:copy")) {
      if (!eligible) throw Error("Invalid web copy location");
      const expanded = expandWebCopy(content, section, sources);
      length += expanded.length - content.length;
      if (length > 65536) throw Error("Oversized web result");
      rows[i] = label + expanded;
      continue; // A reference is never a source, even after expansion.
    }
    // Leave URLs, source metadata, diagnostic rows and control text visible.
    if (!eligible || content.length < 36 || webControls.test(content) || webProtected.test(content)) continue;
    // Long separators can be a single token. Require enough actual fields.
    if ((content.match(/[\p{L}\p{N}]+/gu) || []).length < 6) continue;
    if (restore) sources.set(i+1, {section, content});
    else rows[i] = label + shorten(content, i+1, section);
  }
  if (restore && length > 65536) throw Error("Oversized web result");
  return rows;
}

// Short copies count original rows, excluding this legend. Use an explicit
// opt-in so older results and literal [=...] text keep their old meaning.
const copyLegend = "[tuh:copy =row]\n";
const maxWebRange = 192;
function restoreWebLines(value) {
  if (typeof value !== "string" || value.length > 65536) throw TypeError("Expected a web display");
  if (value.startsWith(copyLegend)) {
    value = value.slice(copyLegend.length);
    const copies = (value.match(/\[=/g) || []).length;
    if (value.includes("[tuh:copy") || copies < 4 || copies > 8192)
      throw Error("Invalid web copy legend");
    value = value.replace(/\[=/g, "[tuh:copy ");
    if (value.length > 65536) throw Error("Oversized web result");
  }
  const rows = value.split("\n"), out = [];
  if (rows.length > 16384) throw Error("Too many web rows");
  for (let i = 0; i < rows.length; i++) {
    // Outside a range a closing tag may be literal text from a v0.15.0 result.
    if (!rows[i].startsWith("[tuh:web ")) {
      out.push(rows[i]);
      continue;
    }
    const m = /^\[tuh:web L(0|[1-9]\d{0,8})-(0|[1-9]\d{0,8})(@P\d{1,9})?\]$/.exec(rows[i]);
    if (!m || +m[2] < +m[1] || +m[2] - +m[1] >= maxWebRange) throw Error("Invalid web range");
    const legacy = rows[i+1]?.startsWith("| ");
    for (let n = +m[1]; n <= +m[2]; ++n) {
      if (!rows[++i]?.startsWith(legacy ? "| " : " ")) throw Error("Incomplete web range");
      out.push("L" + n + (m[3] || "") + ":" + rows[i].slice(legacy ? 1 : 0));
    }
    if (!legacy && rows[++i] !== "[/web]") throw Error("Missing web terminator");
  }
  if (out.length > 8192) throw Error("Too many web rows");
  return webCopies(out, true).join("\n");
}

function packWebLines(value) {
  if (value.length < 200 || value.length > 65536 || !value.includes("\ue200cite\ue202turn") ||
      value.includes("[tuh:") ||
      value.includes("[/web]") || /[\0\r]|…\d+ tokens truncated…/.test(value)) return value;
  const rows = value.split("\n"), out = [];
  if (rows.length > 8192) return value;
  webCopies(rows, false);
  let numbered = false;
  for (let i = 0; i < rows.length;) {
    const row = rows[i];
    if (row.startsWith("\ue200")) numbered = webView.test(row);
    const match = numbered && !webControls.test(row) && webLine.exec(row);
    if (!match) {
      out.push(rows[i++]);
      continue;
    }
    const first = +match[1], page = match[2] || "";
    let count = 0;
    while (count < maxWebRange && i + count < rows.length && first + count < 1e9 &&
           !webControls.test(rows[i+count]) && rows[i+count].startsWith("L" + (first+count) + page + ": ")) count++;
    if (count < (page ? 3 : 5)) out.push(...rows.slice(i, i+count));
    else {
      out.push("[tuh:web L" + first + "-" + (first+count-1) + page + "]");
      for (let j = 0; j < count; ++j) {
        const text = rows[i+j];
        out.push(text.slice(text.indexOf(":") + 1));
      }
      out.push("[/web]");
    }
    i += count;
  }
  let result = out.join("\n");
  // Charge for the legend and never reinterpret a literal short marker.
  if (result.length <= 65536 && !result.includes("[=") &&
      (result.match(/\[tuh:copy /g) || []).length >= 4) {
    result = copyLegend + result.replace(/\[tuh:copy /g, "[=");
  }
  return result.length < value.length && restoreWebLines(result) === value ? result : value;
}

// Runs in the Code Mode cell. No dynamic evaluation or access to host files.
// Install before the original module executes, without replacing its promises.
function automatic(g, skip, budget, style = 0, adaptive = false, count = null, factory = createDisplay) {
  const { tools, text, store, load } = g;
  if (typeof tools?.exec_command !== "function" ||
      [text, store, load].some(fn => typeof fn !== "function")) return;
  const original = tools.exec_command;
  const show = factory({text, store, load}, adaptive ? "automatic-bounded" : "automatic", {skip, style, adaptive, count});
  let calls = 0, used = false, ready, webCalls = 0, page;
  let remaining = Math.min(budget * 4, 1024 * 1024) - 64;
  function charge(value) {
    if (calls > 1 || remaining < 0) return;
    if (typeof value !== "string" || value.length > remaining) {
      remaining = -1;
      return;
    }
    // Charge one byte per UTF-16 unit up front, then only the UTF-8 excess.
    remaining -= value.length + 4;
    if (remaining < 0) return;
    const first = value.search(/[^\x00-\x7f]/);
    if (first < 0) return;
    for (let i = first; i < value.length && remaining >= 0; ++i) {
      const n = value.codePointAt(i);
      if (n < 128) continue;
      remaining -= n < 2048 ? 1 : 2;
      if (n >= 65536) ++i;
    }
  }
  function execute(...args) {
    ++calls;
    const promise = original.apply(this, args);
    if (calls === 1) {
      try {
        const command = Object.getOwnPropertyDescriptor(args[0], "cmd")?.value;
        if (typeof command === "string" && args.length === 1) promise.then(result => {
          if (result?.exit_code === 0 && result.session_id == null && !result.timed_out &&
              !result.interrupted && typeof result.output === "string") {
            ready = {command, output: result.output};
          }
        }, () => {});
      } catch {} // Unfamiliar input or tool contract. Keep the native result.
    }
    return promise;
  }
  function rawText(value, ...rest) {
    if (!used) charge(value);
    return text(value, ...rest);
  }
  // A terminal tr can encode spaces for transport. Some clients reverse it
  // just before printing. Check the whole visible value, including any cap
  // notice. Do not recover, store or display bytes the caller left out.
  function restoredSpaces(value) {
    if ((style !== 11 && style !== 12) || webCalls || typeof value !== "string" ||
        value.length < 512 || value.length > 65536 || value.length !== ready.output.length ||
        ready.command.length > 65536 || !value.includes("\n")) return false;
    const match = /\|[ \t]*(?:\/usr\/bin\/)?tr[ \t]+(['"]) \1[ \t]+(['"])([~^_])\2[ \t\r\n]*$/.exec(ready.command);
    if (!match) return false;
    const encoded = ready.output;
    const payload = encoded.replace(/^Warning: truncated output \(original token count: \d+\)\nTotal output lines: \d+\n\n/, "")
                           .replace(/…\d+ tokens truncated…/, "");
    if (payload.split(match[3], 9).length < 9) return false;
    // stderr can interleave complete, unconverted lines. Allow a bounded
    // number only when each is wholly literal. Mixed rows remain ambiguous.
    if (payload.includes(" ")) {
      let literal = 0, converted = 0;
      for (const row of payload.split("\n")) {
        if (row.includes(" ")) {
          if (row.includes(match[3]) || row.length > 512 || ++literal > 8) return false;
        } else if (row.includes(match[3])) converted++;
      }
      if (converted < 3 || literal > converted) return false;
    }
    return encoded.replaceAll(match[3], " ") === value;
  }
  function print(value, ...rest) {
    if (!used) charge(value);
    if (!adaptive && !used && remaining >= 0 && !rest.length && calls === 0 && webCalls === 1 &&
        typeof value === "string" && value === page) {
      used = true;
      let output = value;
      try { output = packWebLines(value); } catch {} // Unknown response shape.
      return text(output);
    }
    if (used || remaining < 0 || rest.length || calls !== 1 ||
        !ready || (value !== ready.output && !restoredSpaces(value))) return text(value, ...rest);
    used = true;
    return show(ready.command, {exit_code: 0, output: value});
  }
  tools.exec_command = execute;
  g.text = print;
  // Observe the original promise. Never reissue a search, modify its
  // arguments or return a transformed result to a JavaScript consumer.
  try {
    const web = tools.web__run;
    if (!adaptive && typeof web === "function" && !skip.includes("web__run") && !("tuh" in g)) {
      tools.web__run = function(...args) {
        ++webCalls;
        const promise = web.apply(this, args);
        if (webCalls === 1 && args.length === 1) {
          try {
            promise.then(value => {
              if (typeof value === "string") page = value;
            }, () => {});
          } catch {} // A different tool contract should pass through.
        }
        return promise;
      };
    }
  } catch {} // Some hosts expose only a subset of tools.
  if (!("tuh" in g)) g.tuh = Object.freeze({
    rawText, restoreWeb: restoreWebLines, canonical: show.canonical,
    search: show.search, evidence: show.evidence, definition: show.definition,
    recall: show.recall, view: show.view, rows: show.rows, slice: show.slice,
    source: show.source, sourceSlice: show.sourceSlice, clear: show.clear
  });
}
