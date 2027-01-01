"use strict";
const $ = (id) => document.getElementById(id);
const PARTS = [["contract", "Contract record"], ["invoices", "Invoices"], ["mailbox", "Shared mailbox"],
  ["folder", "Client folder"]];
const STATUS = { ready: "Ready", waits: "Waits", refused: "Refused" };
let proposals = [], staff = [], last = null;

function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs)) {
    if (key === "onclick") node.addEventListener("click", value);
    else if (value !== false && value !== null) node.setAttribute(key, value);
  }
  node.append(...children.filter((c) => c !== null && c !== false && c !== undefined));
  return node;
}
const day = (iso) => iso ? new Date(iso + "T00:00:00Z").toLocaleDateString("en-US",
  { timeZone: "UTC", year: "numeric", month: "short", day: "numeric" }) : "Not stated";
const money = (s) => "$" + Number(s).toLocaleString("en-US", { minimumFractionDigits: 2 });
const chosen = () => proposals.find((p) => p.id === $("proposal").value);

function showPaper(quote) {
  const text = chosen().text;
  const pre = $("text");
  pre.replaceChildren();
  let at = null;
  if (quote) {
    const words = quote.trim().split(/\s+/).map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
    at = new RegExp(words.join("\\s+")).exec(text);
  }
  if (at) {
    const mark = el("mark", {}, at[0]);
    pre.append(text.slice(0, at.index), mark, text.slice(at.index + at[0].length));
    $("paper").showModal();
    mark.scrollIntoView({ block: "center" });
  } else {
    pre.textContent = text;
    $("paper").showModal();
  }
}
const sourceLink = (q) => el("li", {}, el("button", { class: "link", type: "button", onclick: () => showPaper(q.quote) },
  q.label + ": show the sentence"));
const tag = () => el("span", { class: "tag" }, "changed");
const marked = (key) => last.changed.includes(key);

function row(label, value, key) {
  const hit = key && marked(key);
  return el("tr", { class: hit ? "changed" : null }, el("th", {}, label), el("td", {}, value, hit ? tag() : null));
}
const table = (...rows) => el("div", { class: "box" }, el("table", {}, ...rows));

function commands(list) {
  if (!list.length) return el("p", { class: "small" }, "No command is prepared for this part.");
  const shown = list.map((c) => c.line || c.request + (c.body ? "\n" + JSON.stringify(c.body, null, 2) : ""));
  return el("details", {}, el("summary", {}, `Commands (${list.length}): prepared, not sent: no account is connected`),
    el("pre", {}, shown.join("\n\n")));
}

const BODY = {
  contract(p) {
    return [table(
      row("Service starts", day(p.start), "contract:start"),
      row("Term ends", day(p.end), "contract:end"),
      row("Renews on", p.renewal_date ? `${day(p.renewal_date)} for ${p.renewal_months} months` : "Not stated",
        "contract:renewal_date"),
      row("Last day to give notice that it should not renew", day(p.last_notice_day), "contract:last_notice_day"))];
  },
  invoices(p) {
    if (!p.rows.length) return [];
    const rows = p.rows.map((r) => {
      const hit = marked("invoice:" + r.n);
      const what = r.lines.map((l) => `${l.label} ${money(l.amount)}`).join("; ");
      return el("tr", { class: hit ? "changed" : null }, el("td", {}, String(r.n)),
        el("td", {}, day(r.date), hit ? tag() : null), el("td", {}, what), el("td", { class: "num" }, money(r.amount)));
    });
    const count = p.rows.length + p.later.count;
    const later = p.later.count ? ` (${p.later.count} after the twelfth: ${money(p.later.amount)})` : "";
    return [table(el("tr", {}, el("th", {}, "No."), el("th", {}, "Dated"), el("th", {}, "For"),
      el("th", { class: "num" }, "Amount")), ...rows),
    el("p", { class: marked("invoices") ? "changed" : null },
      el("strong", {}, `${count} invoices add up to ${money(p.total)}${later}. `),
      "That is the contract total worked out from the terms, to the cent.", marked("invoices") ? tag() : null),
    ...p.notes.map((n) => el("p", { class: "small" }, n))];
  },
  mailbox(p) {
    return [table(
      row("Address", p.address),
      row("Person at the client", p.contact || "Not named in the proposal"),
      ...p.people.map((name) => row("May open and read it", name, "mailbox:" + name)))];
  },
  folder(p) {
    const people = Object.entries(p.may_open).map(([name, via]) =>
      row(name, via ? `Passed down from the ${via} folder` : "Given on this folder", "folder:" + name));
    const gone = last.changed.filter((c) => c.startsWith("folder:") && !(c.slice(7) in p.may_open))
      .map((c) => row(c.slice(7), "No longer has access", c));
    const out = [el("p", {}, "Folder: " + p.path + (p.payroll ? ", with a Payroll folder inside" : "")),
      el("p", { class: "small" }, "Access given on a folder also opens every folder inside it. " +
        (p.opened.length ? "This is who the team below could open, and who else would be opened:" : "Who may open it:"))];
    out.push(table(el("tr", {}, el("th", {}, "Person"), el("th", {}, "How")), ...people, ...gone));
    if (p.opened.length) {
      out.push(el("p", {}, el("strong", {}, "The request would also open, for another client:")));
      out.push(table(el("tr", {}, el("th", {}, "Person"), el("th", {}, "Folder")),
        ...p.opened.map((o) => el("tr", {}, el("td", {}, o.person), el("td", {}, o.folder)))));
    }
    return out;
  },
};

function gist(name, p) {
  if (p.status !== "ready") return p.reason.charAt(0).toUpperCase() + p.reason.slice(1);
  if (name === "contract") return `Ends ${day(p.end)}; notice by ${day(p.last_notice_day)}`;
  if (name === "invoices") return `${p.rows.length + p.later.count} invoices, ${money(p.total)} in all`;
  if (name === "mailbox") return `${p.address} for ${p.people.join(" and ")}`;
  return `${Object.keys(p.may_open).length} people may open it`;
}

function render(result) {
  const open = [...document.querySelectorAll(".card[open]")].map((c) => c.dataset.part);
  last = result;
  $("headline").textContent = result.headline;
  $("notes").textContent = result.notes.join(" ") + (result.notes.length ? " What changed is marked in yellow." : "");
  $("cards").replaceChildren(...PARTS.map(([name, title]) => {
    const p = result.parts[name];
    const touched = marked("status:" + name) || result.changed.some((c) => c.startsWith(name === "invoices" ? "invoice" : name));
    const who = p.owner === "You" ? "you" : p.owner;
    const card = el("details", { class: "card " + p.status, "data-part": name },
      el("summary", {}, title, el("span", { class: "chip" }, STATUS[p.status]), touched ? tag() : null,
        el("span", { class: "gist" }, gist(name, p))),
      p.question ? el("p", { class: "ask" }, el("strong", {}, `Question for ${who}: `), p.question) : null,
      ...BODY[name](p),
      p.quotes.length ? el("ul", { class: "plain" }, ...p.quotes.filter((q) => q.quote).map(sourceLink)) : null,
      commands(p.commands));
    card.open = open.includes(name);
    return card;
  }));
  const c = result.count, a = c.assumed;
  $("president").textContent = `For the president: this handoff takes ${c.hand_minutes} minutes a client by hand ` +
    `and about ${c.now_minutes} this way, ${c.saved_percent}% less. The goal is ${c.goal_percent}% more efficiency ` +
    "for the team, and this is one task of it. The minutes are assumed, not measured.";
  $("assumed").replaceChildren(table(
    el("tr", {}, el("th", {}, "Part"), el("th", { class: "num" }, "By hand"), el("th", { class: "num" }, "Check and send")),
    ...PARTS.map(([name, title]) => el("tr", {}, el("td", {}, title), el("td", { class: "num" }, a.hand[name] + " min"),
      el("td", { class: "num" }, a.now[name] + " min")))),
  el("p", { class: "small" }, `Each stopped part adds ${a.answer} minutes for the person who answers. ` +
    "The time by hand has no such minutes added."));
  $("count").textContent = `The same code ran ${c.proposals} made-up signed proposals, ${c.traps} of them with a trap: ` +
    `${c.untouched} set up rightly without a touch, ${c.stopped} rightly stopped with a question, ${c.wrong} wrong.`;
  fillPeople(result.team);
  $("start").value = result.start_date || "";
  $("fee").value = result.monthly_fee || "";
  $("result").hidden = false;
}

function fillPeople(team) {
  const option = (name) => el("option", { value: name }, name);
  $("out").replaceChildren(...team.map(option));
  $("in").replaceChildren(...staff.filter((s) => !team.includes(s)).map(option));
}

async function setUp(change) {
  $("error").hidden = true;
  $("run").disabled = $("apply").disabled = true;
  try {
    const response = await fetch("/api/setup", { method: "POST", headers: { "content-type": "application/json" },
      body: JSON.stringify({ proposal: $("proposal").value, change }) });
    const body = await response.json();
    if (!response.ok) throw new Error(typeof body.detail === "string" ? body.detail : "That value cannot be used.");
    render(body);
  } catch (problem) {
    $("error").textContent = problem.message;
    $("error").hidden = false;
  } finally {
    $("run").disabled = $("apply").disabled = false;
  }
}

function showFact() {
  for (const span of document.querySelectorAll("[data-for]")) span.hidden = span.dataset.for !== $("fact").value;
}

function apply() {
  const fact = $("fact").value;
  const value = fact === "start_date" ? $("start").value : fact === "monthly_fee" ? $("fee").value
    : { out: $("out").value, in: $("in").value };
  return setUp({ [fact]: value });
}

function clearResult() {
  last = null;
  $("result").hidden = true;
  $("error").hidden = true;
  $("cards").replaceChildren();
}

const STEPS = [
  ["1 of 4: a night shelter signed. Next sets this client up.", async () => {
    $("proposal").value = "d3-shelter";
    await setUp();
  }],
  ["2 of 4: one sentence says what is ready. Next opens the folder plan, which was refused.", async () => {
    const card = document.querySelector('[data-part="folder"]');
    if (card) { card.open = true; card.scrollIntoView(); }
  }],
  ["3 of 4: the wide request would open another client's files. Next puts Jonah in Andre's place.", async () => {
    $("fact").value = "replace";
    showFact();
    await setUp({ replace: { out: "Andre", in: "Jonah" } });
    document.querySelector('[data-part="folder"]').scrollIntoView();
  }],
  ["4 of 4: the folder is ready, and the people who changed are marked.", null],
];
let at = 0;
function showStep() {
  $("step").textContent = STEPS[at][0];
  $("next").textContent = STEPS[at][1] ? "Next" : "Close";
  $("guide").hidden = false;
}
async function next() {
  const act = STEPS[at][1];
  if (!act) { $("guide").hidden = true; return; }
  $("next").disabled = true;
  await act();
  $("next").disabled = false;
  at += 1;
  showStep();
}

function reset() {
  $("proposal").value = proposals[0].id;
  $("fact").value = "start_date";
  showFact();
  $("guide").hidden = true;
  clearResult();
  scrollTo(0, 0);
}

async function start() {
  const data = await (await fetch("/api/proposals")).json();
  proposals = data.proposals;
  staff = data.staff;
  $("proposal").replaceChildren(...proposals.map((p) => el("option", { value: p.id }, `${p.client} (${p.about})`)));
  $("run").addEventListener("click", () => setUp());
  $("apply").addEventListener("click", apply);
  $("fact").addEventListener("change", showFact);
  $("proposal").addEventListener("change", clearResult);
  $("read").addEventListener("click", () => showPaper());
  $("reset").addEventListener("click", reset);
  $("tour").addEventListener("click", () => { reset(); at = 0; showStep(); });
  $("next").addEventListener("click", next);
}
start();
