// Local adapter for codex app-server --code-mode-host. Node built-ins only.
"use strict";
const http2 = require("node:http2");
const { spawn } = require("node:child_process");
const { Duplex, Transform } = require("node:stream");
const { readFileSync } = require("node:fs");
const { join } = require("node:path");

// The first 12 bits of a key are recoverable from its bucket and the
// remaining base64 digits. Dropping padding is lossless because the length
// modulo four determines it. The caller must still match the entire tail.
function bucket(prefix, tail) {
  let h = 0;
  for (let i=0;i<tail.length;i++) h = (h*31+tail.charCodeAt(i))|0;
  return (prefix ^ h) & 4095;
}
let packed;
function vocabulary() {
  if (packed !== undefined) return packed;
  try {
    const dir = process.env.TIKTOKEN_CACHE_DIR || process.env.DATA_GYM_CACHE_DIR ||
      join(require("node:os").tmpdir(), "data-gym-cache");
    const file = join(dir, "fb374d419588a4632f3f557e76b4b70aebbca790");
    if (require("node:fs").statSync(file).size !== 3613922) return null;
    const data = readFileSync(file);
    if (require("node:crypto").createHash("sha256").update(data).digest("hex") !==
        "446a9538cb6c348e3516120d7c08b09f57c36495e2acfffe59a5bf8b0cfb1a2d") return null;
    const groups = Array(4096).fill("~");
    const abc = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    const text = data.toString("ascii");
    for (let pos=0;pos<text.length;) {
      const space = text.indexOf(" ",pos), end = text.indexOf("\n",space);
      const rank = Number(text.slice(space+1,end));
      if (rank>=256) {
        const prefix = (abc.indexOf(text[pos])<<6) | abc.indexOf(text[pos+1]);
        const tail = text.slice(pos+2,space).replace(/=+$/,"");
        // Neither delimiter appears in a key or in a three-digit rank.
        groups[bucket(prefix,tail)] += tail+"!"+abc[rank>>12]+abc[(rank>>6)&63]+abc[rank&63]+"~";
      }
      pos=end+1;
    }
    packed = JSON.stringify(groups);
  } catch { packed = null; }
  return packed;
}

function makeCounter(groups, bucket) {
  const abc = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
  const decode = new Uint8Array(128);
  for (let i=0; i<abc.length; i++) decode[abc.charCodeAt(i)] = i;
  const memo = new Map();
  // Generate only the digits actually stored, without encoding the
  // prefix, allocating byte arrays or converting the whole vocabulary.
  function rank(s) {
    if (s.length < 2) return Infinity;
    const second = s.charCodeAt(1);
    const prefix = (s.charCodeAt(0)<<4) | (second>>>4);
    const third = s.charCodeAt(2)|0;
    let key = abc[((second&15)<<2)|(third>>>6)];
    if (s.length>2) key += abc[third&63];
    let i = 3;
    for (;i+2<s.length;i+=3) {
      const x = (s.charCodeAt(i)<<16) | (s.charCodeAt(i+1)<<8) | s.charCodeAt(i+2);
      key += abc[x>>>18]+abc[(x>>>12)&63]+abc[(x>>>6)&63]+abc[x&63];
    }
    if (i<s.length) {
      const x = s.charCodeAt(i), y = s.charCodeAt(i+1)|0;
      key += abc[x>>>2]+abc[((x&3)<<4)|(y>>>4)];
      if (i+1<s.length) key += abc[(y&15)<<2];
    }
    const group = groups[bucket(prefix,key)];
    const at = group.indexOf("~"+key+"!");
    if (at<0) return Infinity;
    const j = at+key.length+2;
    return (decode[group.charCodeAt(j)]<<12)|(decode[group.charCodeAt(j+1)]<<6)|decode[group.charCodeAt(j+2)];
  }
  function size(word) {
    if (word.length===1 && word.charCodeAt(0)<128) return 1;
    const cached = memo.get(word);
    if (cached!==undefined) return cached;
    const s=/^[\x00-\x7f]*$/.test(word) ? word : encodeURIComponent(word).replace(/%([A-F0-9]{2})/g,(_,hex)=>String.fromCharCode(parseInt(hex,16)));
    if(s.length>2048) throw Error("oversized piece");
    let n=1;
    if(s.length>1 && rank(s)===Infinity) {
      const parts=s.split(""), scores=parts.slice(1).map((b,i)=>rank(parts[i]+b));
      for(;;) {
        let at=-1, min=Infinity;
        for(let i=0;i<scores.length;i++) if(scores[i]<min) {min=scores[i]; at=i;}
        if(at<0) break;
        parts.splice(at,2,parts[at]+parts[at+1]); scores.splice(at,1);
        if(at>0) scores[at-1]=rank(parts[at-1]+parts[at]);
        if(at<scores.length) scores[at]=rank(parts[at]+parts[at+1]);
      }
      n=parts.length;
    }
    memo.set(word,n);
    return n;
  }
  const pattern=/[^\r\n\p{L}\p{N}]?[\p{Lu}\p{Lt}\p{Lm}\p{Lo}\p{M}]*[\p{Ll}\p{Lm}\p{Lo}\p{M}]+(?:'[sStTmMdD]|'[rR][eE]|'[vV][eE]|'[lL][lL])?|[^\r\n\p{L}\p{N}]?[\p{Lu}\p{Lt}\p{Lm}\p{Lo}\p{M}]+[\p{Ll}\p{Lm}\p{Lo}\p{M}]*(?:'[sStTmMdD]|'[rR][eE]|'[vV][eE]|'[lL][lL])?|\p{N}{1,3}| ?[^\p{White_Space}\p{L}\p{N}]+[\r\n/]*|\p{White_Space}*[\r\n]+|\p{White_Space}+(?!\P{White_Space})|\p{White_Space}+/gu;
  // Layout candidates often share identical text. Cache only completed
  // counts in this isolate. Never persist candidates or sum across joins.
  const totals = new Map();
  let units = 0;
  function scan(text, stop) {
    const known = totals.get(text);
    if (known!==undefined) return known;
    let n=0, m;
    pattern.lastIndex=0; // A previous oversized piece may have aborted a scan.
    while ((m=pattern.exec(text))!==null) {
      n+=size(m[0]);
      if (n>=stop && pattern.lastIndex<text.length) {
        // The candidate lost. Preserve errors from later malformed or
        // oversized pieces without merging the rest or caching a subtotal.
        // UTF-8 takes at most three bytes per well-formed UTF-16 unit.
        if (text.length-pattern.lastIndex>2048 || /[^\x00-\x7f]/.test(text.slice(pattern.lastIndex))) {
          while ((m=pattern.exec(text))!==null) {
            if (m[0].length>682 || /[\ud800-\udfff]/.test(m[0])) size(m[0]);
          }
        }
        return Infinity;
      }
    }
    if (text.length<=65536) {
      if (totals.size>=512 || units+text.length>262144) {
        totals.clear();
        units=0;
      }
      totals.set(text,n);
      units+=text.length;
    }
    return n;
  }
  const count = text => scan(text, Infinity);
  if (typeof boundedCounts !== "undefined") boundedCounts.set(count, scan);
  return count;
}

function preload(skip, budget = 10000, style = 0, adaptive = process.env.DOBI_SAVE_DISPLAY === "adaptive") {
  const source = name => readFileSync(join(__dirname, name), "utf8");
  const groups = adaptive && vocabulary();
  const count = groups ? "(" + makeCounter + ")(" + groups + "," + bucket + ")" : "null";
  return Buffer.from("try{(function(global,module){\n" + source("display.js") +
    "\n" + source("automatic.js") + "\nautomatic(global," + JSON.stringify(skip) +
    "," + budget + "," + ([1, 2, 11, 12].includes(style) ? style : 0) + "," + Boolean(adaptive) + "," + count + ");})(globalThis);}catch{}\n");
}

function varint(n) {
  const b = [];
  while (n >= 128) { b.push((n & 127) | 128); n >>>= 7; }
  return Buffer.from([...b, n]);
}

// Preserve the gRPC frame and every protobuf field except ExecuteRequest.source
// (field 4). Unknown layouts, compressed frames and malformed inputs pass through.
function prepareParts(buf, prefix) {
  if (buf.length < 5 || buf[0] !== 0 || buf.readUInt32BE(1) !== buf.length-5) return [buf];
  let i = 5, source, budget;
  function read() {
    let n = 0;
    for (let shift=0; shift<35 && i<buf.length; shift+=7) {
      const v = buf[i++];
      n += (v & 127) * 2**shift;
      if (n > 0xffffffff) break;
      if (v < 128) return n;
    }
    throw Error("unsupported protobuf value");
  }
  try {
    while (i < buf.length) {
      const tag = read();
      if (tag < 8 || (tag >>> 3 === 4 && tag !== 34) || (tag >>> 3 === 7 && tag !== 56)) return [buf];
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
            if (source || !length) return [buf];
            source = { start, offset: i, length };
          }
          i += length;
          break;
        }
        default: return [buf];
      }
    }
    if (i !== buf.length || !source) return [buf];
    const {start, offset, length} = source;
    if (buf[offset] === 35) return [buf]; // hashbang must remain first
    if (typeof prefix === "function") prefix = prefix(budget);
    const data = prefix.parts || [prefix];
    if (!Array.isArray(data) || data.some(b => !(b instanceof Uint8Array)) ||
        data.reduce((n,b) => n + b.length, 0) !== prefix.length) return [buf];
    const encoded = varint(length + prefix.length);
    const header = Buffer.alloc(5);
    header.writeUInt32BE(buf.length - 5 + prefix.length + encoded.length - (offset-start), 1);
    return [header, buf.subarray(5,start), encoded, ...data, buf.subarray(offset)];
  } catch { return [buf]; }
}

// Callers needing a contiguous frame keep the original API and identity on bypass.
function prepare(buf, prefix) {
  const parts = prepareParts(buf, prefix);
  return parts.length === 1 ? parts[0] : Buffer.concat(parts);
}

function transform(prefix) {
  // One Execute per stream. Avoid async iterator and Promise setup per
  // part. Only the bounded final frame can produce multiple output slices.
  const chunks = [];
  let size = 0, bypass = false;
  function drain() {
    const buf = chunks.length === 1 ? chunks[0] : Buffer.concat(chunks, size);
    chunks.length = 0;
    return buf;
  }
  return new Transform({
    transform(chunk, encoding, done) {
      if (bypass) return done(null, chunk);
      if (size + chunk.length > 16 * 1024 * 1024) {
        bypass = true;
        if (size) this.push(drain());
        return done(null, chunk);
      }
      chunks.push(chunk);
      size += chunk.length;
      done();
    },
    flush(done) {
      if (!bypass && size) {
        // Share immutable prefix buffers with the HTTP/2 writer. The
        // readable queue holds only views until the consumer resumes.
        for (const part of prepareParts(drain(), prefix)) {
          if (part.length) this.push(part);
        }
      }
      done();
    }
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

// Only a decimal budget changes between frames. Keep one immutable
// adapter per bridge, and copy its parts straight into the outgoing frame.
function budgetPrefix(skip,style) {
  const standard = preload(skip,10000,style);
  const marker = Buffer.from("automatic(global," + JSON.stringify(skip) + ",");
  const start = standard.lastIndexOf(marker) + marker.length;
  if (start < marker.length || standard.toString("ascii",start,start+6)!=="10000,")
    throw Error("Unexpected preload layout");
  const head = standard.subarray(0,start), tail = standard.subarray(start+5);
  return budget => {
    if (budget == null || budget === 10000) return standard;
    const digits = Buffer.from(String(budget));
    return {parts:[head,digits,tail],length:head.length+digits.length+tail.length};
  };
}

function serve(host, skip, owner, style) {
  const prefix = process.env.DOBI_SAVE_DISPLAY === "raw" ? Buffer.alloc(0) : budgetPrefix(skip,style);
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
module.exports = { prepare, preload, varint, prepareParts, transform };
