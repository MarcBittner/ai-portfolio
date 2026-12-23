const $ = (s) => document.querySelector(s);
const money = (n) => !n ? "$0" : n >= 1e6 ? "$" + (n / 1e6).toFixed(2) + "M" : "$" + Math.round(n / 1000) + "K";
let added = {};
let desk = null;
let selected = null;

function el(tag, attrs = {}, ...kids) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "onclick") node.onclick = v;
    else node.setAttribute(k, v);
  }
  node.append(...kids.filter((k) => k !== null && k !== undefined));
  return node;
}

const tag = (cls, text) => el("span", { class: "tag " + cls }, text);

async function api(path, body) {
  const res = await fetch(path, body ? {
    method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
  } : undefined);
  if (!res.ok) {
    const detail = await res.json().then((j) => j.detail).catch(() => null);
    throw new Error(typeof detail === "string" ? detail : "The request failed. Try again.");
  }
  return res.json();
}

function fail(err) {
  $("#error").hidden = false;
  $("#error").textContent = err.message;
}

async function load() {
  desk = await api("/api/desk", { touches: added });
  $("#error").hidden = true;
  const s = desk.summary;
  $("#headline").textContent =
    `Reps call ${money(s.rep_commit)} commit. The evidence supports ${money(s.evidence_commit)}.`;
  $("#subline").textContent = `${s.overstated} of ${desk.deals.length} deals are staged ahead of their evidence. ` +
    `${s.single_threaded} rest on fewer than two active groups. ${money(s.open)} open, as of ${desk.as_of}. ` +
    "Pick an account.";
  $("#deal-table tbody").replaceChildren(...desk.deals.map((d) => el("tr",
    d.id === selected ? { class: "selected" } : {},
    el("td", {}, el("button", { type: "button", onclick: () => open(d.id) }, d.name)),
    el("td", {}, money(d.amount)),
    el("td", {}, d.rep_stage_label),
    el("td", {}, tag(d.overstated ? "bad" : "ok", d.evidence_stage_label)),
    ...Object.values(d.coverage).map((c) => el("td", {}, tag(c.state, c.state))),
  )));
  detail();
}

function open(id) {
  selected = id;
  load().then(() => $("#detail").scrollIntoView({ behavior: "smooth" })).catch(fail);
}

function draftCard(m) {
  return el("div", { class: "card" },
    el("h4", {}, `${m.person}, ${m.title} `, tag(m.state, m.state)),
    m.draft ? el("div", {},
      el("div", {}, `Quotes: ${m.draft.cites.source}, ${m.draft.cites.date}`),
      el("pre", {}, `Subject: ${m.draft.subject}\n\n${m.draft.body}`),
    ) : el("p", {}, m.note));
}

function form(deal) {
  const person = el("select", { id: "f-person" },
    ...deal.people.map((p) => el("option", { value: p.id }, `${p.name} (${p.title})`)));
  const kind = el("select", { id: "f-kind" },
    ...["call", "meeting", "workshop", "proof of value", "email reply"].map((k) => el("option", {}, k)));
  const shows = el("select", { id: "f-shows" }, el("option", { value: "" }, "Contact only"),
    ...Object.entries(desk.shows).map(([k, v]) => el("option", { value: k }, v)));
  const note = el("input", { id: "f-note", maxlength: "300", placeholder: "What was said" });
  const f = el("form", {},
    el("label", {}, "Person", person), el("label", {}, "Activity", kind),
    el("label", {}, "What it shows", shows), el("label", {}, "Note", note),
    el("button", { type: "submit" }, "Add activity"));
  f.onsubmit = (event) => {
    event.preventDefault();
    const touch = { date: desk.as_of, person: person.value, kind: kind.value, note: note.value,
      shows: shows.value ? [shows.value] : [] };
    const before = added[deal.id] || [];
    added[deal.id] = [...before, touch];
    load().catch((err) => { added[deal.id] = before; fail(err); });
  };
  return f;
}

function detail() {
  const d = desk.deals.find((x) => x.id === selected);
  if (!d) return $("#detail").replaceChildren();
  const person = Object.fromEntries(d.people.map((p) => [p.id, p]));
  $("#detail").replaceChildren(
    el("h2", {}, `${d.name}, ${d.industry}`),
    el("p", {}, `Rep says ${d.rep_stage_label}. Evidence says ${d.evidence_stage_label}.`),
    el("h3", {}, "Exit criteria"),
    el("div", { class: "cards" }, ...d.ladder.map((s) => el("div", { class: "card" }, el("h4", {}, s.label),
      el("ul", {}, ...s.criteria.map((c) => el("li", {}, tag(c.met ? "ok" : "bad", c.met ? "met" : "missing"),
        " " + c.text)))))),
    el("h3", {}, "Log an activity"), form(d),
    el("h3", {}, "Threads to open next"),
    d.moves.length ? el("div", { class: "cards" }, ...d.moves.map(draftCard))
      : el("p", {}, "All four groups were active in the last 30 days."),
    el("h3", {}, "Governance questions to be ready for"),
    el("div", { class: "cards" }, ...d.systems.map((s) => el("div", { class: "card" },
      el("h4", {}, s.name), el("p", {}, `${s.does}. Owner: ${s.owner || "none named"}.`),
      ...s.questions.map((q) => el("div", {}, el("strong", {}, q.topic), ": " + q.gap,
        el("ul", {}, el("li", {}, "Engineer: " + q.engineer), el("li", {}, "Chief AI Officer: " + q.executive))))))),
    el("h3", {}, "Activity"),
    el("div", { class: "scroll" }, el("table", {},
      el("thead", {}, el("tr", {}, ...["Date", "Person", "Activity", "Note"].map((h) => el("th", {}, h)))),
      el("tbody", {}, ...[...d.touches].reverse().map((t) => el("tr", {},
        el("td", {}, t.date), el("td", {}, person[t.person].name), el("td", {}, t.kind), el("td", {}, t.note)))))),
  );
}

async function prospects() {
  const list = await api("/api/prospects");
  $("#prospects").replaceChildren(
    el("h2", {}, "Which new account to open first"),
    el("p", {}, "Scored from dated public signals. Older than 30 days counts for a third."),
    el("div", { class: "cards" }, ...list.map((a) => el("div", { class: "card" },
      el("h4", {}, `${a.name}, ${a.industry} `, tag("ok", `score ${a.score}`)),
      el("ul", {}, ...a.signals.map((s) => el("li", {},
        `+${s.points} ${s.source}, ${s.age} days ago, ${s.group}: ${s.text}`))),
      el("strong", {}, "Opening note to " + a.opener.to), el("pre", {}, a.opener.body)))));
}

function show(name) {
  for (const n of ["deals", "prospects"]) {
    $("#" + n).hidden = n !== name;
    $("#tab-" + n).classList.toggle("on", n === name);
  }
}

$("#tab-deals").onclick = () => show("deals");
$("#tab-prospects").onclick = () => { show("prospects"); prospects().catch(fail); };
$("#reset").onclick = () => { added = {}; selected = null; show("deals"); load().catch(fail); };
load().catch(fail);
