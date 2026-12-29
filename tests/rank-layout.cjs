"use strict";
const assert = require("node:assert/strict");
const { createHash } = require("node:crypto");
const { readFileSync } = require("node:fs");
const { tmpdir } = require("node:os");
const { join } = require("node:path");
const vm = require("node:vm");
const bridge = require.resolve("../token_harness/bridge.cjs");

// Exercise the actual serialized lookup in the injected isolate.
function probe(adaptive) {
  const ctx = {};
  const source = require(bridge).preload([], 8192, 11, adaptive).toString();
  vm.runInNewContext(source.replace("automatic(global,",
    "global.count = ((...args) => args.at(-1))(global,")
    .replace("function size(word)", "globalThis.rank = rank; function size(word)"), ctx);
  return ctx;
}

const dir = process.env.TIKTOKEN_CACHE_DIR || process.env.DATA_GYM_CACHE_DIR ||
  join(tmpdir(), "data-gym-cache");
const file = join(dir, "fb374d419588a4632f3f557e76b4b70aebbca790");
const sha = bytes => createHash("sha256").update(bytes).digest("hex");
let data;
try { data = readFileSync(file); } catch {}
const valid = data && sha(data) === "446a9538cb6c348e3516120d7c08b09f57c36495e2acfffe59a5bf8b0cfb1a2d";

// A file cannot contain the cache. Force a miss before any successful load.
const original = process.env.TIKTOKEN_CACHE_DIR;
try {
  process.env.TIKTOKEN_CACHE_DIR = __filename;
  assert.equal(probe(true).count, null);
} finally {
  if (original === undefined) delete process.env.TIKTOKEN_CACHE_DIR;
  else process.env.TIKTOKEN_CACHE_DIR = original;
  delete require.cache[bridge];
}
assert.equal(probe(false).count, null);
const { rank, count } = probe(true);
if (!valid) {
  assert.equal(count, null);
  console.log("Missing vocabulary fallback OK. Full rank tests require the o200k_base cache.");
  return;
}
assert.equal(typeof count, "function");
assert.equal(typeof rank, "function");

const expected = new Map();
for (const line of data.toString("ascii").trimEnd().split("\n")) {
  const [key, n] = line.split(" ");
  const bytes = Buffer.from(key, "base64").toString("latin1");
  if (bytes.length > 1) expected.set(bytes, Number(n));
}
assert.equal(expected.size, 199998 - 256);
assert.equal(rank(""), Infinity);
for (let i = 0; i < 256; i++) assert.equal(rank(String.fromCharCode(i)), Infinity);
// Every rank, including both sides of every six-bit rollover.
for (const [s, n] of expected) assert.equal(rank(s), n, "rank " + n);
const check = s => assert.equal(rank(s), expected.get(s) ?? Infinity);
// Exhaust all prefixes and all possible one-digit tails for two-byte keys.
for (let i = 0; i < 65536; i++) check(String.fromCharCode(i >>> 8, i & 255));

// Construct an absent key whose entire tail is a suffix of a longer
// key in the same bucket. A lookup missing its left delimiter would hit.
const alphabet64 = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
function hash(tail) {
  let h = 0;
  for (const c of tail) h = (31*h + c.charCodeAt(0)) & 4095;
  return h;
}
let collisions = 0;
for (const s of expected.keys()) {
  if (s.length < 5) continue;
  const tail = Buffer.from(s, "latin1").toString("base64").slice(2).replace(/=+$/, "");
  const prefix = (s.charCodeAt(0) << 4) | (s.charCodeAt(1) >>> 4);
  const suffix = tail.slice(4);
  const alt = prefix ^ hash(tail) ^ hash(suffix);
  const key = alphabet64[alt >>> 6] + alphabet64[alt & 63] + suffix;
  const other = Buffer.from(key, "base64").toString("latin1");
  if (expected.has(other)) continue;
  assert.equal(rank(other), Infinity);
  if (++collisions === 8192) break;
}
assert.equal(collisions, 8192);

let seed = 123456789;
function random(n) {
  seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
  return Math.floor(seed / 4294967296 * n);
}
for (let i = 0; i < 20000; i++) {
  check(Array.from({length: 3 + random(32)}, () => String.fromCharCode(random(256))).join(""));
}

// Freeze the per-string count sequence from the v0.28.0 lookup.
const alphabet = Array.from("abcXYZ 09.,!\n\r\t\0éλЖйאمرحباहिन्दी你好かな한글🧪💻🙂\u0301\u200d");
const samples = ["Здравей, свят!", "لماذا؟", "नमस्ते दुनिया", "こんにちは 世界", "👨‍👩‍👧‍👦",
  "e\u0301\r\n", "let x = 0xFF; // тест", "  🧪\t\0", "ภาษาไทย", "한글", ""];
for (let i = 0; i < 1500; i++) {
  samples.push(Array.from({length: random(80)}, () => alphabet[random(alphabet.length)]).join(""));
}
assert.equal(sha(JSON.stringify(samples.map(s => count(s)))), "84b0338ac8241f52619f57618eec77bb745b049e78abd9c382628c5ea13a6646");
console.log("All merge ranks, two-byte probes, suffix collisions, random bytes, multilingual counts and fallback OK");
