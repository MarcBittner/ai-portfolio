const $ = (id) => document.getElementById(id);
const el = (tag, text, cls) => {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
};
const level = () => Number(document.querySelector("input[name=level]:checked").value);
const dollars = (n) => "$" + n.toFixed(2);
const TAGS = { open: "Still has access", late: "Closed late", ask: "May still have access",
  unproven: "Closing time not proven", early: "Closed too early" };
let shown = false;
let asked = 0;

const STEPS = [
  ["Press “Check everyone who left”.", "check"],
  ["Now choose “Also apps Finance paid for” and watch the card change.", "picker"],
  ["Open the line that counts the apps, to see what was not checked.", "coverage"],
  ["Press “Download the evidence”. That ends the tour.", "evidence"],
];
let step = 0;

function tour(next) {
  step = next;
  $("tour").hidden = step >= STEPS.length;
  if ($("tour").hidden) return;
  $("tourstep").textContent = `Step ${step + 1} of ${STEPS.length}.`;
  $("tourtext").textContent = STEPS[step][0];
}
const reached = (n) => { if (step === n - 1 && !$("tour").hidden) tour(n); };

function field(list, name, value) {
  list.append(el("dt", name), el("dd", value));
}

function card(c, people) {
  const box = $("card");
  box.replaceChildren();
  box.hidden = !c;
  if (!c) return;
  box.className = c.group;
  box.append(el("p", TAGS[c.group], "tag"), el("h3", `${c.name}, ${c.office}`));
  const list = el("dl");
  field(list, "Last day", c.last_day);
  field(list, "App", c.app);
  field(list, "Account", c.matched ? `${c.account} (${c.matched})` : c.account);
  field(list, "Access", c.when);
  if (c.closed) field(list, "Closed on", `${c.closed} (${c.office} time)`);
  field(list, "Last used", c.last_used);
  field(list, "Seat (one paid place)", c.monthly === null ? "no charge on the statement"
    : `${dollars(c.monthly)} a month${c.yearly ? " (yearly price divided by 12)" : ""}`);
  box.append(list);
  const found = el("p", "", "found");
  found.append(el("b", "How it was found: "), c.how_found);
  const next = el("p", "", "next");
  next.append(el("b", "Next step: "), c.next_step);
  const why = el("p", "", "why");
  why.append(el("b", "Why it happened: "), c.cause, " ", el("b", "Repair: "), c.repair);
  box.append(found, next, why);
  if (c.candidates.length) {
    box.append(el("p", "It could be: " + c.candidates.map((p) =>
      `${p.name}, ${p.office} (${p.left ? "left" : "works here"})`).join(" or "), "why"));
  }
  const rest = people.find((p) => p.name === c.name).problems.slice(1);
  if (rest.length) box.append(el("p", "Also for this person: " + rest.map(one).join(" "), "why"));
}

const one = (f) => `${f.app} ${f.when}.` + (f.result === "open" || f.result === "ask" ? ` ${f.next_step}` : "");

function line(person) {
  const [worst, ...rest] = person.problems;
  const same = [...new Set(rest.filter((f) => f.result === worst.result && f.app !== worst.app).map((f) => f.app))];
  const other = rest.filter((f) => f.result !== worst.result);
  const item = el("li");
  item.append(el("b", `${person.name}, ${person.office}`),
    `, last day ${person.last_day}: ${worst.app} ${worst.when}` +
    (same.length ? ` (also ${same.join(", ")})` : "") + ". " +
    `${worst.cause} Repair: ${worst.repair}`);
  if (worst.result === "open" || worst.result === "ask") item.append(" " + worst.next_step);
  if (other.length) item.append(" Also: " + other.map(one).join(" "));
  return item;
}

// Each person stands under one heading only, so the headings add up to the sentence.
function lists(data) {
  const box = $("lists");
  box.replaceChildren();
  const titles = { open: "Also still open", late: "Closed late", ask: "A person has to confirm",
    unproven: "Closing time not proven", early: "Closed before the last day: someone could not work" };
  for (const [group, title] of Object.entries(titles)) {
    const items = data.people.filter((p) => p.group === group && p.name !== data.card?.name).map(line);
    if (!items.length) continue;
    const list = el("ul");
    list.append(...items);
    box.append(el("h3", title), list);
  }
}

function coverage(data) {
  const n = data.not_checked.length;
  $("coverline").textContent = `${data.checked.length} apps checked, ` +
    (n ? `${n} not checked` : "0 without an answer");
  const box = $("covered");
  box.replaceChildren(el("p", "Checked: " + data.checked.join(", ") + "."));
  const add = (title, rows) => {
    if (!rows.length) return;
    const list = el("ul");
    rows.forEach((r) => list.append(el("li", r)));
    box.append(el("h3", title), list);
  };
  add("Not checked", data.not_checked.map((a) => `${a.app}: ${a.reason}. Ask ${a.owner}.`));
  add("Charges no rule can name: ask Finance", data.ask_finance.map((c) =>
    `${c.description}, $${c.amount}, ${c.date}, card of ${c.card_holder}`));
  add("Only looks like software, left out", data.not_software);
}

function render(data) {
  $("sentence").textContent = data.sentence;
  coverage(data);
  card(data.card, data.people);
  lists(data);
  const m = data.money;
  $("money").textContent = !data.counts.open ? "No open seat of a leaver in the apps checked, so no cost to add up."
    : m.lines.length ? `The leavers' open seats cost ${dollars(m.monthly)} a month (` +
      `${m.lines.map((l) => `${l.app} ${dollars(l.monthly)}`).join(" + ")}), prices from the card statement.`
      : "The card statement shows no charge for the open seats.";
  const fine = data.people.filter((p) => p.group === "ok");
  $("fine").querySelector("summary").textContent =
    `${fine.length} people lost all access the same day in the apps checked`;
  $("fine").querySelector("ul").replaceChildren(...fine.map((p) =>
    el("li", `${p.name}, ${p.office}, last day ${p.last_day}: ${p.latest}`)));
  $("evidence").href = `/api/evidence.csv?level=${data.level}`;
  $("result").hidden = false;
}

async function getJson(url) {
  const answer = await fetch(url);
  if (!answer.ok) throw new Error(String(answer.status));
  return answer.json();
}

async function run() {
  const ticket = ++asked;
  $("error").hidden = true;
  try {
    const data = await getJson(`/api/check?level=${level()}`);
    if (ticket !== asked) return false;
    shown = true;
    render(data);
    return true;
  } catch {
    $("result").hidden = true;
    $("error").textContent = "The check did not answer. Press “Check everyone who left” again.";
    $("error").hidden = false;
    return false;
  }
}

$("check").addEventListener("click", async () => {
  if (await run()) {
    reached(1);
    if (level() === 3) reached(2);
    $("sentence").scrollIntoView({ behavior: "smooth", block: "start" });
  }
});
$("picker").addEventListener("change", async () => {
  if (shown && await run() && level() === 3) reached(2);
});
$("coverage").addEventListener("toggle", () => { if ($("coverage").open) reached(3); });
$("evidence").addEventListener("click", () => { if (step === 3) tour(4); });
$("reset").addEventListener("click", () => {
  asked++;
  shown = false;
  document.querySelector("input[name=level][value='1']").checked = true;
  document.querySelectorAll("details").forEach((d) => { d.open = false; });
  $("result").hidden = true;
  $("error").hidden = true;
  tour(0);
  window.scrollTo({ top: 0 });
});
$("tourclose").addEventListener("click", () => { $("tour").hidden = true; });
$("tourshow").addEventListener("click", () => $(STEPS[step][1]).scrollIntoView({ behavior: "smooth", block: "center" }));

getJson("/api/score").then((s) => {
  $("wrongtext").textContent = `Counted on a second made-up firm with ${s.accounts} accounts, with other planted ` +
    `cases. ${s.outlived} accounts of leavers stayed open or were closed late.`;
  const names = ["Behind the company sign-in", "Also Google log", "Also card statement"];
  $("score").replaceChildren(...s.choices.map((c) => {
    const row = el("tr");
    row.append(...[names[c.level - 1], c.found, c.missed, c.wrongly_named, c.to_a_person].map((v) => el("td", String(v))));
    return row;
  }));
});
tour(0);
