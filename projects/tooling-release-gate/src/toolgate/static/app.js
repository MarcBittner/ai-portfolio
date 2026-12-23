const state = { changes: new Set(), retested: new Set() };
const $ = (id) => document.getElementById(id);

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

function row(cells) {
  const tr = el("tr");
  cells.forEach((c) => {
    const td = el("td");
    td.append(c instanceof Node ? c : String(c));
    tr.append(td);
  });
  return tr;
}

async function post(path) {
  const res = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ changes: [...state.changes], retested: [...state.retested] }),
  });
  if (!res.ok) throw new Error((await res.json()).detail || "The request failed.");
  return res;
}

function verdict(data) {
  const box = $("verdict");
  box.className = data.ready ? "ready" : "blocked";
  box.replaceChildren(el("strong", data.ready ? "Ready to release tooling" : `Not ready: ${data.blockers.length} open items`));
  if (!data.ready) {
    const list = el("ul");
    data.blockers.forEach((b) => list.append(el("li", b)));
    box.append(list);
  }
  const s = data.schedule;
  box.append(el("p", `Longest retest ${s.retest_days} days. Schedule float left: ${s.float_days} days.`));
}

function requirements(items) {
  const words = { pass: "Pass", fail: "Fail", unproven: "Predicted, not tested" };
  $("requirements").replaceChildren(...items.map((r) => {
    const tile = el("div", undefined, `tile ${r.status}`);
    tile.dataset.id = r.id;
    tile.append(
      el("span", r.name, "label"),
      el("strong", `${r.key === "cost" ? r.value.toFixed(2) : r.value.toLocaleString("en-US")} ${r.unit}`),
      el("span", `${r.rule === "max" ? "at most" : "at least"} ${r.limit.toLocaleString("en-US")}`),
      el("span", words[r.status], "state"),
      el("span", r.source, "source"),
    );
    return tile;
  }));
}

function changes(items) {
  $("changes").replaceChildren(...items.map((c) => {
    const card = el("label", undefined, `card${c.applied ? " on" : ""}`);
    const box = el("input");
    box.type = "checkbox";
    box.checked = c.applied;
    box.value = c.id;
    box.addEventListener("change", () => {
      if (box.checked) state.changes.add(c.id);
      else { state.changes.delete(c.id); state.retested.delete(c.id); }
      refresh();
    });
    const head = el("span", undefined, "title");
    head.append(box, el("b", c.title));
    const delta = `${c.cost >= 0 ? "+" : ""}${c.cost.toFixed(2)} USD · ${c.mass >= 0 ? "+" : ""}${c.mass} g · retest ${c.days} days`;
    card.append(head, el("span", `${c.from} → ${c.to}`), el("span", delta, "source"),
      el("span", c.retested ? `Retest in: ${c.retest}` : `Retest needed: ${c.retest}`, c.retested ? "done" : "source"));
    return card;
  }));
}

function tables(data) {
  $("failures").replaceChildren(...data.failures.map((f) => {
    const name = el("span");
    name.append(el("b", f.item), el("br"), f.mode);
    const why = el("details");
    why.append(el("summary", "Root cause"));
    const list = el("ol");
    f.why.forEach((w) => list.append(el("li", w)));
    why.append(list);
    return row([name, f.effect, f.s, f.o, f.d, f.rpn, el("span", f.status, `pill ${f.status.split(" ")[0]}`), why]);
  }));
  $("testers").replaceChildren(...data.testers.map((t) =>
    row([t.id, t.hand, el("span", t.comfort, t.comfort < 4 ? "low" : ""), t.said])));
  $("bom").replaceChildren(...data.bom.map((b) =>
    row([b.part, b.name, b.cost.toFixed(2), b.mass, b.changes.join(", ")])));
}

async function refresh() {
  $("ecr").hidden = true;
  $("message").textContent = "";
  try {
    const data = await (await post("/api/review")).json();
    verdict(data);
    requirements(data.requirements);
    changes(data.changes);
    tables(data);
  } catch (err) {
    $("message").textContent = err.message;
  }
}

$("retest").addEventListener("click", async () => {
  if (!state.changes.size) { $("message").textContent = "Tick at least one design change first."; return; }
  state.changes.forEach((id) => state.retested.add(id));
  await refresh();
  $("message").textContent = "Retest results recorded for every ticked change.";
});

$("record").addEventListener("click", async () => {
  try {
    const text = await (await post("/api/change-record")).text();
    $("ecr").textContent = text;
    $("ecr").hidden = false;
    $("message").textContent = "";
  } catch (err) {
    $("message").textContent = err.message;
  }
});

$("reset").addEventListener("click", () => {
  state.changes.clear();
  state.retested.clear();
  refresh();
});

refresh();
