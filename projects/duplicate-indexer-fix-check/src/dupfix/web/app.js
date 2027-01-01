"use strict";
const $ = (id) => document.getElementById(id);
const el = (tag, text, cls) => {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
};
const rule = () => document.querySelector('input[name="rule"]:checked').value;

let view = null;      // what the page shows now
let saved = null;     // the saved run, when every live set is taken
let tourClosed = false;
let timer = null;

function problem(text) {
  $("problem").textContent = text || "";
  $("problem").hidden = !text;
}

async function call(path, body) {
  const options = body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) };
  const response = await fetch(path, options);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : "That did not work. Reload the page.");
  return data;
}

function take(data) {
  if (data.mode === "saved") {
    saved = data.saved;
    view = saved.start;
  } else {
    saved = null;
    view = data;
  }
  render();
  watch();
}

function watch() {
  clearTimeout(timer);
  if (view.job && view.job.running && !saved) {
    timer = setTimeout(async () => {
      try { take(await call("/api/state")); } catch (error) { problem(error.message); }
    }, 500);
  }
}

async function act(path, body, savedName) {
  problem("");
  if (saved) {
    view = saved[savedName];
    render();
    return;
  }
  try {
    take(await call(path, body));
  } catch (error) {
    problem(error.message);
    try { take(await call("/api/state")); } catch (again) { problem(again.message); }
  }
}

function tableRows(table, head, lines) {
  table.replaceChildren();
  const top = table.createTHead().insertRow();
  head.forEach((text) => top.append(el("th", text)));
  const body = table.createTBody();
  lines.forEach((cells) => {
    const row = body.insertRow();
    cells.forEach((cell) => row.append(el("td", String(cell))));
  });
}

function servers() {
  const body = $("servers").tBodies[0];
  body.replaceChildren();
  view.rows.forEach((server) => {
    const row = body.insertRow();
    row.className = server.status;
    const name = el("td", server.server);
    const short = [server.memory.low ? "memory" : "", server.disk.low ? "disk" : ""].filter(Boolean).join(" and ");
    if (server.note) name.append(el("small", server.note));
    else if (short) name.append(el("small", "short of " + short));
    const memory = el("td", `${server.memory.available} of ${server.memory.total} MB`, server.memory.low ? "low" : "");
    const disk = el("td", `${server.disk.free} of ${server.disk.size} MB`, server.disk.low ? "low" : "");
    let running = server.programs;
    if (view.job && view.job.running && view.job.progress[server.server]) running += ` · ${view.job.progress[server.server]}`;
    row.append(name, memory, disk, el("td", running));
  });
}

function cause() {
  const found = view.found;
  $("cause").hidden = !found;
  if (!found) return;
  const m = found.memory;
  tableRows($("memory"), ["total", "used", "free", "cache", "available"],
    [[`${m.total} MB`, `${m.used} MB`, `${m.free} MB`, `${m.cache} MB`, `${m.available} MB`]]);
  tableRows($("programs"), ["memory", "project", "apps asking", "program", "running for", "PID"],
    found.programs.map((p) => [`${p.mb} MB`, p.project,
      p.asked === null ? "not asked" : p.asked ? "yes" : "no", p.program, `${p.age_s} s`, p.pid]));
  tableRows($("folders"), ["KB", "folder on server 3"], found.folders.map((f) => [f.kb, f.path]));
  $("sentence").textContent = found.cause;
  $("why").textContent = found.why;
}

function perServer(list, items) {
  list.replaceChildren();
  items.forEach((item) => {
    const line = el("li", undefined, item.dark || item.failed ? "dark" : item.changes === false ? "still" : "");
    const text = el("div");
    item.lines.forEach((sentence) => text.append(el("div", sentence)));
    if (item.dark) text.append(el("div", item.dark, "warning"));
    if (item.failed) text.append(el("div", `Failed: ${item.failed}`, "warning"));
    if (item.recap) {
      const r = item.recap;
      text.append(el("div", `ok=${r.ok} changed=${r.changed} failed=${r.failures}`, "recap"));
    }
    line.append(el("b", item.server), text);
    list.append(line);
  });
}

function running(kinds) {
  return view.job && view.job.running && kinds.includes(view.job.kind);
}

function progressText() {
  if (view.job.waiting) return "Another visitor's run is going. Yours starts when it ends.";
  const done = Object.entries(view.job.progress).map(([server, step]) => `${server}: ${step}`);
  return done.length ? done.join(" · ") : "Ansible is starting…";
}

function tryOut() {
  $("try").hidden = !view.found;
  const blocked = view.blocked.tryout;
  $("tryout").disabled = Boolean(blocked);
  $("tryout-reason").textContent = running(["tryout"]) ? progressText() : blocked;
  document.querySelectorAll('input[name="rule"]').forEach((radio) => {
    radio.disabled = Boolean(blocked) || Boolean(saved && view.first_done);
  });
  const result = view.tryout;
  $("verdict").hidden = !result;
  $("tryout-list").hidden = !result;
  $("tryout-command").textContent = result ? `Tried ${result.when}. Ran: ${result.command} (${result.seconds} s)` : "";
  if (!result) return;
  document.querySelector(`input[name="rule"][value="${result.rule}"]`).checked = true;
  $("verdict").textContent = result.verdict;
  $("verdict").className = "verdict " + (result.safe ? "ok" : "bad");
  perServer($("tryout-list"), result.servers);
}

const RUN_NAMES = { first: "Server 3", others: "The other five", again: "Second run over all six" };

function fixing() {
  $("fix").hidden = !(view.tryout || view.first_done);
  $("first").disabled = Boolean(view.blocked.first);
  $("others").disabled = Boolean(view.blocked.others);
  $("break").disabled = Boolean(view.blocked.others);
  const reason = view.first_done ? view.blocked.others : view.blocked.first;
  $("fix-reason").textContent = running(["first", "others"]) ? progressText()
    : view.first_done ? reason : reason || view.blocked.others;
  const run = view.run;
  $("run").hidden = !run;
  $("match").hidden = !view.match;
  if (view.match) {
    $("match").textContent = `End state is what the try-out said a whole run would leave: ${view.match.same} of ${view.match.of} servers.`;
    $("match").className = "verdict " + (view.match.same === view.match.of ? "ok" : "bad");
  }
  if (!run) return;
  let head = `${RUN_NAMES[run.kind]}: finished in ${run.seconds} s.`;
  if (run.broken) head = `${RUN_NAMES[run.kind]}: broken off after the first copy was stopped, on ${run.broken}. Press Fix the others to run it again.`;
  else if (run.code !== 0) head = `${RUN_NAMES[run.kind]}: stopped on a failure.`;
  else if (run.servers.every((s) => s.recap && s.recap.changed === 0)) head += " changed=0 on every server: nothing left to do.";
  $("run-head").textContent = head;
  $("run-head").className = "verdict " + (run.code === 0 ? "ok" : "bad");
  perServer($("run-list"), run.servers);
  $("output").textContent = `$ ${run.command}\n${run.output}`;
}

function after() {
  $("after").hidden = !view.first_done;
  $("restart").disabled = Boolean(view.blocked.restart);
  $("again").disabled = Boolean(view.blocked.again);
  $("after-reason").textContent = running(["again"]) ? progressText() : view.blocked.again;
  const result = view.restart;
  $("restart-list").hidden = !result;
  if (!result) return;
  const count = (list) => `${list.length} indexer${list.length === 1 ? "" : "s"} running (project ${list.join(" and ")})`;
  perServer($("restart-list"), [
    { server: "With the name", lines: [`Folder renamed from ${result.was} to ${result.folder} and started: ${count(result.with_name)}.`] },
    { server: "Without it", lines: [`The same two starts on a scratch copy: ${count(result.without_name)}. The twin is back.`], dark: "" },
  ]);
}

function tour() {
  const line = $("tour");
  line.hidden = tourClosed;
  if (tourClosed) return;
  if (view.others_done) {
    const close = el("button", "Close the tour", "second");
    close.type = "button";
    close.onclick = () => { tourClosed = true; tour(); };
    line.replaceChildren(document.createTextNode("Step 4 of 4 done: the extra copies are stopped. "), close);
    return;
  }
  const safe = view.tryout && view.tryout.safe;
  line.textContent = !view.found ? "Step 1 of 4: press Find the cause on server 3."
    : view.first_done ? "Step 4 of 4: press Fix the others."
    : safe ? "Step 3 of 4: press Fix server 3."
    : view.tryout ? "Step 2 of 4: choose another rule until all six are safe."
    : "Step 2 of 4: press Try the fix without changing anything.";
}

function render() {
  $("banner").hidden = !saved;
  $("banner").textContent = saved ? "Three visitors are using the live servers right now, so this is a saved run, recorded earlier. The buttons step through it. Reset sample data tries for live servers again." : "";
  servers();
  $("find-box").hidden = Boolean(view.found);
  $("find").disabled = Boolean(view.blocked.find);
  cause();
  tryOut();
  fixing();
  after();
  tour();
  $("reset").disabled = Boolean(view.job && view.job.running && !saved);
  $("working").textContent = view.job && view.job.error ? view.job.error : view.job && view.job.running ? "Working…" : "";
}

$("find").onclick = async () => {
  await act("/api/find", {}, "found");
  $("cause").scrollIntoView({ behavior: "smooth" });
};
$("tryout").onclick = () => act("/api/tryout", { rule: rule() }, `tryout:${rule()}`);
document.querySelectorAll('input[name="rule"]').forEach((radio) => {
  radio.onchange = () => { if (view.tryout) $("tryout").onclick(); };
});
$("first").onclick = () => act("/api/fix-first", {}, "first");
$("others").onclick = () => act("/api/fix-others", { break_off: false }, "others");
$("break").onclick = () => act("/api/fix-others", { break_off: true }, "broken");
$("restart").onclick = () => act("/api/restart", {}, "restart");
$("again").onclick = () => act("/api/again", {}, "again");
$("reset").onclick = async () => {
  problem("");
  $("working").textContent = "Building a fresh set…";
  $("reset").disabled = true;
  try {
    const data = await call("/api/reset", {});
    tourClosed = false;
    document.querySelector('input[name="rule"][value="older"]').checked = true;
    take(data);
    window.scrollTo({ top: 0 });
  } catch (error) {
    problem(error.message);
    render();
  }
};

call("/api/state").then(take).catch((error) => problem(error.message));
