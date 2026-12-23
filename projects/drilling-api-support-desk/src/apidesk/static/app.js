const $ = (id) => document.getElementById(id);
const el = (tag, text, cls) => {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
};
let desk, current, faq = [], notes = new Map();

async function post(path, body) {
  const response = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  if (!response.ok) throw new Error("The desk could not handle that request (" + response.status + ")");
  return response.json();
}

async function run(ask, into) {
  const reply = await post("/api/desk/run", ask);
  into.replaceChildren(el("span", "HTTP " + reply.status, "status " + (reply.status === 200 ? "good" : "bad")));
  if (reply.status === 200) into.append(el("span", "  " + reply.body.count + " of " + reply.body.total_matching + " matching rows" + (reply.body.count > 3 ? " (first 3 shown)" : "")));
  into.append(el("pre", JSON.stringify(reply.body, null, 1)));
}

function codeCard(title, code) {
  const card = el("article", undefined, "card");
  const copy = el("button", "Copy");
  copy.onclick = () => navigator.clipboard.writeText(code).then(() => (copy.textContent = "Copied"));
  card.append(el("h2", title), copy, el("pre", code));
  return card;
}

async function fix(ask, subject, key, into) {
  const answer = await post("/api/desk/fix", ask);
  const card = el("article", undefined, "card");
  card.append(el("h2", answer.findings.length ? "Cause and fix" : "No fault found in this request"));
  const list = el("ol");
  for (const finding of answer.findings) {
    const item = el("li", finding.cause + " ");
    item.append(el("strong", "Fix: " + finding.change));
    list.append(item);
  }
  card.append(list, el("label", "Corrected request"), el("pre", "GET " + answer.fixed_url + "\nAuthorization: " + answer.fixed_auth));
  const proof = answer.proof;
  card.append(el("span", (proof.ok ? "Checked: " : "Not solved yet: ") + "HTTP " + proof.status + ", " + proof.note, "status " + (proof.ok ? "good" : "bad")));
  if (proof.ok) {
    const publish = el("button", "Publish to FAQ", "go");
    publish.onclick = () => {
      if (!faq.some((f) => f.subject === subject)) faq.push({ subject, answer });
      publish.textContent = "Published";
      render();
    };
    const row = el("div", undefined, "row");
    row.append(publish);
    card.append(row);
  }
  for (const finding of answer.findings) {
    if (!notes.has(finding.code)) notes.set(finding.code, { suggestion: finding.suggestion, from: new Set() });
    notes.get(finding.code).from.add(key);
  }
  into.replaceChildren(card);
  if (proof.ok) into.append(codeCard("Python example", answer.python), codeCard("JavaScript example", answer.javascript));
  render();
}

function open(ticket) {
  current = ticket;
  $("subject").textContent = ticket.id + ": " + ticket.subject;
  $("message").textContent = ticket.from + ": " + ticket.message;
  $("request").textContent = "GET " + ticket.url + "\nAuthorization: " + ticket.auth;
  $("result").replaceChildren();
  $("answer").replaceChildren();
  for (const b of $("list").querySelectorAll("button")) b.classList.toggle("on", b.dataset.id === ticket.id);
}

function table(head, rows) {
  const wrap = el("div", undefined, "tablewrap"), t = el("table"), tr = el("tr");
  head.forEach((h) => tr.append(el("th", h)));
  t.append(tr);
  for (const row of rows) {
    const line = el("tr");
    row.forEach((c) => line.append(el("td", c)));
    t.append(line);
  }
  wrap.append(t);
  return wrap;
}

function markdown() {
  return faq.map((f) => "## " + f.subject + "\n\n" + f.answer.findings.map((x) => x.cause + " " + x.change + ".").join("\n")
    + "\n\n```python\n" + f.answer.python + "```\n\n```javascript\n" + f.answer.javascript + "```\n").join("\n");
}

function render() {
  $("faqn").textContent = faq.length;
  $("engn").textContent = notes.size;
  const page = el("article", undefined, "card");
  page.append(el("h2", "Frequently asked questions"));
  if (!faq.length) page.append(el("p", "Nothing published yet. Answer a ticket and press Publish to FAQ."));
  for (const f of faq) {
    page.append(el("h3", f.subject));
    for (const x of f.answer.findings) page.append(el("p", x.cause + " " + x.change + "."));
  }
  $("faq").replaceChildren(page);
  if (faq.length) $("faq").append(codeCard("How-to page in Markdown, ready to publish", markdown()));
  const eng = el("article", undefined, "card");
  eng.append(el("h2", "What developers trip on, for the engineering team"));
  eng.append(notes.size
    ? table(["Suggested change", "Seen in"], [...notes.values()].sort((a, b) => b.from.size - a.from.size).map((n) => [n.suggestion, [...n.from].join(", ")]))
    : el("p", "No tickets diagnosed yet."));
  $("eng").replaceChildren(eng);
}

function start() {
  faq = [];
  notes = new Map();
  $("list").replaceChildren(...desk.tickets.map((t) => {
    const li = el("li"), b = el("button", t.subject);
    b.dataset.id = t.id;
    b.append(el("small", t.id + " · " + t.from));
    b.onclick = () => open(t);
    li.append(b);
    return li;
  }));
  open(desk.tickets[0]);
  $("cresult").replaceChildren();
  $("canswer").replaceChildren();
  render();
}

const asked = () => ({ url: $("curl").value, auth: $("cauth").value, goal: $("goal").value });
$("run").onclick = () => run({ url: current.url, auth: current.auth }, $("result"));
$("fix").onclick = () => fix(current, current.subject, current.id, $("answer"));
$("crun").onclick = () => run(asked(), $("cresult"));
$("cfix").onclick = () => fix(asked(), "Checked request: " + $("curl").value, "Checked request", $("canswer"));
$("reset").onclick = start;
for (const tab of document.querySelectorAll("nav [data-tab]")) {
  tab.onclick = () => {
    for (const other of document.querySelectorAll("nav [data-tab]")) {
      other.classList.toggle("on", other === tab);
      $(other.dataset.tab).hidden = other !== tab;
    }
  };
}

fetch("/api/desk").then((r) => r.json()).then((data) => {
  desk = data;
  for (const [name, fields] of Object.entries(desk.dictionary)) {
    const card = el("article", undefined, "card");
    card.append(el("h2", "Dataset: " + name), table(["Field", "Unit", "Meaning"], fields));
    $("dict").append(card);
  }
  start();
});
