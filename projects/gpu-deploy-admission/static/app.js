const $ = id => document.getElementById(id);
const el = (tag, text, cls) => { const e = document.createElement(tag); if (text !== undefined) e.textContent = text; if (cls) e.className = cls; return e; };
const row = (cells, tag = "td") => { const tr = el("tr"); cells.forEach(c => { const td = el(tag); td.append(c); tr.append(td); }); return tr; };
let samples = [], fixed = "";
const road = {};
const latest = {};
const turn = k => { const n = latest[k] = (latest[k] || 0) + 1; return () => n === latest[k]; };

async function post(path, body) {
  const r = await fetch(path, { method: "POST", body: JSON.stringify(body) });
  const j = await r.json();
  if (!r.ok) throw new Error(j.error);
  return j;
}

async function check() {
  const box = $("verdict"), t = $("findings");
  const current = turn("check");
  try {
    const j = await post("/api/check", { manifest: $("manifest").value, road });
    if (!current()) return;
    t.replaceChildren();
    fixed = j.fixed;
    const open = j.verdict.findings.filter(f => !f.fixedByPlatform);
    const done = j.verdict.findings.length - open.length;
    box.className = "banner " + (j.verdict.allowed ? "good" : "bad");
    box.textContent = j.verdict.allowed
      ? "ADMITTED" + (done ? `: the platform fixed ${done} thing${done > 1 ? "s" : ""} for you` : ": nothing to change")
      : `REJECTED: ${open.length} thing${open.length > 1 ? "s" : ""} to fix`;
    if (!j.verdict.findings.length) return;
    t.append(row(["Rule", "What is wrong, and the fix"], "th"));
    j.verdict.findings.forEach(f => {
      const why = el("div", f.why); why.append(el("div", f.where)); why.lastChild.style.color = "#667";
      why.append(el("div", f.fixedByPlatform ? "Done by the platform" : "Fix: " + f.fix, "fix"));
      t.append(row([el("code", f.rule), why]));
    });
  } catch (e) {
    if (!current()) return;
    t.replaceChildren();
    fixed = "";
    box.className = "banner bad";
    box.textContent = "REJECTED: " + e.message;
  }
}

async function fleet() {
  const current = turn("fleet");
  const j = await post("/api/fleet", { road });
  if (!current()) return;
  $("fleet").textContent = `${j.admitted} of ${j.total} deploys admitted. ${j.tookThePathUnchanged} were already right as written.`;
  const t = $("fleettable");
  t.replaceChildren(row(["Requirement", "Teams missed it", "Still rejected", "Platform does this"], "th"));
  j.rules.forEach(r => {
    let box = "Team must fix";
    if (r.paveable) {
      box = el("input"); box.type = "checkbox"; box.checked = r.onRoad; box.setAttribute("aria-label", "Platform does " + r.id);
      box.onchange = () => { road[r.id] = box.checked; refresh(); };
    }
    const name = el("div", r.title); name.append(el("div")); name.lastChild.append(el("code", r.id));
    t.append(row([name, String(r.missed), String(r.blocked), box]));
  });
}

async function attack() {
  const off = $("off").value;
  const current = turn("attack");
  const j = await post("/api/attacks", { road, off: off ? { [off]: true } : {} });
  if (!current()) return;
  const through = j.attacks.filter(a => a.outcome === "got through").length;
  $("attacksum").className = "banner " + (through ? "bad" : "good");
  $("attacksum").textContent = through ? `${through} of ${j.attacks.length} attacks got through` : `0 of ${j.attacks.length} attacks got through`;
  const t = $("attacks");
  t.replaceChildren(row(["Attack", "Result", "Rule"], "th"));
  j.attacks.forEach(a => t.append(row([a.title,
    el("span", a.outcome, "banner " + (a.outcome === "got through" ? "bad" : a.outcome === "refused" ? "good" : "mid")),
    el("code", a.stoppedBy.join(", "))])));
}

let attacked = false;
async function refresh() {
  await fleet();
  if ($("findings").rows.length || fixed) await check();
  if (attacked) await attack();
}

function load() {
  turn("check");
  $("manifest").value = samples.find(s => s.id === $("sample").value).manifest;
  fixed = "";
  $("findings").replaceChildren();
  $("verdict").className = "banner mid";
  $("verdict").textContent = "Press Check deploy.";
}

(async () => {
  const j = await (await fetch("/api/samples")).json();
  samples = j.samples;
  samples.forEach(s => $("sample").append(new Option(s.label, s.id)));
  j.rules.forEach(r => $("off").append(new Option(r.id, r.id)));
  $("sample").onchange = load;
  $("check").onclick = check;
  $("usefix").onclick = () => { if (fixed) { $("manifest").value = fixed; check(); } };
  $("attack").onclick = () => { attacked = true; attack(); };
  $("off").onchange = () => { attacked = true; attack(); };
  load();
  fleet();
})();
