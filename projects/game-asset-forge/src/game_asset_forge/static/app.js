import { startGame } from "./game.js";

const $ = (id) => document.getElementById(id);
const el = (tag, text, cls) => {
  const n = document.createElement(tag);
  if (text !== undefined) n.textContent = text;
  if (cls) n.className = cls;
  return n;
};
const query = () => new URLSearchParams({ prompt: $("prompt").value || "crystal", budget: $("budget").value, version: $("version").value });

const json = async (url, opts) => {
  const res = await fetch(url, opts);
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(typeof body.detail === "string" ? body.detail : `request failed (${res.status})`);
  return body;
};

function gateTable(table, gates) {
  table.replaceChildren();
  const head = el("tr");
  ["Asset", "Check", "Axis", "Measured", "Limit", "Result"].forEach((h) => head.append(el("th", h)));
  table.append(head);
  for (const g of gates) {
    const tr = el("tr");
    [g.asset, g.gate, g.axis, `${g.value} ${g.unit}`, String(g.limit)].forEach((v) => tr.append(el("td", v)));
    const result = el("td", g.pass ? "pass" : "fail", g.pass ? "pass" : "fail");
    if (!g.pass) result.title = g.fix;
    tr.append(result);
    table.append(tr);
  }
}

let game;
async function generate() {
  const q = query();
  $("hud").textContent = "Loading assets...";
  $("maps").replaceChildren(...["albedo", "normal", "roughness", "burst"].map((name) => {
    const fig = el("figure");
    const img = el("img");
    img.src = `/api/asset/${name}.png?${q}`;
    img.alt = name;
    fig.append(img, el("figcaption", name === "burst" ? "VFX flipbook" : name));
    return fig;
  }));
  $("pack").href = `/api/pack.zip?${q}`;
  try {
    gateTable($("gates"), (await json(`/api/inspect?${q}`)).gates);
    game?.stop();
    game = await startGame($("game"), $("hud"), q);
  } catch (err) {
    $("hud").textContent = `Could not load: ${err.message}`;
  }
}

$("brief").addEventListener("submit", (e) => { e.preventDefault(); generate(); });

async function applyMotion(heights) {
  const out = await json(`/api/motion?version=${$("version").value}`, {
    method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ heights }),
  });
  game?.setMotion(out.keys);
  const g = out.gates[0];
  $("motion").textContent = `${out.keys.times.length} keyframes applied. Loop check: ${g.pass ? "pass" : "fail"} (${g.value} units of drift).`;
}

$("sample").addEventListener("click", () => {
  const heights = Array.from({ length: 24 }, (_, i) => 72 - 52 * Math.abs(Math.sin((Math.PI * i) / 24)));
  applyMotion(heights).catch((e) => { $("motion").textContent = e.message; });
});

async function trackVideo(file) {
  const video = el("video");
  video.muted = true;
  video.src = URL.createObjectURL(file);
  await new Promise((ok, no) => { video.onloadeddata = ok; video.onerror = () => no(new Error("this browser cannot decode that video")); });
  const w = 96, h = 96, canvas = el("canvas");
  canvas.width = w; canvas.height = h;
  const ctx = canvas.getContext("2d", { willReadFrequently: true });
  const frames = [];
  const span = Math.min(video.duration || 2, 3);
  for (let i = 0; i < 30; i++) {
    await new Promise((ok) => { video.onseeked = ok; video.currentTime = (span * i) / 30 + 0.001; });
    ctx.drawImage(video, 0, 0, w, h);
    frames.push(ctx.getImageData(0, 0, w, h).data);
  }
  const background = new Float32Array(w * h);
  for (let p = 0; p < w * h; p++) {
    const values = frames.map((f) => f[p * 4] + f[p * 4 + 1] + f[p * 4 + 2]).sort((a, b) => a - b);
    background[p] = values[15];
  }
  const heights = [];
  for (const f of frames) {
    let sum = 0, n = 0;
    for (let p = 0; p < w * h; p++) {
      if (Math.abs(f[p * 4] + f[p * 4 + 1] + f[p * 4 + 2] - background[p]) > 60) { sum += Math.floor(p / w); n++; }
    }
    if (n) heights.push(sum / n);
  }
  URL.revokeObjectURL(video.src);
  if (heights.length < 4) throw new Error("no moving subject found in that clip");
  return heights;
}

$("video").addEventListener("change", async (e) => {
  const file = e.target.files[0];
  if (!file) return;
  $("motion").textContent = "Tracking...";
  try { await applyMotion(await trackVideo(file)); } catch (err) { $("motion").textContent = err.message; }
});

$("stress").addEventListener("click", async () => {
  $("note").textContent = "Running...";
  const runs = await json("/api/stress");
  const table = el("table");
  const head = el("tr");
  ["Axis", "Candidate A", "Candidate B"].forEach((h) => head.append(el("th", h)));
  table.append(head);
  for (const axis of Object.keys(runs.a.axes).sort()) {
    const tr = el("tr");
    tr.append(el("td", axis));
    for (const v of ["a", "b"]) {
      const t = runs[v].axes[axis];
      tr.append(el("td", `${t.passed}/${t.total}`, t.passed === t.total ? "pass" : "fail"));
    }
    table.append(tr);
  }
  const link = el("a", "Download candidate A feedback note");
  link.href = "/api/feedback?version=a";
  link.download = "feedback-a.md";
  $("scores").replaceChildren(table, link);
  $("note").textContent = await (await fetch("/api/feedback?version=a")).text();
});

$("upload").addEventListener("change", async (e) => {
  const file = e.target.files[0];
  if (!file) return;
  const kind = file.name.split(".").pop().toLowerCase();
  const table = $("upgates");
  try {
    const out = await json(`/api/check?kind=${encodeURIComponent(kind)}&budget=${$("budget").value}`, { method: "POST", body: file });
    gateTable(table, out.gates);
  } catch (err) {
    table.replaceChildren(el("caption", err.message, "fail"));
  }
});

generate();
