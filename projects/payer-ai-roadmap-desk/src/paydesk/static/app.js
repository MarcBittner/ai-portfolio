const $ = (id) => document.getElementById(id);
const el = (tag, text, cls) => {
  const n = document.createElement(tag);
  if (text !== undefined) n.textContent = text;
  if (cls) n.className = cls;
  return n;
};
const money = (n) => "$" + n.toLocaleString("en-US");
const fields = { volume: "Items a month", minutes: "Minutes each", share: "Share handed off, %", data: "Data readiness, 1 to 5", points: "Build points", run_cost: "Run cost an item, $" };
const settings = ["points_per_wave", "waves", "hourly_cost", "point_cost"];
let ideas = [];

async function call(url, body) {
  const r = await fetch(url, body && { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const data = await r.json();
  if (!r.ok) throw new Error(Array.isArray(data.detail) ? data.detail.map((d) => `${d.loc.at(-1)}: ${d.msg}`).join("; ") : data.detail);
  return data;
}

function drawIdeas() {
  $("ideas").replaceChildren(...ideas.map((idea) => {
    const row = el("div", undefined, "idea");
    const use = el("input");
    use.type = "checkbox";
    use.checked = true;
    use.setAttribute("aria-label", `Include: ${idea.name}`);
    use.onchange = () => { idea.off = !use.checked; };
    const body = el("div");
    const more = el("details");
    more.append(el("summary", idea.name));
    const grid = el("div", undefined, "fields");
    for (const [key, label] of Object.entries(fields)) {
      const l = el("label", label);
      const i = el("input");
      i.type = "number";
      i.step = "any";
      i.value = idea[key];
      i.onchange = () => { idea[key] = Number(i.value); };
      l.append(i);
      grid.append(l);
    }
    more.append(grid);
    body.append(el("div", idea.area, "area"), more);
    row.append(use, body);
    return row;
  }));
}

function card(r) {
  const box = el("div", undefined, r.wave ? "item" : "item out");
  if (r.coverage) box.classList.add("coverage");
  box.append(el("strong", r.name), el("p", r.pattern_text),
    el("p", `${r.hours.toLocaleString("en-US")} hours a month · ${money(r.yearly)} a year · build ${money(r.build)} · ${r.payback === null ? "never pays back" : `pays back in ${r.payback} months`}`));
  if (r.why) box.append(el("p", r.why[0].toUpperCase() + r.why.slice(1), "why"));
  const d = el("details");
  const list = el("ul");
  for (const c of r.controls) {
    const li = el("li");
    li.append(el("strong", `${c.name}: `), c.rule);
    list.append(li);
  }
  d.append(el("summary", `Controls (${r.controls.length})`), list);
  box.append(d);
  return box;
}

async function build() {
  $("error").textContent = "";
  try {
    const chosen = ideas.filter((i) => !i.off).map(({ off, ...i }) => i);
    if (!chosen.length) throw new Error("Tick at least one idea.");
    const res = await call("/api/plan", { ideas: chosen, settings: Object.fromEntries(settings.map((k) => [k, Number($(k).value)])) });
    const t = res.total;
    $("total").textContent = `${t.count} of ${res.ideas.length} ideas planned: ${t.hours.toLocaleString("en-US")} staff hours a month, ${money(t.yearly)} a year after run cost, ${money(t.build)} to build.`;
    const groups = res.used.map((used, i) => [`Wave ${i + 1} · ${used} of ${res.settings.points_per_wave} build points`, res.ideas.filter((r) => r.wave === i + 1)]);
    groups.push(["Not planned", res.ideas.filter((r) => !r.wave)]);
    $("road").replaceChildren(...groups.filter(([, rows], i) => rows.length || i < res.used.length).flatMap(([title, rows]) => [el("h3", title), ...rows.map(card)]));
    $("readout").textContent = res.readout;
    $("road-card").hidden = $("readout-card").hidden = false;
  } catch (e) {
    $("error").textContent = e.message;
  }
}

async function judge() {
  const f = $("pilot");
  const body = { coverage: f.coverage.checked };
  for (const i of f.querySelectorAll("input[type=number]")) body[i.name] = Number(i.value);
  try {
    const res = await call("/api/pilot", body);
    const list = el("ul");
    for (const c of res.checks) list.append(el("li", `${c.ok ? "Passed" : "Failed"} · ${c.name}: ${c.got} (needs ${c.need})`, c.ok ? "" : "no"));
    $("verdict").replaceChildren(el("h3", `Verdict: ${res.verdict}`, res.verdict), el("p", res.why), list);
  } catch (e) {
    $("verdict").replaceChildren(el("p", e.message, "no"));
  }
}

const tour = [
  ["ideas-card", "Ten ideas a plan's teams might bring to a workshop. Open one to change its volume or data readiness.", () => {}],
  ["road-card", "The roadmap ranks by yearly value for each build point. Coverage work and weak data cannot enter the first wave.", () => build()],
  ["road-card", "Open Controls under any idea. Where coverage is at stake, the tool never denies care: a clinician decides.", () => { const d = $("road").querySelector(".coverage details"); if (d) d.open = true; }],
  ["readout-card", "The same plan as one page of plain text for the client's leaders.", () => build()],
  ["pilot-card", "This pilot saves time but is right in 96% of cases; coverage work needs 98%. So it stays a pilot.", () => judge()],
];
let at = -1;

function endTour() {
  at = -1;
  $("tour").hidden = true;
  document.body.classList.remove("touring");
  document.querySelector(".lit")?.classList.remove("lit");
}

async function step(i) {
  if (i >= tour.length) return endTour();
  at = i;
  const [id, text, act] = tour[i];
  await act();
  $("tour").hidden = false;
  document.body.classList.add("touring");
  $("tour-text").textContent = text;
  $("tour-count").textContent = `${i + 1} of ${tour.length}`;
  $("tour-next").textContent = i === tour.length - 1 ? "Done" : "Next";
  document.querySelector(".lit")?.classList.remove("lit");
  $(id).classList.add("lit");
  (i === 2 ? $(id).querySelector(".coverage") || $(id) : $(id)).scrollIntoView({ block: "start" });
}

async function main() {
  const start = await call("/api/start");
  ideas = start.ideas;
  for (const k of settings) $(k).value = start.settings[k];
  drawIdeas();
  $("build").onclick = build;
  $("pilot").onsubmit = (e) => { e.preventDefault(); judge(); };
  $("copy").onclick = async () => { await navigator.clipboard.writeText($("readout").textContent); $("copy").textContent = "Copied"; };
  $("tour-start").onclick = () => step(0);
  $("tour-next").onclick = () => step(at + 1);
  $("tour-end").onclick = endTour;
}
main();
