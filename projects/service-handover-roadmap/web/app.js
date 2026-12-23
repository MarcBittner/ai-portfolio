const $ = (id) => document.getElementById(id);
let setup, scenario, result, selected = null, latest = 0;

function el(tag, text, cls) {
  const n = document.createElement(tag);
  if (text !== undefined) n.textContent = text;
  if (cls) n.className = cls;
  return n;
}

function options(id, values, format = String) {
  $(id).replaceChildren(...values.map((v) => new Option(format(v), v)));
}

const range = (a, b) => Array.from({ length: b - a + 1 }, (_, i) => a + i);

function syncControls() {
  $("regionLaunch").checked = !!scenario.regionLaunch;
  $("hiringSlips").checked = !!scenario.hiringSlips;
  $("offPeak").checked = !!scenario.offPeak;
  $("featureShare").value = scenario.featureShare;
  $("minRotation").value = scenario.minRotation;
  $("first").value = scenario.first;
  for (const d of setup.disciplines) $("hire-" + d).value = scenario.hires[d];
}

async function refresh() {
  const turn = ++latest;
  try {
    const res = await fetch("api/plan", { method: "POST", body: JSON.stringify(scenario) });
    const body = await res.json();
    if (!res.ok) throw new Error(body.error);
    if (turn !== latest) return;
    result = body;
    render();
  } catch (e) {
    $("headline").textContent = "Could not build the plan: " + e.message + ". Change a setting to try again.";
  }
}

function head(first, rest) {
  const tr = el("tr");
  tr.append(...[...first, ...result.quarters, ...rest].map((t) => el("th", t)));
  return tr;
}

function render() {
  $("headline").textContent = result.headline;
  $("changes").replaceChildren(...(result.changes.length ? result.changes : ["Nothing. This is the agreed plan."]).map((c) => el("li", c)));

  const rows = result.rows.map((r) => {
    const tr = el("tr");
    const name = el("td");
    const b = el("button", r.name);
    b.onclick = () => { selected = r.id; renderDetail(); $("detail").scrollIntoView({ behavior: "smooth", block: "nearest" }); };
    name.append(b, el("small", r.discipline + ", now: " + r.holder));
    tr.append(name);
    result.quarters.forEach((_, q) => {
      if (q === r.owned) tr.append(el("td", "Owned", "owned"));
      else if (r.owned >= 0 && q > r.owned) tr.append(el("td", "runs", "run"));
      else if (r.work[q] > 0) tr.append(el("td", r.work[q] + " eng", "work"));
      else tr.append(el("td", ""));
    });
    tr.append(el("td", r.owned < 0 ? r.waiting : "", "why"));
    return tr;
  });
  $("roadmap").replaceChildren(head(["Service"], ["Still blocked by"]), ...rows);

  const team = result.capacity.map((c) => {
    const tr = el("tr");
    tr.append(el("td", c.discipline));
    c.engineers.forEach((n, q) => {
      const td = el("td", n + " eng");
      td.append(el("small", c.running[q] + " running, " + c.spare[q] + " spare"));
      tr.append(td);
    });
    return tr;
  });
  const cost = el("tr");
  cost.append(el("td", "Monthly live cost owned (budget $" + result.budgetUsd / 1000 + "k)"));
  cost.append(...result.costUsd.map((c) => el("td", "$" + c / 1000 + "k", c > result.budgetUsd ? "over" : "")));
  $("team").replaceChildren(head(["Discipline"], []), ...team, cost);
  renderDetail();
}

function renderDetail() {
  const r = result.rows.find((x) => x.id === selected);
  $("detail").hidden = !r;
  if (!r) return;
  $("detail-name").textContent = r.name + ": readiness checks";
  $("detail-facts").textContent =
    (r.playersBlocked ? "Players cannot play if this is down. " : "Players can still play if this is down. ") +
    "Takeover " + (r.owned < 0 ? "does not fit the plan: " + r.waiting : "in " + result.quarters[r.owned]) +
    ". Costs $" + r.monthlyUsd.toLocaleString("en-US") + " a month to run.";
  $("checks").replaceChildren(...setup.gates.map((g) => {
    const label = el("label", undefined, "check");
    const box = el("input");
    box.type = "checkbox";
    const passed = scenario.passed[r.id] || [];
    const before = !r.open.includes(g.id) && !passed.includes(g.id);
    box.checked = !r.open.includes(g.id);
    box.disabled = before;
    box.onchange = () => {
      scenario.passed[r.id] = box.checked ? [...passed, g.id] : passed.filter((x) => x !== g.id);
      refresh();
    };
    label.append(box, " " + g.label + (before ? " (already done)" : ""));
    return label;
  }));
}

async function start() {
  try {
    setup = await (await fetch("api/setup")).json();
  } catch {
    $("headline").textContent = "Could not load the plan. Reload the page.";
    return;
  }
  const fresh = () => ({ ...structuredClone(setup.agreed), passed: {}, first: "" });
  scenario = fresh();
  options("featureShare", [30, 40, 50, 60, 70], (v) => v + "%");
  options("minRotation", range(2, 6), (v) => v + " engineers");
  for (const d of setup.disciplines) options("hire-" + d, range(0, 3));
  const first = await (await fetch("api/plan", { method: "POST", body: "{}" })).json();
  $("first").replaceChildren(new Option("Default order", ""), ...first.rows.map((r) => new Option(r.name, r.id)));
  syncControls();

  for (const id of ["regionLaunch", "hiringSlips", "offPeak"]) $(id).onchange = (e) => { scenario[id] = e.target.checked; refresh(); };
  for (const id of ["featureShare", "minRotation"]) $(id).onchange = (e) => { scenario[id] = Number(e.target.value); refresh(); };
  $("first").onchange = (e) => { scenario.first = e.target.value; refresh(); };
  for (const d of setup.disciplines) $("hire-" + d).onchange = (e) => { scenario.hires[d] = Number(e.target.value); refresh(); };
  $("reset").onclick = () => { scenario = fresh(); selected = null; syncControls(); refresh(); };
  refresh();
}

start();
