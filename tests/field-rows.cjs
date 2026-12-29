"use strict";
const assert = require("node:assert/strict");
const createDisplay = require("../token_harness/display.js");
const make = () => {
  let saved, shown;
  const show = createDisplay({
    load: () => saved, store: (_, v) => { saved = v; }, text: v => { shown = v; }
  }, "fields", {adaptive:true, style:11, count:s=>s.length});
  return (raw,id) => {
    show("cat example",{output:raw,exit_code:0});
    assert.equal(show.recall(id),raw);
    assert.equal(show.canonical(shown),"[tuh:read "+id+"]\n"+show.view(id));
    return shown;
  };
};
const names = "alpha beta gamma delta echo foxtrot golf hôtel india juliet kilo lima".split(" ");
const rows = names.map((name,i)=>"service="+name+" | scope=local metric="+String(i).padStart(3,"0")+"ms | result=ok");
const diagnostic="WARNING service=alpha | scope=local metric=007ms | result=ok";
for (const gaps of [false,true]) {
  const run=make();
  const raw = [...rows.flatMap((r,i)=>gaps?[r,"step "+i]:[r]),diagnostic].join("\n");
  const shown=run(raw,1);
  assert.ok(shown.length<raw.length);
  assert.ok(shown.endsWith(diagnostic));
  const lines=shown.split("\n").slice(1);
  const definition=lines.shift();
  const match=(gaps?/^\[tuh:template ~A = (.*)\]$/:/^\[tuh:rows 12\] (.*)$/).exec(definition);
  assert.ok(match,definition);
  // Independent expansion, including embedded pipes in the fixed pattern.
  const decoded=lines.map((line,i)=>{
    if (gaps ? !line.startsWith("~A") : i>=12) return line;
    const values=(gaps?line.slice(2):line).split("|");
    const expanded=match[1].replace(/#/g,()=>values.shift());
    assert.equal(values.length,0);
    return expanded;
  });
  assert.equal(decoded.join("\n"),raw);
  assert.match(run(raw,2),/\[(?:\+r1|src1):/);
}
console.log("Contiguous and interleaved mixed fields OK");
