// Fold only sequential line labels in complete, numbered web tool results.
// No web text enters session storage. Keep citation, source and word-limit
// records exactly as received. A leading bar separates each quoted line.
function restoreWebLines(value) {
  if (typeof value !== "string" || value.length > 65536) throw TypeError("Expected a web display");
  const rows = value.split("\n"), out = [];
  for (let i = 0; i < rows.length; i++) {
    if (!rows[i].startsWith("[tuh:web ")) {
      out.push(rows[i]);
      continue;
    }
    const m = /^\[tuh:web L(\d{1,9})-(\d{1,9})(@P\d{1,9})?\]$/.exec(rows[i]);
    if (!m || +m[2] < +m[1] || +m[2] - +m[1] >= 96) throw Error("Invalid web range");
    for (let n = +m[1]; n <= +m[2]; ++n) {
      if (!rows[++i]?.startsWith("| ")) throw Error("Incomplete web range");
      out.push("L" + n + (m[3] || "") + ":" + rows[i].slice(1));
    }
  }
  return out.join("\n");
}

function packWebLines(value) {
  if (value.length < 200 || value.length > 65536 || value.includes("[tuh:") ||
      /[\0\r]|…\d+ tokens truncated…/.test(value)) return value;
  const rows = value.split("\n"), out = [];
  if (rows.length > 8192) return value;
  const header = /^\ue200cite\ue202turn\d+view\d+\ue201 \[wordlim: \d+\].*; Total lines: \d+$/;
  const line = /^L(0|[1-9]\d{0,8})(@P\d{1,9})?: /;
  // PDF extraction can emit isolated control characters. Leave each such
  // row in place and restart numbering on the next clean span.
  const controls = /[\x00-\x08\x0b-\x1f\x7f]/;
  let numbered = false;
  for (let i = 0; i < rows.length;) {
    const row = rows[i];
    if (row.startsWith("\ue200")) numbered = header.test(row);
    const match = numbered && !controls.test(row) && line.exec(row);
    if (!match) {
      out.push(rows[i++]);
      continue;
    }
    const first = +match[1], page = match[2] || "";
    let count = 0;
    while (count < 96 && i + count < rows.length && first + count < 1e9 &&
           !controls.test(rows[i+count]) && rows[i+count].startsWith("L" + (first+count) + page + ": ")) count++;
    if (count < (page ? 6 : 10)) out.push(...rows.slice(i, i+count));
    else {
      out.push("[tuh:web L" + first + "-" + (first+count-1) + page + "]");
      for (let j = 0; j < count; ++j) {
        const text = rows[i+j];
        out.push("|" + text.slice(text.indexOf(":") + 1));
      }
    }
    i += count;
  }
  const result = out.join("\n");
  return result.length < value.length && restoreWebLines(result) === value ? result : value;
}

// Runs in the Code Mode cell. No dynamic evaluation or access to host files.
// Install before the original module executes, without replacing its promises.
function automatic(g, skip, budget) {
  const { tools, text, store, load } = g;
  if (typeof tools?.exec_command !== "function" ||
      [text, store, load].some(fn => typeof fn !== "function")) return;
  const original = tools.exec_command;
  const show = createDisplay({text, store, load}, "automatic", {skip});
  let calls = 0, used = false, ready, webCalls = 0, page;
  let remaining = Math.min(budget * 4, 1024 * 1024) - 64;
  function charge(value) {
    if (typeof value !== "string" || value.length > remaining) {
      remaining = -1;
      return;
    }
    for (const ch of value) {
      const n = ch.codePointAt(0);
      remaining -= n < 128 ? 1 : n < 2048 ? 2 : n < 65536 ? 3 : 4;
    }
    remaining -= 4;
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
  function print(value, ...rest) {
    if (!used) charge(value);
    if (!used && remaining >= 0 && !rest.length && calls === 0 && webCalls === 1 &&
        typeof value === "string" && value === page) {
      used = true;
      let output = value;
      try { output = packWebLines(value); } catch {} // Unknown response shape.
      return text(output);
    }
    if (used || remaining < 0 || rest.length || calls !== 1 ||
        !ready || value !== ready.output) return text(value, ...rest);
    used = true;
    return show(ready.command, {exit_code: 0, output: value});
  }
  tools.exec_command = execute;
  g.text = print;
  // Observe the original promise. Never reissue a search, modify its
  // arguments or return a transformed result to a JavaScript consumer.
  try {
    const web = tools.web__run;
    if (typeof web === "function" && !skip.includes("web__run") && !("tuh" in g)) {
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
    rawText, restoreWeb: restoreWebLines,
    search: show.search, evidence: show.evidence,
    recall: show.recall, view: show.view, rows: show.rows, slice: show.slice,
    source: show.source, sourceSlice: show.sourceSlice, clear: show.clear
  });
}
