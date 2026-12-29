// Only the installed preload runs in the VM. The tools and their results are synthetic.
"use strict";
const assert = require("node:assert/strict");
const vm = require("node:vm");
const {compileAdapter, preload} = require("../token_harness/bridge.cjs");

const skip = ["skip-tool", "web__run"];
const sample = i => Array.from({length: 90}, (_, row) =>
  "worker " + i + " completed processing record " + row + " successfully").join("\n");

async function read(install, output, {memory = new Map(), cmd = "cat sample", budget, flags = {}} = {}) {
  const result = Object.freeze({output, exit_code: 0, ...flags});
  const promise = Promise.resolve(result);
  const args = Object.freeze({cmd});
  const printed = [];
  let calls = 0;
  const web = async () => "unused";
  const ctx = {
    tools: {exec_command(request) {
      ++calls;
      assert.equal(request, args);
      return promise;
    }, web__run: web},
    load: key => structuredClone(memory.get(key)),
    store: (key, value) => memory.set(key, structuredClone(value)),
    text: value => printed.push(value)
  };
  install(ctx, budget);
  assert.equal(ctx.tools.web__run, web);
  const pending = ctx.tools.exec_command(args);
  assert.equal(pending, promise);
  assert.equal(await pending, result);
  ctx.text(result.output);
  assert.equal(calls, 1);
  assert.equal(printed.length, 1);
  return {value: printed[0], api: ctx.tuh, memory};
}

async function check(style, adaptive) {
  const exclusions = [...skip];
  const install = compileAdapter(exclusions, style, adaptive);
  exclusions.length = 0; // The installer should retain its original configuration.
  const reference = (ctx, budget) =>
    vm.runInNewContext(preload(skip, budget, style, adaptive).toString(), ctx);
  const baseline = await read(reference, sample(0));
  assert.notEqual(baseline.value, sample(0));

  // All contexts begin before any result is printed. Each gets its own first read.
  const cells = await Promise.all(Array.from({length: 40}, (_, i) => read(install, sample(i))));
  assert.equal(cells[0].value, baseline.value);
  cells[0].api.clear();
  assert.throws(() => cells[0].api.recall(1), /unavailable/);
  for (let i = 1; i < cells.length; i++) {
    assert.equal(cells[i].api.recall(1), sample(i));
    assert.throws(() => cells[i].api.recall(2), /unavailable/);
  }

  for (const options of [{cmd: "/bin/skip-tool sample"}, {cmd: "cat sample # token-use-harness:raw"},
                         {budget: 40}, {flags: {exit_code: 1}}, {flags: {session_id: 0}}]) {
    const actual = await read(install, sample(0), options);
    assert.equal(actual.value, sample(0));
    assert.equal(actual.memory.size, 0);
    assert.equal(actual.value, (await read(reference, sample(0), options)).value);
  }

  // A shared host store intentionally carries history between installations.
  const next = await read(install, sample(2), {memory: cells[1].memory});
  const first = await read(reference, sample(1));
  const expected = await read(reference, sample(2), {memory: first.memory});
  assert.equal(next.value, expected.value);
  assert.equal(next.api.recall(1), sample(1));
  assert.equal(next.api.recall(2), sample(2));
  assert.throws(() => cells[2].api.recall(2), /unavailable/);
}

(async () => {
  await check(0, false);
  await check(12, true);
  console.log("Persistent installer isolation, exclusions and preload parity passed");
})().catch(error => { console.error(error); process.exitCode = 1; });
