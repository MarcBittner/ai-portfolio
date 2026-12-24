const $ = (id) => document.getElementById(id);
let incidents = [];
let current;

function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

const query = () => `incident=${current.id}&rtt=${$("rtt").value}&fix=${$("fix").checked ? 1 : 0}`;

async function api(path) {
  const res = await fetch(path);
  if (!res.ok) throw new Error(`the server answered ${res.status}`);
  return path.startsWith("/api/report") ? res.text() : res.json();
}

function guard(task) {
  return () => task().catch((error) => {
    $("outcome").textContent = `Could not load: ${error.message}`;
    $("outcome").className = "outcome bad";
  });
}

async function replay() {
  const run = await api(`/api/run?${query()}`);
  $("outcome").textContent = `${run.outcome.ok ? "PASS" : "FAIL"}: ${run.outcome.text}`;
  $("outcome").className = `outcome ${run.outcome.ok ? "good" : "bad"}`;
  const box = $("finding");
  box.hidden = !run.finding;
  if (run.finding) {
    box.replaceChildren(el("h3", "Root cause, read from the logs"), el("p", run.finding.cause));
    const list = el("ul");
    list.append(...run.finding.evidence.map((e) => el("li", e)));
    box.append(list, el("p", `Permanent fix: ${run.finding.permanentFix}`));
  }
  $("frames").replaceChildren(...run.frames.map((f) => {
    const row = el("tr", undefined, "pick");
    row.tabIndex = 0;
    row.append(el("td", f.at), el("td", f.from), el("td", f.to), el("td", f.label));
    const show = () => { $("raw").hidden = false; $("raw").textContent = f.raw; };
    row.onclick = show;
    row.onkeydown = (event) => { if (event.key === "Enter") show(); };
    return row;
  }));
  $("logs").replaceChildren(...run.logs.map((l) => {
    const { at, service, event, level, trace_id, ...fields } = l;
    const row = el("tr", undefined, level);
    row.append(el("td", at), el("td", service), el("td", event), el("td", JSON.stringify(fields)));
    return row;
  }));
  $("raw").hidden = true;
}

async function checkAll() {
  const rows = await api(`/api/sweep?${query()}`);
  const table = el("table");
  const head = el("tr");
  head.append(el("th", "Round trip"), el("th", "Result"), el("th", "What happened"));
  table.append(head, ...rows.map((r) => {
    const row = el("tr", undefined, r.ok ? "" : "error");
    row.append(el("td", `${r.rttMs} ms`), el("td", r.ok ? "PASS" : "FAIL"), el("td", r.text));
    return row;
  }));
  $("sweepOut").replaceChildren(table);
}

async function draft() {
  $("report").textContent = await api(`/api/report?${query()}`);
  $("report").hidden = false;
}

function choose(incident) {
  current = incident;
  $("title").textContent = `${incident.ticket}: ${incident.title}`;
  $("reported").textContent = incident.reported;
  $("fixLabel").textContent = `Apply fix: ${incident.fixLabel}`;
  $("fix").checked = false;
  $("sweepOut").replaceChildren();
  $("report").hidden = true;
  for (const b of $("tickets").children) b.setAttribute("aria-pressed", String(b.dataset.id === incident.id));
  return replay();
}

function stale() {
  $("sweepOut").replaceChildren();
  $("report").hidden = true;
  return replay();
}

$("rtt").oninput = () => { $("rttText").textContent = `${$("rtt").value} ms`; };
$("rtt").onchange = guard(stale);
$("fix").onchange = guard(stale);
$("replay").onclick = guard(replay);
$("sweep").onclick = guard(checkAll);
$("draft").onclick = guard(draft);
$("rtt").oninput();

guard(async () => {
  incidents = await api("/api/incidents");
  $("tickets").replaceChildren(...incidents.map((incident) => {
    const b = el("button", `${incident.ticket} ${incident.title}`);
    b.dataset.id = incident.id;
    b.onclick = guard(() => choose(incident));
    return b;
  }));
  await choose(incidents[0]);
})();
