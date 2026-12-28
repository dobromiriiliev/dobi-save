const vm = require("node:vm");
const {preload} = require(process.env.O + "/token_harness/bridge.cjs");
const rows = JSON.parse(require("fs").readFileSync(0,"utf8"));
(async()=>{
 const observations = [];
 for (const [name,output] of rows) {
   let shown;
   const result = {output,exit_code:0};
   const ctx = {text:x=>{shown=x},store(){},load(){},tools:{exec_command:async()=>result}};
   vm.runInNewContext(preload([],10000,0,true).toString(),ctx);
   const item=await ctx.tools.exec_command({cmd:"cat "+name});
   ctx.text(item.output);
   if(item.output!==output) throw Error("native result changed");
   observations.push(shown);
 }
 process.stdout.write(JSON.stringify(observations));
})();
