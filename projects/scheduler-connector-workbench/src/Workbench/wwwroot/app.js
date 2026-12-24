const $ = id => document.getElementById(id);
const el = (tag, text, cls) => {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
};
const option = (value, text) => new Option(text, value);
const table = (node, head, rows) => {
  node.replaceChildren();
  const top = node.insertRow();
  head.forEach(h => top.append(el("th", h)));
  rows.forEach(cells => {
    const row = node.insertRow();
    cells.forEach(c => c instanceof Node ? row.append(c) : row.append(el("td", c)));
  });
};
let catalog;

async function post(path, body) {
  const reply = await fetch(path, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  const data = await reply.json().catch(() => ({}));
  if (!reply.ok) throw new Error(data.error || "The request failed. Try again.");
  return data;
}

async function busy(button, target, work) {
  button.disabled = true;
  try {
    await work();
  } catch (error) {
    target.replaceChildren(el("p", error.message, "fail"));
  } finally {
    button.disabled = false;
  }
}

function customers() {
  const system = $("system").value;
  $("customer").replaceChildren(option("", "Product defaults"),
    ...catalog.customers.filter(c => c.system === system).map(c => option(c.name, c.name)));
  $("keynote").textContent = "Duplicate rule: " + catalog.connectors.find(c => c.id === system).keyNote + ".";
}

function card(title, o, good) {
  const box = el("div", undefined, "card " + (good === null ? "" : good ? "good" : "bad"));
  box.append(el("h3", title), el("div", `Exit ${o.exitCode}: ${o.result}`, "big"),
    el("div", `Runs started on the target: ${o.remoteRuns}. Rows loaded: ${o.rowsLoaded.toLocaleString("en-US")}.`));
  if (o.leftRunning) box.append(el("div", "Still running on the target after the scheduler stopped watching.", "fail"));
  const log = el("ol", undefined, "log");
  o.log.forEach(l => log.append(el("li", `+${l.second}s  ${l.text}`)));
  box.append(log);
  return box;
}

const run = () => busy($("run"), $("compare"), async () => {
  const r = await post("/api/run", { system: $("system").value, fault: $("fault").value, customer: $("customer").value });
  const wrong = r.script.exitCode !== r.connector.exitCode || r.script.remoteRuns !== r.connector.remoteRuns || r.script.leftRunning !== r.connector.leftRunning;
  $("compare").replaceChildren(card("Quick wrapper script", r.script, wrong ? false : null), card("Connector engine", r.connector, true));
});

const chain = () => busy($("chain"), $("steps"), async () => {
  const steps = await post("/api/chain", { failAt: Number($("failAt").value), fault: $("chainFault").value });
  table($("steps"), ["Job", "System", "Result", "Exit", "Runs", "Last log line"],
    steps.map(s => [s.name, s.system, s.state, s.exitCode ?? "-", s.remoteRuns, s.detail]));
});

const draft = () => busy($("draft"), $("drafted"), async () => {
  $("drafted").replaceChildren(el("p", "Drafting and testing. A model reply can take up to 40 seconds.", "muted"));
  const d = await post("/api/draft", { note: $("note").value });
  const out = [el("p", `Drafted by: ${d.source}.` + (d.fallback ? ` ${d.fallback}.` : ""), "muted")];
  if (d.secretRemoved) out.push(el("p", "A password or token in the note was removed before drafting. Settings hold a secret reference only.", "pass"));
  out.push(el("p", d.accepted ? "Accepted: every check passed." : "Rejected: fix the failed checks first.", "big " + (d.accepted ? "pass" : "fail")));
  if (d.settings) {
    const s = d.settings;
    const settings = el("table");
    table(settings, ["Setting", "Value"], [["System", d.system], ["Target", s.target], ["Secret", s.secretRef], ["Timeout (minutes)", s.timeoutMinutes],
      ["Poll (seconds)", s.pollSeconds], ["Submit attempts", s.maxAttempts], ["Rejected rows", s.partialIsWarning ? "Warn (exit 4)" : "Fail (exit 1)"]]);
    const wrap = el("div", undefined, "scroll");
    wrap.append(settings);
    out.push(wrap);
  }
  const checks = el("table");
  table(checks, ["Check", "Result", "Detail"], d.checks.map(c => [c.name, el("td", c.passed ? "Pass" : "Fail", c.passed ? "pass" : "fail"), c.detail]));
  const wrap = el("div", undefined, "scroll");
  wrap.append(checks);
  out.push(wrap);
  $("drafted").replaceChildren(...out);
});

fetch("/api/catalog").then(r => r.json()).then(data => {
  catalog = data;
  $("system").append(...data.connectors.map(c => option(c.id, c.name)));
  $("fault").append(...data.faults.map(f => option(f.id, f.name)));
  $("chainFault").append(...data.faults.map(f => option(f.id, f.name)));
  $("fault").value = "lost_reply";
  $("chainFault").value = "job_fails";
  customers();
  table($("findings"), ["Customer requirement", "Asked by", "Verdict", "Who"], data.findings.map(f => [f.requirement, f.customers, f.verdict, f.who]));
  $("system").onchange = customers;
  $("run").onclick = run;
  $("chain").onclick = chain;
  $("draft").onclick = draft;
  run();
  chain();
});
