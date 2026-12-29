"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const source = fs.readFileSync(require.resolve("../token_harness/automatic.js"), "utf8");
const env = {createDisplay: () => (_, result) => "display:" + result.output};
vm.runInNewContext(source, env);

const plain = Array.from({length: 60}, (_, i) => "L" + i + ": repeated numbered text").join("\n");
assert.equal(env.packWebLines(plain), plain);
const page = "\ue200cite\ue202turn0view1\ue201 [wordlim: 100] example; Total lines: 60\n" + plain;
const packed = env.packWebLines(page);
assert.ok(packed.length < page.length);
assert.equal(env.restoreWebLines(packed), page);

async function run(prior, output, space, twice = false) {
  const g = {
    text: value => value, store() {}, load() {},
    tools: {exec_command: async () => ({exit_code: 0, output})}
  };
  env.automatic(g, [], space / 4);
  g.tuh.rawText(prior);
  await g.tools.exec_command({cmd: "cat sample"});
  if (twice) await g.tools.exec_command({cmd: "cat more"});
  return g.text(output);
}

(async () => {
  for (const prior of ["", "ascii".repeat(500), "a".repeat(250) + "é", "Б好🧪\ud800", "\udc00"]) {
    for (const output of ["ascii", "xyéz好🧪🧪", "\ud800x\udc00", "é".repeat(4096)]) {
      const exact = 64 + 8 + Buffer.byteLength(prior) + Buffer.byteLength(output);
      assert.equal(await run(prior, output, exact), "display:" + output);
      assert.equal(await run(prior, output, exact - 1), output);
      assert.equal(await run(prior, output, exact, true), output);
    }
  }
  assert.equal(await run({}, "raw", 4096), "raw");
  console.log("Automatic UTF-8 boundaries, multiple commands and web detection OK");
})().catch(error => { console.error(error); process.exitCode = 1; });
