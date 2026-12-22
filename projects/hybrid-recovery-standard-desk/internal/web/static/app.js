const $ = (id) => document.getElementById(id);
const fixes = new Set();
let latest;

function cell(tag, content, cls) {
  const el = document.createElement(tag);
  if (cls) el.className = cls;
  el.append(content);
  return el;
}

function table(id, heads, rows) {
  const head = document.createElement("tr");
  head.append(...heads.map((h) => cell("th", h)));
  $(id).replaceChildren(head, ...rows);
}

function row(cells, cls) {
  const tr = cell("tr", "", cls);
  tr.append(...cells.map((c) => (c instanceof HTMLTableCellElement ? c : cell("td", c))));
  return tr;
}

function dur(m) {
  if (m === 0) return "none";
  if (m >= 1440 && m % 1440 === 0) return `${m / 1440} d`;
  return m >= 60 ? `${Math.floor(m / 60)} h${m % 60 ? ` ${m % 60} min` : ""}` : `${m} min`;
}

async function post(url, body) {
  const res = await fetch(url, { method: "POST", body });
  const data = await res.json();
  if (!res.ok) throw new Error(data.error);
  return data;
}

async function evaluate() {
  latest = await post("/api/evaluate", JSON.stringify({ fixes: [...fixes], lost: $("lost").value }));
  const met = latest.drill.filter((r) => r.meets).length;
  const open = latest.findings.filter((f) => !f.closed);
  $("summary").textContent = `${met} of ${latest.drill.length} services meet their recovery target. ${open.length} gaps open, about ${open.reduce((n, f) => n + f.days, 0)} engineer days.`;
  $("summary").className = met === latest.drill.length ? "good" : "bad";
  table("drill", ["Service", "Tier", "Down for (limit)", "Data lost (limit)", "Result", "Because"],
    latest.drill.map((r) => row([
      r.service, r.tier,
      `${r.downMinutes < 0 ? "until the site returns" : dur(r.downMinutes)} (${dur(r.rtoMinutes)})`,
      `${dur(r.lostMinutes)} (${dur(r.rpoMinutes)})`,
      cell("td", r.meets ? "Meets" : "Misses", r.meets ? "good" : "bad"),
      r.why,
    ])));
  table("findings", ["Fix", "Risk", "Gap", "Action", "Days", "Services behind it"],
    latest.findings.map((f) => {
      const box = document.createElement("input");
      box.type = "checkbox";
      box.checked = f.closed;
      box.setAttribute("aria-label", `Fix: ${f.gap}`);
      box.onchange = () => { box.checked ? fixes.add(f.id) : fixes.delete(f.id); evaluate(); };
      return row([box, f.priority, f.gap, f.fix, f.days, f.affects.join(", ")], f.closed ? "closed" : "");
    }));
  table("standard", ["Tier", "Back within", "Data lost at most", "Restore test every", "Zones", "Second region"],
    latest.standard.map((t) => row([t.tier, dur(t.rtoMinutes), dur(t.rpoMinutes), `${t.testEveryDays} days`, t.zones ? "required" : "optional", t.secondSite ? "required" : "optional"])));
}

async function loadSample() {
  $("plan").value = await (await fetch("plan.json")).text();
}

$("lost").onchange = evaluate;
$("top3").onclick = () => { latest.findings.filter((f) => !f.closed).slice(0, 3).forEach((f) => fixes.add(f.id)); evaluate(); };
$("all").onclick = () => { latest.findings.forEach((f) => fixes.add(f.id)); evaluate(); };
$("reset").onclick = () => { fixes.clear(); $("lost").value = "eastus2"; evaluate(); };
$("sample").onclick = loadSample;
$("check").onclick = async () => {
  $("violations").replaceChildren();
  try {
    const r = await post("/api/plan", $("plan").value);
    $("verdict").textContent = r.violations.length ? `Blocked: ${r.violations.length} violations, ${r.checked} resources checked.` : `Passes: ${r.checked} resources checked.`;
    $("verdict").className = r.violations.length ? "bad" : "good";
    if (r.violations.length) table("violations", ["Resource", "Rule", "What to change"], r.violations.map((v) => row([v.address, v.rule, v.message])));
  } catch (e) {
    $("verdict").textContent = e.message;
    $("verdict").className = "bad";
  }
};

loadSample();
evaluate();
