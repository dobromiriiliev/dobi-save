"use strict";
const assert = require("node:assert/strict");
const vm = require("node:vm");
const {preload} = require("../token_harness/bridge.cjs");
const source = preload(["token-lens"],10000,0,true).toString();
async function read(output, cmd="cat file", exit_code=0, change=x=>x) {
  const mem = new Map(), printed = [];
  const result = {output, exit_code};
  const promise = Promise.resolve(result);
  const context = {load:k=>mem.get(k),store:(k,v)=>mem.set(k,v),
    tools:{exec_command:()=>promise}, text:v=>printed.push(v)};
  vm.runInNewContext(source,context);
  const p = context.tools.exec_command({cmd});
  assert.equal(p, promise);
  assert.equal(await p, result);
  context.text(change(result.output));
  assert.equal(result.output,output);
  assert.equal(printed.length,1);
  if (printed[0]===change(output)) assert.equal(mem.size,0);
  return printed[0];
}
(async()=>{
  const block = "progress two steps done\nprogress three steps done\n";
  const raw = "start\n"+block.repeat(150)+"ERROR id=73\n";
  assert.equal(await read(raw),"start\n[tuh:repeat 150 times]\n"+block+"[tuh:end]\nERROR id=73\n");
  for(const value of ["small", "a".repeat(3000), "世界\n".repeat(600),raw.repeat(10),
                        "one\n".repeat(60)+"x".repeat(1300)]) assert.equal(await read(value),value);
  for(const cmd of ["token-lens file","cat file # token-use-harness:raw"])
    assert.equal(await read(raw,cmd),raw);
  assert.equal(await read(raw,"cat file",1),raw);
  assert.equal(await read(raw,"cat file",0,s=>s.slice(2)),raw.slice(2));
  console.log("adaptive display OK");
})().catch(e=>{console.error(e);process.exitCode=1;});
