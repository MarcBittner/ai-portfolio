"use strict";
const $ = (id) => document.getElementById(id);
let samples = [];

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

async function compile() {
  $("error").textContent = "";
  const body = {
    source: $("source").value,
    passes: [...document.querySelectorAll("#passes input:checked")].map((i) => i.value),
    replicate: $("replicate").checked,
    bug: $("bug").checked,
  };
  for (const key of ["rows", "cols", "arrays", "weight_bits", "input_bits"]) body[key] = Number($(key).value);
  let res, data;
  try {
    res = await fetch("/api/compile", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    data = await res.json();
  } catch {
    $("results").hidden = true;
    $("error").textContent = "The server did not answer. Try again.";
    return;
  }
  if (!res.ok) {
    $("results").hidden = true;
    const d = data.detail;
    $("error").textContent = typeof d === "string" ? d : d.map((x) => `${x.loc.at(-1)}: ${x.msg}`).join("; ");
    return;
  }
  render(data);
}

function render(r) {
  $("results").hidden = false;
  const failed = r.checks.filter((c) => !c.ok);
  $("verdict").textContent = failed.length
    ? `Rejected: the output changed at "${failed[0].pass}". Do not ship this build.`
    : r.checks.length ? "Compiled. The output matches the original after every pass." : "Compiled with no graph passes.";
  $("verdict").className = "verdict " + (failed.length ? "bad" : "ok");

  const stats = $("stats");
  stats.replaceChildren();
  for (const [key, label, unit] of [["latency_us", "Latency", " µs"], ["energy_uj", "Energy", " µJ"], ["sram_kb", "SRAM traffic", " KB"], ["nodes", "Operators", ""], ["arrays_used", "Arrays in use", ""]]) {
    const box = el("div", undefined, "stat");
    box.append(el("span", label), el("b", r.after[key] + unit), el("span", `as written ${r.before[key]}${unit}`));
    stats.append(box);
  }

  const log = $("log");
  log.replaceChildren();
  r.log.forEach((entry, i) => {
    const check = r.checks[i];
    const li = el("li");
    li.append(el("strong", entry.pass + " "), el("span", check.ok ? `same output (largest gap ${check.max_diff.toExponential(1)})` : `OUTPUT CHANGED by ${check.max_diff.toPrecision(2)}`, check.ok ? "ok" : "bad"));
    const notes = el("ul");
    entry.notes.forEach((n) => notes.append(el("li", n)));
    notes.querySelectorAll("li").forEach((n) => (n.style.cssText = "border:0;padding:0"));
    li.append(notes);
    log.append(li);
  });
  $("quant").textContent = r.quant.sqnr_db === null
    ? "Quantisation noise: none measured."
    : `Cutting weights to ${r.quant.bits} bits: signal-to-noise ${r.quant.sqnr_db} dB on the shrunk copy (higher is closer to full precision).`;

  const a = r.after;
  $("resident").textContent = a.resident
    ? `${a.arrays_needed} arrays hold all weights at once; ${a.arrays_used} are in use.`
    : `The weights need ${a.arrays_needed} arrays, more than the chip has, so layers are reloaded as they run.`;
  const layers = $("layers");
  layers.replaceChildren();
  for (const l of a.layers) {
    const li = el("li");
    li.append(el("strong", `${l.name} (${l.op})`), el("div", `${l.weights[0]} × ${l.weights[1]} weights → ${l.tiles[0]} × ${l.tiles[1]} tiles, ${l.copies} cop${l.copies === 1 ? "y" : "ies"}, ${l.fill}% of the cells used, ${l.us} µs`));
    const bar = el("div", undefined, "bar");
    const fill = el("i");
    fill.style.width = `${Math.max(l.fill, 1)}%`;
    bar.append(fill);
    li.append(bar);
    layers.append(li);
  }
  $("ir_after").textContent = r.ir_after;
  $("ir_before").textContent = r.ir_before;
}

function pick(id) {
  const sample = samples.find((s) => s.id === id);
  $("sample").value = id;
  $("source").value = sample.source;
}

const STEPS = [
  ["s-model", "A camera defect model as written: batch norms, separate ReLUs, a dropout and a branch left over from training.", () => { pick("defect"); $("bug").checked = false; return compile(); }],
  ["s-cost", "Compiled: fewer operators and less traffic through SRAM, and spare arrays run copies of the slowest layers.", null],
  ["s-check", "Every pass is checked by running the model before and after it.", null],
  ["s-check", "Now the fold forgets the batch-norm shift, a classic bug. The check catches it and names the pass.", () => { $("bug").checked = true; return compile(); }],
  ["s-map", "Each conv and linear layer is cut into tiles that fit the arrays. Low fill means wasted cells.", () => { $("bug").checked = false; return compile(); }],
  ["s-set", "Your turn: set Arrays on chip to 4 and compile, or edit the graph.", null],
];
let step = -1;

async function show(i) {
  step = i;
  document.querySelectorAll("section").forEach((s) => s.classList.remove("lit"));
  const on = i >= 0 && i < STEPS.length;
  $("coach").hidden = !on;
  document.body.classList.toggle("touring", on);
  if (!on) return;
  const [id, text, action] = STEPS[i];
  $("coach-next").disabled = true;
  if (action) await action();
  if (step !== i) return;
  $("coach-next").disabled = false;
  $("coach-text").textContent = `${i + 1}/${STEPS.length}. ${text}`;
  $("coach-next").textContent = i === STEPS.length - 1 ? "Finish" : "Next";
  $(id).classList.add("lit");
  $(id).scrollIntoView();
}

$("tour").onclick = () => show(0);
$("coach-next").onclick = () => show(step + 1);
$("coach-end").onclick = () => show(-1);
$("compile").onclick = compile;
$("sample").onchange = () => { pick($("sample").value); compile(); };

(async () => {
  const options = await (await fetch("/api/options")).json();
  samples = options.samples;
  for (const s of samples) $("sample").append(new Option(s.title, s.id));
  for (const p of options.passes) {
    const label = el("label", undefined, "check");
    const box = el("input");
    box.type = "checkbox";
    box.value = p.id;
    box.checked = true;
    label.append(box, " " + p.title);
    $("passes").append(label);
  }
  pick(samples[0].id);
  compile();
})();
