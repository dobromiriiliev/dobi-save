"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const source = fs.readFileSync(require.resolve("../token_harness/display.js"), "utf8")
  .replace("return show;", "return sortedWindows;");
const scan = code => new Function("module", code + "\nreturn createDisplay({}, 'ascii');")({});
const fast = scan(source);
const fallback = source.replace("if (line.length <= 8192 &&", "if (false &&");
assert.notEqual(source, fallback);
const reference = scan(fallback);
function check(rows, keep = []) {
  assert.deepEqual(fast(rows, keep), reference(rows, keep));
}

// Every ASCII pair at the beginning and at the last eligible offset.
// Small batches ensure late pairs aren't skipped by the field budget.
for (let a = 0; a < 128; a++) {
  const pairs = Array.from({length:128}, (_,b) => String.fromCharCode(a,b));
  check(pairs.flatMap(pair => [pair+"123456", "prefix"+pair+"ABCDEF", pair+"12345"]));
}
check(["", "short", "123456", "1234567", " skip:ThisRow", "αβ.Γ7__x中文", "😀:aBcDeFg9", "a\ud800bcdefghi"], [,,,,true]);
check(["x".repeat(8192), "a".repeat(8193), "a\u00a0b".repeat(100)]);
// Keep duplicate starts and prioritize primary windows when crossing either cap.
check(["aB1.".repeat(2000), "first second third fourth", " a".repeat(4096)]);
check([" :".repeat(4096), "x:a,".repeat(2048)]);
check([...Array(8191).fill("abcdefg"), "  12345678", "tail:123456"]);
console.log("ASCII windows match Unicode expressions across character pairs and budgets");
