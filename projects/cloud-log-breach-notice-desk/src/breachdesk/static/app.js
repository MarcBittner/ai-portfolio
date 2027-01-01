const $ = (id) => document.getElementById(id);
const el = (tag, attrs = {}, ...children) => {
  const node = Object.assign(document.createElement(tag), attrs);
  node.append(...children);
  return node;
};
const day = (iso) => new Date(iso.slice(0, 10) + "T00:00:00Z").toLocaleDateString("en-US",
  { weekday: "short", month: "short", day: "numeric", year: "numeric", timeZone: "UTC" });
const stamp = (iso) => new Date(iso).toLocaleString("en-US",
  { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit", hourCycle: "h23", timeZone: "UTC" });
const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;

let caseData, used, previous;

async function api(path, body) {
  $("error").hidden = true;
  try {
    const response = await fetch(path, body && {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
    });
    const json = await response.json();
    if (!response.ok) throw new Error(typeof json.detail === "string" ? json.detail : "The request was refused.");
    return json;
  } catch (error) {
    $("error").textContent = `That did not work: ${error.message} Press the button again.`;
    $("error").hidden = false;
    $("error").scrollIntoView({ block: "center" });
    throw error;
  }
}

const choices = () => {
  const form = $("facts");
  const out = {};
  for (const select of form.querySelectorAll("select")) out[select.name] = select.value;
  out.conclude_low = $("conclude").checked;
  return out;
};

function gateConclusion() {
  const open = [...$("factors").querySelectorAll("select")].filter((s) => s.value === "unanswered").length;
  $("conclude").disabled = open > 0;
  if (open) $("conclude").checked = false;
  $("whyoff").textContent = open
    ? `Greyed out: ${plural(open, "factor")} still unanswered.`
    : "The page never ticks this for you.";
}

const ANSWERS = {
  nature: ["Points to low risk", "Sensitive and identifying"],
  recipient: ["Someone bound to keep it private", "Unknown or untrusted"],
  viewed: ["Shown it was not opened", "Taken or opened, or may have been"],
  mitigated: ["Risk removed, with proof", "Not removed"],
};

function setup(data) {
  caseData = data;
  const when = new Date(data.alarm_time).toLocaleDateString("en-US",
    { weekday: "long", month: "long", day: "numeric", year: "numeric", timeZone: "UTC" });
  $("alarm").textContent = `Alarm, ${when}, ${data.alarm_time.slice(11, 16)} UTC: the account of a lead nurse (${data.account}) ` +
    `downloaded ${data.alarm_rule}. You work at Brindlewick Software (made up), which keeps these files for three care agencies; Larkspur is one.`;
  for (const [key, text] of Object.entries(data.factors)) {
    const select = el("select", { name: key },
      el("option", { value: "unanswered" }, "Not answered"),
      el("option", { value: "low" }, ANSWERS[key][0]),
      el("option", { value: "not_low" }, ANSWERS[key][1]));
    select.addEventListener("change", gateConclusion);
    $("factors").append(el("label", {}, text, select));
  }
  for (const step of data.steps) {
    const note = el("small", {}, step.note + " ");
    if (step.link) note.append(el("a", { href: step.link }, "Source"));
    $("steplist").append(el("label", { className: "check" },
      el("input", { type: "checkbox", value: step.key }), el("span", {}, step.name, note)));
  }
  for (const agency of data.agencies) $("agency").append(el("option", { value: agency.key }, agency.name));
  gateConclusion();
}

function showClocks(result) {
  const body = $("clocks").querySelector("tbody");
  body.replaceChildren();
  for (const agency of result.agencies) {
    const head = el("th", { colSpan: 3 }, `${agency.name}: ${plural(agency.clients, "client")} counted`,
      el("div", { className: "small" }, `Contract (made up): ${agency.contract}`));
    body.append(el("tr", { className: "group" }, head));
    for (const clock of agency.clocks) {
      const who = el("td", {}, clock.who + " ", el("a", { href: clock.rule[1] }, clock.rule[0]));
      if (clock.note) who.append(el("div", { className: "small" }, clock.note));
      body.append(el("tr", { className: clock.overdue ? "overdue" : "" }, who,
        el("td", { className: "due" }, day(clock.due)),
        el("td", {}, clock.overdue ? `${-clock.days_left} days overdue` : String(clock.days_left))));
    }
  }
}

async function openEvidence(item, li, button) {
  const old = li.querySelector(".evidence");
  if (old) {
    old.remove();
    button.textContent = "Show query and rows";
    return;
  }
  button.disabled = true;
  try {
    const e = await api(`/api/evidence/${item.key}`);
    const table = el("table", {},
      el("thead", {}, el("tr", {}, ...e.columns.map((c) => el("th", {}, c)))),
      el("tbody", {}, ...e.rows.map((row) =>
        el("tr", {}, ...row.map((v) => el("td", {}, v === "" || v === null ? "(none)" : String(v)))))));
    li.append(el("div", { className: "evidence" },
      el("h3", {}, "SQL that ran here, on the made-up tables"), el("pre", {}, e.sql),
      el("h3", {}, "The same question in KQL, Azure's query language (not run here)"), el("pre", {}, e.kql),
      el("p", { className: "small" }, e.total > e.rows.length
        ? `First ${e.rows.length} of ${e.total} rows.` : plural(e.total, "row") + "."),
      el("div", { className: "scroll" }, table)));
    button.textContent = "Hide query and rows";
  } finally {
    button.disabled = false;
  }
}

function showTimeline(items) {
  const list = $("timeline");
  list.replaceChildren();
  const kind = { "cannot be told": "cannot", "not the intruder": "clear", alarm: "alarmline" };
  for (const item of items) {
    const li = el("li", { className: kind[item.tier] || "" },
      el("span", { className: "when" }, stamp(item.time)),
      el("span", { className: "title" }, item.title), el("p", {}, item.detail));
    const button = el("button", { type: "button" }, "Show query and rows");
    button.addEventListener("click", () => openEvidence(item, li, button));
    li.append(button);
    list.append(li);
  }
}

async function assess(body) {
  const result = await api("/api/assess", body);
  used = body;
  $("results").hidden = false;
  $("verdict").textContent = result.headline;
  $("verdict").className = `verdict ${result.level}`;
  $("changed").textContent = !previous ? ""
    : previous === result.headline ? "Counted again: the verdict is unchanged. Check the dates and notes below."
      : `Before: ${previous}.`;
  previous = result.headline;
  $("dates").textContent =
    `Counted as discovered ${day(result.discovered)}. Days left are counted from ${day(result.today)}.`;
  showClocks(result);
  $("notes").replaceChildren(...result.notes.map((n) => {
    const li = el("li", {}, n.text + " ");
    if (n.link) li.append(el("a", { href: n.link[1] }, n.link[0]));
    return li;
  }));
  if (!$("timeline").children.length) showTimeline(result.timeline);
  $("draftout").replaceChildren();
}

function showReplay(r) {
  const box = (n, label) => el("div", {}, el("b", {}, String(n)), label);
  const out = $("replayout");
  out.replaceChildren(
    el("h3", {}, `Of ${r.total} downloads by the intruder or by nobody the logs can name`),
    el("div", { className: "tally" },
      box(r.already, `had already happened when the steps took effect, ${stamp(r.effect_time)}`),
      box(r.stopped, `would have been stopped (${plural(r.clients_spared, "client")} spared)`),
      box(r.through, "would still have gone through")),
    ...r.paths.map((p) =>
      el("p", {}, `Still open ${p.path}: ${plural(p.reads, "download")}, the last at ${stamp(p.last)}.`)),
    el("h3", {}, r.legit_stopped
      ? `Honest night work these steps would have stopped: ${plural(r.legit_stopped, "download")}`
      : "These steps would not have stopped any honest night work."),
    ...r.legit.map((g) => {
      const rows = el("table", {}, el("tbody", {}, ...g.rows.map((row) => el("tr", {},
        el("td", {}, stamp(row.TimeGenerated)), el("td", {}, row.AuthenticationType),
        el("td", {}, row.CallerIpAddress), el("td", {}, row.ObjectKey)))));
      return el("details", {}, el("summary", {}, `${g.who}: ${g.reads}, stopped by “${g.step}”`),
        el("div", { className: "scroll evidence" }, rows));
    }));
}

async function write(kind, button) {
  button.disabled = true;
  try {
    const d = await api("/api/draft", { kind, agency: $("agency").value, choices: used });
    $("draftout").replaceChildren(el("h3", {}, d.title), el("p", { className: "small" }, d.label),
      el("div", { className: "draft" }, d.text));
  } finally {
    button.disabled = false;
  }
}

const TOUR = [
  ["s1", "1 of 4. Read the verdict and dates, then open a line of the timeline."],
  ["s2", "2 of 4. Change what turned out to be true and press Assess again."],
  ["s3", "3 of 4. Choose containment steps and replay the night."],
  ["s4", "4 of 4. Write the summary or a letter."],
];
let step = 0;
function tour(index) {
  step = index;
  $("tour").hidden = false;
  $("tourtext").textContent = TOUR[step][1];
  $("tournext").textContent = step === TOUR.length - 1 ? "Close tour" : "Next";
  $(TOUR[step][0]).scrollIntoView({ behavior: "smooth" });
}

$("tournext").addEventListener("click", () => {
  if (step === TOUR.length - 1) $("tour").hidden = true;
  else tour(step + 1);
});
$("run").addEventListener("click", async () => {
  $("run").disabled = true;
  try {
    previous = undefined;
    await assess(choices());
    tour(0);
  } catch {
    $("run").disabled = false;
  }
});
$("facts").addEventListener("submit", async (event) => {
  event.preventDefault();
  await assess(choices());
  $("s1").scrollIntoView({ behavior: "smooth" });
});
$("steps").addEventListener("change", () => {
  const none = !$("steps").querySelector("input:checked");
  $("replay").disabled = none;
  $("replaywhy").textContent = none ? "Choose at least one step." : "";
  $("replayout").replaceChildren();
});
$("steps").addEventListener("submit", async (event) => {
  event.preventDefault();
  const steps = [...$("steps").querySelectorAll("input:checked")].map((i) => i.value);
  showReplay(await api("/api/replay", { steps }));
});
$("summary").addEventListener("click", () => write("summary", $("summary")));
$("letter").addEventListener("click", () => write("letter", $("letter")));
$("agency").addEventListener("change", () => $("draftout").replaceChildren());
$("reset").addEventListener("click", () => {
  $("facts").reset();
  $("steps").reset();
  $("steps").dispatchEvent(new Event("change"));
  gateConclusion();
  $("agency").selectedIndex = 0;
  for (const id of ["timeline", "notes", "replayout", "draftout"]) $(id).replaceChildren();
  $("results").hidden = true;
  $("tour").hidden = true;
  $("error").hidden = true;
  $("run").disabled = false;
  window.scrollTo(0, 0);
});

$("run").disabled = true;
api("/api/case").then((data) => {
  setup(data);
  $("run").disabled = false;
});
