// Puts the face model's runtime beside the page and packs the large files, so that the server never has to.
import fs from "node:fs";
import path from "node:path";
import { gzipSync } from "node:zlib";

const from = "node_modules/@mediapipe/tasks-vision/wasm", dist = "dist";
fs.mkdirSync(path.join(dist, "wasm"), { recursive: true });
for (const f of ["vision_wasm_internal.js", "vision_wasm_internal.wasm"]) fs.copyFileSync(path.join(from, f), path.join(dist, "wasm", f));
const packed = (dir) => fs.readdirSync(path.join(dist, dir)).filter((f) => /\.(js|css|wasm|task)$/.test(f)).map((f) => path.join(dist, dir, f));
for (const f of [...packed("assets"), ...packed("wasm"), ...packed("model")]) fs.writeFileSync(f + ".gz", gzipSync(fs.readFileSync(f), { level: 9 }));
