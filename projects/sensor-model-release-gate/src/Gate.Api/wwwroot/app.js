const $ = (id) => document.getElementById(id);
const el = (tag, text, cls) => {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
};
let state;
let checked;

async function call(url, body) {
  const response = await fetch(url, body === undefined ? {} : {
    method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
  });
  const data = await response.json().catch(() => null);
  if (!response.ok) throw new Error(data?.error ?? "The server did not answer. Try again.");
  return data;
}

async function guard(button, work) {
  $("error").textContent = "";
  button.disabled = true;
  try { await work(); }
  catch (e) { $("error").textContent = e.message; $("error").scrollIntoView({ block: "nearest" }); }
  finally { button.disabled = false; syncRelease(); }
}

const ask = () => ({
  model: $("model").value,
  cut: Number($("cut").value),
  limit: $("limit").value === "" ? null : Number($("limit").value),
});

function syncRelease() { $("release").disabled = !checked?.pass; }

function stale() {
  checked = null;
  $("result").hidden = true;
  $("parts-box").hidden = true;
  $("cut-out").textContent = Number($("cut").value).toFixed(2);
  const model = state?.models.find((m) => m.key === $("model").value);
  if (model) $("inputs").textContent = "Reads: " + model.features.join(", ").replaceAll("_", " ");
}

function showLog(log) {
  $("shipped").textContent = log.shipped;
  $("log").replaceChildren(...log.entries.map((e) =>
    el("li", `${e.at}: ${state.models.find((m) => m.key === e.model).name} released, reject above ${e.cut.toFixed(2)}`)));
  $("rollback").hidden = log.entries.length === 0;
}

function siteCard(s) {
  const card = el("div", undefined, "site");
  card.append(el("strong", `${s.site} (database schema v${s.schema})`));
  const table = el("table");
  const row = (tag, cells) => {
    const tr = el("tr");
    tr.append(...cells.map((c) => el(tag, c)));
    table.append(tr);
  };
  row("th", ["", "Today", "Candidate"]);
  row("td", [`Leaks missed, of ${s.leaks}`, s.missedNow, s.missed]);
  row("td", [`Good parts rejected, of ${s.good}`, s.falseNowPct + "%", s.falsePct + "%"]);
  card.append(table);
  return card;
}

function showReport(r) {
  checked = r;
  $("result").hidden = false;
  $("verdict").textContent = r.pass ? "Ready to release: every check passed." : "Do not release: a check failed.";
  $("verdict").className = r.pass ? "pass" : "fail";
  $("checks").replaceChildren(...r.checks.map((c) => {
    const li = el("li");
    li.append(el("strong", `${c.pass ? "Passed" : "Failed"}: ${c.title}`, c.pass ? "pass" : "fail"), el("div", c.detail));
    return li;
  }));
  $("sites").replaceChildren(...r.sites.map(siteCard));
  $("parts-box").hidden = r.disagreements.length === 0;
  $("part").replaceChildren();
  $("parts").replaceChildren(...r.disagreements.map((id) => {
    const button = el("button", id, "quiet");
    button.onclick = () => guard(button, () => showPart(id));
    return button;
  }));
  syncRelease();
}

async function showPart(id) {
  const p = await call(`/api/parts/${encodeURIComponent(id)}?model=${encodeURIComponent(checked.model)}`);
  const ns = "http://www.w3.org/2000/svg";
  const top = Math.max(...p.trace, 0.5);
  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("viewBox", "0 0 400 160");
  svg.setAttribute("role", "img");
  svg.setAttribute("aria-label", `Pressure rise of part ${p.id} over 20 seconds`);
  const line = document.createElementNS(ns, "polyline");
  line.setAttribute("points", p.trace.map((v, i) => `${8 + (i * 384) / (p.trace.length - 1)},${150 - (Math.max(v, 0) / top) * 138}`).join(" "));
  line.setAttribute("fill", "none");
  line.setAttribute("stroke", "#0f5f8f");
  line.setAttribute("stroke-width", "2");
  svg.append(line);
  const says = (rejects) => (rejects ? "rejects it" : "passes it");
  $("part").replaceChildren(
    el("p", `${p.id}, ${p.site}: ${p.leak ? "it really leaks" : "it is a good part"}.`),
    el("p", `Today's rule ${says(p.ruleRejects)}. The candidate ${says(p.score > checked.cut)} (score ${p.score.toFixed(2)}).`),
    svg,
    el("p", "Pressure rise over 20 seconds. A leak keeps climbing; water leaving the surface levels off.", "note"));
}

const steps = [
  ["pick", "Pick a candidate. Each one fails or passes for a different reason. Then run the checks."],
  ["result", "Five checks decide: same answer in C# as in Python, no new missed leaks, few good parts rejected, runs on old databases, repeatable."],
  ["parts-box", "Look at the parts where the new model and today's rule disagree."],
  ["log-box", "Only a model that passes can be released, and a release can be rolled back."],
];
let step = 0;

function tour(n, scroll = true) {
  document.querySelectorAll(".lit").forEach((x) => x.classList.remove("lit"));
  if (n >= steps.length || n < 0) { $("tour").hidden = true; localStorage.setItem("toured", "1"); return; }
  step = n;
  const [id, text] = steps[n];
  $("tour").hidden = false;
  $("tour-text").textContent = `${n + 1} of ${steps.length}. ${text}`;
  $("tour-next").textContent = n === steps.length - 1 ? "Done" : "Next";
  if (!$(id).hidden) { $(id).classList.add("lit"); if (scroll) $(id).scrollIntoView({ block: "start", behavior: "smooth" }); }
}

$("tour-start").onclick = () => tour(0);
$("tour-next").onclick = () => tour(step + 1);
$("tour-end").onclick = () => tour(-1);
for (const id of ["model", "cut", "limit"]) $(id).oninput = stale;
$("run").onclick = () => guard($("run"), async () => {
  checked = null;
  showReport(await call("/api/check", ask()));
  $("result").scrollIntoView({ block: "start", behavior: "smooth" });
});
$("release").onclick = () => guard($("release"), async () => {
  showLog(await call("/api/release", ask()));
  $("log-box").scrollIntoView({ block: "start", behavior: "smooth" });
});
$("rollback").onclick = () => guard($("rollback"), async () => showLog(await call("/api/rollback", {})));

guard($("run"), async () => {
  state = await call("/api/state");
  $("model").replaceChildren(...state.models.map((m) => {
    const o = el("option", m.name);
    o.value = m.key;
    return o;
  }));
  $("sql").textContent = state.sql.trim();
  stale();
  showLog(state.log);
  if (!localStorage.getItem("toured")) tour(0, false);
});
