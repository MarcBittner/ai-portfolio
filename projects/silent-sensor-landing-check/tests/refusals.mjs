// Every wrong file or list must be refused by the page's own check, and every right one started.
import assert from "node:assert/strict";
import { generateKeyPairSync, sign } from "node:crypto";
import { readFileSync } from "node:fs";
import { checkFile, fromBase64 } from "../src/silentsensor/static/verify.js";

const read = (path) => readFileSync(new URL(path, import.meta.url));
const build = (name) => read(`../src/silentsensor/static/builds/${name}`);
const listText = build("release.json").toString();
const signature = fromBase64(build("release.sig").toString());
const publicKey = fromBase64(build("public-key.txt").toString());
const ask = (over) => checkFile({ file: "wait-200.wasm", bytes: build("wait-200.wasm"), listText, signature,
  publicKey, ...over });

for (const name of ["bench.wasm", "wait-60.wasm", "wait-200.wasm", "wait-500.wasm"]) {
  assert.equal((await ask({ file: name, bytes: build(name) })).refused, null, name);
}
assert.equal((await ask({ bytes: build("wait-200-changed.wasm") })).refused, "file", "changed after signing");
assert.equal((await ask({ bytes: build("wait-500.wasm") })).refused, "file", "another file under the right name");
const flipped = listText.replace(/"sha256": "(.)/, (all, d) => all.slice(0, -1) + (d === "0" ? "1" : "0"));
assert.notEqual(flipped, listText);
assert.equal((await ask({ listText: flipped })).refused, "list", "one digit changed in the list");
const other = generateKeyPairSync("ed25519");
assert.equal((await ask({ signature: sign(null, Buffer.from(listText), other.privateKey) })).refused, "list",
  "signature by another key");
const old = { listText: read("data/old-release.json").toString(),
  signature: fromBase64(read("data/old-release.sig").toString()) };
assert.equal((await ask(old)).refused, "file", "a correct old list for a newer build");
assert.equal((await ask({ file: "wait-60.wasm", bytes: build("wait-60.wasm"), ...old })).refused, "file");
console.log("ok");
