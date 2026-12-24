const $ = id => document.getElementById(id);
const el = (tag, text, cls) => { const e = document.createElement(tag); if (text !== undefined) e.textContent = text; if (cls) e.className = cls; return e; };
const money = n => "$" + Math.round(n).toLocaleString("en-US");
const FIELDS = [
  ["users", "People using it"], ["questions_per_user_day", "Requests per person per day"],
  ["pages_per_month", "Document pages per month"], ["documents_gb", "Content to search, GB"],
  ["m365_share", "Staff with Microsoft 365 Copilot, %"],
  ["system", "System it connects to", ["Business Central", "SharePoint", "On-premises ERP"]],
  ["data", "Data", ["internal", "personal", "financial"]],
  ["writes", "What it writes", ["none", "drafts", "posts"]],
  ["audience", "Who uses it", ["staff", "customers"]],
  ["residency", "Data residency", ["EU", "any"]],
];
let cases = [], current, prices = {}, seq = 0;

async function post(url, body) {
  const r = await fetch(url, {method: "POST", headers: {"content-type": "application/json"}, body: JSON.stringify(body)});
  const d = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(typeof d.detail === "string" ? d.detail : "Check the inputs and try again.");
  return d;
}
const body = () => ({case: current, prices, small_share: $("share").value / 100});

async function assess() {
  const mine = ++seq;
  $("explanation").hidden = true;
  let r;
  try { r = await post("api/assess", body()); } catch (e) { $("verdict").textContent = e.message; return; }
  if (mine !== seq) return;
  const level = r.verdict === "Feasible" ? "ok" : r.verdict === "Hand to a specialist" ? "stop" : "condition";
  $("verdict").textContent = r.verdict;
  $("verdict").className = "v-" + level;
  const best = r.options.find(o => o.name === r.recommended);
  $("design").textContent = best.name;
  $("money").textContent = money(best.monthly) + " a month";
  $("year").textContent = money(best.yearly) + " a year, before build work";
  $("checks").replaceChildren(...r.checks.map(c => {
    const li = el("li", undefined, c.level);
    li.append(el("b", c.area + ": "), c.text);
    return li;
  }));
  const head = el("tr");
  head.append(...["Design", "Per month", "What makes up the figure"].map(t => el("th", t)));
  $("options").replaceChildren(head, ...r.options.map(o => {
    const tr = el("tr", undefined, o.name === r.recommended ? "best" : "");
    const name = el("td"); name.append(el("b", o.name), el("small", o.fits ? o.why : "Does not fit this job. " + o.why));
    const lines = el("td");
    o.lines.forEach(l => { const d = el("div", `${l.name}: ${money(l.usd)}`); d.append(el("small", `${l.kind}. ${l.how}`)); lines.append(d); });
    tr.append(name, el("td", money(o.monthly)), lines);
    return tr;
  }));
  const c = r.capacity;
  $("capacity").textContent = `Peak of about ${c.peak_tokens_per_minute.toLocaleString("en-US")} tokens a minute. ` +
    `Pay as you go tokens: ${money(c.payg_tokens_usd)} a month. Smallest provisioned commitment: ${money(c.provisioned_floor_usd)} a month. ${c.advice}`;
  $("handoverBox").hidden = !r.handover;
  $("handover").textContent = r.handover;
  $("copy").textContent = "Copy handover note";
}

function pick(c) {
  current = {...c}; delete current.id;
  $("ask").textContent = "Partner asks: " + c.ask;
  document.querySelectorAll("#cases button").forEach(b => b.classList.toggle("on", b.dataset.id === c.id));
  $("form").replaceChildren(...FIELDS.map(([key, label, choices]) => {
    const wrap = el("label", label);
    const input = el(choices ? "select" : "input");
    if (choices) input.append(...choices.map(v => el("option", v)));
    else { input.type = "number"; input.min = key === "users" ? 1 : 0; }
    input.value = current[key]; input.name = key;
    input.onchange = () => { current[key] = choices ? input.value : Math.round(Number(input.value) || 0); assess(); };
    wrap.append(input);
    return wrap;
  }));
  assess();
}

$("form").onsubmit = e => e.preventDefault();
$("share").oninput = () => { $("shareValue").textContent = $("share").value + "%"; assess(); };
$("explain").onclick = async () => {
  const box = $("explanation"); box.hidden = false; box.textContent = "Drafting...";
  const mine = seq;
  try {
    const d = await post("api/explain", {...body(), audience: $("audience").value});
    if (mine === seq) box.replaceChildren(el("p", d.text), el("small", `${d.source}. ${d.checked}.`));
  } catch (e) { box.textContent = e.message; }
};
$("copy").onclick = async () => {
  try { await navigator.clipboard.writeText($("handover").textContent); $("copy").textContent = "Copied"; }
  catch { getSelection().selectAllChildren($("handover")); }
};
document.querySelectorAll("nav button").forEach(b => b.onclick = () => {
  document.querySelectorAll("nav button").forEach(x => x.classList.toggle("on", x === b));
  $("assess").hidden = b.dataset.tab !== "assess";
  $("askTab").hidden = b.dataset.tab !== "ask";
});
async function ask(e) {
  e?.preventDefault();
  const box = $("answer"); box.hidden = false; box.textContent = "Searching the notes...";
  $("sources").replaceChildren();
  try {
    const d = await post("api/ask", {question: $("question").value});
    box.replaceChildren(el("p", d.text), el("small", `${d.source}. ${d.checked}.`));
    $("sources").replaceChildren(...d.notes.map(n => { const li = el("li"); li.value = n.id; li.append(el("b", n.title + ". "), n.text); return li; }));
  } catch (err) { box.textContent = err.message; }
}
$("askForm").onsubmit = ask;
$("examples").append(...["When is Copilot Studio enough?", "How are Copilot Credits bought?", "Can we move a mainframe to quantum computers?"].map(q => {
  const b = el("button", q); b.type = "button"; b.onclick = () => { $("question").value = q; ask(); }; return b;
}));

fetch("api/start").then(r => r.json()).then(d => {
  cases = d.cases;
  $("cases").append(...cases.map(c => { const b = el("button", c.title); b.dataset.id = c.id; b.onclick = () => pick(c); return b; }));
  const table = $("prices");
  d.prices.forEach(p => {
    const tr = el("tr"), input = el("input");
    input.type = "number"; input.min = 0; input.step = "any"; input.value = p.value; input.setAttribute("aria-label", p.label);
    input.onchange = () => { prices[p.key] = Number(input.value) || 0; assess(); };
    const cell = el("td"); cell.append(input);
    tr.append(el("td", p.label), cell); table.append(tr);
  });
  pick(cases[0]);
});
