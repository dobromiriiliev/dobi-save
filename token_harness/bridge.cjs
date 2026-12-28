// Local adapter for codex app-server --code-mode-host. Node built-ins only.
"use strict";
const http2 = require("node:http2");
const { spawn } = require("node:child_process");
const { Duplex, Transform } = require("node:stream");
const { readFileSync } = require("node:fs");
const { join } = require("node:path");

function preload(skip, budget = 10000, style = 0, adaptive = process.env.DOBI_SAVE_DISPLAY === "adaptive") {
  const source = name => readFileSync(join(__dirname, name), "utf8");
  return Buffer.from("try{(function(global,module){\n" + source("display.js") +
    "\n" + source("automatic.js") + "\nautomatic(global," + JSON.stringify(skip) +
    "," + budget + "," + ([1, 2, 11, 12].includes(style) ? style : 0) + "," + Boolean(adaptive) + ");})(globalThis);}catch{}\n");
}

function varint(n) {
  const b = [];
  while (n >= 128) { b.push((n & 127) | 128); n >>>= 7; }
  return Buffer.from([...b, n]);
}

// Preserve the gRPC frame and every protobuf field except ExecuteRequest.source
// (field 4). Unknown layouts, compressed frames and malformed inputs pass through.
function prepare(buf, prefix) {
  if (buf.length < 5 || buf[0] !== 0 || buf.readUInt32BE(1) !== buf.length-5) return buf;
  let i = 5, source, budget;
  function read() {
    let n = 0;
    for (let shift=0; shift<35 && i<buf.length; shift+=7) {
      const v = buf[i++];
      n += (v & 127) * 2**shift;
      if (v < 128 && n <= 0xffffffff) return n;
    }
    throw Error("unsupported protobuf value");
  }
  try {
    while (i < buf.length) {
      const tag = read();
      if (tag < 8 || (tag >>> 3 === 4 && tag !== 34) || (tag >>> 3 === 7 && tag !== 56)) return buf;
      switch (tag & 7) {
        case 0: {
          const value = read();
          if (tag === 56) budget = value;
          break;
        }
        case 1: i += 8; break;
        case 5: i += 4; break;
        case 2: {
          const start = i, length = read();
          if (tag === 34) {
            if (source || !length) return buf;
            source = { start, offset: i, length };
          }
          i += length;
          break;
        }
        default: return buf;
      }
    }
    if (i !== buf.length || !source) return buf;
    const {start, offset, length} = source;
    if (buf[offset] === 35) return buf; // hashbang must remain first
    if (typeof prefix === "function") prefix = prefix(budget);
    const out = Buffer.concat([buf.subarray(0, start), varint(length + prefix.length),
      prefix, buf.subarray(offset)]);
    out.writeUInt32BE(out.length - 5, 1);
    return out;
  } catch { return buf; }
}

function transform(prefix) {
  let chunks = [], size = 0;
  return new Transform({
    transform(chunk, enc, done) {
      size += chunk.length;
      if (size > 16 * 1024 * 1024) {
        for (const b of chunks) this.push(b);
        chunks = [];
        return done(null,chunk);
      }
      chunks.push(chunk);
      done();
    },
    flush(done) { done(null, prepare(Buffer.concat(chunks), prefix)); }
  });
}

function relay(socket, host, prefix) {
  const child = spawn(host, ["--listen", "grpc+stdio://"], {stdio:["pipe","pipe","inherit"]});
  const pipe = Duplex.from({readable:child.stdout, writable:child.stdin});
  const peer = http2.connect("http://localhost", {createConnection: () => pipe});
  function stop() {
    if (!socket.destroyed) socket.destroy();
    if (!peer.destroyed) peer.destroy();
    if (child.exitCode === null) child.kill();
  }
  for (const endpoint of [child, peer, socket, pipe]) endpoint.on("error", stop);
  for (const endpoint of [child, peer, socket]) endpoint.once("close", stop);
  socket.on("stream", (stream, headers) => {
    if (headers[":method"] !== "POST" ||
        !headers[":path"]?.startsWith("/codex.code_mode.v1.CodeModeHost/")) {
      stream.respond({":status":404});
      stream.end();
      return;
    }
    let remote;
    try { remote = peer.request(headers, {endStream:false}); }
    catch { stream.close(http2.constants.NGHTTP2_INTERNAL_ERROR); return; }
    let trailers;
    stream.on("error", () => remote.close());
    stream.on("close", () => { if (!remote.closed) remote.close(); });
    remote.on("error", () => stream.close(http2.constants.NGHTTP2_INTERNAL_ERROR));
    remote.on("response", reply => {
      if (stream.destroyed || stream.closed) return;
      stream.respond(reply,{waitForTrailers:true});
      stream.on("wantTrailers", () => {
        if (!stream.destroyed && !stream.closed) stream.sendTrailers(trailers || {});
      });
      remote.pipe(stream);
    });
    remote.on("trailers", data => { trailers = data; });
    if (headers[":path"] === "/codex.code_mode.v1.CodeModeHost/Execute") {
      stream.pipe(transform(prefix)).pipe(remote);
    } else stream.pipe(remote);
  });
}

function serve(host, skip, owner, style) {
  const standard = preload(skip, 10000, style);
  const prefix = process.env.DOBI_SAVE_DISPLAY === "raw" ? Buffer.alloc(0) : budget => budget == null || budget === 10000 ? standard : preload(skip, budget, style);
  const server = http2.createServer();
  // The app-server multiplexes its sessions on one HTTP/2 connection.
  // A reconnect always gets a fresh native host with empty session stores.
  server.maxConnections = 1;
  server.on("session", socket => relay(socket, host, prefix));
  server.listen(0, "127.0.0.1", () => console.log(server.address().port));
  // The desktop adapter execs the bundled CLI in place. It retains the
  // same PID without an extra parent, and owns stdin for its JSON-RPC API.
  if (owner) {
    const watch = () => { if (process.ppid !== owner) process.exit(0); };
    watch();
    setInterval(watch, 1000).unref();
  } else {
    process.stdin.resume();
    process.stdin.on("end", () => process.exit(0));
  }
}

if (require.main === module) serve(process.argv[2],JSON.parse(process.argv[3]),Number(process.argv[4]), Number(process.argv[5]));
module.exports = { prepare, preload, varint };
