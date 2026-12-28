// Synthetic, offline Code Mode web results. No requests or host storage.
"use strict";
const assert = require("node:assert/strict");
const vm = require("node:vm");
const {preload} = require("../token_harness/bridge.cjs");
const header = "\ue200cite\ue202turn5view0\ue201 [wordlim: 200] Crawled: today; Content type: application/pdf; Source: open(...); Total lines: 320";
const intro = "Reference (https://example.org)\n" + header + "\n";
const rows = (n, first = 0, page = "") => Array.from({length:n}, (_, i) =>
  "L" + (i + first) + page + ": " + (i % 3 ? "  ✨: άβ | data " + i : "")).join("\n");
const html = intro + rows(10);
const pdf = intro + rows(6, 7, "@P4");
const mixed = html + "\n" + rows(14,25) + "\n\n" + pdf + "\n" + rows(7,13,"@P5") + "\n";
const params = Object.freeze({open: [{ref_id:"turn5view0"}]});
async function render(value, {skip=[], budget=50000, variant=""}={}) {
  const calls = [], prints = [];
  let storage = 0;
  const promise = Promise.resolve(value);
  const ctx = {
    tools: {web__run(...args) {calls.push(args); return promise;},
      exec_command: () => Promise.resolve({exit_code:0, output:"ok"})},
    load() {storage++;}, store() {storage++;},
    text: (...args) => prints.push(args)
  };
  vm.runInNewContext(preload(skip, budget).toString(), ctx);
  const request = ctx.tools.web__run(params);
  assert.equal(promise, request);
  if (variant === "reject") {
    await assert.rejects(request, /offline/);
    ctx.text(html);
    assert.deepEqual(prints, [[html]]);
    return;
  }
  const result = await request;
  assert.equal(result, value);
  if (variant === "multiple") await ctx.tools.web__run(params);
  if (variant === "mixed") await ctx.tools.exec_command({cmd:"echo ok"});
  if (variant === "slice") ctx.text(result.slice(0,-1));
  else if (variant === "raw") ctx.tuh.rawText(result);
  else if (variant === "extra") ctx.text(result, 42);
  else ctx.text(result);
  assert.equal(storage,0);
  assert.equal(calls.length, variant === "multiple" ? 2 : 1);
  for (const args of calls) {
    assert.equal(args.length,1);
    assert.equal(args[0],params);
  }
  assert.equal(prints.length, 1);
  if (variant === "extra") assert.equal(prints[0][1],42);
  return {out:prints[0][0], restore:ctx.tuh.restoreWeb};
}

(async () => {
  const {out,restore} = await render(mixed);
  assert(out.length < mixed.length);
  assert(out.startsWith(intro + "[tuh:web L0-9]\n \n   ✨: άβ | data 1"));
  assert(out.includes("[tuh:web L25-38]"));
  assert(out.includes(intro + "[tuh:web L7-12@P4]"));
  assert(out.includes("[tuh:web L13-19@P5]"));
  assert.equal(restore(out),mixed);
  assert(out.includes("\n[/web]\n[tuh:web L25-38]"));
  assert.equal(restore("[tuh:web L7-8@P2]\n| first\n|  second"),"L7@P2: first\nL8@P2:  second");
  // A genuine copy can refer only to a preceding literal from this response.
  const prose = "A fictional observatory recorded the position of each star in the sky " +
    "at the very same time every night using one small camera. 🌟";
  const card = "\ue200cite\ue202turn8search1\ue201 [wordlim: 200] Published: yesterday";
  const source = "Archive (https://example.org/page)";
  const search = [source,card,prose,source,card,prose,"Another detail"].join("\n");
  const compact = (await render(search)).out;
  assert.equal(compact, search.replace(prose+"\nAnother","[tuh:copy 3]\nAnother"));
  assert.equal(restore(compact),search);
  for (const raw of [search.replaceAll(card,"unrecognized"), search.replaceAll(prose,"-".repeat(200)),
    search.replaceAll(prose, "WARNING " + prose), search.replaceAll(prose, source + " " + prose),
    search.replaceAll(prose, prose + " [wordlim: 90]"), search.replaceAll(prose,"x".repeat(240)),
    search.replaceAll(prose, prose + "\x02"), search + "\n[/web]", search + "\n[tuh:copy 3]"]) {
    assert.equal((await render(raw)).out,raw);
  }
  const range = intro + Array.from({length:12},(_,i) =>
    "L" + (100+i) + "@P1: " + (i === 2 ? "WARNING " + prose : prose)).join("\n");
  const packed = (await render(range)).out;
  assert(packed.startsWith("[tuh:copy =row]\n"));
  assert(packed.includes(" [=3]\n WARNING "+prose));
  assert.equal((packed.match(/\[=3\]/g) || []).length,10);
  assert.equal(restore(packed),range);
  // Decode earlier long-form displays, even if they contain literal [= text.
  const old = packed.split("\n").slice(1).join("\n").replaceAll("[=", "[tuh:copy ");
  assert.equal(restore(old), range);
  const conflict = range + "\n[=3]";
  const longForm = (await render(conflict)).out;
  assert(!longForm.includes("[tuh:copy =row]"));
  assert(longForm.includes("[tuh:copy 3]"));
  assert.equal(restore(longForm),conflict);
  for (const malformed of [packed.replace("[=3]", "[=99]"), packed.replace("[=3]", "[=1]"),
    packed.replace("[=3]", "[=bad]"), packed.replace("[=3]", "[tuh:copy 3]"),
    "[tuh:copy =row]\n[=1]", "[tuh:copy =row]\n" + "[=".repeat(8200)]) {
    assert.throws(() => restore(malformed));
  }
  // A substring shorter than the old 96-unit floor is still an exact copy.
  const span = "one cold star rose above the bay as the sky began to change color";
  const partial = [source,card,"🌒"+span+" 🌐",source,card,"🌟"+span+"!"].join("\n");
  const small = (await render(partial)).out;
  assert(small.includes("[tuh:copy 3@3-"));
  assert.equal(restore(small),partial);
  const shifted = [source,card,"old✨"+prose+"😀",source,card,"new?"+prose+"😁"].join("\n");
  const clipped = (await render(shifted)).out;
  assert(clipped.endsWith("new?[tuh:copy 3@5-"+(4+prose.length)+"]😁"));
  assert.equal(restore(clipped),shifted);
  // Count blank lines and source records. Keep page and snippet bodies separate.
  const both = range + "\n\n" + search;
  const all = (await render(both)).out;
  assert(all.endsWith("[=18]\nAnother detail"));
  assert.equal(restore(all),both);
  const fail = [card,prose,"[tuh:copy 2]"].join("\n");
  for (const invalid of [fail+"\n[tuh:copy 3]",fail.replace("copy 2","copy 0"),
    fail.replace("copy 2","copy 4"), fail.replace("copy 2","copy 1"),
    fail.replace("copy 2","copy 2@3-2"), fail.replace("copy 2","copy 2@1-99999"),
    fail.replace("copy 2","copy 2@1-"+(prose.length-1)),
    fail.replace("copy 2","copy 2@1-105][tuh:copy 2"), fail.replace("copy 2","copy 2]x["),
    fail + "\n[tuh:copy 2]".repeat(600), "[tuh:web L5-6]\n a\n b", "[tuh:web L5-6]\n a\n[/web]",
    "[tuh:web L5-6]\n a\n b\n fake", "[tuh:web L5-6]\n a\n| b\n[/web]"]) {
    assert.throws(()=>restore(invalid));
  }
  for (let i=0; i<24; ++i) {
    const base = "a".repeat(i)+"🧩"+prose+"🚀"+i;
    const raw = [source,card,base,source,card,"α".repeat(i)+prose+"🤖"+i,base].join("\n");
    assert.equal(restore((await render(raw)).out),raw);
  }

  const tricky = intro + rows(200) + "\nL200: \x02pdf\n" + rows(16,201);
  const folded = (await render(tricky)).out;
  assert(folded.includes("[tuh:web L0-191]"));
  assert(folded.includes("\nL200: \x02pdf\n[tuh:web L201-216]"));
  assert.equal(restore(folded),tricky);
  // Small groups are profitable on pages with long labels.
  const tiny = intro + rows(3,123456,"@P133") + "\n" + rows(5,100345);
  const joined = (await render(tiny)).out;
  assert(joined.includes("[tuh:web L123456-123458@P133]"));
  assert(joined.includes("[tuh:web L100345-100349]"));
  assert.equal(restore(joined), tiny);
  assert.throws(() => restore("[tuh:web L1-193]\n" + " a\n".repeat(193) + "[/web]"));
  const badHeader = intro.replace("view0","search0");
  for (const value of [badHeader+rows(30),intro+rows(4),intro+rows(2,3,"@P0"),
    intro+rows(5,999999996),intro+rows(9,9).replace("L13:","L013:"),
    mixed+"\r",mixed+"\0",mixed+"[tuh:read 1]",mixed+"…10 tokens truncated…",
    mixed+"x".repeat(65536),mixed+"\n".repeat(8192),{text:mixed}]) {
    assert.equal((await render(value)).out,value);
  }
  for (const opts of [{budget:20},{skip:["web__run"]},{variant:"multiple"},
    {variant:"mixed"},{variant:"raw"},{variant:"extra"}]) {
    assert.equal((await render(mixed,opts)).out,mixed);
  }
  assert.equal((await render(mixed,{variant:"slice"})).out,mixed.slice(0,-1));
  await render(Promise.reject(Error("offline")),{variant:"reject"});
  for (const invalid of ["[tuh:web L5-3]", "[tuh:web L1-97]",
    "[tuh:web L1-10]\n| incomplete", "[tuh:web L2-3]\n| ok\nmissing"]) {
    assert.throws(()=>restore(invalid));
  }
  console.log("Web display, restoration and passthrough checks passed.");
})().catch(e => { console.error(e); process.exitCode = 1; });
