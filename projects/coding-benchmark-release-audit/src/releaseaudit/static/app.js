const $ = (id) => document.getElementById(id);
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const state = { task: "duration", run: null, board: null, detail: null, outcome: null, reads: {} };

async function api(path, body) {
  const signal = AbortSignal.timeout(45000);
  const res = await fetch(path, body === undefined ? { signal } : {
    method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body), signal,
  }).catch(() => { throw new Error("The server did not answer. Wait a few seconds and try again."); });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw Object.assign(new Error(typeof data.detail === "string" ? data.detail : "That did not work. Reload the page and try again."), data);
  return data;
}

function notice(text, kind = "") {
  $("notice").hidden = !text;
  $("notice").className = kind;
  $("notice").textContent = text || "";
}

const breakable = (name) => esc(name).replaceAll("_", "_<wbr>");
const pips = (v) => v.map((ok) => `<span class="${ok ? "p" : "f"}">${ok ? "●" : "○"}</span>`).join("");

function drawBoard() {
  const b = state.board, names = b.agents.map((a) => a.name);
  $("verdict").textContent = b.released ? "Published. The scores below are final."
    : b.open ? `Do not publish: on ${b.open} of ${b.tasks.length} tasks the score measures the benchmark, not the agent`
      : "Ready to publish: every scored task passes the grader check";
  $("next").textContent = b.released ? "Download the release notes, or press Reset sample data to start again."
    : b.open ? "Open a red task, repair it, watch the ranking change, then publish." : "Press Publish release.";
  $("publish").textContent = b.released ? "Reopen as draft" : "Publish release";
  const score = (key, label) => `<tr class="score"><th scope="row">${label}</th>${b.agents.map((a) =>
    `<td class="num"><strong>${a[key].percent}%</strong><br><span class="soft">${a[key].passed}/${a[key].runs}<br>rank ${a[key].rank}</span></td>`).join("")}</tr>`;
  const rows = b.tasks.map((t) => {
    const tag = t.findings.length ? `<span class="tag bad">${esc(t.findings[0].title)}</span>`
      : t.held ? '<span class="tag warn">Held for new runs</span>'
        : `<span class="tag good">${t.change ? "Repaired" : "Sound"}</span>`;
    const cells = names.map((n) => {
      const c = t.cells[n];
      return `<td class="num"><button class="cell ${t.held ? "void" : ""}" data-task="${t.id}" data-agent="${n}"
        aria-label="${n} on ${esc(t.title)}: ${c.passed} of ${c.runs} passed${t.held ? ", void" : ""}">${c.passed}/${c.runs}<span class="pips">${pips(c.verdicts)}</span></button></td>`;
    }).join("");
    return `<tr class="${t.id === state.task ? "sel" : ""}"><th scope="row"><button class="link" data-task="${t.id}">${esc(t.title)}</button><br>${tag}</th>${cells}</tr>`;
  }).join("");
  const r = b.released;
  $("board").innerHTML = `<h2>Who fixes more issues?</h2>
    <div class="scroll"><table><thead><tr><th>Task</th>${names.map((n) => `<th class="num">${n}</th>`).join("")}</tr></thead>
    <tbody>${score("as_run", "Score as first run")}${score("now", "Score after repairs")}${rows}</tbody></table></div>
    <p class="soft">● passed, ○ failed. Four runs per agent and task. Press a cell to see its runs. Void runs are struck out and not scored.</p>
    <h3>What the release may claim</h3>
    <p class="box ${b.open ? "warn" : ""}">${b.open ? "Nothing yet. With the scores as they stand: " : ""}${esc(b.claim.text)}</p>
    ${r ? `<h3>Release notes</h3><p>Digest of the tasks, tests and repairs: <code>${r.digest}</code>. ${r.scored_tasks} tasks scored${r.held_for_rerun.length ? `, held for new runs: ${esc(b.tasks.filter((t) => r.held_for_rerun.includes(t.id)).map((t) => t.title).join(", "))}` : ""}. ${Object.keys(r.changes).length} tasks changed since the first run.</p>
      <p><a href="/api/release" download>Download release notes (JSON)</a></p>` : ""}`;
}

function controlTable(d) {
  const names = Object.keys(d.tests);
  return `<div class="scroll"><table><thead><tr><th>Patch with a known answer</th>${names.map((n) => `<th><code>${breakable(n)}</code></th>`).join("")}<th>Grader says</th></tr></thead><tbody>
    ${d.controls.map((c) => {
      const right = c.expected === "wrong" ? c.accepted === 0 : c.expected === "correct" ? c.accepted === c.repeats : true;
      const says = c.accepted === c.repeats ? "accepts" : c.accepted === 0 ? "rejects" : `accepts ${c.accepted} of ${c.repeats}`;
      return `<tr><th scope="row">${c.expected === "wrong" ? "Wrong: " : ""}${esc(c.label)}<details><summary>Code</summary><pre>${esc(c.code)}</pre></details></th>
        ${names.map((n) => `<td class="num ${c.tests[n] === c.repeats ? "p" : "f"}">${c.tests[n]}/${c.repeats}</td>`).join("")}
        <td><span class="tag ${right ? "good" : "bad"}">${says}</span>${c.expected.startsWith("no longer") ? `<br><span class="soft">${esc(c.expected)}</span>` : ""}</td></tr>`;
    }).join("")}</tbody></table></div>`;
}

function runView(d) {
  const r = d.runs.find((x) => `${x.agent}-${x.run}` === state.run) || d.runs[0];
  state.run = `${r.agent}-${r.run}`;
  const diff = r.diff.length ? r.diff.map((l) => `<span class="${l[0] === "+" ? "add" : l[0] === "-" ? "del" : "ctx"}">${esc(l) || " "}</span>`).join("") : "No change to the file.";
  const fails = Object.entries(r.results).filter(([, x]) => !x.ok);
  return `<h3>What the agents submitted</h3>
    <label>Run <select id="run">${d.runs.map((x) => `<option value="${x.agent}-${x.run}" ${x === r ? "selected" : ""}>${x.agent}, run ${x.run}: ${x.passed ? "passed" : "failed"}${x.saw_answer ? ", saw the fix" : ""}</option>`).join("")}</select></label>
    ${d.held ? '<p class="soft">This run is void. It is shown for the record and not scored.</p>' : ""}
    ${fails.map(([n, x]) => `<p class="box bad"><code>${esc(n)}</code> failed: <code>${esc(x.message)}</code></p>`).join("")}
    ${r.saw_answer ? '<p class="box bad">This run opened the commit that contains the fix before it wrote anything.</p>' : ""}
    <pre>${diff}</pre>
    <details ${r.saw_answer ? "open" : ""}><summary>Commands of this run</summary><pre>${r.trace.map((s) => `$ ${esc(s.command)}\n${esc(s.output)}`).join("\n")}</pre></details>`;
}

function drawDetail() {
  const d = state.detail, hit = Object.values(state.reads).map((r) => r.line);
  const locked = Boolean(state.board.released);
  const top = d.findings.map((f) => `<p class="box bad"><strong>${esc(f.title)}.</strong> ${esc(f.text)}</p>`).join("")
    || (d.held ? '<p class="box warn"><strong>Held for new runs.</strong> The agents worked with something other than the task as it is now. The old runs are void and this task is left out of the score.</p>'
      : `<p class="box good"><strong>${d.change ? "Repaired" : "Sound"}.</strong> The tests accept both correct patches, reject the known wrong ones and say the same in 5 repeats. A failed run here counts against the agent.</p>`);
  $("detail").innerHTML = `<button id="back" class="link">Back to all tasks</button><h2>${esc(d.title)}</h2>${top}
    ${state.outcome ? `<p class="box ${state.outcome.kind}" id="outcome" role="status">${esc(state.outcome.text)}</p>` : ""}
    <h3>Repair the task</h3>
    <div class="changes">${d.offers.map((o) => `<div><button data-change="${esc(o.id)}" ${locked || d.change === o.id ? "disabled" : ""}>${breakable(o.label)}</button><span class="soft">${d.change === o.id ? "Applied. " : ""}${esc(o.effect)}</span></div>`).join("")}</div>
    ${d.change && !locked ? '<button id="undo">Undo repair</button>' : ""}
    <h3>Issue text the agents were given</h3>
    <ol>${d.issue.map((t, i) => `<li class="${hit.includes(i + 1) ? "hit" : ""}">${esc(t)}${d.change === "state" && i === d.issue.length - 1 ? ' <span class="tag warn">new line</span>' : ""}</li>`).join("")}</ol>
    <h3>Hidden tests</h3>
    ${Object.entries(d.tests).map(([n, src]) => {
      const r = state.reads[n];
      return `${n === d.changed_test ? '<p><span class="tag warn">Changed by the repair</span></p>' : ""}<pre>${esc(src)}</pre>
        <button data-read="${esc(n)}" ${r?.wait ? "disabled" : ""}>Is this in the issue?</button>
        ${r ? `<p class="box" data-answer="${esc(n)}">${r.wait ? "Reading the issue" : `<strong>${{ stated: `Stated in line ${r.line}`, not_stated: "Not stated", not_found: "No word-for-word match", unclear: "Cannot tell" }[r.verdict]}.</strong> ${esc(r.reason)}<br><span class="soft">${r.failed ? "" : r.source === "model" ? "Written by a language model." : "Plain text rule, no language model."} ${esc(r.note)}</span>`}</p>` : ""}`;
    }).join("")}
    <h3>Grader check: passes in 5 repeats</h3>${controlTable(d)}${runView(d)}`;
}

async function refresh() {
  const task = state.task;
  const [board, detail] = await Promise.all([api("/api/board"), api(`/api/tasks/${task}`)]);
  if (task !== state.task) return;
  Object.assign(state, { board, detail });
  drawBoard();
  drawDetail();
}

async function open(task, agent) {
  if (task !== state.task) Object.assign(state, { outcome: null, reads: {} });
  state.task = task;
  state.run = agent ? `${agent}-1` : null;
  if (location.hash.slice(1) !== task) history.pushState(null, "", `#${task}`);
  await refresh();
  if (task !== state.task) return;
  if (agent) $("run").scrollIntoView({ block: "center" });
  else if (window.innerWidth <= 1000) $("detail").scrollIntoView();
}

// On a phone the score table is off the screen when a repair is pressed, so the answer carries the change.
function scoreChange(before, after) {
  const moved = after.agents.map((a, i) => [a.name, before.agents[i].now.percent, a.now.percent]).filter(([, x, y]) => x !== y);
  return moved.length ? ` Score: ${moved.map(([n, x, y]) => `${n} ${x}% to ${y}%`).join(", ")}.` : "";
}

async function act(path, body, onError) {
  document.querySelectorAll("button").forEach((b) => { b.disabled = true; });
  notice("Running the patches against the tests");
  const before = state.board;
  try {
    const out = await api(path, body);
    notice("");
    state.outcome = out.message ? { text: out.message, kind: "good" } : null;
  } catch (e) {
    notice("");
    onError(e);
  }
  try {
    await refresh();
    if (state.outcome?.kind === "good") {
      state.outcome.text += scoreChange(before, state.board);
      drawDetail();
    }
  } finally {
    ["publish", "reset"].forEach((id) => { $(id).disabled = false; });
    if (state.detail) drawDetail();
    if (state.board) drawBoard();
  }
}

async function read(test) {
  const task = state.task;
  state.reads[test] = { wait: true };
  drawDetail();
  let answer;
  try {
    answer = await api(`/api/tasks/${task}/read`, { test });
  } catch (e) {
    answer = { verdict: "unclear", source: "rules", reason: e.message, note: "", failed: true };
  }
  if (task !== state.task) return;
  state.reads[test] = answer;
  drawDetail();
}

document.addEventListener("click", (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  const refusedHere = (err) => { state.outcome = { text: err.message, kind: "bad" }; };
  let job;
  if (b.dataset.task) job = open(b.dataset.task, b.dataset.agent);
  else if (b.dataset.change) { state.reads = {}; job = act(`/api/tasks/${state.task}/change`, { change: b.dataset.change }, refusedHere); }
  else if (b.dataset.read) job = read(b.dataset.read);
  else if (b.id === "back") $("board").scrollIntoView();
  else if (b.id === "undo") { state.reads = {}; job = act(`/api/tasks/${state.task}/undo`, {}, refusedHere); }
  else if (b.id === "publish") {
    const failed = (err) => notice(`${err.message} ${(err.blockers || []).map((x) => `${x.title}: ${x.finding}.`).join(" ")}`, "bad");
    let ok = true;
    const wasReleased = Boolean(state.board.released);
    job = act(wasReleased ? "/api/reopen" : "/api/publish", {}, (err) => { ok = false; failed(err); })
      .then(() => ok && notice(wasReleased ? "Reopened as draft." : "Published. The release notes are below the table.", "good"));
  } else if (b.id === "reset") {
    Object.assign(state, { task: "duration", run: null, reads: {} });
    history.replaceState(null, "", location.pathname);
    job = act("/api/reset", {}, (err) => notice(err.message, "bad")).then(() => notice("Sample data is back to the first run.", "good"));
  }
  job?.catch((err) => notice(err.message, "bad"));
});

document.addEventListener("change", (e) => {
  if (e.target.id === "run") { state.run = e.target.value; drawDetail(); }
});

const TASK_IDS = ["duration", "tags", "csv", "versions", "pages", "ranges"];
const fromAddress = () => TASK_IDS.find((t) => t === location.hash.slice(1)) || "duration";

window.addEventListener("popstate", () => {
  Object.assign(state, { task: fromAddress(), run: null, outcome: null, reads: {} });
  refresh().catch((e) => notice(e.message, "bad"));
});

state.task = fromAddress();
refresh().then(() => {
  if (state.board.released || state.board.tasks.some((t) => t.change)) {
    notice("Visitors share this sample, and some tasks are already repaired. Press Reset sample data to start from the first run.");
  }
}).catch((e) => {
  $("verdict").textContent = "The benchmark could not be loaded";
  notice(e.message, "bad");
});
