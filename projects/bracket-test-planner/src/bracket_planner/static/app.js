const $ = (id) => document.getElementById(id);
const COLORS = { best: "#c25400", unsure: "#6a3fb5", balanced: "#0b5c8c" };
let setup, state, tested, sort = "balanced", leakData, leakSeen = false;

async function api(path, body) {
  const res = await fetch("api/" + path, body && { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  if (!res.ok) throw new Error((await res.json().catch(() => ({}))).detail || "The server did not answer (" + res.status + ").");
  return res.json();
}

function guard(fn) {
  return async (...args) => {
    $("error").hidden = true;
    try { await fn(...args); } catch (e) { $("error").textContent = String(e.message); $("error").hidden = false; }
  };
}

const used = () => tested.length - setup.start.length;
const left = () => Math.max(0, Number($("budget").value) - used());
const shape = (i) => { const [w, r, f, h] = setup.catalogue[i]; return `wall ${w} · rib ${r} · corner ${f} · hole ${h} mm`; };

function heat(values, lo, hi, m, dots, label) {
  const W = 320, H = 230, L = 34, B = 30, nx = m.walls.length, ny = m.ribs.length;
  const cw = (W - L - 4) / nx, ch = (H - B - 4) / ny;
  let s = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${label}, by wall thickness and rib height, from ${lo.toFixed(1)} to ${hi.toFixed(1)} kN">`;
  values.forEach((v, k) => {
    const t = hi > lo ? (v - lo) / (hi - lo) : 0;
    s += `<rect x="${L + (k % nx) * cw}" y="${4 + (ny - 1 - Math.floor(k / nx)) * ch}" width="${cw + .5}" height="${ch + .5}" fill="hsl(207 65% ${94 - 70 * t}%)"/>`;
  });
  for (const i of dots) {
    const [w, r] = setup.catalogue[i];
    const x = L + cw / 2 + (w - 1.5) / 3.5 * (cw * (nx - 1)), y = 4 + ch / 2 + (1 - r / 12) * (ch * (ny - 1));
    s += `<circle cx="${x}" cy="${y}" r="4" fill="#fff" stroke="#16202a" stroke-width="1.5"/>`;
  }
  s += `<text x="${L}" y="${H - 16}">1.5</text><text x="${W - 4}" y="${H - 16}" text-anchor="end">5</text><text x="${(W + L) / 2}" y="${H - 4}" text-anchor="middle">wall thickness, mm</text>`;
  s += `<text x="${L - 4}" y="12" text-anchor="end">12</text><text x="${L - 4}" y="${H - B}" text-anchor="end">0</text><text transform="translate(11 ${(H - B) / 2}) rotate(-90)" text-anchor="middle">rib height, mm</text></svg>`;
  return s + `<figcaption>light ${lo.toFixed(1)} kN · dark ${hi.toFixed(1)} kN</figcaption>`;
}

function draw() {
  const m = state.map;
  $("map-mean").innerHTML = heat(m.mean, Math.min(...m.mean), Math.max(...m.mean), m, tested, "Guessed strength");
  $("map-sd").innerHTML = heat(m.sd.map((v) => 1.96 * v), 0, 3.4, m, tested, "Uncertainty, plus or minus");
  $("coverage").textContent = `Honesty check: the model says "guess ± band, right 95 times in 100". For the ${setup.catalogue.length - tested.length} untested brackets it is right ${Math.round(state.coverage * 100)} times in 100 (checked against the made-up truth). The dots sit on the map by wall and rib only; their own corner and hole may differ from the sliders.`;
  $("left").textContent = `${left()} of ${$("budget").value} tests left. First print: ${setup.start.length} brackets already tested.`;
  const key = { best: (i) => state.mean[i], unsure: (i) => state.band[i], balanced: (i) => state.mean[i] + 1.5 * state.band[i] / 1.96 }[sort];
  const rest = setup.catalogue.map((_, i) => i).filter((i) => !tested.includes(i)).sort((a, b) => key(b) - key(a)).slice(0, 5);
  $("candidates").innerHTML = rest.map((i) => `<li><span>#${i}: ${state.mean[i].toFixed(1)} ± ${state.band[i].toFixed(1)} kN<small>${shape(i)}</small></span><button type="button" data-test="${i}" ${left() ? "" : "disabled"}>Test</button></li>`).join("");
  $("log").innerHTML = state.results.map((r, n) => `<li><span class="${r.strong ? "strong" : ""}">${n < setup.start.length ? "First print" : "Test " + (n - setup.start.length + 1)}: #${r.id} held ${r.load.toFixed(2)} kN${r.strong ? " ★ strong" : ""}<small>${shape(r.id)}</small></span></li>`).reverse().join("");
  document.querySelectorAll("[data-rule]").forEach((b) => { b.disabled = !left(); });
}

let asked = 0;
async function refresh() {
  const mine = ++asked;
  const next = await api("state", { tested, fillet: Number($("fillet").value), hole: Number($("hole").value) });
  if (mine !== asked) return;
  state = next;
  draw();
}

function drawRace(r) {
  const W = 340, H = 220, L = 36, B = 30, n = r.best.found.length - 1;
  const x = (k) => L + k / n * (W - L - 8), y = (v) => 6 + (1 - v) * (H - B - 6);
  let s = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Share of runs that found a strong bracket, by number of tests">`;
  for (const v of [0, .5, 1]) s += `<line x1="${L}" y1="${y(v)}" x2="${W - 8}" y2="${y(v)}" stroke="#d8dee4"/><text x="${L - 4}" y="${y(v) + 4}" text-anchor="end">${v * 100}%</text>`;
  for (const [rule, d] of Object.entries(r)) s += `<polyline fill="none" stroke="${COLORS[rule]}" stroke-width="2.5" ${rule === "unsure" ? 'stroke-dasharray="6 3"' : rule === "best" ? 'stroke-dasharray="2 3"' : ""} points="${d.found.map((v, k) => x(k) + "," + y(v)).join(" ")}"/>`;
  for (const k of [0, 5, 10, 15]) s += `<text x="${x(k)}" y="${H - 16}" text-anchor="middle">${k}</text>`;
  s += `<text x="${(W + L) / 2}" y="${H - 3}" text-anchor="middle">tests after the first print</text></svg>`;
  const pct = (v) => Math.round(v * 100) + "%";
  const rows = Object.entries(r).map(([rule, d]) => `<tr><th style="color:${COLORS[rule]}">${setup.rules[rule]}${rule === "best" ? " (dotted)" : rule === "unsure" ? " (dashed)" : " (solid)"}</th><td>${pct(d.found[5])}</td><td>${pct(d.found[10])}</td><td>${d.half === null ? "more than 15" : d.half}</td></tr>`).join("");
  const order = Object.keys(r).sort((a, b) => r[b].found[5] - r[a].found[5]);
  const mine = state.results.findIndex((v) => v.strong);
  const own = mine < 0 ? `Your run: no strong bracket yet after ${used()} tests.` : mine < setup.start.length ? "Your run: the first print already held a strong bracket." : `Your run: strong bracket found at test ${mine - setup.start.length + 1}.`;
  $("race").innerHTML = `${s}<table><tr><th>Rule</th><th>found within 5</th><th>within 10</th><th>tests for half the runs</th></tr>${rows}</table><p><b>${setup.rules[order[0]]}</b> is ahead at 5 tests over ${setup.runs} runs. ${own}</p><p>Most uncertain learns about the whole range of shapes but does not aim at strong ones.</p>`;
}

function drawLeak(byBatch) {
  const d = leakData, f = (s) => `<td><b>${s.r2.toFixed(2)}</b></td><td>${s.error.toFixed(2)} kN</td>`;
  let rows = `<tr><th>Random split</th>${f(d.random)}</tr>`;
  if (byBatch) rows += `<tr><th>Split by batch</th>${f(d.batch)}</tr><tr><th>${d.fresh_batches} new batches printed later</th>${f(d.fresh)}</tr>`;
  const text = byBatch
    ? `In the random split, ${Math.round(d.shared * 100)}% of test brackets had a near-copy from their own batch in training. Holding out whole batches removes that. The new batches show which score to believe: the batch split.`
    : "R² of 1 is perfect; 0 is no better than always guessing the average. This looks ready to use. Is it?";
  $("leak").innerHTML = `<table><tr><th>How scored</th><th>R²</th><th>typical miss</th></tr>${rows}</table><p>${text}</p>`;
}

const TOUR = [
  ["s-model", "Two maps of the same shapes. Left: the guess. Right: how much of it is a guess. Pale spots on the right are near tested brackets."],
  ["s-pick", "You have a budget. Press Test on a bracket, or let a rule spend the rest. Each result changes both maps."],
  ["s-race", "Press Run the repeats to see which rule finds a strong bracket with fewer tests, over many runs."],
  ["s-leak", "Score with a random split, then split by batch. Watch the good score fall."],
  ["s-note", "Write the note: what was tried, what is known, what to test next. Then copy it."],
];
let step = -1;
function tour(n) {
  step = n;
  document.querySelectorAll("section").forEach((s) => s.classList.remove("lit"));
  const on = n >= 0 && n < TOUR.length;
  $("tour").hidden = !on;
  document.body.classList.toggle("touring", on);
  if (!on) return;
  const [id, text] = TOUR[n];
  $(id).classList.add("lit");
  $("tour-text").textContent = `Step ${n + 1} of ${TOUR.length}. ${text}`;
  $("tour-next").textContent = n === TOUR.length - 1 ? "Finish" : "Next";
  $(id).scrollIntoView({ block: "start" });
}

async function start() {
  setup = await api("setup");
  tested = [...setup.start];
  $("budget").innerHTML = setup.budgets.map((b) => `<option ${b === 10 ? "selected" : ""}>${b}</option>`).join("");
  await refresh();
}

async function add(ids) {
  tested.push(...ids);
  $("note").hidden = true;
  $("copy-note").disabled = true;
  await refresh();
}

let busy = false;
async function once(fn) {
  if (busy) return;
  busy = true;
  try { await fn(); } finally { busy = false; }
}

document.addEventListener("click", guard(async (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  if (b.dataset.test) await once(() => add([Number(b.dataset.test)]));
  else if (b.dataset.rule) await once(async () => add((await api("pick", { tested, rule: b.dataset.rule, count: left() })).chosen));
  else if (b.dataset.sort) {
    sort = b.dataset.sort;
    document.querySelectorAll("[data-sort]").forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
    draw();
  }
}));
$("reset").onclick = guard(async () => { tested = [...setup.start]; $("race").innerHTML = ""; await add([]); });
$("budget").onchange = guard(async () => draw());
for (const id of ["fillet", "hole"]) $(id).oninput = guard(async () => { $(id + "-out").textContent = Number($(id).value).toFixed(1); await refresh(); });
$("run-race").onclick = guard(async () => {
  $("race").textContent = "Running…";
  try { drawRace(await api("race")); } catch (e) { $("race").textContent = ""; throw e; }
});
$("leak-random").onclick = guard(async () => { leakData = await api("leak"); $("leak-batch").disabled = false; drawLeak(false); });
$("leak-batch").onclick = guard(async () => { leakSeen = true; drawLeak(true); });
$("make-note").onclick = guard(async () => {
  $("note").textContent = (await api("note", { tested, leak_seen: leakSeen })).note;
  $("note").hidden = false;
  $("copy-note").disabled = false;
});
$("copy-note").onclick = guard(async () => {
  await navigator.clipboard.writeText($("note").textContent);
  $("copy-note").textContent = "Copied";
  setTimeout(() => { $("copy-note").textContent = "Copy"; }, 1500);
});
$("tour-start").onclick = () => tour(0);
$("tour-next").onclick = () => tour(step + 1);
$("tour-end").onclick = () => tour(-1);
guard(start)();
