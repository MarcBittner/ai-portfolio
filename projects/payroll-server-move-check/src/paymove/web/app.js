"use strict";
const $ = id => document.getElementById(id);
const make = (tag, text, cls) => {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
};
const TAGS = { good: "Good", open: "One open point", bad: "Fault", unknown: "Not checked" };
const STATUS = { "4": "held", "5": "queued to run", "7": "running", "9": "ended" };
const server = key => "new server " + key.slice(-1);
const dayTime = value => new Date(value.replace(" ", "T")).toLocaleString("en-US",
  { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });

function table(head, rows) {
  const box = make("div", undefined, "scroll");
  const t = make("table");
  const top = t.createTHead().insertRow();
  head.forEach(h => top.append(make("th", h)));
  const body = t.createTBody();
  rows.forEach(([cells, flag]) => {
    const row = body.insertRow();
    if (flag) row.className = "flag";
    cells.forEach(c => { row.insertCell().textContent = c; });
  });
  box.append(t);
  return box;
}

const evidence = {
  records(c) {
    return [
      make("p", "A list of each table, its rows and a checksum (a figure worked out from the content) was written in the same read as the copy. The new side is compared with that list, not with the old system now, because people kept working."),
      table(["Table", "Rows on the list", "Rows found", "Content", "Added since"],
        (c.list || []).slice().sort((a, b) => a.same - b.same || b.added - a.added).map(t => [[t.table,
          t.listed.toLocaleString("en-US"), t.found === null ? "table missing" : t.found.toLocaleString("en-US"),
          t.same ? "same" : "differs", t.added.toLocaleString("en-US")], !t.same])),
      make("p", "Two columns are changed on purpose after a restore and are left out of the checksum: the gateway address and the run status of a job. The other checks read them."),
    ];
  },
  jobs(c) {
    return [
      make("p", "Process Scheduler is the part of PeopleSoft that runs waiting jobs. A job held on both sides never runs; a job set to run on both runs twice."),
      table(["Job", "Runs", "Old system", "New system", "Job server"],
        (c.list || []).map(j => [[j.job, dayTime(j.runs_at), STATUS[j.old_status] || j.old_status,
          STATUS[j.new_status] || j.new_status, j.server || "any"], Boolean(j.problem)])),
    ];
  },
  servers(c) {
    return [
      make("p", "This is a list that is checked, not machines that run here. A fault domain is a group of hardware that fails together, so each pair sits in two."),
      table(["Role", "New server", "Fault domain", "Database role"],
        (c.list || []).map(s => [[s.role, s.host, s.fault_domain.replace("FAULT-DOMAIN-", "Fault domain "),
          s.db_role ? s.db_role.toLowerCase() : "-"], false])),
    ];
  },
  connections(c) {
    const messages = c.messages || [];
    const where = make("div");
    const seen = new Map(messages.map(m => [m.gateway, m.gateway_url]));
    seen.forEach((url, gateway) => where.append(make("p",
      (gateway === "OUTSIDE" ? "Gateway for partners outside: " : "Gateway for systems inside: ") + url, "address")));
    return [
      make("p", "A gateway is the program that passes messages on. Its address is read from the restored database. Each gateway writes the message number into its own log; the old one is only read, never stopped."),
      where,
      table(["Message", "To", "Stopped first", "In the log of", "Times received", "Answer"],
        messages.map(m => [[String(m.number), m.name, m.stopped ? server(m.stopped) : "nothing",
          m.seen_by.join(", ") || "no gateway", String(m.received), m.answer], m.result !== "ok"])),
    ];
  },
};

const NAMES = { records: "Records", jobs: "Waiting jobs", servers: "Servers", connections: "Connections" };

function show(result) {
  $("result").hidden = false;
  $("stale").hidden = true;
  $("verdict").className = result.verdict;
  $("headline").textContent = result.headline;
  $("reason").textContent = result.reason;
  $("more").textContent = result.more_reasons ? `${result.more_reasons} more reason(s) in the lines below.` : "";
  $("runsheet").hidden = !result.run_sheet;
  $("runsheet").textContent = result.run_sheet ? "Line for the run sheet: " + result.run_sheet : "";
  const open = new Set([...document.querySelectorAll(".line[open]")].map(d => d.dataset.name));
  $("lines").replaceChildren(...Object.keys(NAMES).map(name => {
    const check = result.checks[name];
    const line = make("details", undefined, "line " + check.status);
    line.dataset.name = name;
    line.id = "line-" + name;
    line.open = open.has(name);
    const summary = make("summary");
    summary.append(make("b", NAMES[name]), make("span", TAGS[check.status], "tag"), make("span", check.summary, "figure"));
    const body = make("div", undefined, "evidence");
    if (check.status !== "unknown") body.append(...evidence[name](check));
    line.append(summary, body);
    return line;
  }));
}

const chosen = () => $("form").elements.choice.value;

async function check(scroll = true) {
  $("go").disabled = true;
  $("go").textContent = "Checking…";
  $("error").hidden = true;
  try {
    const response = await fetch("/api/check", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ choice: chosen() }) });
    const body = await response.json();
    if (!response.ok) throw new Error(typeof body.detail === "string" ? body.detail : "The check did not run.");
    show(body);
    if (scroll) $("result").scrollIntoView({ behavior: "smooth" });
  } catch (error) {
    $("result").hidden = true;
    $("error").hidden = false;
    $("error").textContent = "No result, so no green light. " + (error.message || "Press the button again.");
  } finally {
    $("go").disabled = false;
    $("go").textContent = "Check the new servers";
  }
}

function choose(value) {
  $("form").elements.choice.value = value;
  if (!$("result").hidden) $("stale").hidden = false;
}

const TOUR = [
  ["Check the copy as the team left it: messages to the bank still go to the old server.", "Run the check", async () => { choose("A"); await check(); }],
  ["Open Connections. The bank's message number stands in the old gateway's log.", "Open Connections", async () => {
    if (!$("line-connections")) await check(false);
    $("line-connections").open = true;
    $("line-connections").scrollIntoView({ behavior: "smooth" });
  }],
  ["Send the bank's messages to new server 1 directly. It works until that server stops.", "Try new server 1", async () => { choose("B"); await check(); }],
  ["Use the shared address. With one new server stopped, the other carries the message.", "Try it and close", async () => { choose("C"); await check(); }],
];
let step = 0;

function tour(at) {
  step = at;
  const open = at < TOUR.length;
  $("tour").hidden = !open;
  document.body.classList.toggle("touring", open);
  if (!open) return;
  $("tourStep").textContent = `Step ${at + 1} of ${TOUR.length}`;
  $("tourText").textContent = TOUR[at][0];
  $("tourNext").textContent = TOUR[at][1];
}

$("form").addEventListener("submit", event => { event.preventDefault(); check(); });
$("form").addEventListener("change", () => { if (!$("result").hidden) $("stale").hidden = false; });
$("tourStart").addEventListener("click", () => tour(0));
$("tourClose").addEventListener("click", () => tour(TOUR.length));
$("tourNext").addEventListener("click", async () => {
  $("tourNext").disabled = true;
  await TOUR[step][2]();
  $("tourNext").disabled = false;
  if (!$("tour").hidden) tour(step + 1);
});
$("reset").addEventListener("click", () => {
  tour(TOUR.length);
  $("form").reset();
  $("result").hidden = true;
  $("error").hidden = true;
  $("lines").replaceChildren();
  $("count").open = false;
  window.scrollTo({ top: 0 });
});

async function start() {
  const data = await (await fetch("/api/start")).json();
  $("choices").replaceChildren(...data.choices.map((c, index) => {
    const label = make("label", undefined, "choice");
    const input = make("input");
    input.type = "radio";
    input.name = "choice";
    input.value = c.value;
    input.defaultChecked = index === 0;
    const text = make("span", c.value === "C" ? c.label + " (a load balancer: it picks a server that is up)" : c.label);
    text.append(make("small", new URL(c.address).hostname));
    label.append(input, text);
    return label;
  }));
  const n = data.count;
  $("countLine").textContent = `Tried on ${n.copies} practice copies with the answer written down first: ` +
    `${n.right} of ${n.faults} faults found with the right reason, ${n.clean_stopped} of ${n.clean} clean copies stopped.`;
  const facts = make("ul");
  [`Faults found with the right reason: ${n.right} of ${n.faults}`,
    `Faults stopped with a wrong or extra reason: ${n.wrong_reason}`,
    `Faults missed: ${n.missed} of ${n.faults}`,
    `Clean copies stopped without cause: ${n.clean_stopped} of ${n.clean}`,
    `Connection faults where the ping by itself said Success: ${n.ping_alone_success} of ${n.connection_faults}. The ping answers another question: whether something answers.`,
  ].forEach(text => facts.append(make("li", text)));
  $("countBody").replaceChildren(
    make("p", `Made-up copies from seed ${n.seed}, counted while building, after the rules were fixed on another set.`, "small"),
    facts,
    table(["#", "Planted", "Answer", "Outcome"], n.cases.map(c => [[String(c.number), c.label, c.verdict,
      { right: "found", wrong_reason: "wrong reason", missed: "missed", passed: "let through", stopped: "stopped" }[c.outcome]],
    !["right", "passed"].includes(c.outcome)])));
}
start().catch(() => {
  $("error").hidden = false;
  $("error").textContent = "The page could not load its data. Reload it.";
});
