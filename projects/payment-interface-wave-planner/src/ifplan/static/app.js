const $ = (s) => document.querySelector(s);
const form = $("#settings");
let state = null, own = null, asked = 0;

const el = (tag, text, cls) => {
  const e = document.createElement(tag);
  if (text !== undefined) e.textContent = text;
  if (cls) e.className = cls;
  return e;
};

function show(tab) {
  for (const s of document.querySelectorAll("main > section")) s.hidden = s.id !== tab;
  for (const b of $("#tabs").children) b.setAttribute("aria-current", b.dataset.tab === tab);
}

function settings() {
  const f = form.elements;
  const out = Object.fromEntries(["engineers", "seats", "review_weeks", "weeks", "freeze"].map((n) => [n, Number(f[n].value)]));
  return { ...out, edge: f.edge.checked, defer: f.defer.checked };
}

async function run(csv = own) {
  const mine = ++asked;
  $("#verdict").classList.add("busy");
  try {
    const r = await fetch("/api/plan", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ ...settings(), ...(csv ? { csv } : {}) }) });
    const body = await r.json().catch(() => ({}));
    if (mine !== asked) return false;
    if (!r.ok) throw new Error(body.detail || `The server answered ${r.status}.`);
    state = body;
    own = csv;
    $("#error").hidden = true;
    render();
    return true;
  } catch (e) {
    if (mine === asked) {
      $("#error").textContent = e.message;
      $("#error").hidden = false;
      $("#error").scrollIntoView({ block: "nearest" });
    }
    return false;
  } finally {
    if (mine === asked) $("#verdict").classList.remove("busy");
  }
}

function render() {
  const p = state.plan, s = state.settings, missed = p.mandatory - p.in_time;
  const v = $("#verdict");
  v.className = missed ? "bad" : "good";
  v.replaceChildren(
    el("strong", `${p.in_time} of ${p.mandatory} required interfaces are live in time`),
    el("span", missed ? `${missed} miss week ${p.last_release_week}, the last release before the freeze. All work ends in week ${p.finish_week}.` : `All are live by week ${p.last_release_week}, the last release before the freeze.`),
    el("span", `${p.effort_days} build days · ${p.translated} translated at the edge · ${p.review_queue_weeks} interface-weeks spent waiting for a review seat`),
  );
  $("#levers").replaceChildren(...state.levers.map((l) => {
    const li = el("li");
    const b = el("button", "Try it", "quiet");
    b.type = "button";
    b.onclick = () => {
      for (const [k, x] of Object.entries(l.change)) form.elements[k][typeof x === "boolean" ? "checked" : "value"] = x;
      run();
    };
    li.append(el("span", `${l.label[0].toUpperCase()}${l.label.slice(1)}: ${l.gain > 0 ? "+" : ""}${l.gain} in time`), b);
    return li;
  }));
  const size = Math.max(1, Math.ceil(s.weeks / 4));
  const groups = [0, 1, 2, 3].map((q) => ({ name: `Weeks ${q * size + 1} to ${Math.min((q + 1) * size, s.weeks)}`, items: p.items.filter((i) => i.live && i.live > q * size && i.live <= Math.min((q + 1) * size, s.weeks)) }));
  groups.push({ name: `After week ${s.weeks}: past the date`, items: p.items.filter((i) => !i.live || i.live > s.weeks) });
  const most = Math.max(1, ...groups.map((g) => g.items.length));
  $("#waves").replaceChildren(...groups.map((g) => {
    const row = el("div", undefined, "wave");
    const bar = el("div", undefined, "bar");
    for (const [cls, n] of [["need", g.items.filter((i) => i.mandatory && !i.late).length], ["late", g.items.filter((i) => i.late).length], ["other", g.items.filter((i) => !i.mandatory).length]]) {
      const part = el("i", undefined, cls);
      part.style.width = `${(100 * n) / most}%`;
      bar.append(part);
    }
    row.append(el("span", g.name), bar, el("span", `${g.items.length} released, ${g.items.filter((i) => i.late).length} late`));
    return row;
  }));
  $("#standards").replaceChildren(...state.standards.map((st) => {
    const li = el("li");
    li.append(el("strong", `${st.id} ${st.rule}`), el("span", st.breaks.length ? `${st.breaks.length} break it` : "No breaks"));
    const chips = el("div", undefined, "chips");
    for (const id of st.breaks.slice(0, 12)) chips.append(idButton(id));
    if (st.breaks.length > 12) chips.append(el("span", `and ${st.breaks.length - 12} more`));
    li.append(chips);
    return li;
  }));
  $("#bidtext").textContent = state.bid;
  list();
}

function idButton(id) {
  const b = el("button", id, "chip");
  b.onclick = () => detail(id);
  return b;
}

function list() {
  if (!state) return;
  const q = $("#find").value.trim().toLowerCase(), lateOnly = $("#late").checked;
  const items = new Map(state.plan.items.map((i) => [i.id, i]));
  const found = state.interfaces.filter((r) => {
    if (lateOnly && !items.get(r.id)?.late) return false;
    return !q || `${r.id} ${r.source} ${r.target} ${r.message} ${r.style} ${r.platform}`.toLowerCase().includes(q);
  });
  $("#count").textContent = `${found.length} interfaces${found.length > 40 ? ", first 40 shown" : ""}`;
  $("#rows").replaceChildren(...found.slice(0, 40).map((r) => {
    const i = items.get(r.id);
    const li = el("li");
    const b = el("button", undefined, "row");
    b.append(el("strong", `${r.id} ${r.source} → ${r.target}`), el("span", `${r.message} · ${r.style} · ${r.platform}`), el("span", when(i), i?.late ? "tag bad" : "tag"));
    b.onclick = () => detail(r.id);
    li.append(b);
    return li;
  }));
}

const when = (i) => (!i ? "deferred" : !i.live ? "not reached" : `live week ${i.live}${i.late ? ", LATE" : ""}`);

function detail(id) {
  const r = state.interfaces.find((x) => x.id === id), i = state.plan.items.find((x) => x.id === id), d = r.design;
  const dlg = $("#detail");
  const close = el("button", "Close", "quiet");
  close.onclick = () => dlg.close();
  const part = (title, text) => (text ? [el("h3", title), el("p", text)] : []);
  dlg.replaceChildren(
    el("h2", `${r.id} ${r.source} → ${r.target}`),
    el("p", `${r.message} · ${r.style} · ${r.platform} · ${r.effort_days} build days · ${when(i)}`),
    ...part("Needs first", r.depends_on.join(", ")),
    ...part("Target pattern", d.pattern),
    ...part("Why", d.why),
    ...part("Message", d.message_change),
    ...part("The review board will ask", d.objection),
    ...part("Answer", d.answer),
    ...part("Standards it breaks today", d.breaks.join(" ")),
    close,
  );
  if (!$("#tour").hidden && (step === 4 || step === 5)) {
    const next = el("button", "Next: show the bid text");
    next.onclick = () => $("#tour-next").click();
    dlg.append(" ", next);
  }
  if (!dlg.open) dlg.showModal();
  dlg.scrollTop = 0;
}

const change = (values) => {
  for (const [k, x] of Object.entries(values)) form.elements[k][typeof x === "boolean" ? "checked" : "value"] = x;
  return run();
};

const start = () => change({ engineers: 9, seats: 4, review_weeks: 2, weeks: 44, freeze: 6, edge: false, defer: false });

const TOUR = [
  ["Five steps, about two minutes. The bank has 44 weeks, and no releases in the last 6.", "Start", async () => { show("plan"); own = null; await start(); }],
  ["1 of 5. With 9 engineers and 4 security review seats the date is missed. The usual answer is to hire.", "Add 2 engineers", async () => { show("plan"); await change({ engineers: 11 }); }],
  ["2 of 5. Hiring buys almost nothing: finished work waits for review. Ask the bank for review seats instead.", "Go back to 9, take 8 seats", async () => { show("plan"); await change({ engineers: 9, seats: 8 }); }],
  ["3 of 5. Better, still short. Translate at the edge, but only where no consumer loses structured data.", "Translate where safe", async () => { show("plan"); await change({ edge: true }); }],
  ["4 of 5. Now each decision has to survive the review board. Open a payment that calls over REST with no idempotency key.", "Open one interface", async () => {
    show("list");
    const r = state.interfaces.find((x) => x.style === "sync REST" && x.money && !x.idempotent) || state.interfaces[0];
    detail(r.id);
  }],
  ["5 of 5. The same plan, written as the architecture section of a proposal.", "Show the bid text", async () => { $("#detail").close(); show("bid"); }],
  ["End of the tour. Change any number, open any interface, or plan your own list under Your data.", "Run the tour again", null],
];
let step = 0;

function tour() {
  $("#tour-text").textContent = TOUR[step][0];
  $("#tour-next").textContent = TOUR[step][1];
}

$("#tour-next").onclick = async () => {
  if (!TOUR[step][2]) { step = 0; show("plan"); tour(); return; }
  $("#tour-next").disabled = true;
  await TOUR[step][2]();
  $("#tour-next").disabled = false;
  step += 1;
  tour();
};
$("#tour-end").onclick = () => ($("#tour").hidden = true);
$("#tabs").onclick = (e) => e.target.dataset.tab && show(e.target.dataset.tab);
form.onsubmit = (e) => { e.preventDefault(); run(); };
$("#find").oninput = list;
$("#late").onchange = list;
$("#load").onclick = async () => {
  if (!$("#csv").value.trim()) { $("#error").textContent = "Paste a CSV first."; $("#error").hidden = false; return; }
  if (await run($("#csv").value)) show("plan");
};
$("#unload").onclick = async () => { if (await run(null)) show("plan"); };
$("#copy").onclick = async () => {
  try { await navigator.clipboard.writeText(state.bid); $("#copy").textContent = "Copied"; }
  catch { getSelection().selectAllChildren($("#bidtext")); }
};
show("plan");
tour();
run();
