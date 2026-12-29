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
// Use only after exact vocabulary digest verification. Ranks are sequential.
function pack(data) {
  const abc = Buffer.from("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/");
  const decode = new Uint8Array(128);
  for (let i=0;i<64;i++) decode[abc[i]]=i;
  const offsets=new Uint32Array(4096), starts=new Uint32Array(199998), sizes=new Uint16Array(199998), ids=new Uint16Array(199998);
  let n=0;
  for(let i=0;i<data.length;n++){
    const prefix=decode[data[i]]<<6 | decode[data[i+1]];
    const start=i+=2;
    let h=0;
    while(i<data.length && data[i]!==32 && data[i]!==61) h=(h*31+data[i++])|0;
    const id=(prefix^h)&4095;
    starts[n]=start;
    sizes[n]=i-start;
    ids[n]=id;
    if(n>=256) offsets[id]+=i-start+5;
    while(i<data.length && data[i++]!==10){}
  }
  if(n!==199998) throw Error("Unexpected vocabulary length");
  let length=1;
  for(let i=0;i<4096;i++){
    const span=offsets[i];
    offsets[i]=length+2;
    length+=span+4;
  }
  const out=Buffer.alloc(length);
  out[0]=91;
  for(let i=0;i<4096;i++){
    const begin=offsets[i];
    out[begin-2]=34;
    out[begin-1]=126;
    const end=i===4095?length:offsets[i+1]-2;
    out[end-2]=34;
    out[end-1]=i===4095?93:44;
  }
  for(let i=256;i<n;i++){
    const id=ids[i];
    let pos=offsets[id];
    for(let start=starts[i],end=start+sizes[i];start<end;) out[pos++]=data[start++];
    out[pos++]=33;
    out[pos++]=abc[i>>12];
    out[pos++]=abc[(i>>6)&63];
    out[pos++]=abc[i&63];
    out[pos++]=126;
    offsets[id]=pos;
  }
  return out.toString("ascii");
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
    packed = pack(data);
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

  let pairs;
  function rank(s) {
    if(s.length !== 2) return uncached(s);
    pairs ??= new Uint32Array(4096);
    const id=(s.charCodeAt(0)<<8)|s.charCodeAt(1);
    // Keep all four high bits as a tag. The index and tag identify
    // the complete pair. Eighteen bits suffice for every pinned rank.
    const tag=id>>>12, idx=(id^tag)&4095, v=pairs[idx];
    const hit=(v>>>18)===tag ? v&262143 : 0;
    if(hit) return hit===1 ? Infinity : hit-2;
    const r=uncached(s);
    pairs[idx]=(tag<<18)|(r===Infinity ? 1 : r+2);
    return r;
  }
  function uncached(s) {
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
    const id = bucket(prefix,key);
    const group = typeof groups === "function" ? groups(id) : groups[id];
    const at = group.indexOf("~"+key+"!");
    if (at<0) return Infinity;
    const j = at+key.length+2;
    return (decode[group.charCodeAt(j)]<<12)|(decode[group.charCodeAt(j+1)]<<6)|decode[group.charCodeAt(j+2)];
  }
  const ends=new Uint16Array(2049), scores=new Float64Array(2048);
  function size(word) {
    if (word.length===1 && word.charCodeAt(0)<128) return 1;
    const cached = memo.get(word);
    if (cached!==undefined) return cached;
    const s=/^[\x00-\x7f]*$/.test(word) ? word : encodeURIComponent(word).replace(/%([A-F0-9]{2})/g,(_,hex)=>String.fromCharCode(parseInt(hex,16)));
    if(s.length>2048) throw Error("oversized piece");
    let n=1;
    if(s.length>1 && rank(s)===Infinity) {
      n=s.length;
      if(n>2) {
        ends[0]=0;
        for(let i=1;i<=n;i++) ends[i]=i;
        for(let i=0;i<n-1;i++) scores[i]=rank(s.slice(i,i+2));
        while(n>3) {
          let at=-1,min=Infinity;
          for(let i=0;i<n-1;i++) if(scores[i]<min) {min=scores[i]; at=i;}
          if(at<0) break;
          --n;
          for(let i=at+1;i<=n;i++) ends[i]=ends[i+1];
          for(let i=at+1;i<n-1;i++) scores[i]=scores[i+1];
          if(at>0) scores[at-1]=rank(s.slice(ends[at-1],ends[at+1]));
          if(at<n-1) scores[at]=rank(s.slice(ends[at],ends[at+2]));
        }
        if(n===3 && (scores[0]<Infinity || scores[1]<Infinity)) n=2;
      }
    }

    memo.set(word,n);
    return n;
  }
  const unicode=/[^\r\n\p{L}\p{N}]?[\p{Lu}\p{Lt}\p{Lm}\p{Lo}\p{M}]*[\p{Ll}\p{Lm}\p{Lo}\p{M}]+(?:'[sStTmMdD]|'[rR][eE]|'[vV][eE]|'[lL][lL])?|[^\r\n\p{L}\p{N}]?[\p{Lu}\p{Lt}\p{Lm}\p{Lo}\p{M}]+[\p{Ll}\p{Lm}\p{Lo}\p{M}]*(?:'[sStTmMdD]|'[rR][eE]|'[vV][eE]|'[lL][lL])?|\p{N}{1,3}| ?[^\p{White_Space}\p{L}\p{N}]+[\r\n/]*|\p{White_Space}*[\r\n]+|\p{White_Space}+(?!\P{White_Space})|\p{White_Space}+/gu;
  // ASCII has no marks, titlecase letters or Unicode apostrophes.
  const ascii=/[^\r\nA-Za-z0-9]?[A-Z]*[a-z]+(?:'[sStTmMdD]|'[rR][eE]|'[vV][eE]|'[lL][lL])?|[^\r\nA-Za-z0-9]?[A-Z]+[a-z]*(?:'[sStTmMdD]|'[rR][eE]|'[vV][eE]|'[lL][lL])?|[0-9]{1,3}| ?[^\sA-Za-z0-9]+[\r\n/]*|\s*[\r\n]+|\s+(?!\S)|\s+/g;
  // Layout candidates often share identical text. Cache only completed
  // counts in this isolate. Never persist candidates or sum across joins.
  const totals = new Map();
  let units = 0;
  function scan(text, stop) {
    const known = totals.get(text);
    if (known!==undefined) return known;
    let n=0, m;
    const pattern = /[^\x00-\x7f]/.test(text) ? unicode : ascii;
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
  let i = 5, source, budget, session, invalidSession = false;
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
          if (tag === 10) {
            if (session || length !== 36) invalidSession = true;
            else {
              session = buf.toString("latin1",i,i+length);
              if (!/^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/.test(session)) invalidSession = true;
            }
          }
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
    if (typeof prefix === "function") prefix = prefix(budget, invalidSession ? undefined : session, undefined, buf.subarray(offset,offset+length));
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
      stream.pipe(transform(observedPrefix(prefix, remote))).pipe(remote);
    } else stream.pipe(remote);
  });
}

// Only a decimal budget changes between frames. Keep one immutable
// adapter per bridge, and copy its parts straight into the outgoing frame.
function budgetPrefix(skip,style, standard = preload(skip,10000,style)) {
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

// Only public rank data crosses cell boundaries. Each bridge connection
// gets a fresh namespace. Never evaluate a value returned by load().
function checksum(s) {
  let h = 0x811c9dc5;
  for (let i = 0; i < s.length; ++i) h = Math.imul(h ^ s.charCodeAt(i), 16777619);
  return h;
}

function sessionGroups(g, key, seed, checks, hash) {
  const width = 16, chunks = [], checked = [];
  if (seed) {
    try {
      for (let i = 0; i < seed.length; i += width)
        g.store(key + "/" + (i / width), seed.slice(i, i + width));
    } catch {} // A cold cell can still use the verified embedded ranks.
    return seed;
  }
  // A missing or damaged shard aborts scoring. show() then emits raw
  // output without storing a reference. No heuristic counts or retries.
  return function group(i) {
    if (checked[i] !== undefined) return checked[i];
    const j = i >>> 4;
    const chunk = chunks[j] ??= g.load(key + "/" + j);
    const s = Array.isArray(chunk) && chunk[i & 15];
    if (typeof s !== "string" || s.length > 65536 || hash(s) !== checks[i])
      throw Error("Unavailable rank group");
    return checked[i] = s;
  };
}

// Reusable adapter for a JS host with a persistent realm. Compile trusted
// installed sources once. Context, text history and counters belong to a
// single installation. User JavaScript is never compiled by this helper.
function compileAdapter(skip, style, adaptive = true) {
  const groups = adaptive && vocabulary();
  const install = new Function("global", "budget", "skip", "style", "adaptive", "groups", "module",
    readFileSync(join(__dirname,"display.js"),"utf8") + "\n" +
    readFileSync(join(__dirname,"automatic.js"),"utf8") + "\n" +
    "automatic(global,skip,budget,style,adaptive,groups ? (" + makeCounter + ")(groups," + bucket + ") : null);");
  const ranks = groups ? Object.freeze(JSON.parse(groups)) : null;
  const exclusions = Object.freeze([...skip]);
  const mode = [1, 2, 11, 12].includes(style) ? style : 0;
  return (g, budget = 10000) => install(g, budget, exclusions, mode, adaptive, ranks);
}

// The last ExecuteEvent normally ends in empty completed (field 5)
// followed by host duration (field 6, varint). This is a cache hint only.
// Keep a bounded copy, never delay or modify the response. Even a false
// hit requires the requested rank groups to be present and checked.
function observeSeed(remote, admit) {
  let ok = false, tail = Buffer.alloc(0);
  remote.on("trailers", h => { ok = h["grpc-status"] === "0"; });
  remote.on("data", chunk => {
    tail = chunk.length >= 13 ? Buffer.from(chunk.subarray(-13)) :
      Buffer.concat([tail, chunk]).subarray(-13);
  });
  remote.once("end", () => {
    if (ok && /\x2a\x00\x30[\x80-\xff]{0,9}[\x00-\x7f]$/.test(tail.toString("latin1"))) admit();
    tail = Buffer.alloc(0);
  });
}

function observedPrefix(prefix, remote) {
  return typeof prefix === "function" ? (budget, id, _, src) => prefix(budget, id, remote, src) : prefix;
}

// Speed profile. Keep one literal copy of recent reads in the native session.
// No vocabulary, eval, generated user code or round trips to a sidecar.
function quickDisplay({text, store, load}, scope, options) {
  const key = "tuh/display/v2/" + scope;
  const avoid = /\b(?:errors?|warn(?:ings?)?|failed|failure|fatal|traceback|panic|denied)\b|…[0-9]+ tokens truncated…|Warning: truncated output|Total output lines:/i;
  const excluded = [...options.skip, "lens-read","read-excerpts","token-lens"];
  function show(command, {output: raw}) {
    let out = raw, state;
    try {
      if (raw.length >= 200 && raw.length <= 65536 && command &&
          !command.includes("token-use-harness:raw") &&
          !/[^\x00-\x7f]/.test(command) && !excluded.some(w=>command.includes(w)) &&
          !/^[\s]*(?:[\[{]|diff --git |--- |@@ |<\?xml|-----BEGIN |Warning: truncated output)|[\x00-\x08\x0b-\x1f\x7f]|\[(?:tuh:|d\d+:|(?:\+?r\d+|src\d+|here):\d)|\n(?:diff --git |@@ )/.test(raw)) {
        const prior = load(key) || {next:1,reads:[]};
        const id = prior.next, lines = raw.split("\n");
        if (lines.length <= 8192 && Number.isSafeInteger(id) && id>0) {
          // Keep labeled results for the API but avoid copying seven full
          // unlabeled outputs into the host store each time we print.
          const reads = prior.reads.filter(r=>r.view || r.pinned).slice(-6);
          const r=prior.reads.at(-1);
          let view=null;
          if (r && !r.view && !r.pinned) reads.push({...r,pinned:true});
          if (r && raw===r.raw && !avoid.test(raw) &&
              (raw.match(/(?:^|\s)[a-zA-Z0-9]+/g)||[]).length>=64)
            view="[src"+r.id+":1"+(lines.length>1?"-"+lines.length:"")+"]";
          if (!view && r && lines.length>=6 && r.raw.length>=256) {
            // Only build a row index if a sampled line actually recurs.
            let probe=0;
            for(let j=0;j<lines.length && probe<12;j+=3) {
              if(lines[j].length<16) continue;
              probe++;
              if(!r.raw.includes(lines[j])) continue;
              const old=r.raw.split("\n"), index=new Map(), result=[];
              for(let z=0;z<old.length;z++) if(old[z].length>=16) index.set(old[z],z);
              let changed=false;
              for(let z=0;z<lines.length;) {
                const k=index.get(lines[z]);
                let n=0;
                if(k!==undefined) while(z+n<lines.length && old[k+n]===lines[z+n] &&
                    !avoid.test(lines[z+n])) n++;
                if(n>=3 && (lines.slice(z,z+n).join("\n").match(/[a-zA-Z]+|[0-9]{1,3}/g)||[]).length>=48) {
                  result.push("[src"+r.id+":"+(k+1)+"-"+(k+n)+"]");
                  changed=true; z+=n;
                } else {
                  for(let a=0;a<Math.max(n,1);a++) result.push(lines[z++]);
                }
              }
              if(changed) view=result.join("\n");
              break;
            }
          }
          // One pass over adjacent lines. Find a repeated path or header
          // without generating, sorting and scoring thousands of suffixes.
          if (!view && lines.length>2 && !/@[A-H]/.test(raw)) {
            let best=0, literal="";
            for(let i=1;i<lines.length;i++) {
              const a=lines[i-1], b=lines[i];
              if(a.length<20 || b.length<20 || a[0]!==b[0] || a[12]!==b[12]) continue;
              let k=0;
              while(k<192 && k<a.length && a[k]===b[k]) k++;
              if(k<20) continue;
              if(k<a.length && a.charCodeAt(k)>=0xdc00 && a.charCodeAt(k)<=0xdfff) k--;
              const part=a.slice(0,k);
              if(part===literal || avoid.test(part) || !/^[ -~]+$/.test(part)) continue;
              const units=(part.match(/[a-zA-Z]+|[0-9]{1,3}/g)||[]).length;
              if (units<6) continue;
              let end=i+1;
              while(end<lines.length && lines[end].startsWith(part)) end++;
              const gain=(units-3)*(end-i);
              if (gain>best) {best=gain;literal=part;}
              i=end-1;
            }
            if (best>=24) {
              let n=0;
              const packed=lines.map(row=>{
                if(!row.startsWith(literal) || avoid.test(row)) return row;
                n++;return "@A"+row.slice(literal.length);
              });
              if (n>=4 && n*(literal.match(/[a-zA-Z]+|[0-9]{1,3}/g).length-3)>=30)
                view="[tuh:literal @A = "+literal+"]\n"+packed.join("\n");
            }
          }
          if (!view && lines.length>=32 && /^ {0,12}[1-9]\d{0,8}[\t: -]/m.test(raw)) {
            const packed=[];
            for (let i=0;i<lines.length;) {
              const m=/^( {0,12})([1-9]\d{0,8})([\t: -])/.exec(lines[i]);
              if (!m) {packed.push(lines[i++]);continue;}
              const start=+m[2], width=m[1]?m[1].length+m[2].length:0, sep=m[3];
              let n=0;
              while (n<96 && i+n<lines.length && lines[i+n].startsWith(String(start+n).padStart(width)+sep) &&
                     !avoid.test(lines[i+n])) n++;
              if (n<32) {for(let k=0;k<Math.max(n,1);k++) packed.push(lines[i++]);continue;}
              packed.push("[tuh:lines "+start+"-"+(start+n-1)+" width "+width+" "+
                (sep==="\t"?"tab":sep===" "?"space":sep)+"]");
              for(let k=0;k<n;k++) packed.push(lines[i++].slice(Math.max(width,String(start+k).length)+1));
            }
            if (packed.length>lines.length) view=packed.join("\n");
          }
          if (r && !r.view && !r.pinned && !view?.includes("[src")) reads.pop();
          if (view) {
            const space=options.style%10===1?"":" ";
            out=([1,2,11,12].includes(options.style)?"[read"+space+id+"]":"[tuh:read "+id+"]")+"\n"+view;
          }
          reads.push({id,raw,view,sourceOnly:!view,binary:false});
          state={next:id+1,reads,snapshot:Date.now().toString(36)+"-"+Math.random().toString(36).slice(2)};
        }
      }
    } catch { out=raw; state=null; }
    if (state && out!==raw) {
      try { store(key,state); } catch { out=raw; state=null; }
    }
    try { text(out); }
    catch (err) { if (state && out!==raw) store(key,null); throw err; }
    if (state && out===raw) try { store(key,state); } catch {}
  }
  if (typeof helpers==="function") Object.assign(show,helpers({text,store,load},scope,options));
  return show;
}

// Specialize for a single exact print. Extra arguments, ambiguous Unicode
// budgets, streaming and transformed output fall back to native rendering.
function automaticFast(g,skip,budget,style) {
  const {text,store,load,tools}=g, exec=tools?.exec_command;
  if(typeof exec!=="function" || typeof text!=="function" ||
     typeof store!=="function" || typeof load!=="function") return;
  let calls=0,ready,left=Math.min(budget*4,1048576)-64;
  tools.exec_command=function(...args) {
    const promise=exec.apply(this,args);
    if(++calls===1 && args.length===1) try {
      const cmd=Object.getOwnPropertyDescriptor(args[0],"cmd")?.value;
      if(typeof cmd==="string") promise.then(r=>{
        if(r?.exit_code===0 && r.session_id==null && !r.timed_out && !r.interrupted &&
            typeof r.output==="string") ready={cmd,output:r.output};
      },()=>{});
    } catch {}
    return promise;
  };
  g.text=function(v,...rest) {
    if(left>=0) {
      if(typeof v!=="string" || rest.length) left=-1;
      else {
        left-=v.length+4;
        if(left>=0 && /[^\x00-\x7f]/.test(v)) {
          left-=2*v.match(/[^\x00-\x7f]/g).length;
        }
      }
      if(left>=0 && calls===1 && ready && ready.output===v) {
        left=-1;
        return quick({text,store,load},"automatic-bounded",{skip,style})(ready.cmd,ready);
      }
    }
    return text(v,...rest);
  };
  if(!("tuh" in g)) g.tuh=Object.freeze({rawText(...args){left=-1;return text(...args);}});
}

function fastPrefix(skip,style) {
  const auto=readFileSync(join(__dirname,"automatic.js"),"utf8");
  const display=readFileSync(join(__dirname,"display.js"),"utf8");
  // Keep the previous observer for helpers and restored-space displays.
  // Only strip leading indentation and whole comment lines in the two
  // controlled functions. Never transform any part of user JS.
  const trim=fn=>String(fn).replace(/^[ \t]+/gm,"").replace(/^\/\/.*$/gm,"");
  const make=full=>budgetPrefix(skip,style,Buffer.from(
    "try{(function(global,module){\n"+
    (full?display+"\nconst helpers=createDisplay;\n"+auto:
      "const automatic="+trim(automaticFast)+";") +
    "\nconst quick="+trim(quickDisplay)+";\n"+
    "automatic(global,"+JSON.stringify(skip)+",10000,"+([1,2,11,12].includes(style)?style:0)+",true,null,quick);})(globalThis);}catch{}\n"));
  const main=make(false), api=make(true);
  return (budget,session,remote,src)=> (src && !src.includes("tuh") && !src.includes("eval(") &&
    !src.includes("replaceAll") && !src.includes("| tr ") ? main : api)(budget);
}

function sessionPrefix(skip, style) {
  if (process.env.DOBI_SAVE_DISPLAY === "adaptive" && process.env.DOBI_SAVE_FAST === "1")
    return fastPrefix(skip, style);
  const ordinary = budgetPrefix(skip, style);
  const data = process.env.DOBI_SAVE_DISPLAY === "adaptive" && vocabulary();
  if (!data || process.env.DOBI_SAVE_SESSION_RANKS === "off") return ordinary;
  const key = JSON.stringify("tuh/o200k/1/" + require("node:crypto").randomUUID());
  const checks = JSON.stringify(JSON.parse(data).map(checksum));
  const full = ordinary().toString();
  const offset = full.indexOf(data);
  if (offset < 0) return ordinary;
  function variant(args) {
    const replacement = "(" + sessionGroups + ")(global," + key + "," + args + ")";
    return budgetPrefix(skip, style, Buffer.from(full.slice(0,offset) + replacement + full.slice(offset + data.length)));
  }
  const cold = variant(data), warm = variant("null," + checks + "," + checksum);
  const sessions = new Map();
  return (budget, session, remote) => {
    if (!session) return ordinary(budget);
    const n = sessions.get(session) || 0;
    // Bound accounting memory and periodically reseed if the first cell
    // failed to compile, was cancelled or storage was unavailable.
    if (!n && sessions.size >= 256) sessions.delete(sessions.keys().next().value);
    if (remote && n % 32 === 0) {
      // Until successful completion even a concurrent request is cold.
      // Failed, cancelled and unfamiliar replies cannot strand a session.
      observeSeed(remote, () => {
        if ((sessions.get(session) || 0) !== n) return;
        if (!n && sessions.size >= 256) sessions.delete(sessions.keys().next().value);
        sessions.set(session, n + 1);
      });
    } else sessions.set(session, n + 1);
    return (n % 32 === 0 ? cold : warm)(budget);
  };
}

function serve(host, skip, owner, style) {
  const server = http2.createServer();
  // The app-server multiplexes its sessions on one HTTP/2 connection.
  // A reconnect always gets a fresh native host with empty session stores.
  server.maxConnections = 1;
  server.on("session", socket => relay(socket, host, process.env.DOBI_SAVE_DISPLAY === "raw" ? Buffer.alloc(0) : sessionPrefix(skip,style)));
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
module.exports = { prepare, preload, varint, prepareParts, transform, sessionPrefix, compileAdapter };
