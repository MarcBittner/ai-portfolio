const $ = (id) => document.getElementById(id);
const money = (n) => "$" + Math.round(n).toLocaleString("en-US");
const passed = new Set();
const queued = new Set();
let current = null;
let draftSeq = 0;

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

async function loadWeek() {
  const capacity = $("capacity").value;
  $("capacityValue").textContent = capacity;
  const res = await fetch(`/api/week?capacity=${capacity}&passed=${[...passed].join(",")}`);
  if (!res.ok) { $("weekNote").textContent = "Could not load the list. Reload the page."; return; }
  const w = await res.json();
  $("weekNote").textContent = `Week ${w.week}. Ranked by yearly value × how many extra meetings letters have produced for that kind of account. ${w.waiting} more wait for next week.`;
  $("send").replaceChildren(...w.send.map(row));
  $("holdSummary").textContent = `${w.holdBack.length} held back on purpose, to compare against (about ${w.holdOutPercent}%)`;
  $("hold").replaceChildren(...w.holdBack.map((p) => el("li", `${p.company}: ${p.playName}`)));
  $("blockedSummary").textContent = `${w.blocked.length} left out, with the reason`;
  $("blocked").replaceChildren(...w.blocked.map((b) => el("li", `${b.company}: ${b.reason}`)));
}

function row(p) {
  const tr = el("tr");
  const name = el("td");
  name.append(el("b", p.company), el("div", `${p.firstName}, ${p.role} · rep ${p.rep}`, "small"));
  const why = el("td");
  why.append(el("span", p.playName), el("div", p.fact, "small"));
  const actions = el("td", undefined, "actions");
  if (queued.has(p.id)) actions.append(el("span", "Queued ✓", "ok"));
  const write = el("button", "Write letter");
  write.onclick = () => openLetter(p);
  const pass = el("button", "Pass", "quiet");
  pass.onclick = () => { passed.add(p.id); loadWeek(); };
  actions.append(write, pass);
  tr.append(name, why, el("td", money(p.annualValue), "num"), el("td", money(p.expectedAdded), "num"), actions);
  return tr;
}

async function openLetter(p) {
  const seq = ++draftSeq;
  current = p;
  $("letterHint").hidden = true;
  $("letter").hidden = false;
  $("who").textContent = `To ${p.firstName} at ${p.company}`;
  $("fact").textContent = `On file: ${p.fact}`;
  $("source").textContent = "writing… (a small free model, can take up to 45 seconds)";
  $("text").value = "";
  $("verdict").replaceChildren();
  $("rejectedBox").hidden = true;
  $("approve").disabled = $("breakIt").disabled = true;
  $("letterSection").scrollIntoView({ behavior: "smooth" });
  let draft;
  try {
    const res = await fetch(`/api/draft/${p.id}`, { method: "POST" });
    if (!res.ok) throw new Error(res.status === 429 ? "Too many drafts this minute. Try again shortly." : "Could not write the letter.");
    draft = await res.json();
  } catch (e) {
    if (seq === draftSeq) $("source").textContent = e.message;
    return;
  }
  if (seq !== draftSeq) return;
  $("source").textContent = draft.source;
  $("text").value = draft.text;
  count();
  $("approve").disabled = $("breakIt").disabled = false;
  if (draft.rejected) {
    $("rejectedBox").hidden = false;
    $("rejected").textContent = draft.rejected + "\n\nThrown out because:\n" + draft.rejectedFor.map((x) => `- ${x.rule}: ${x.detail}`).join("\n");
  }
}

function count() { $("count").textContent = $("text").value.trim().length; }

$("text").oninput = () => { count(); $("verdict").replaceChildren(); };

$("breakIt").onclick = () => {
  $("text").value += "\n\nP.S. I noticed you viewed our quote. I can guarantee 30% off this week.";
  count();
  $("verdict").replaceChildren();
};

$("approve").onclick = async () => {
  const p = current;
  const res = await fetch(`/api/approve/${p.id}`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ text: $("text").value }),
  });
  if (!res.ok) { $("verdict").replaceChildren(el("p", "Could not check the letter.", "bad")); return; }
  const out = await res.json();
  if (out.queued) {
    queued.add(p.id);
    $("verdict").replaceChildren(el("p", "Passed every check. Queued for the pen.", "ok"));
    loadWeek();
  } else {
    const list = el("ul");
    list.append(...out.problems.map((x) => el("li", `${x.rule}: ${x.detail}`)));
    $("verdict").replaceChildren(el("p", "Not sent. Fix these first:", "bad"), list);
  }
};

async function loadResults() {
  const res = await fetch("/api/results");
  if (!res.ok) return;
  const pts = (x) => (x * 100).toFixed(1);
  $("results").replaceChildren(...(await res.json()).map((r) => {
    const tr = el("tr");
    tr.append(
      el("td", r.name),
      el("td", `${pts(r.mailedRate)} (${r.mailed} accounts)`, "num"),
      el("td", `${pts(r.heldRate)} (${r.held} accounts)`, "num"),
      el("td", `${pts(r.lift)} (${pts(r.low)} to ${pts(r.high)})`, "num"),
      el("td", r.verdict, r.low > 0 ? "ok" : ""),
    );
    return tr;
  }));
}

$("capacity").oninput = loadWeek;
loadWeek();
loadResults();
