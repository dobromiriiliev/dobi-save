// Runs in the Code Mode cell. No dynamic evaluation or access to host files.
// Install before the original module executes, without replacing its promises.
function automatic(g, skip, budget) {
  const { tools, text, store, load } = g;
  if (typeof tools?.exec_command !== "function" ||
      [text, store, load].some(fn => typeof fn !== "function")) return;
  const original = tools.exec_command;
  const show = createDisplay({text, store, load}, "automatic", {skip});
  let calls = 0, used = false, ready;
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
  function print(value, ...rest) {
    if (!used) charge(value);
    if (used || remaining < 0 || rest.length || calls !== 1 ||
        !ready || value !== ready.output) return text(value, ...rest);
    used = true;
    return show(ready.command, {exit_code: 0, output: value});
  }
  tools.exec_command = execute;
  g.text = print;
  if (!("tuh" in g)) g.tuh = Object.freeze({
    search: show.search, evidence: show.evidence,
    recall: show.recall, view: show.view, rows: show.rows, slice: show.slice,
    source: show.source, sourceSlice: show.sourceSlice, clear: show.clear
  });
}
