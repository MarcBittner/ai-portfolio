const $ = (s) => document.querySelector(s);
const el = (tag, text, cls) => { const e = document.createElement(tag); if (text !== undefined) e.textContent = text; if (cls) e.className = cls; return e; };
const svg = (name, attrs) => { const e = document.createElementNS("http://www.w3.org/2000/svg", name); for (const k in attrs) e.setAttribute(k, attrs[k]); return e; };
const form = $("#traffic");
let timer, seq = 0;

const post = async (url, body) => {
  const r = await fetch(url, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  const data = await r.json();
  if (!r.ok) throw new Error(data.detail.map((d) => `${d.loc.at(-1)}: ${d.msg}`).join("; "));
  return data;
};

const scenario = () => {
  const s = {};
  for (const i of form.elements) if (i.value !== "") s[i.name] = Number(i.value);
  s.capacity = {};
  for (const i of document.querySelectorAll("#capacities input")) if (i.value !== "") s.capacity[i.name] = Number(i.value);
  s.fixes = [...document.querySelectorAll("#fixes input:checked")].map((i) => i.value);
  return s;
};

function draw(r) {
  const v = $("#verdict");
  v.className = r.holds ? "good" : "bad";
  v.replaceChildren(el("strong", r.holds ? "The store holds" : "Not ready for this send"));
  v.append(el("div", `Orders turned away: ${r.orders_lost.toLocaleString()} of ${r.orders_offered.toLocaleString()} ($${r.revenue_lost.toLocaleString()})`));
  if (r.first_to_break) v.append(el("div", `Gives first: ${r.first_to_break}`));
  if (r.late.length) v.append(el("div", `More than 4 hours behind: ${r.late.join(", ")}`));
  if (r.max_surge !== null) v.append(el("div", `Checkout takes up to ${r.max_surge}x normal traffic with no one turned away.`));

  const top = Math.max(...r.series.map((p) => p.offered), 1);
  const line = (key, colour, width) => svg("polyline", {
    fill: "none", stroke: colour, "stroke-width": width, "vector-effect": "non-scaling-stroke",
    points: r.series.map((p, i) => `${(i / (r.series.length - 1)) * 600},${155 - (p[key] / top) * 148}`).join(" "),
  });
  $("#chart").replaceChildren(line("offered", "#b45309", 4), line("taken", "#1d4ed8", 2));

  $("#parts").replaceChildren(...r.parts.map((p) => {
    const li = el("li", undefined, p.waits && p.peak_load > 1 ? "over" : "");
    let text = `${p.name}: ${Math.round(p.peak_load * 100)}% of capacity at the peak`;
    if (!p.waits) text += p.backlog ? `, queued ${p.backlog.toLocaleString()}, ${p.drain_minutes === null ? "never catches up" : p.drain_minutes ? `clears ${p.drain_minutes} min after the hour that follows the peak` : "cleared within the hour after the peak"}` : ", behind a queue";
    const bar = el("div", undefined, "bar"), fill = el("i");
    fill.style.width = `${Math.min(p.peak_load, 1) * 100}%`;
    bar.append(fill);
    li.append(el("div", text), bar);
    return li;
  }));
  $("#note").textContent = r.note;
}

async function update() {
  const mine = ++seq;
  try {
    const r = await post("/api/run", scenario());
    if (mine !== seq) return;
    $("#error").textContent = "";
    draw(r);
  } catch (e) {
    if (mine === seq) $("#error").textContent = e.message;
  }
}

const later = () => { $("#plan").textContent = ""; clearTimeout(timer); timer = setTimeout(update, 250); };

$("#find").addEventListener("click", async () => {
  try {
    const p = await post("/api/plan", scenario());
    for (const i of document.querySelectorAll("#fixes input")) i.checked = p.fixes.includes(i.value);
    await update();
    $("#plan").textContent = p.holds
      ? (p.fixes.length ? `Cheapest plan that holds: ${p.fixes.length} items ticked below, ${p.weeks} weeks, $${p.monthly.toLocaleString()} a month.` : "Cheapest plan that holds: no work needed.")
      : "No plan fits these weeks. The ticked items turn away the fewest orders: cap the send, send in waves, or move the date.";
  } catch (e) {
    $("#error").textContent = e.message;
  }
});

$("#copy").addEventListener("click", async (e) => {
  try { await navigator.clipboard.writeText($("#note").textContent); e.target.textContent = "Copied"; }
  catch { getSelection().selectAllChildren($("#note")); e.target.textContent = "Selected: copy it"; }
  setTimeout(() => { e.target.textContent = "Copy note"; }, 2000);
});

const STEPS = [
  ["#s-traffic", "Say what the send will do: normal traffic, how hard it surges and for how long. Open the capacity list to put in your own load-test figures."],
  ["#s-result", "The verdict, the orders turned away and the part that gives first. The bars show every part of the order path."],
  ["#s-fixes", "Tick work to see its effect, or let the search pick the cheapest set that fits the weeks you have."],
  ["#s-note", "A short note for the people who decide: verdict, money at risk, the work and its cost."],
];
let step = -1;
function tour(n) {
  document.querySelectorAll(".lit").forEach((e) => e.classList.remove("lit"));
  step = n;
  const on = n >= 0 && n < STEPS.length;
  $("#tour").hidden = !on;
  document.body.classList.toggle("touring", on);
  if (!on) return;
  const target = $(STEPS[n][0]);
  target.classList.add("lit");
  target.scrollIntoView({ block: "start" });
  $("#tour-text").textContent = `${n + 1} of ${STEPS.length}. ${STEPS[n][1]}`;
  $("#tour-next").textContent = n === STEPS.length - 1 ? "Finish" : "Next";
}
$("#tour-start").addEventListener("click", () => tour(0));
$("#tour-next").addEventListener("click", () => tour(step + 1));
$("#tour-end").addEventListener("click", () => tour(-1));

(async () => {
  const s = await (await fetch("/api/setup")).json();
  for (const i of form.elements) i.value = s.defaults[i.name];
  $("#capacities").append(...s.parts.map((p) => {
    const label = el("label", p.name), input = el("input");
    Object.assign(input, { type: "number", inputMode: "numeric", min: 1, max: 10000000, name: p.id, value: p.capacity });
    label.append(input);
    return label;
  }));
  $("#fixes").append(...s.fixes.map((f) => {
    const label = el("label", undefined, "fix"), box = el("input"), text = el("span", f.label);
    Object.assign(box, { type: "checkbox", value: f.id });
    text.append(el("div", `${f.weeks} ${f.weeks === 1 ? "week" : "weeks"}, $${f.monthly.toLocaleString()} a month, ${f.kind}`, "fine"));
    label.append(box, text);
    return label;
  }));
  document.addEventListener("input", later);
  await update();
})();
