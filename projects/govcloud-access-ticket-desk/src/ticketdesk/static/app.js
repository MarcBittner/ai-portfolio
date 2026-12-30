const $ = (s) => document.querySelector(s);
const make = (tag, text, cls) => {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
};
const TONE = { "DO IT": "good", ALLOWED: "good", allows: "good", pass: "good", WAIT: "warn", CHECK: "warn", FIX: "warn", "FIX FIRST": "warn", open: "warn", "cannot decide": "warn", "CANNOT DECIDE": "warn", "no allow": "off" };
const tag = (text) => make("span", text, "tag " + (TONE[text] || "bad"));

async function call(url, body) {
  const response = await fetch(url, body && { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : "The request was not accepted (" + response.status + ").");
  return data;
}
const fail = (box, error) => box.replaceChildren(make("p", error.message, "error"));
const list = (kind, items) => {
  const node = make(kind);
  items.forEach((item) => node.append(make("li", item)));
  return node;
};

let catalog, latest = 0;

function open(kind, ticket) {
  $("#title").textContent = ticket ? `${ticket.id} · ${ticket.title} (${ticket.from})` : "New ticket: " + catalog.kinds[kind].label;
  const form = $("#facts");
  form.replaceChildren();
  form.dataset.kind = kind;
  if (ticket) $("#kind").value = "";
  catalog.kinds[kind].questions.forEach((question) => {
    const label = make("label", question.label, "f");
    const select = make("select");
    select.name = question.key;
    question.options.forEach(([value, text]) => select.add(new Option(text, value)));
    const unknown = question.options.find(([value]) => value === "unknown");
    select.value = ticket ? ticket.facts[question.key] : unknown ? "unknown" : question.options[0][0];
    label.append(select);
    form.append(label);
  });
  document.querySelectorAll("#queue button").forEach((b) => b.classList.toggle("on", !!ticket && b.dataset.id === ticket.id));
  decide();
}

async function decide() {
  const mine = ++latest;
  const form = $("#facts");
  const box = $("#answer");
  try {
    const result = await call("/api/decide", { kind: form.dataset.kind, facts: Object.fromEntries(new FormData(form)) });
    if (mine !== latest) return;
    const head = make("h3");
    head.append(tag(result.verdict));
    const gates = make("ul");
    result.gates.forEach((gate) => {
      const item = make("li", gate.name + " ");
      item.append(tag(gate.state));
      gates.append(item);
    });
    box.replaceChildren(head, make("p", result.reason), make("h3", "Gates"), gates, make("h3", "Steps"), list("ol", result.steps),
      make("h3", "Reply to the requester"), make("p", result.reply), make("h3", "Closing note"), make("p", result.note));
  } catch (error) {
    fail(box, error);
  }
}

async function traceCall(event) {
  if (event) event.preventDefault();
  const box = $("#verdict");
  try {
    const result = await call("/api/access", Object.fromEntries(new FormData($("#call"))));
    const head = make("h3");
    head.append(tag(result.verdict));
    const layers = make("ul");
    result.layers.forEach((layer) => {
      const item = make("li", layer.layer + " ");
      item.append(tag(layer.state), make("div", layer.statements.length ? "Matching: " + layer.statements.join(", ") : "No statement matches"));
      layers.append(item);
    });
    box.replaceChildren(head, make("p", result.layer ? `${result.layer}: ${result.why}.` : "Every layer allows it."), layers, make("p", result.fix));
  } catch (error) {
    fail(box, error);
  }
}

async function orderFindings() {
  const box = $("#ordered");
  try {
    const result = await call("/api/findings", { csv: $("#csv").value });
    const summary = make("p", `${result.rows.length} findings, ${result.overdue} past due.`);
    box.replaceChildren(summary, ...result.rows.map((row, i) => {
      const card = make("div", undefined, "card");
      const head = make("h3", `${i + 1}. ${row.id} · ${row.resource} `);
      head.append(make("span", row.severity, "tag " + (row.severity === "critical" ? "bad" : row.severity === "high" ? "warn" : "off")));
      const due = row.days_left < 0 ? `${-row.days_left} days past due` : `${row.days_left} days left`;
      card.append(head, make("p", `${row.title}. ${row.internet_facing ? "Faces the internet. " : ""}${due}.`), make("p", row.next + "."));
      return card;
    }));
  } catch (error) {
    fail(box, error);
  }
}

const TOUR = [
  ["tickets", "T-1041", "#answer", "A developer wants into an export-controlled group. The manager said yes, but eligibility was never checked, so the answer is WAIT. Change 'U.S. person attribute' to No and it becomes REFUSE."],
  ["tickets", "T-1042", "#answer", "A desktop hangs after an update. A rebuild replaces volumes, so nothing runs until the user accepts losing recent work."],
  ["tickets", "T-1044", "#answer", "One Harbor error for a whole team is not a user fault: it is handled as an incident."],
  ["access", null, "#verdict", "The permission set allows a WorkSpace rebuild, yet the call is denied: the organization's region guardrail wins. Set the region and the ARN to us-gov-west-1 and trace again."],
  ["findings", null, "#ordered", "Scanner findings in patch order. Add your own lines in the box and order the queue again."],
];
let step = -1;

function show(tab) {
  document.querySelectorAll("main > section").forEach((s) => (s.hidden = s.id !== tab));
  document.querySelectorAll("nav button").forEach((b) => b.classList.toggle("on", b.dataset.tab === tab));
}

function tour(n) {
  document.querySelectorAll(".lit").forEach((e) => e.classList.remove("lit"));
  step = n;
  $("#tour").hidden = n < 0 || n >= TOUR.length;
  if ($("#tour").hidden) return;
  const [tab, ticket, target, text] = TOUR[n];
  show(tab);
  if (ticket) {
    const found = catalog.tickets.find((t) => t.id === ticket);
    open(found.kind, found);
  }
  $("#tourtext").textContent = `${n + 1} of ${TOUR.length}. ${text}`;
  $("#next").textContent = n === TOUR.length - 1 ? "Finish" : "Next";
  $(target).classList.add("lit");
  $(target).scrollIntoView({ block: "nearest" });
}

async function start() {
  catalog = await call("/api/tickets");
  catalog.tickets.forEach((ticket) => {
    const button = make("button", `${ticket.id} · ${ticket.title}`);
    button.dataset.id = ticket.id;
    button.onclick = () => open(ticket.kind, ticket);
    $("#queue").append(button);
  });
  $("#kind").add(new Option("Choose a kind", ""));
  Object.entries(catalog.kinds).forEach(([key, kind]) => $("#kind").add(new Option(kind.label, key)));
  $("#kind").onchange = (e) => e.target.value && open(e.target.value);
  $("#facts").onchange = decide;
  $("#facts").onsubmit = (e) => e.preventDefault();
  open(catalog.tickets[0].kind, catalog.tickets[0]);
  const sample = await call("/api/access/sample");
  Object.entries(sample).forEach(([key, value]) => ($("#call").elements[key].value = value));
  $("#call").onsubmit = traceCall;
  traceCall();
  $("#csv").value = (await call("/api/findings/sample")).csv;
  $("#sort").onclick = orderFindings;
  orderFindings();
  document.querySelectorAll("nav button").forEach((b) => (b.onclick = () => show(b.dataset.tab)));
  $("#start").onclick = () => tour(0);
  $("#next").onclick = () => tour(step + 1);
  $("#stop").onclick = () => tour(-1);
}
start();
