const $ = id => document.getElementById(id);
let sample, checks = {}, controlsWritten = false, queue = Promise.resolve();

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

async function call(path, body) {
  const options = body ? {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)} : {};
  const response = await fetch(path, {...options, signal: AbortSignal.timeout(15000)});
  return {status: response.status, data: await response.json()};
}

const candidate = () => ({yaml: $("yaml").value, environments: checks});

function verdict(kind, text, items = [], next = "") {
  const box = $("verdict");
  box.className = "verdict " + kind;
  box.replaceChildren(el("strong", text));
  if (items.length) {
    const list = el(kind === "good" ? "ol" : "ul");
    items.forEach(item => list.append(el("li", item)));
    box.append(list);
  }
  if (next) box.append(el("p", next));
}

// The filled button is the one to press next.
function highlight(id) {
  ["tasks", "controls", "checks", "cutover", "rehearse"].forEach(b => $(b).classList.toggle("primary", b === id));
}

function nextStep() {
  if (!controlsWritten) {
    highlight("controls");
    return "Next: 2. Add controls to the YAML.";
  }
  if (!Object.keys(checks).length) {
    highlight("checks");
    return "Next: 3. Set environment checks. Approvals, gates and locks cannot be written in the file.";
  }
  highlight("controls");
  return "Correct the YAML below, or press 2. Add controls to the YAML to write it again.";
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
  $("rows").className = "";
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
  if (!names.length) return $("environments").replaceChildren(el("p", "No environment yet.", "none"));
  $("environments").replaceChildren(...names.map(name => {
    const box = el("div", undefined, "env");
    box.append(el("h3", name));
    const c = checks[name], list = el("ul");
    if (!c) {
      box.append(el("p", Object.keys(checks).length
        ? "This environment has no checks. Azure DevOps can create it on first use and deploy without approval."
        : "No checks set yet.", "warn"));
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
    highlight("tasks");
    return verdict("", "No YAML yet. Start with 1. Convert the tasks.");
  }
  const {status, data} = await call("/api/rehearse", candidate());
  if (status !== 200) {
    return unread("Not cleared. " + data.detail);
  }
  table(data.rows);
  environments(data.environments);
  const differ = data.rows.filter(r => !r.same).length;
  if (differ) return verdict("bad", `${differ} of ${data.rows.length} comparisons differ. Do not cut over.`, [], nextStep());
  highlight("cutover");
  verdict("good", `All ${data.rows.length} comparisons are the same.`, [], "Next: 4. Cut over.");
}

function unread(text) {
  table(sample.rows);
  environments();
  highlight("controls");
  verdict("bad", text, [], "Correct the YAML below, or press 2. Add controls to the YAML to write it again.");
}

async function convert(controls) {
  const {data} = await call("/api/convert", {controls});
  $("yaml").value = data.yaml;
  controlsWritten = controls;
  await run();
}

async function cutover() {
  const {status, data} = await call("/api/cutover", candidate());
  if (data.rows) {
    table(data.rows);
    environments(data.environments);
  }
  if (status === 200) return verdict("good", data.detail, data.record);
  if (status !== 409) return unread("Cut over refused. " + data.detail);
  if (!data.rows) highlight("tasks");
  verdict("bad", data.detail, data.differences, data.rows ? nextStep() : "Start with 1. Convert the tasks.");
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
  controlsWritten = false;
  $("yaml").value = "";
  sample = (await call("/api/sample")).data;
  classic();
  await run();
}

// Presses run one after another, so a quick second press cannot overtake the first.
function act(work) {
  queue = queue.then(async () => {
    if (!sample) await reset();
    await work();
  }).catch(() => verdict("bad", "The server did not answer. "
    + ($("yaml").value.trim() ? "Your YAML is still here. Press the button again." : "Press 1. Convert the tasks to try again.")));
  return queue;
}

function press(id, work) {
  $(id).onclick = async () => {
    await act(work);
    if (id === "reset") return;
    const box = $("verdict").getBoundingClientRect();
    if (box.top < 0 || box.bottom > innerHeight * 0.6) $("steps").scrollIntoView({block: "start"});
  };
}

press("reset", async () => { await reset(); scrollTo(0, 0); });
press("tasks", () => convert(false));
press("controls", () => convert(true));
press("checks", async () => { checks = (await call("/api/checks")).data; await run(); });
press("rehearse", run);
press("cutover", cutover);
$("yaml").oninput = () => {
  $("rows").className = "stale";
  highlight("rehearse");
  verdict("", "The YAML changed. Press Rehearse to compare it again.");
};
act(() => {});
