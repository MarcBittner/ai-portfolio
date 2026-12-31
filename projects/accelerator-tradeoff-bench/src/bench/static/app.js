const $ = (id) => document.getElementById(id);
const FIELDS = ["tflops:Compute, TFLOPS", "mem_gbs:Memory bandwidth, GB/s", "mem_gb:Memory per chip, GB",
  "link_gbs:Link bandwidth, GB/s", "link_us:Link latency, µs", "watts:Power, W", "usd:Price, $"].map((s) => s.split(":"));
const LOAD = ["net", "context", "output", "batch", "weight_bytes", "attention", "draft", "accept"];
let presets, last, traffic, timer, seq = 0;

const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const num = (v) => v >= 1000 ? Math.round(v).toLocaleString("en-US") : String(Number(v.toPrecision(3)));
const table = (head, rows) => `<table><tr>${head.map((h) => `<th>${esc(h)}</th>`).join("")}</tr>${rows.map((r) => `<tr>${r.map((c) => `<td>${esc(c)}</td>`).join("")}</tr>`).join("")}</table>`;

function designs() {
  const names = { a: ["Design A: bandwidth first", "bandwidth"], b: ["Design B: capacity first", "capacity"] };
  $("designs").innerHTML = Object.entries(names).map(([key, [title, preset]]) => {
    const chip = presets.chips[preset];
    return `<h3>${title}</h3><div class="form"><label>Chips<input id="${key}-chips" type="number" inputmode="numeric" value="${key === "a" ? 16 : 8}"></label>` +
      FIELDS.map(([f, label]) => `<label>${label}<input id="${key}-${f}" type="number" step="any" inputmode="decimal" value="${chip[f]}"></label>`).join("") + "</div>";
  }).join("");
}

function ask() {
  const body = {};
  for (const id of LOAD) body[id] = ["net", "attention"].includes(id) ? $(id).value : Number($(id).value);
  for (const key of ["a", "b"]) {
    body[key] = { chips: Number($(`${key}-chips`).value), chip: Object.fromEntries(FIELDS.map(([f]) => [f, Number($(`${key}-${f}`).value)])) };
  }
  return body;
}

async function post(path, body) {
  const answer = await fetch(path, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  const data = await answer.json().catch(() => ({}));
  if (!answer.ok) throw new Error(data.detail || "The server did not answer. Try again.");
  return data;
}

function fail(message) {
  $("error").textContent = message;
  $("error").hidden = !message;
}

function card(title, r) {
  if (!r.fits) return `<div class="find bad"><b>${title}: does not fit</b>Weights and one request need more than the ${num(r.have_gb)} GB these chips can use. Use at least ${r.min_chips} chips.</div>`;
  const tiles = [[num(r.tokens_s), "tokens/s, all users"], [num(r.user_tokens_s), "tokens/s, one user"], [num(r.ttft_s) + " s", "first token"],
    [num(r.joules_token) + " J", "energy per token"], ["$" + num(r.usd_mtok), "per million tokens"], [`${r.batch} of ${num(r.max_batch)}`, "requests at once / room"]];
  const bar = ["compute", "memory", "network"].map((k) => `<i class="${k}" style="width:${(r.share[k] * 100).toFixed(1)}%"></i>`).join("");
  const word = { compute: "compute", memory: "memory bandwidth", network: "chip-to-chip links" }[r.bottleneck];
  return `<h3>${title}: limited by ${word}</h3><div class="bar" role="img" aria-label="${word} is the largest share">${bar}</div>
    <div class="tiles">${tiles.map(([v, l]) => `<div class="tile"><b>${v}</b><span>${l}</span></div>`).join("")}</div>
    <p class="small soft">Memory: ${num(r.weights_gb)} GB weights + ${num(r.cache_gb)} GB cache for the requests asked for, ${num(r.have_gb)} GB usable.</p>`;
}

const speed = (r) => r.fits ? num(r.tokens_s) : "does not fit";
const price = (r) => r.fits ? "$" + num(r.usd_mtok) : "-";

function note() {
  const d = last.data, a = d.a, b = d.b, body = last.body;
  const lines = ["ARCHITECTURE NOTE (made-up parts, analytical estimate)",
    `Workload: ${$("net").selectedOptions[0].text}, context ${num(body.context)}, ${body.batch} requests at once.`];
  if (a.fits && b.fits) {
    const win = a.usd_mtok <= b.usd_mtok ? "A" : "B";
    lines.push(`Decision: design ${win} is cheaper per token on this workload ($${num(a.usd_mtok)} for A, $${num(b.usd_mtok)} for B).`,
      `Speed: A ${num(a.tokens_s)} tokens/s, B ${num(b.tokens_s)}. First token: A ${num(a.ttft_s)} s, B ${num(b.ttft_s)} s.`,
      `Limits: A by ${a.bottleneck}, B by ${b.bottleneck}.`);
  } else lines.push("Decision: open. " + [["A", a], ["B", b]].filter(([, r]) => !r.fits).map(([n, r]) => `Design ${n} needs at least ${r.min_chips} chips.`).join(" "));
  if (d.spend.length) lines.push(`Next silicon for A: ${d.spend[0].knob}, ${num(d.spend[0].gain_pct)}% more throughput.`);
  if (traffic) lines.push(`At ${traffic.rate} requests/s: p95 first token ${num(traffic.data.continuous.p95_first_s)} s with continuous batching.`);
  lines.push("To check before committing: kernel efficiency, expert imbalance, collective overlap, thermals.");
  $("note").textContent = lines.join("\n");
}

function draw() {
  const d = last.data;
  $("results").innerHTML = card("Design A", d.a) + card("Design B", d.b);
  const best = d.spend[0];
  $("spend-say").textContent = !best ? "Design A does not fit this model yet." :
    best.gain_pct < 0.5 ? "No single 25% step helps much here." : `Best use of area: ${best.knob}, +${num(best.gain_pct)}% throughput.`;
  $("spend").innerHTML = d.spend.length ? table(["25% more of", "Gain", "Area, mm²", "Gain per 100 mm²"],
    d.spend.map((r) => [r.knob, num(r.gain_pct) + "%", num(r.mm2), num(r.gain_per_100mm2) + "%"])) : "";
  $("tech").innerHTML = table(["Change", "Tokens/s", "One user", "$/M tokens", "Limit"],
    d.techniques.map((r) => [r.name, speed(r), r.fits ? num(r.user_tokens_s) : "-", price(r), r.fits ? r.bottleneck : "-"]));
  $("work").innerHTML = table(["Model", "A tokens/s", "B tokens/s", "A $/M", "B $/M"],
    d.workloads.map((w) => [w.name, speed(w.a), speed(w.b), price(w.a), price(w.b)]));
  note();
}

async function update() {
  const mine = ++seq, body = ask();
  try {
    const data = await post("/api/estimate", body);
    if (mine !== seq) return;
    last = { body, data };
    fail("");
    draw();
  } catch (e) { if (mine === seq) fail(e.message); }
}

function changed(e) {
  if (e.target.id !== "rate") {
    clearTimeout(timer);
    timer = setTimeout(update, 250);
  }
  traffic = null;
  $("traffic").innerHTML = "";
  $("traffic-say").textContent = "";
}

async function simulate() {
  const rate = Number($("rate").value);
  $("simulate").disabled = true;
  $("traffic-say").textContent = "Simulating…";
  try {
    const data = await post("/api/traffic", { ...ask(), rate });
    fail("");
    traffic = { rate, data };
    const c = data.continuous, s = data.static;
    $("traffic-say").textContent = `p95 wait for the first token: ${num(c.p95_first_s)} s with continuous batching, ${num(s.p95_first_s)} s with static batches.`;
    $("traffic").innerHTML = table(["", "Continuous", "Static"], [["First token, median", num(c.p50_first_s) + " s", num(s.p50_first_s) + " s"],
      ["First token, p95", num(c.p95_first_s) + " s", num(s.p95_first_s) + " s"], ["Output tokens/s", num(c.tokens_s), num(s.tokens_s)],
      ["Mean batch", num(c.mean_batch), num(s.mean_batch)], ["Time busy", num(c.busy_pct) + "%", num(s.busy_pct) + "%"]]);
    note();
  } catch (e) {
    $("traffic-say").textContent = "";
    fail(e.message);
  }
  $("simulate").disabled = false;
}

const TOUR = [
  ["s-load", "A mixture-of-experts model with a 32K context, 64 requests at once. Change any field and every number follows."],
  ["s-chips", "Two invented designs: A spends on memory bandwidth, B on memory capacity."],
  ["s-result", "The bar shows where one decode step goes. That names the limit of each design."],
  ["s-spend", "Each row adds 25% of one thing and ranks the gain by the area it costs."],
  ["s-tech", "The same chips with speculative decoding, lighter attention, smaller weights or a bigger batch."],
  ["s-work", "A design that wins on one model can lose, or not fit at all, on a larger one."],
  ["s-traffic", "A simulated queue of 200 requests compares continuous with static batching.", () => simulate()],
  ["s-note", "The result as a short note to send to the team. That is the whole tour."],
];
let at = -1;

function tour(i) {
  document.querySelectorAll(".lit").forEach((e) => e.classList.remove("lit"));
  at = i;
  $("tour").hidden = i < 0;
  if (i < 0) return;
  const [id, text, act] = TOUR[i];
  $("tour-text").textContent = text;
  $("tour-n").textContent = `${i + 1} of ${TOUR.length}`;
  $("tour-next").textContent = i === TOUR.length - 1 ? "Done" : "Next";
  $(id).classList.add("lit");
  $(id).scrollIntoView({ behavior: "smooth", block: "start" });
  if (act) act();
}

async function start() {
  presets = await (await fetch("/api/presets")).json();
  $("net").innerHTML = Object.entries(presets.nets).map(([k, v]) => `<option value="${k}">${esc(v)}</option>`).join("");
  const reset = () => {
    for (const el of document.querySelectorAll("#s-load input")) el.value = el.defaultValue;
    $("net").value = "moe700"; $("weight_bytes").value = "1"; $("attention").value = "full"; $("rate").value = "2";
    designs(); traffic = null; $("traffic").innerHTML = ""; $("traffic-say").textContent = ""; tour(-1); update();
  };
  reset();
  document.querySelector("main").addEventListener("input", changed);
  $("reset").onclick = reset;
  $("simulate").onclick = simulate;
  $("tour-go").onclick = () => tour(0);
  $("tour-next").onclick = () => tour(at === TOUR.length - 1 ? -1 : at + 1);
  $("tour-end").onclick = () => tour(-1);
  $("copy-note").onclick = () => navigator.clipboard.writeText($("note").textContent).then(
    () => { $("copy-note").textContent = "Copied"; }, () => fail("The browser did not allow copying. Select the text."));
}
start().catch(() => fail("The page could not load. Reload it."));
