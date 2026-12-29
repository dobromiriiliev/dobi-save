"use strict";
const assert = require("node:assert/strict");
const {EventEmitter} = require("node:events");
const {randomUUID} = require("node:crypto");
const {sessionPrefix} = require("../token_harness/bridge.cjs");
process.env.DOBI_SAVE_DISPLAY = "adaptive";
delete process.env.DOBI_SAVE_SESSION_RANKS;
const prefix = sessionPrefix([],11);
const session = randomUUID();
const attempt = new EventEmitter();
const first = prefix(10000, session, attempt);
if (!first.includes("function makeCounter")) {
  console.log("Session acknowledgment tests require the local rank cache");
  return;
}
function finish(remote, status, data) {
  for (const octet of data) remote.emit("data",Buffer.from([octet]));
  remote.emit("trailers",{"grpc-status":status});
  remote.emit("end");
}
const done = [42,0,48,128,10];
const parallel = new EventEmitter();
assert.equal(prefix(10000,session,parallel), first);
attempt.emit("close");
finish(parallel,"13",done);
const failed = new EventEmitter();
assert.equal(prefix(10000,session,failed), first);
finish(failed,"0",[42,3,10,1,65,48,1]);
const success = new EventEmitter();
assert.equal(prefix(10000,session,success),first);
finish(success,"0",done);
for(let i=1;i<32;i++) assert(prefix(10000,session,new EventEmitter()).length < first.length/10);
assert.equal(prefix(10000,session,new EventEmitter()),first);
console.log("Interrupted, failed and overlapping seeds, fragmented replies and 32-cell refresh passed");
