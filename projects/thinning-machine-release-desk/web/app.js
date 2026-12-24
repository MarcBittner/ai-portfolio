const $ = (id) => document.getElementById(id);
const el = (tag, text, cls) => { const e = document.createElement(tag); if (text !== undefined) e.textContent = text; if (cls) e.className = cls; return e; };
const get = async (path, body) => {
  const r = await fetch(path, body ? { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) } : undefined);
  if (!r.ok) throw new Error(`Request failed (${r.status})`);
  return r.json();
};
const table = (node, head, rows) => {
  const thead = el("thead"), tr = el("tr"), tbody = el("tbody");
  head.forEach((h) => tr.append(el("th", h)));
  thead.append(tr);
  rows.forEach((r) => tbody.append(r));
  node.replaceChildren(thead, tbody);
};
const row = (...cells) => { const tr = el("tr"); cells.forEach((c) => { const td = el("td"); td.append(c); tr.append(td); }); return tr; };
const signed = (n) => (n > 0 ? "+" : "") + n.toFixed(2);
const TEAMS = [["hardware", "Hardware"], ["embedded", "Embedded"], ["vision", "Vision"], ["data", "Data"], ["app", "App"], ["field", "Field"]];
let machine = "FB-02";

document.querySelectorAll("nav button").forEach((b) => b.addEventListener("click", () => {
  document.querySelectorAll("nav button").forEach((x) => x.classList.toggle("on", x === b));
  document.querySelectorAll("main section").forEach((s) => (s.hidden = s.id !== b.dataset.tab));
}));

async function woods() {
  const f = await get("/api/field");
  const need = f.machines.filter((m) => m.todo.length).length;
  $("woods-sum").textContent = `${need} of ${f.machines.length} machines need attention. Diameter error is against ${f.plot_stems} hand-taped stems per machine; the prescription cuts below ${f.limit_in} inches.`;
  table($("machines"), ["Machine", "Unit", "Conditions", "Average error (in)", "9 in 10 within (in)", "Wrong side of limit", "To do"],
    f.machines.map((m) => {
      const tr = row(m.id, m.unit, m.condition_label, signed(m.bias_in), m.p90_in.toFixed(2),
        el("span", `${m.wrong_side_pct}%`, m.wrong_side_pct > f.gate.wrong_side_pct ? "bad" : ""),
        m.todo.length ? el("span", m.todo.join(". "), "bad") : el("span", "Nothing", "ok"));
      tr.className = "pick" + (m.id === machine ? " sel" : "");
      tr.addEventListener("click", () => {
        machine = m.id;
        document.querySelectorAll("#machines tbody tr").forEach((x) => x.classList.toggle("sel", x === tr));
        stem();
      });
      return tr;
    }));
}

const svg = (tag, attrs) => { const e = document.createElementNS("http://www.w3.org/2000/svg", tag); Object.entries(attrs).forEach(([k, v]) => e.setAttribute(k, v)); return e; };

async function stem() {
  const s = await get(`/api/stem?machine=${machine}&index=${$("stem-index").value}&release=${$("stem-release").value}`);
  const xs = s.points.map((p) => p[0]), ys = s.points.map((p) => p[1]);
  const mid = [...xs].sort((a, b) => a - b)[xs.length >> 1], near = Math.min(...ys);
  const scale = 260 / Math.max(34, Math.max(...xs) - Math.min(...xs), Math.max(...ys) - near);
  const X = (x) => 160 + (x - mid) * scale, Y = (y) => 235 - (y - near) * scale;
  const used = new Set(s.used || []);
  const nodes = s.points.map((p, i) => svg("circle", { cx: X(p[0]), cy: Y(p[1]), r: 2.6, fill: used.has(i) ? "#1f6f46" : "#c9772b" }));
  if (s.circle) nodes.push(svg("circle", { cx: X(s.circle[0]), cy: Y(s.circle[1]), r: s.circle[2] * scale, fill: "none", stroke: "#17231c", "stroke-width": 1.5 }));
  const label = svg("text", { x: 160, y: 254, "text-anchor": "middle", "font-size": 11, fill: "#5d6b62" });
  label.textContent = "camera side";
  $("slice").replaceChildren(...nodes, label);
  $("stem-title").textContent = `${machine}: stem ${+$("stem-index").value + 1}, as the camera saw it`;
  const facts = [el("p", `Hand tape: ${s.truth.toFixed(1)} in`)];
  if (s.dbh === null) facts.push(el("p", `Not reported. ${s.reason}.`, "warn"));
  else {
    const wrong = (s.dbh < s.limit_in) !== (s.truth < s.limit_in);
    const places = wrong && s.dbh.toFixed(1) === s.truth.toFixed(1) ? 2 : 1;
    if (places === 2) facts[0].textContent = `Hand tape: ${s.truth.toFixed(2)} in`;
    facts.push(el("p", `Release ${s.release} reads: ${s.dbh.toFixed(places)} in (${signed(s.dbh - s.truth)})`, Math.abs(s.dbh - s.truth) > 1.5 ? "bad" : "ok"));
    if (wrong) facts.push(el("p", `Wrong side of the ${s.limit_in} inch limit: this tree would be marked wrongly.`, "bad"));
  }
  facts.push(el("small", "Green points were used for the fit. Orange points were left out."));
  $("stem-facts").replaceChildren(...facts);
}

let asked = 0;
async function check() {
  const mine = ++asked;
  $("decision").textContent = "Running the check plots…";
  $("decision").className = "decision";
  $("check").replaceChildren();
  $("rollout").replaceChildren();
  const c = await get(`/api/release?release=${$("candidate").value}`);
  if (mine !== asked) return;
  $("decision").textContent = c.decision;
  $("decision").className = "decision " + (c.ships ? "ok" : "bad");
  $("rules").textContent = `${c.note} Rules, in every condition: average error within ${c.gate.bias_in} in, 9 in 10 stems within ${c.gate.p90_in} in, at most ${c.gate.unmeasured_pct}% not measured, at most ${c.gate.wrong_side_pct}% on the wrong side of the limit.`;
  table($("check"), ["Field condition", "Installed 3.0: 9 in 10 within", `${c.release}: average error`, `${c.release}: 9 in 10 within`, "Not measured", "Wrong side", "Result"],
    c.rows.map((r, i) => row(r.label, `${c.installed[i].p90_in.toFixed(2)} in`, `${signed(r.bias_in)} in`, `${r.p90_in.toFixed(2)} in`,
      `${r.unmeasured_pct}%`, `${r.wrong_side_pct}%`, el("span", r.failures.length ? "Fails" : "Passes", r.failures.length ? "bad" : "ok"))));
  const out = [];
  if (!c.rollout.waves.length) out.push(el("p", "No machine gets a held release.", "muted"));
  c.rollout.waves.forEach((w) => out.push(el("p", `${w.name}: ${w.machines.join(", ")}`)));
  c.rollout.blocked.forEach((b) => out.push(el("p", `Waits: ${b.id}. ${b.why}.`, "warn")));
  $("rollout").replaceChildren(...out);
}

const planBody = () => Object.fromEntries([...TEAMS.map(([k]) => [k, Math.min(4, Math.max(0, Math.round(+$(`hire-${k}`).value) || 0))]), ["invest_pct", +$("invest").value]]);

async function season() {
  $("invest-out").textContent = `${$("invest").value}%`;
  const p = await get("/api/plan", planBody());
  $("season-sum").textContent = `Late this season: ${p.late_commitments} partner commitment${p.late_commitments === 1 ? "" : "s"}, ${p.late_investments} long-term item${p.late_investments === 1 ? "" : "s"}.`;
  $("season-sum").className = "decision " + (p.late_commitments ? "bad" : "ok");
  table($("teams"), ["Team", "People", "New hires", `Load over ${p.season_weeks} weeks`],
    p.teams.map((t) => row(t.label, String(t.people), String(t.hires), el("span", `${t.load_pct}%`, t.load_pct > 95 ? "bad" : ""))));
  table($("work"), ["Work", "Kind", "Teams", "Due week", "Finishes week", "Status"],
    p.items.map((i) => row(i.name, i.kind === "commitment" ? "Partner commitment" : "Long-term", i.teams.join(", "), String(i.due), String(i.finish),
      el("span", i.late_weeks ? `${i.late_weeks} weeks late` : "On time", i.late_weeks ? "bad" : "ok"))));
}

async function note() {
  const b = $("write");
  b.disabled = true; b.textContent = "Writing…";
  try {
    const n = await get("/api/brief", { release: $("candidate").value, plan: planBody() });
    const list = el("ul");
    n.facts.forEach((f) => list.append(el("li", f)));
    $("note-out").replaceChildren(el("h2", "This week"), list, el("h2", "Decision needed"), el("div", n.ask, "card"),
      el("p", `Written by: ${n.source}. Check: ${n.checked}.`, "muted"));
  } catch (e) {
    $("note-out").replaceChildren(el("p", e.message, "bad"));
  }
  b.disabled = false; b.textContent = "Write the weekly note";
}

async function start() {
  $("hires").append(el("span", "Add hires (start in week 5, full speed by week 8):"));
  TEAMS.forEach(([k, label]) => {
    const l = el("label", `${label} `), i = el("input");
    Object.assign(i, { type: "number", min: 0, max: 4, value: 0, id: `hire-${k}` });
    i.addEventListener("change", season);
    l.append(i);
    $("hires").append(l);
  });
  (await get("/api/releases")).forEach((r) => $("candidate").append(new Option(r.label, r.id)));
  $("invest").addEventListener("change", season);
  $("run-check").addEventListener("click", check);
  $("candidate").addEventListener("change", check);
  $("write").addEventListener("click", note);
  $("stem-index").addEventListener("input", stem);
  $("stem-release").addEventListener("change", stem);
  woods(); stem(); check(); season();
}
start();
