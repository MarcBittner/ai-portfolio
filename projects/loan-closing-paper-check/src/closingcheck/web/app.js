"use strict";
const $ = (id) => document.getElementById(id);
let state = null;
let papers = null;
const open = new Set();

function el(tag, props = {}, ...children) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children.filter((c) => c !== null && c !== undefined));
  return node;
}

async function call(path, body) {
  const options = body === undefined ? {} : { method: "POST", body: JSON.stringify(body) };
  let response, data;
  try {
    response = await fetch(path, options);
    data = await response.json();
  } catch {
    throw new Error("The server did not answer. Try again.");
  }
  if (!response.ok) throw new Error(data.error);
  return data;
}

async function act(path, body) {
  $("error").hidden = true;
  try {
    state = await call(path, body);
    if (state.checked && !papers) papers = await call("/api/papers");
    render();
    return true;
  } catch (failure) {
    $("error").textContent = failure.message;
    $("error").hidden = false;
    try { state = await call("/api/state"); render(); } catch { /* the message above stands */ }
    return false;
  }
}

function pageView(ref) {
  const paper = papers[ref.doc];
  const text = paper.pages[ref.page - 1];
  const at = text.indexOf(ref.quote);
  const body = el("div", {}, text.slice(0, at), el("mark", { textContent: ref.quote }), text.slice(at + ref.quote.length));
  return el("div", { className: "page" }, el("h3", { textContent: `${paper.name}, page ${ref.page}` }), body);
}

function itemView(item) {
  const shown = open.has(item.key);
  const show = el("button", { className: "quiet", textContent: shown ? "Hide the pages" : "Show the pages" });
  show.setAttribute("aria-expanded", shown);
  show.onclick = () => { shown ? open.delete(item.key) : open.add(item.key); render(); };
  const strike = el("button", { className: "quiet", textContent: item.out ? "Put back" : "Leave out" });
  strike.onclick = () => act("/api/strike", { key: item.key, out: !item.out });
  const meta = item.asked ? `In this choice the question goes out on ${item.asked}.` : null;
  const node = el("li", {}, el("div", { textContent: `${item.sentence} (From: ${item.source}.)` }),
    meta && el("div", { className: "meta", textContent: meta }), el("div", { className: "row" }, show, strike));
  node.dataset.key = item.key;
  if (shown) {
    const pages = item.refs.map(pageView);
    if (pages.length < 2) {
      pages.push(el("div", { className: "page none" }, el("h3", { textContent: item.name }), el("div", { textContent: "No paper in the folder." })));
    }
    node.append(el("div", { className: "pages" }, ...pages));
  }
  return node;
}

function render() {
  $("papers").textContent = state.paper_count;
  $("results").hidden = !state.checked;
  $("check").disabled = state.checked;
  $("check").textContent = state.checked ? "Papers checked. Reset to run again" : "Check the papers";
  if (!state.checked) return;

  $("headline").textContent = `${state.count} ${state.count === 1 ? "thing" : "things"} to ask for. Expected closing: ${state.closing}.`;
  $("planned").textContent = `Planned closing: ${state.planned}. Read: the term sheet and ${state.paper_count} papers, ${state.page_count} pages in all.`;

  const box = $("choices");
  box.querySelectorAll("label").forEach((n) => n.remove());
  for (const [key, label] of Object.entries(state.choices)) {
    const input = el("input", { type: "radio", name: "when", value: key, checked: key === state.choice });
    input.onchange = () => act("/api/choice", { choice: key });
    box.append(el("label", {}, input, el("span", { textContent: `${key}. ${label}` })));
  }
  const now = state.figures[state.choice], a = state.figures.A;
  $("days").textContent = now.days;
  $("nothing").textContent = now.for_nothing;
  $("days-a").textContent = state.choice === "A" ? "How the past deals ran" : `A, as the past deals ran: ${a.days}`;
  $("nothing-a").textContent = state.choice === "A" ? `Out of ${now.questions} questions asked` : `Out of ${now.questions} asked. A, as the past deals ran: ${a.for_nothing}`;
  $("verdict").textContent = state.verdict;
  $("c-note").textContent = state.choice === "C" && state.figures.B.days === now.days
    ? `C closes earlier than B on ${state.earlier_with_c} of the ${state.deals} deals; the middle deal does not move.` : "";

  const head = state.request.text.split("\n1. ")[0].split("\n");
  $("head").replaceChildren(...head.map((line) => el("div", { textContent: line })));
  $("items").replaceChildren(...state.items.filter((i) => !i.out).map(itemView));
  $("head").hidden = $("thanks").hidden = state.count === 0;
  const out = state.items.filter((i) => i.out);
  $("left-out").replaceChildren(...(out.length ? [
    el("p", { className: "small", textContent: "Left out by you. Not in the request; the closing day still counts them." }),
    el("ul", {}, ...out.map(itemView))] : []));

  const unread = $("unread");
  unread.hidden = state.unread.length === 0;
  unread.querySelector("summary").textContent = `For a person: ${state.unread.length} answers could not be read`;
  unread.querySelector("ul").replaceChildren(...state.unread.map((t) => el("li", { textContent: t })));

  $("strip").replaceChildren(...state.strip.steps.map((s, n) => el("li", { className: s.holds ? "holds" : "" },
    el("span", { textContent: `${n + 1}. ${s.name}${s.holds ? " (holds the closing)" : ""}` }),
    el("b", { textContent: `${s.days} days` }))));
  $("strip-note").replaceChildren(...state.strip.note.map((t) => el("p", { textContent: t })));

  const button = $("approve");
  button.textContent = `Approve this request as ${state.lead}`;
  button.disabled = Boolean(state.approval) || state.count === 0;
  $("approved").textContent = state.approval ? `Approved by ${state.approval.by}. Saved, not mailed.`
    : state.count === 0 ? "Nothing is left to ask for, so there is nothing to approve."
    : state.approval_lapsed ? "The text changed after your approval. Read it and approve again."
    : "Approval belongs to exactly this text. It is saved, not mailed.";
}

function table(headings, rows) {
  return el("div", { className: "scroll" }, el("table", {},
    el("thead", {}, el("tr", {}, ...headings.map((h) => el("th", { textContent: h })))),
    el("tbody", {}, ...rows.map((r) => el("tr", {}, ...r.map((c) => el("td", { textContent: c })))))));
}

let measured = false;
async function loadMeasure() {
  if (measured) return;
  measured = true;
  try {
    const m = await call("/api/measure");
    $("assumed").replaceChildren(...m.assumed.map(([what, why]) => el("li", {}, what, el("div", { className: "meta", textContent: why }))));
    if (!m.rows) return;
    $("measure-body").replaceChildren(
      el("p", { textContent: `${m.folders} made-up folders with known faults, read by fixed text patterns, not by the recorded answers. A missed fault costs days at the end; a needless question costs the client's patience, so there is no single score.` }),
      table(["Kind of fault", "Real faults", "Missed", "Of those, sent to a person", "Needless questions", "Missed by only looking whether the paper is there"],
        m.rows.map((r) => [r.name, r.faults, r.missed, r.told, r.needless, r.presence_missed])),
      el("p", { className: "small", textContent: `Only looking whether the paper is there asks ${m.presence_needless} needless questions.` }));
  } catch (failure) {
    measured = false;
    $("measure-body").textContent = failure.message;
  }
}

const TOUR = [
  ["Step 1 of 4. Check the signed terms against every paper.", "Check the papers", async () => act("/api/check", {})],
  ["Step 2 of 4. The term sheet says 50 megawatts. Open the item to see what the grid owner now allows.", "Open the 40 against 50 item", async () => {
    open.add("grid:grid-amendment");
    render();
    document.querySelector('[data-key="grid:grid-amendment"]')?.scrollIntoView({ block: "start" });
    return true;
  }],
  ["Step 3 of 4. Ask everything at once and watch both figures move.", "Choose B", async () => {
    const done = await act("/api/choice", { choice: "B" });
    $("when").scrollIntoView();
    return done;
  }],
  ["Step 4 of 4. Approve exactly this text. It is saved, not mailed.", "Approve and close the tour", async () => {
    const done = await act("/api/approve", { text_id: state.request.id });
    $("approval").scrollIntoView({ block: "center" });
    return done;
  }],
];
let step = -1;

function showStep(n) {
  step = n;
  const on = n >= 0 && n < TOUR.length;
  $("tour").hidden = !on;
  document.body.classList.toggle("touring", on);
  if (!on) return;
  $("tour-text").textContent = TOUR[n][0];
  $("tour-next").textContent = TOUR[n][1];
}

$("check").onclick = () => act("/api/check", {});
$("reset").onclick = () => { open.clear(); showStep(-1); act("/api/reset", {}); window.scrollTo(0, 0); };
$("tour-start").onclick = async () => { open.clear(); if (await act("/api/reset", {})) showStep(0); };
$("tour-close").onclick = () => showStep(-1);
$("tour-next").onclick = async () => {
  const n = step;
  $("tour-next").disabled = true;
  if ((await TOUR[n][2]()) && step === n) showStep(n + 1);
  $("tour-next").disabled = false;
};
$("approve").onclick = () => act("/api/approve", { text_id: state.request.id });
$("measure").ontoggle = () => { if ($("measure").open) loadMeasure(); };
$("when").querySelector("details").ontoggle = loadMeasure;

act("/api/state");
