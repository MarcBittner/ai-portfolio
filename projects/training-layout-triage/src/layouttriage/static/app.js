const $ = (s) => document.querySelector(s);
const el = (tag, text, cls) => { const e = document.createElement(tag); if (text !== undefined) e.textContent = text; if (cls) e.className = cls; return e; };
let samples = {};

async function call(url, body) {
  $("#error").textContent = "";
  const res = await fetch(url, body && { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const d = data.detail;
    const msg = Array.isArray(d) ? d.map((x) => `${x.loc.at(-1)}: ${x.msg}`).join("; ") : d || `error ${res.status}`;
    $("#error").textContent = msg;
    throw new Error(msg);
  }
  return data;
}

function tab(name) {
  document.querySelectorAll("nav button").forEach((b) => b.classList.toggle("on", b.dataset.tab === name));
  $("#plan").hidden = name !== "plan";
  $("#hang").hidden = name !== "hang";
  $("#error").textContent = "";
}

const name = (r) => [`TP ${r.tp}`, `PP ${r.pp}`, r.ep > 1 ? `EP ${r.ep}` : "", r.fsdp ? "FSDP" : "DDP", `${r.dp} copies`].filter(Boolean).join(" · ");

async function plan() {
  const job = Object.fromEntries([...$("#job").elements].filter((i) => i.name).map((i) => [i.name, i.type === "checkbox" ? i.checked : i.value === "" ? null : Number(i.value)]));
  $("#best").replaceChildren(); $("#rows").replaceChildren();
  const d = await call("/api/layouts", job);
  if (!d.rows.length) { $("#best").append(el("div", "No layout divides this job evenly.", "result no")); return; }
  const top = d.rows[0];
  const box = el("div", undefined, "result" + (top.fits ? "" : " no"));
  box.append(el("p", top.fits ? `Use ${name(top)}` : `Nothing fits. The closest tried: ${name(top)}`));
  box.append(el("p", `${top.need_gib} of ${job.gpu_gib} GiB per GPU · ${d.fitting} of ${d.tried} layouts fit`));
  const track = el("div", undefined, "track");
  const key = el("p", undefined, "key");
  for (const [k, label] of [["state", "weights, gradients, AdamW"], ["gathered", "gathered layer"], ["activations", "activations"], ["reserved", "held back"]]) {
    const seg = el("span", undefined, k);
    seg.style.width = `${(100 * top.parts[k]) / Math.max(job.gpu_gib, top.need_gib)}%`;
    track.append(seg);
    key.append(el("i", undefined, `k ${k}`), `${label} ${top.parts[k]}`);
  }
  box.append(track, key);
  $("#best").append(box);
  const head = el("tr");
  head.append(...["TP", "PP", "EP", "Split", "Copies", "GiB", "Fits"].map((h) => el("th", h)));
  $("#rows").append(head, ...d.rows.map((r) => {
    const tr = el("tr", undefined, r.fits ? "" : "over");
    tr.append(...[r.tp, r.pp, r.ep, r.fsdp ? "FSDP" : "DDP", r.dp, r.need_gib, r.fits ? "yes" : "no"].map((v) => el("td", String(v))));
    return tr;
  }));
}

function pick(key) {
  $("#log").value = samples[key].log;
  $("#world").value = samples[key].world;
  $("#verdict").replaceChildren(); $("#grid").replaceChildren(); $("#key").hidden = true;
}

const list = (a) => a.slice(0, 16).join(", ") + (a.length > 16 ? ` and ${a.length - 16} more` : "");

async function find() {
  $("#verdict").replaceChildren(); $("#grid").replaceChildren(); $("#key").hidden = true;
  const world = $("#world").value === "" ? null : Number($("#world").value);
  const d = await call("/api/triage", { log: $("#log").value, world });
  const box = el("div", undefined, d.seq === null ? "result" : "result no");
  box.append(el("p", d.verdict));
  if (d.culprits.length) box.append(el("p", `Never arrived: rank ${list(d.culprits)}${d.nodes.length ? ` on ${list(d.nodes)}` : ""}`));
  if (d.waiting.length) box.append(el("p", `${d.waiting.length} ranks wait in ${d.op}, call ${d.seq}`));
  d.faults.forEach((f) => box.append(el("p", f)));
  box.append(el("p", `Next: ${d.next}`));
  if (d.skipped) box.append(el("p", `${d.skipped} lines were not understood and were left out.`, "hint"));
  $("#verdict").append(box);
  const size = Math.min(world || Math.max(0, ...d.waiting, ...d.culprits) + 1, 2048);
  const bad = new Set(d.culprits), wait = new Set(d.waiting);
  for (let r = 0; r < size; r++) {
    const cell = el("i", undefined, bad.has(r) ? "bad" : wait.has(r) ? "wait" : "fine");
    cell.title = `rank ${r}`;
    $("#grid").append(cell);
  }
  $("#key").hidden = false;
}

const PRESETS = {
  video: { params_b: 400, expert_share: 0.8, experts: 64, gpus: 4096, tokens: 32768, gpu_gib: 80 },
  tight: { params_b: 70, expert_share: 0, experts: 0, gpus: 1024, tokens: 8000000, gpu_gib: 80 },
};
function preset(key) {
  for (const [k, v] of Object.entries(PRESETS[key])) $("#job").elements[k].value = v;
  return plan();
}

const STEPS = [
  ["A made-up 70B model on 1024 GPUs. The green box is the layout to use and where each GPU's memory goes.", () => { tab("plan"); $("#job").reset(); return plan(); }],
  ["Now 400B, most of it in experts, on 4096 GPUs. Each table row is another way to cut it.", () => { tab("plan"); return preset("video"); }],
  ["One GPU fell off the bus. Red is the rank that never arrived; the others wait for it.", () => { tab("hang"); pick("gpu"); return find(); }],
  ["No fault reported: the answer is to look at what runs before the call.", () => { tab("hang"); pick("loader"); return find(); }],
  ["Everyone arrived and nothing finished: that points at the network. Change the lines and try your own.", () => { tab("hang"); pick("network"); return find(); }],
];
let step = 0;
async function show(i) {
  step = i;
  $("#tour").hidden = false;
  $("#tour p").textContent = `${i + 1} of ${STEPS.length}. ${STEPS[i][0]}`;
  $("#next").textContent = i === STEPS.length - 1 ? "Finish" : "Next";
  await STEPS[i][1]();
  $(i < 2 ? "#best" : "#verdict").scrollIntoView({ block: "start" });
}

document.querySelectorAll("nav button").forEach((b) => (b.onclick = () => tab(b.dataset.tab)));
document.querySelectorAll("[data-preset]").forEach((b) => (b.onclick = () => preset(b.dataset.preset)));
$("#job").onsubmit = (e) => { e.preventDefault(); plan(); };
$("#find").onclick = find;
$("#start").onclick = () => show(0);
$("#next").onclick = () => (step === STEPS.length - 1 ? ($("#tour").hidden = true) : show(step + 1));
$("#stop").onclick = () => ($("#tour").hidden = true);
call("/api/samples").then((d) => {
  samples = d;
  for (const [k, s] of Object.entries(d)) {
    const b = el("button", s.title); b.type = "button"; b.onclick = () => pick(k);
    $("#samples").append(b, " ");
  }
  pick("gpu");
});
plan();
