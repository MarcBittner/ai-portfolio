const $ = id => document.getElementById(id);
let sample, checks = {};

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

async function call(path, body) {
  const options = body ? {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)} : {};
  const response = await fetch(path, options);
  return {status: response.status, data: await response.json()};
}

const candidate = () => ({yaml: $("yaml").value, environments: checks});

function verdict(kind, text, items = []) {
  const box = $("verdict");
  box.className = "verdict " + kind;
  box.replaceChildren(el("strong", text));
  if (items.length) {
    const list = el("ul");
    items.forEach(item => list.append(el("li", item)));
    box.append(list);
  }
}

function outcome(result, other) {
  if (!result) return el("span", "not written yet", "none");
  const list = el("ul", undefined, "outcome");
  for (const [stage, text] of Object.entries(result)) {
    const differs = other && other[stage] !== text;
    const item = el("li", undefined, differs ? "differs" : "");
    item.append(el("b", stage + ": "), text);
    list.append(item);
  }
  return list;
}

function table(rows) {
  $("rows").replaceChildren(...rows.map(row => {
    const tr = el("tr", undefined, row.new ? (row.same ? "same" : "bad") : "");
    const cells = [el("td", row.title), el("td"), el("td"), el("td", row.new ? (row.same ? "Same" : "Differs") : "")];
    ["Classic release", "Your YAML", "Result"].forEach((label, i) => cells[i + 1].dataset.label = label);
    cells[1].append(outcome(row.classic));
    cells[2].append(outcome(row.new, row.classic));
    tr.append(...cells);
    return tr;
  }));
}

function environments(used) {
  const names = used ? used.map(e => e.name) : Object.keys(checks);
  if (!names.length) return $("environments").replaceChildren(el("p", "None set yet.", "none"));
  $("environments").replaceChildren(...names.map(name => {
    const box = el("div", undefined, "env");
    box.append(el("h3", name));
    const c = checks[name], list = el("ul");
    if (!c) {
      const lead = Object.keys(checks).length ? "No such environment has been set up. " : "";
      box.append(el("p", lead + "No checks: Azure DevOps can create it on first use and deploy straight through.", "warn"));
      return box;
    }
    if (c.approval) {
      const a = c.approval;
      list.append(el("li", `Approval: ${a.approvers.join(", ")}. Self-approval ${a.allowSelfApproval ? "allowed" : "not allowed"}. Expires after ${a.timeoutMinutes / 1440} days.`));
    }
    if (c.alertGate) list.append(el("li", "Query Azure Monitor alerts: no active alerts"));
    if (c.exclusiveLock) list.append(el("li", "Exclusive lock"));
    if (!list.children.length) list.append(el("li", "No checks needed"));
    box.append(list);
    return box;
  }));
}

async function run() {
  if (!$("yaml").value.trim()) {
    table(sample.rows);
    environments();
    return verdict("", "No YAML yet. Start with 1. Convert the tasks.");
  }
  const {status, data} = await call("/api/rehearse", candidate());
  if (status !== 200) {
    table(sample.rows);
    return verdict("bad", "Not passed. " + data.detail);
  }
  table(data.rows);
  environments(data.environments);
  const differ = data.rows.filter(r => !r.same).length;
  if (differ) verdict("bad", `${differ} of ${data.rows.length} situations behave differently. Do not cut over.`);
  else verdict("good", `All ${data.rows.length} situations behave the same. Ready for 4. Cut over.`);
}

async function convert(controls) {
  const {data} = await call("/api/convert", {controls});
  $("yaml").value = data.yaml;
  await run();
}

async function cutover() {
  const {status, data} = await call("/api/cutover", candidate());
  if (status === 200) verdict("good", data.detail, data.record);
  else verdict("bad", data.detail, data.differences);
  $("verdict").scrollIntoView({block: "nearest"});
}

function classic() {
  $("stages").replaceChildren(...sample.stages.map(s => {
    const item = el("li");
    item.append(el("h3", s.name), el("p", s.tasks.join(", "), "tasks"));
    const rules = el("ul");
    if (s.approval) rules.append(el("li", `Approval: ${s.approval.approvers.join(", ")}, not the requester, within ${s.approval.timeoutMinutes / 1440} days`, "rule"));
    s.gates.forEach(g => rules.append(el("li", "Gate: " + g, "rule")));
    if (s.mainOnly) rules.append(el("li", "Artifact filter: main only", "rule"));
    if (s.queue.startsWith("all deploy")) rules.append(el("li", "Queue: deploy all in sequence", "rule"));
    if (s.queue.startsWith("only")) rules.append(el("li", "Queue: deploy latest, cancel the others", "rule"));
    s.groups.forEach(g => rules.append(el("li", "Variable group: " + g)));
    if (!rules.children.length) rules.append(el("li", "No controls"));
    item.append(rules);
    return item;
  }));
}

async function reset() {
  checks = {};
  $("yaml").value = "";
  sample = (await call("/api/sample")).data;
  classic();
  await run();
}

$("reset").onclick = reset;
$("tasks").onclick = () => convert(false);
$("controls").onclick = () => convert(true);
$("checks").onclick = async () => { checks = (await call("/api/checks")).data; await run(); };
$("rehearse").onclick = run;
$("cutover").onclick = cutover;
$("yaml").oninput = () => verdict("", "The YAML changed. Press Rehearse.");
reset();
