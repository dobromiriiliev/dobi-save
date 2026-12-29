"use strict";
const assert=require("node:assert/strict");
const vm=require("node:vm");
const {sessionPrefix}=require("../token_harness/bridge.cjs");
process.env.DOBI_SAVE_DISPLAY="adaptive";
process.env.DOBI_SAVE_FAST="1";
const prefix=sessionPrefix(["skip-me"],11);

async function run(value, {cmd="cat file",budget=10000,api=false,exit=0,
                            history=new Map(),partial=false,twice=false}={}) {
  const b=prefix(budget,"session",null,Buffer.from(api?"tuh.search":"text(await tools.exec_command())"));
  const code=(b.parts?Buffer.concat(b.parts):b).toString();
  assert(!code.includes("function makeCounter"));
  const original={output:value,exit_code:exit}, output=[];
  const g={load:k=>history.get(k),store:(k,v)=>history.set(k,v),text:x=>output.push(x),
           tools:{exec_command:async()=>original}};
  vm.runInNewContext(code,g);
  assert(g.tuh);
  const result=await g.tools.exec_command({cmd});
  assert.equal(original,result);
  if(twice) await g.tools.exec_command({cmd});
  g.text(partial?value.slice(1):value);
  assert.equal(output.length,1);
  assert.equal(original.output,value);
  return [output[0],g.tuh];
}
(async()=>{
  const val=Array.from({length:68},(_,i)=>"project/module/repeated/path/with/many/segments/"+i).join("\n");
  for(const api of [true,false]){
    const history=new Map();
    const [out]=await run(val,{history,api});
    assert(out.startsWith("[read1]\n[tuh:literal @A"));
    assert(out.length<val.length);
    const [again,t]=await run(val,{history,api:true});
    assert(again.includes("[src1:1-68]"));
    assert.equal(t.recall(1),val);
    assert.equal(t.rows(1,2),val.split("\n")[0]);
    assert.equal(t.source(1,1,68),val);
    t.clear();
    assert.throws(()=>t.recall(1));
    const numbered=Array.from({length:64},(_,i)=>(i+1)+":content").join("\n");
    assert((await run(numbered,{api}))[0].includes("[tuh:lines 1-64 width 0 :]"));
    for(const opts of [{cmd:"skip-me"},{cmd:"lens-read"},{cmd:"cat z # token-use-harness:raw"},
                       {exit:1},{twice:true},{budget:40}])
      assert.equal((await run(val,{...opts,api}))[0],val);
    for(const v of ["diff --git a\n"+val,"[tuh:read 1]\n"+val,"{"+val,"\0"+val])
      assert.equal((await run(v,{api}))[0],v);
    assert.equal((await run(val,{partial:true,api}))[0],val.slice(1));
    assert((await run(val+"\nfailed: important",{api}))[0].endsWith("failed: important"));
  }
})().catch(e=>{console.error(e);process.exitCode=1});
