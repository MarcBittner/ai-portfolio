const $ = (id) => document.getElementById(id);
const fmt = (s) => { const m = Math.floor(s / 60), r = Math.round(s % 60); return r ? `${m} min ${r} s` : `${m} min`; };
const el = (tag, text, cls) => { const e = document.createElement(tag); if (text !== undefined) e.textContent = text; if (cls) e.className = cls; return e; };

async function get(path, params) {
  const r = await fetch(`${path}?${new URLSearchParams(params)}`);
  if (!r.ok) throw new Error(`${path}: ${r.status}`);
  $("error").hidden = true;
  return r.json();
}
const fail = () => { $("error").textContent = "The server did not answer. Change a setting to try again."; $("error").hidden = false; };

for (const b of [32, 64, 128, 256, 512]) $("batch").add(new Option(b, b));
for (const n of [2, 4, 8, 16]) $("loaders").add(new Option(n, n));

const slowParams = () => ({ run: $("run").value, batch: $("batch").value, loaders: $("loaders").value, swap: $("swap").checked });
const stopParams = () => ({ stop_at: $("stop_at").value, every: $("every").value, save_s: $("save_s").value, stops_per_day: $("stops_per_day").value });
const seedParams = () => ({ change: $("change").value, n: $("n").value });

async function slow(newRun) {
  const d = await get("api/slow", newRun ? { run: $("run").value } : slowParams());
  const b = d.before;
  if (newRun) { $("batch").value = b.batch; $("loaders").value = b.loaders; $("swap").checked = false; }
  $("slow-findings").replaceChildren(...b.findings.map((f) => {
    const box = el("div", undefined, "finding");
    box.append(el("strong", f.title), el("p", f.why), el("p", f.fix));
    return box;
  }));
  const after = d.after;
  const shown = after.error ? b : after;
  const longest = Math.max(b.step_ms, shown.step_ms);
  $("bars").replaceChildren(el("p", `One training step on each GPU, with the settings below: ${Math.round(shown.step_ms)} ms`), ...shown.workers.map((w) => {
    const row = el("div", undefined, "bar"), track = el("div", undefined, "track");
    for (const k of ["data", "compute", "others", "exchange"]) {
      const s = el("span", undefined, k);
      s.style.width = `${(100 * w[k]) / longest}%`;
      s.title = `${Math.round(w[k])} ms`;
      track.append(s);
    }
    row.append(el("b", `GPU ${w.gpu}`), track);
    return row;
  }));
  const out = $("fix-result");
  if (after.error) out.replaceChildren(el("strong", "Does not run"), el("p", after.error));
  else {
    const left = after.findings.map((f) => f.title[0].toLowerCase() + f.title.slice(1));
    out.replaceChildren(
      el("strong", `${Math.round(after.images_per_s)} images a second (${after.speedup.toFixed(1)}x)`),
      el("p", `Before: ${Math.round(b.images_per_s)}. GPUs computing ${Math.round(b.computing * 100)}% of the time before, ${Math.round(after.computing * 100)}% now.`),
      el("p", left.length ? `Still found: ${left.join(", ")}.` : "No cause of slowness left."));
  }
}

async function stop() {
  $("stop-at-out").textContent = Number($("stop_at").value).toLocaleString("en-US");
  const d = await get("api/stop", stopParams());
  const c = d.chosen, out = $("stop-result");
  if (c.every === 0) out.replaceChildren(el("strong", `Start over: ${fmt(c.total_s)}`), el("p", `All ${c.lost_steps.toLocaleString("en-US")} finished steps are done again.`));
  else out.replaceChildren(
    el("strong", `Go on from step ${c.from_step.toLocaleString("en-US")}: ${fmt(c.total_s)}`),
    el("p", `Starting over: ${fmt(d.start_over.total_s)}. ${d.gained_s >= 0 ? `Checkpoints save ${fmt(d.gained_s)}.` : `Here checkpoints cost ${fmt(-d.gained_s)} more than they give back.`}`),
    el("p", `${c.lost_steps.toLocaleString("en-US")} steps are done again. ${c.saves} saves cost ${fmt(c.saving_s)}.`));
  const head = el("tr");
  for (const h of ["Save every", "Saving costs", "Steps lost", "Whole run"]) head.append(el("th", h));
  $("stop-table").replaceChildren(head, ...d.table.map((r) => {
    const tr = el("tr", undefined, r.every === c.every ? "on" : "");
    for (const v of [r.every ? r.every.toLocaleString("en-US") : "never", fmt(r.saving_s), r.lost_steps.toLocaleString("en-US"), fmt(r.total_s)]) tr.append(el("td", v));
    return tr;
  }));
  $("rule").textContent = `You do not know the stop step in advance. On average, the cheapest choice with this save time and this many stops is about every ${d.rule_steps.toLocaleString("en-US")} steps (Young's rule).`;
}

async function seeds() {
  const d = await get("api/seeds", seedParams());
  const all = [...d.base, ...d.new], lo = Math.min(...all) - 0.2, hi = Math.max(...all) + 0.2;
  const row = (label, values, mean, cls) => {
    const r = el("div", undefined, "seedrow"), line = el("div", undefined, `scale ${cls}`);
    for (const v of values) { const i = el("i"); i.style.left = `${(100 * (v - lo)) / (hi - lo)}%`; i.title = `${v.toFixed(2)}%`; line.append(i); }
    r.append(el("span", `${label}: mean ${mean.toFixed(2)}% (${values.map((v) => v.toFixed(2)).join(", ")})`), line);
    return r;
  };
  $("dots").replaceChildren(row("Current setup", d.base, d.base_mean, ""), row("With the change", d.new, d.new_mean, "new"));
  $("seed-result").replaceChildren(el("strong", d.say),
    el("p", `Gap: ${d.gap >= 0 ? "+" : ""}${d.gap.toFixed(2)} points. A gap this large comes up by chance in ${(d.chance * 100).toFixed(1)} of 100 splits.`));
}

async function note() {
  const s = stopParams();
  delete s.stops_per_day;
  const d = await get("api/note", { ...slowParams(), ...s, ...seedParams() });
  $("note-text").textContent = d.text;
  $("copied").textContent = "";
}

const run = (...fns) => async () => { try { for (const f of fns) await f(); await note(); } catch { fail(); } };
$("run").onchange = run(() => slow(true));
for (const id of ["batch", "loaders", "swap"]) $(id).onchange = run(() => slow(false));
$("stop_at").oninput = run(stop);
for (const id of ["every", "save_s", "stops_per_day"]) $(id).onchange = run(stop);
for (const id of ["change", "n"]) $(id).onchange = run(seeds);
run(() => slow(true), stop, seeds)();

$("copy").onclick = async () => {
  const text = $("note-text").textContent;
  try { await navigator.clipboard.writeText(text); $("copied").textContent = "Copied."; }
  catch { getSelection().selectAllChildren($("note-text")); $("copied").textContent = "Selected: copy it from the menu."; }
};

const TOUR = [
  ["slow", "Run A is slow. Read the orange box, then set loader processes to 8 and watch the bars and the speed."],
  ["slow", "Pick Run B or Run C: each is slow for another reason. Try bigger batches, or swap the slow machine."],
  ["stop", "Drag the step where the machine stops. Compare going on from a checkpoint with starting over, then change how often it saves."],
  ["seeds", "With 3 seeds nothing can be told. Set 5 seeds, then try Longer warm-up: a gap that is only noise."],
  ["note", "Copy the note. It carries what you chose."],
];
let at = 0;
function tour(i) {
  document.querySelectorAll("section").forEach((s) => s.classList.remove("lit"));
  $("tour").hidden = i < 0 || i >= TOUR.length;
  if ($("tour").hidden) return;
  at = i;
  const [id, text] = TOUR[i];
  $(id).classList.add("lit");
  $(id).scrollIntoView({ behavior: "smooth", block: "start" });
  $("tour-text").textContent = `${i + 1} of ${TOUR.length}. ${text}`;
  $("tour-next").textContent = i === TOUR.length - 1 ? "Done" : "Next";
}
$("tour-start").onclick = () => tour(0);
$("tour-next").onclick = () => tour(at + 1);
$("tour-end").onclick = () => tour(-1);
