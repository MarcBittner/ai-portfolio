const $ = (id) => document.getElementById(id);
let state = null;
let open = null;

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

async function call(path, method = "GET") {
  const response = await fetch(path, { method });
  if (!response.ok) throw new Error(`${response.status} ${path}`);
  state = await response.json();
  render();
}

function row(cells) {
  const tr = el("tr");
  for (const cell of cells) {
    const td = el("td");
    td.append(cell);
    tr.append(td);
  }
  return tr;
}

function render() {
  const { go_live: gate, tests, changes } = state;
  $("golive").className = `golive ${gate.ready ? "ready" : "blocked"}`;
  $("golive").textContent = gate.ready
    ? `Go-live: ready. All ${tests.length} acceptance tests pass on the current interface configuration.`
    : `Go-live: blocked. ${gate.open_tests.length} of ${tests.length} tests are not passing.`;

  $("tests").replaceChildren(...tests.map((t) => {
    const view = el("button", "Open trace");
    view.disabled = !t.result;
    view.setAttribute("aria-label", `Open trace ${t.id}`);
    view.onclick = () => { open = t.id; render(); $("tracebox").scrollIntoView(); };
    return row([t.id, t.name, el("span", t.status, `tag ${t.status.replace(" ", "-")}`), view]);
  }));

  $("changes").replaceChildren(...changes.map((c) =>
    row([c.id, c.title, c.link, el("span", c.applied ? "applied" : "open", `tag ${c.applied ? "pass" : "not-run"}`)])));

  const test = tests.find((t) => t.id === open);
  $("tracebox").hidden = !test || !test.result;
  if ($("tracebox").hidden) return;
  const result = test.result;
  $("tracetitle").textContent = `Message trace: ${test.id} ${test.name}`;
  $("finding").textContent = (test.status === "re-test" ? "From the previous configuration. Run the tests again. " : "") + result.finding;
  $("fix").replaceChildren();
  const change = changes.find((c) => c.id === result.change);
  if (change) {
    const button = el("button", change.applied ? `${change.id} applied` : `Apply ${change.id}`, "primary");
    button.disabled = change.applied;
    button.onclick = () => call(`/api/changes/${change.id}/apply`, "POST");
    $("fix").append(el("p", `${change.id}: ${change.title}. Before: ${change.before}. After: ${change.after}.`), button);
  }
  $("trace").replaceChildren(...result.trace.map((hop) => {
    const li = el("li", undefined, hop.fault ? "fault" : "");
    li.append(el("strong", `${hop.from} → ${hop.to}`), ` ${hop.message} · ${hop.protocol}`, el("pre", JSON.stringify(hop.payload)));
    if (hop.fault) li.append(el("p", hop.fault, "why"));
    return li;
  }));
}

$("run").onclick = () => call("/api/tests/run", "POST");
$("reset").onclick = () => { open = null; call("/api/reset", "POST"); };
call("/api/state");
