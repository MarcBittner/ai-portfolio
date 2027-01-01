// Makes a key, signs the release list with it and forgets the private half: it is never written or printed.
// Run after build.mjs. The list names the builds as they were compiled, so the changed one is not in it.
import { generateKeyPairSync, sign, createHash } from "node:crypto";
import { readFileSync, writeFileSync } from "node:fs";
import { setup } from "./flags.mjs";

const at = (path) => new URL(`../${path}`, import.meta.url);
const sha256 = (file) =>
  createHash("sha256").update(readFileSync(at(`src/silentsensor/static/builds/${file}`))).digest("hex");
const { publicKey, privateKey } = generateKeyPairSync("ed25519");

function write(folder, name, number, builds) {
  const text = JSON.stringify({ list: number, builds }, null, 1) + "\n";
  writeFileSync(at(`${folder}/${name}.json`), text);
  writeFileSync(at(`${folder}/${name}.sig`), sign(null, Buffer.from(text), privateKey).toString("base64") + "\n");
}

const entry = (file) => ({ file, sha256: sha256(file) });
const files = ["bench.wasm", ...setup.waits_ms.map((w) => `wait-${w}.wasm`)];
write("src/silentsensor/static/builds", "release", 2, files.map(entry));
// The list before this one: correctly signed, from when the 200 build had other contents. For the tests.
write("tests/data", "old-release", 1, [{ file: "wait-200.wasm", sha256: "0".repeat(64) }]);
writeFileSync(at("src/silentsensor/static/builds/public-key.txt"),
  publicKey.export({ format: "der", type: "spki" }).subarray(-32).toString("base64") + "\n");
console.log("Signed. The private key was used and dropped.");
