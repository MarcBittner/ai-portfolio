const $ = (id) => document.getElementById(id);
const words = { ship: "Ship", canary: "Small group first", hold: "Hold" };
const state = {};
let board = [];
let current = null;

function el(tag, text, cls) {
  const n = document.createElement(tag);
  if (text !== undefined) n.textContent = text;
  if (cls) n.className = cls;
  return n;
}
const pill = (v) => el("span", words[v], "pill " + v);

function drawBoard() {
  const body = document.querySelector("#board tbody");
  body.replaceChildren();
  for (const r of board) {
    const tr = el("tr", undefined, r.id === current ? "on" : "");
    const name = el("td");
    const open = el("button", `${r.service} ${r.version}`);
    open.type = "button";
    open.onclick = () => show(r.id);
    name.append(open, el("small", r.summary));
    tr.append(name);
    for (const area of ["uptime", "supply", "agent"]) {
      const td = el("td");
      td.append(pill(r.areas[area]));
      tr.append(td);
    }
    const last = el("td");
    last.append(pill(r.verdict));
    tr.append(last);
    body.append(tr);
  }
}

function list(id, items) {
  $(id).replaceChildren(...items.map((t) => el("li", t)));
}

function exceptionForm(finding) {
  const form = el("form");
  const field = (label, name, type, cls) => {
    const l = el("label", label, cls);
    const i = el("input");
    i.name = name;
    i.type = type;
    i.required = true;
    l.append(i);
    form.append(l);
    return i;
  };
  field("Approver", "approver", "text");
  field("Reason", "reason", "text");
  field("Days", "days", "number", "days").value = 7;
  form.append(el("button", "Record exception"));
  form.onsubmit = (e) => {
    e.preventDefault();
    const d = new FormData(form);
    apply({ exception: { finding, approver: d.get("approver"), reason: d.get("reason"), days: Number(d.get("days")) } });
  };
  return form;
}

function drawDetail(r) {
  $("detail").hidden = false;
  $("title").replaceChildren(`${r.service} ${r.version} `, pill(r.verdict));
  $("summary").textContent = r.summary;
  $("promise").textContent = `The promise: ${r.promise}, ${r.budget.target}% of the time.`;
  list("customers", r.customers);
  const b = r.budget;
  $("budget").textContent = `${b.usedMinutes} of ${b.allowedMinutes} bad minutes used. ${b.remainingPercent}% left. Last hour burn rate ${b.burnRate}x.`;
  const bar = $("bar");
  bar.style.width = Math.max(0, Math.min(100, b.remainingPercent)) + "%";
  bar.className = b.remainingPercent <= 0 || b.burnRate >= 14.4 ? "hold" : b.remainingPercent < 25 ? "canary" : "ship";
  list("changes", r.changes.map((c) => `${c.name} ${c.previous ? c.previous + " to " : ""}${c.version}`));
  const box = $("findings");
  box.replaceChildren();
  if (!r.findings.length) box.append(el("p", "Nothing blocks this release. Signature, file digest and builder all check out."));
  for (const f of r.findings) {
    const d = el("div", undefined, "finding" + (f.level === "canary" || f.waived ? " canary-edge" : ""));
    d.append(el("strong", f.title), el("p", f.detail));
    if (f.waived) d.append(el("p", `Excepted by ${f.waived.approver} for ${f.waived.days} days: ${f.waived.reason}`));
    else {
      if (f.fix) {
        const btn = el("button", f.fixLabel);
        btn.type = "button";
        btn.onclick = () => apply({ fix: f.fix });
        d.append(btn);
      }
      if (f.level === "hold" && f.id !== "digest" && f.id !== "builder") d.append(exceptionForm(f.id));
    }
    box.append(d);
  }
  $("record").textContent = r.record;
}

async function evaluate(id, req) {
  const res = await fetch("api/evaluate", { method: "POST", body: JSON.stringify({ release: id, ...req }) });
  const body = await res.json();
  if (!res.ok) throw new Error(body.error);
  return body;
}

async function apply({ fix, exception }) {
  const id = current;
  const old = state[id] || { fixes: [], exceptions: [] };
  const next = {
    fixes: fix ? [...old.fixes, fix] : old.fixes,
    exceptions: exception ? [...old.exceptions, exception] : old.exceptions,
  };
  try {
    const r = await evaluate(id, next);
    state[id] = next;
    board = board.map((b) => (b.id === id ? r : b));
    $("error").textContent = "";
    drawBoard();
    drawDetail(r);
  } catch (e) {
    $("error").textContent = e.message;
    $("error").scrollIntoView({ block: "center" });
  }
}

function show(id) {
  current = id;
  $("error").textContent = "";
  drawBoard();
  drawDetail(board.find((r) => r.id === id));
}

$("tamper").onclick = () => apply({ fix: "tamper" });
$("reset").onclick = async () => {
  const id = current;
  delete state[id];
  const r = await evaluate(id, {});
  board = board.map((b) => (b.id === id ? r : b));
  show(id);
};

fetch("api/releases").then((r) => r.json()).then((d) => {
  board = d;
  drawBoard();
});
