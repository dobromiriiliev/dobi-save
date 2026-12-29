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
  if (printed[0]===change(output) && mem.size) {
    assert.equal(context.tuh.recall(1),output);
    assert.equal([...mem.values()][0].reads[0].sourceOnly,true);
  }
  return printed[0];
}
(async()=>{
  const block = "progress two steps done\nprogress three steps done\n";
  const raw = "start\n"+block.repeat(150)+"ERROR id=73\n";
  assert.equal(await read(raw),"start\n[tuh:repeat 150 times]\n"+block+"[tuh:end]\nERROR id=73\n");
  for(const value of ["small", "a".repeat(3000), raw.repeat(10)]) assert.equal(await read(value),value);
  const unicode="世界\n".repeat(60);
  if(source.includes("function makeCounter")) {
    assert.equal(await read(unicode),"[tuh:repeat 60 times]\n世界\n[tuh:end]\n");
    const mem=new Map(), printed=[];
    const raw="lorem ipsum dolor sit amet, consectetur adipiscing elit. ".repeat(6).trim();
    for (let i=0; i<2; i++) {
      const ctx={load:k=>mem.get(k),store:(k,v)=>mem.set(k,v),
        tools:{exec_command:async()=>({output:raw,exit_code:0})},text:v=>printed.push(v)};
      vm.runInNewContext(source,ctx);
      ctx.text((await ctx.tools.exec_command({cmd:"cat input"})).output);
      assert.equal(ctx.tuh.recall(i+1),raw);
    }
    assert.equal(printed[0],raw);
    assert.match(printed[1],/\[src1:1\]/);
    const short="a progress message\n".repeat(14);
    assert.equal(await read(short),"[tuh:repeat 14 times]\na progress message\n[tuh:end]\n");
    for (const lens of ["token-lens","lens-read","read-excerpts"])
      assert.equal(await read(short,"/bin/"+lens+" input"),short);
  } else assert.equal(await read(unicode),unicode);
  for(const cmd of ["token-lens file","cat file # token-use-harness:raw"])
    assert.equal(await read(raw,cmd),raw);
  assert.equal(await read(raw,"cat file",1),raw);
  assert.equal(await read(raw,"cat file",0,s=>s.slice(2)),raw.slice(2));
  console.log("adaptive display OK");
})().catch(e=>{console.error(e);process.exitCode=1;});
