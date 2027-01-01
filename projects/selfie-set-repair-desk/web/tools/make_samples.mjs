// Renders, finishes and measures the sample photos: node tools/make_samples.mjs <scratch folder>
// Needs Chromium with Playwright and python3 with Pillow on this machine. The result is committed, so the app does not need it.
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import http from "node:http";
import { createRequire } from "node:module";
import path from "node:path";
import { build } from "esbuild";
import { name, SETS } from "./samples.mjs";

const { chromium } = createRequire(import.meta.url)("playwright");
const web = path.resolve(import.meta.dirname, ".."), tmp = path.resolve(process.argv[2]), raw = path.join(tmp, "raw"), out = path.join(web, "public/samples");
fs.mkdirSync(raw, { recursive: true });
fs.rmSync(out, { recursive: true, force: true });
await build({
  stdin: { contents: `import * as m from "./tools/mannequin.js"; import { measure } from "./src/measure.ts"; Object.assign(window, { m, measure });`, resolveDir: web },
  bundle: true, format: "esm", outfile: path.join(tmp, "page.js"),
});
const roots = { "/wasm/": path.join(web, "node_modules/@mediapipe/tasks-vision/wasm"), "/samples/": out, "/model/": path.join(web, "public/model"), "/tools/": path.join(web, "tools"), "/": tmp };
const types = { ".js": "text/javascript", ".wasm": "application/wasm", ".jpg": "image/jpeg" };
const srv = http.createServer((q, s) => {
  if (q.url === "/") return s.writeHead(200, { "content-type": "text/html" }).end('<body><script type="module" src="/page.js"></script>');
  const k = Object.keys(roots).find((r) => q.url.startsWith(r)), f = path.join(roots[k], q.url.slice(k.length));
  if (!fs.existsSync(f)) return s.writeHead(404).end();
  s.writeHead(200, { "content-type": types[path.extname(f)] ?? "application/octet-stream" }).end(fs.readFileSync(f));
}).listen(8124);

const plan = [];
for (const s of SETS) for (const [list, reply] of [[s.photos, false], [s.replies ?? [], true]]) list.forEach((p, i) => {
  const like = p.r.like ? p.r.like - 1 : null;
  const src = like === null ? p : s.photos[like];
  plan.push({ set: s, p, name: name(s, i, reply), render: name(s, like ?? i, like === null && reply).replace(".jpg", "-raw.jpg"), r: { ...src.r, ...p.r, chat: p.r.chat } });
});
const browser = await chromium.launch({ args: ["--use-gl=swiftshader", "--enable-unsafe-swiftshader"] });
try {
  const page = await browser.newPage();
  page.on("pageerror", (e) => console.log("page:", e.message));
  await page.goto("http://localhost:8124/");
  await page.waitForFunction("window.measure");
  await page.evaluate(() => m.load("/tools/canonical_face_model.obj"));
  let seed = 1;
  for (const x of plan) {
    seed++;
    if (fs.existsSync(path.join(raw, x.render)) && x.p.r.like) continue;
    const url = await page.evaluate(([a, b, c]) => m.render(a, b, c), [x.set.who, x.r, seed]);
    fs.writeFileSync(path.join(raw, x.render), Buffer.from(url.split(",")[1], "base64"));
  }
  fs.writeFileSync(path.join(tmp, "plan.json"), JSON.stringify(plan.map((x) => ({ name: x.name, render: x.render, r: x.r, camera: x.p.camera }))));
  execFileSync("python3", [path.join(web, "tools/finish.py"), raw, path.join(tmp, "plan.json"), out], { stdio: "inherit" });
  const done = {};
  for (const x of plan) done[x.name] = await page.evaluate(async (n) => measure(await (await fetch("/samples/" + n)).blob()), x.name);
  const row = (s, reply) => ({ r, camera: _, ...p }, i) => {
    const x = plan.find((q) => q.name === name(s, i, reply));
    return { no: reply ? 0 : i + 1, ...p, url: "/samples/" + x.name, rendered: [x.r.yaw, x.r.pitch], m: done[x.name] };
  };
  const sets = SETS.map((s) => ({ id: s.id, birth: s.birth, sent: s.sent, lang: s.lang, photos: s.photos.map(row(s, false)), replies: (s.replies ?? []).map(row(s, true)) }));
  fs.writeFileSync(path.join(web, "src/samples.json"), JSON.stringify(sets, null, 1) + "\n");
  for (const x of plan) { const q = done[x.name]; console.log(x.name.padEnd(12), `${x.r.yaw}/${x.r.pitch}`.padEnd(8), `${q.yaw}/${q.pitch}`.padEnd(12), "faces", q.faces, "share", q.faceShare, "sharp", q.sharp, "light", q.light, q.camera); }
} finally {
  await browser.close();
  srv.close();
}
