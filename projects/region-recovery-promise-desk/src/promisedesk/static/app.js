const $ = (id) => document.getElementById(id);
const FILE_NAMES = { terraform: "main.tf", manifests: "manifests.yaml", recovery: "recovery.yaml" };
const STORE = "region-recovery-files";
const DAY = 1440;

let files = null;
let sample = null;
let shown = "terraform";
let result = null;
let open = null;
let plan = null;
let turn = 0;

const esc = (text) =>
  String(text).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const list = (items) => (items.length < 2 ? items.join("") : `${items.slice(0, -1).join(", ")} and ${items.at(-1)}`);

async function send(path, body) {
  let answer;
  try {
    answer = await fetch(path, body && {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
  } catch {
    throw new Error("The server did not answer. Your files are still on this page. Try again.");
  }
  const data = await answer.json().catch(() => null);
  if (answer.ok && data) return data;
  const detail = data?.detail;
  if (typeof detail === "string") throw new Error(detail);
  throw new Error(`The server answered ${answer.status}. Try again.`);
}

function fail(error) {
  $("error").textContent = error?.message ?? "";
  $("error").hidden = !error;
  if (!error) return;
  if (!result) $("headline").textContent = "These files cannot be read yet.";
  $("error").scrollIntoView({ block: "center" });
}

// One request at a time: a slow answer to an old question must not overwrite a newer one.
async function work(task) {
  const mine = ++turn;
  fail(null);
  document.querySelectorAll("button").forEach((b) => (b.disabled = true));
  try {
    await task(() => mine === turn);
  } catch (error) {
    if (mine === turn) fail(error);
  } finally {
    if (mine === turn) document.querySelectorAll("button").forEach((b) => (b.disabled = false));
  }
}

const badge = (p) => `<span class="badge ${p.verdict}">${esc(p.label)}</span>`;

function timeBar(p) {
  const share = (minutes) => Math.min(100, (minutes / DAY) * 100);
  const beyond = p.minutes === null || p.minutes > DAY;
  const kind = p.minutes === null ? "never" : p.minutes > p.back_within ? "bad" : "";
  const width = beyond ? 100 : Math.max(1, share(p.minutes));
  const mark = Math.min(99.6, share(p.back_within));
  return `<div class="track" aria-hidden="true"><div class="fill ${kind} ${beyond ? "off" : ""}" style="width:${width}%"></div><i class="mark" style="left:${mark}%"></i></div>`;
}

function showResult() {
  const t = result.tally;
  $("headline").textContent = `If ${result.lost} is lost tonight, ${t.kept} of ${t.total} recovery promises hold.`;
  const gone = t.never.length ? `${list(t.never)} would never come back: the only copy of the data is in the lost region. ` : "";
  $("sub").textContent = `${gone}${t.usd_kept} of ${t.usd_total} in yearly contracts is covered. Click a promise to see the line of code that decides it.`;
  $("promises").tBodies[0].innerHTML = result.promises
    .map(
      (p, i) => `<tr data-i="${i}" class="${open === p.name ? "on" : ""}">
      <td><button class="name" aria-expanded="${open === p.name}">${esc(p.name)}</button></td>
      <td class="time"><b>${esc(p.back)}</b> <span class="quiet small">promised ${esc(p.promised)}</span>${timeBar(p)}</td>
      <td data-label="Data lost:"><b>${esc(p.loss)}</b> <span class="quiet small">allowed ${esc(p.lose_at_most)}</span></td>
      <td>${badge(p)}</td><td class="num" data-label="Contracts a year:">${esc(p.usd)}</td></tr>`,
    )
    .join("");
  showWhy();
  $("notes").hidden = !result.notes.length;
  $("notes").innerHTML = `<b>Not judged</b><ul>${result.notes.map((n) => `<li>${esc(n)}</li>`).join("")}</ul>`;
  const lane = 480;
  const part = (minutes) => Math.min(100, (minutes / lane) * 100);
  $("night").tBodies[0].innerHTML = result.steps
    .map((s) => {
      const middle = s.start + s.hands;
      return `<tr><td class="fix">${esc(s.from)}</td><td>${esc(s.title)}${s.estimate ? ' <span class="badge unknown">never drilled</span>' : ""}
      ${s.why ? `<div class="quiet small">${esc(s.why)}</div>` : ""}</td><td class="fix">${s.person ? `Person ${s.person}` : "Nobody"}</td><td class="fix">${esc(s.until)}</td>
      <td class="lane"><div class="gantt"><i class="hands" style="left:${part(s.start)}%;width:${part(middle) - part(s.start)}%"></i><i class="runs" style="left:${part(middle)}%;width:${part(s.end) - part(middle)}%"></i></div></td></tr>`;
    })
    .join("");
}

function evidence(e) {
  const where = e.line ? `<div class="where">${esc(e.file)}, line ${e.line}</div><pre>${esc(e.code)}</pre>` : "";
  return `<p>${esc(e.text)}</p>${where}`;
}

function showWhy() {
  const p = result.promises.find((x) => x.name === open);
  $("why").hidden = !p;
  if (!p) return;
  const road = p.chain
    .map(
      (s) => `<li><b>${esc(s.title)}</b>: starts after ${esc(s.from)}, takes ${esc(s.took)}${s.estimate ? " (a guess, never drilled)" : ""}
      ${s.evidence ? `<div class="quiet small">${esc(s.evidence.text)}${s.evidence.line ? ` <span class="where">${esc(s.evidence.file)}, line ${s.evidence.line}</span>` : ""}</div>` : ""}</li>`,
    )
    .join("");
  $("why").innerHTML = `<h2>${esc(p.name)} ${badge(p)}</h2><p>${esc(p.sentence)}</p>
    ${p.causes.map(evidence).join("")}
    ${road ? `<h3>The chain that sets the time</h3><ol class="road">${road}</ol>` : ""}
    ${p.conditions.length ? `<p>Counts on this: ${esc(p.conditions.join("; "))}.</p>` : ""}
    ${p.estimates.length ? `<p>Never timed in a drill: ${esc(p.estimates.join(", "))}.</p>` : ""}`;
}

function showPlan() {
  $("applied").innerHTML = "";
  if (!plan) {
    $("plan").innerHTML = "";
    return;
  }
  const t = plan.tally;
  const rows = plan.funded
    .map(
      (f) => `<tr><td><b>${esc(f.title)}</b>${f.by_hand ? `<div class="quiet small">By hand: ${esc(f.by_hand)}</div>` : ""}</td>
      <td class="num">${f.days}</td><td class="num">${esc(f.usd)}</td><td class="small">${f.without.map((w) => `<div>${esc(w)}</div>`).join("")}</td></tr>`,
    )
    .join("");
  const left = plan.left
    .map((f) => `<tr><td>${esc(f.title)}</td><td class="num">${f.days}</td><td class="num">${esc(f.usd)}</td><td class="small">${esc(f.why)}</td></tr>`)
    .join("");
  const head = (last) =>
    `<thead><tr><th>Change</th><th class="num">Days</th><th class="num">A month</th><th>${last}</th></tr></thead>`;
  const how = plan.exact
    ? `${plan.tried.toLocaleString("en")} combinations were measured, which is all of them.`
    : `${plan.tried.toLocaleString("en")} likely combinations were measured. There are too many to try all, so a better plan may exist.`;
  $("plan").innerHTML = `<div class="result">
    <p class="big">${plan.funded.length ? `${plan.funded.length === 1 ? "Fund this one change" : `Fund these ${plan.funded.length}`}: ${plan.days} ${plan.days === 1 ? "day" : "days"}, ${esc(plan.usd)} a month. Then ${t.kept} of ${t.total} promises hold.` : `Nothing to fund inside this budget. ${t.kept} of ${t.total} promises hold.`}</p>
    <ul class="chips">${plan.outcomes.map((o) => `<li>${badge({ ...o, label: `${o.name}: ${o.label.toLowerCase()}` })}</li>`).join("")}</ul>
    ${rows ? `<div class="scroll"><table>${head("Without it")}<tbody>${rows}</tbody></table></div>` : ""}
    ${plan.advice.map((a) => `<p style="margin-top:12px">${esc(a)}</p>`).join("")}
    <p class="quiet small" style="margin-top:12px">${how}</p>
    ${plan.funded.length ? '<button id="apply" type="button">Write these changes into the files</button>' : ""}
    ${left ? `<details><summary>${plan.left.length} changes not funded, and why</summary><div class="scroll"><table>${head("Why not")}<tbody>${left}</tbody></table></div></details>` : ""}
    <h3>Note for the board</h3><textarea class="board" id="board" aria-label="Note for the board">${esc(plan.note)}</textarea></div>`;
}

function showDiff(answer) {
  const paint = (text) =>
    text
      .split("\n")
      .map((line) => {
        const kind = /^(\+\+\+|---|@@)/.test(line) ? "at" : line[0] === "+" ? "add" : line[0] === "-" ? "del" : "same";
        return `<span class="${kind}">${esc(line) || " "}</span>`;
      })
      .join("");
  const t = answer.result.tally;
  const agreed = t.kept === plan.tally.kept && t.usd_kept === plan.tally.usd_kept;
  $("applied").innerHTML = `<div class="result"><p class="big">Written. The changed files were read again from the start: ${t.kept} of ${t.total} promises hold${agreed ? ", as planned." : `. The plan said ${plan.tally.kept}.`}</p>
    <p class="quiet">Nothing was sent to a cloud account. Download the files below, or take this diff to a pull request.</p>
    ${answer.diffs.map((d) => `<pre tabindex="0">${paint(d.text)}</pre>`).join("")}</div>`;
}

function keep() {
  try {
    sessionStorage.setItem(STORE, JSON.stringify(files));
  } catch {
    // A full or blocked store only means that a reload starts with the sample again.
  }
}

const crew = () => Number($("people").value) || undefined;
const budget = () => ({ engineer_days: Number($("days").value), usd_per_month: Number($("usd").value) });

function fillBudget(from) {
  $("days").value = from.engineer_days;
  $("usd").value = from.usd_per_month;
  $("people").value = from.people_in_file;
}

function showFile() {
  $("editor").value = files[shown];
  document.querySelectorAll("[data-file]").forEach((b) => b.setAttribute("aria-selected", b.dataset.file === shown));
}

async function readFiles(current) {
  const answer = await send("/api/check", files);
  if (!current()) return;
  result = answer;
  plan = null;
  if (!result.promises.some((p) => p.name === open)) open = null;
  fillBudget(result);
  showResult();
  showPlan();
  keep();
}

$("promises").addEventListener("click", (event) => {
  const row = event.target.closest("tbody tr");
  if (!row) return;
  const name = result.promises[row.dataset.i].name;
  open = open === name ? null : name;
  showResult();
  $("promises").querySelector(`tr[data-i="${row.dataset.i}"] button`).focus({ preventScroll: true });
});

$("budget").addEventListener("submit", (event) => {
  event.preventDefault();
  work(async (current) => {
    const [checked, planned] = await Promise.all([
      send("/api/check", { ...files, people: crew() }),
      send("/api/plan", { ...files, people: crew(), ...budget() }),
    ]);
    if (!current()) return;
    result = checked;
    plan = planned;
    showResult();
    showPlan();
  });
});

$("plan").addEventListener("click", (event) => {
  if (event.target.id !== "apply") return;
  work(async (current) => {
    const answer = await send("/api/apply", { ...files, people: crew(), fixes: plan.funded.map((f) => f.id) });
    if (!current()) return;
    files = answer.files;
    result = answer.result;
    showResult();
    showFile();
    showDiff(answer);
    $("apply").remove();
    keep();
  });
});

$("editor").addEventListener("input", () => {
  files[shown] = $("editor").value;
  $("state").textContent = "Changed. The results above are for the text before.";
  plan = null;
  showPlan();
  keep();
});

document.querySelectorAll("[data-file]").forEach((button) =>
  button.addEventListener("click", () => {
    shown = button.dataset.file;
    showFile();
  }),
);

$("open").addEventListener("change", async () => {
  const [file] = $("open").files;
  if (!file) return;
  if (file.size > 150_000) return fail(new Error("At most 150,000 characters in each file."));
  files[shown] = await file.text();
  $("open").value = "";
  showFile();
  $("state").textContent = `${file.name} is now ${FILE_NAMES[shown]}. Press Read the files again.`;
  plan = null;
  showPlan();
});

$("save").addEventListener("click", () => {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob([files[shown]], { type: "text/plain" }));
  link.download = FILE_NAMES[shown];
  link.click();
  URL.revokeObjectURL(link.href);
});

$("read").addEventListener("click", () =>
  work(async (current) => {
    await readFiles(current);
    if (!current()) return;
    $("state").textContent = "";
    $("verdict").scrollIntoView();
  }),
);

$("reset").addEventListener("click", () =>
  work(async (current) => {
    sample ??= await send("/api/sample");
    if (!current()) return;
    files = { ...sample };
    open = null;
    $("state").textContent = "";
    showFile();
    await readFiles(current);
  }),
);

work(async (current) => {
  sample = await send("/api/sample");
  try {
    files = JSON.parse(sessionStorage.getItem(STORE));
  } catch {
    files = null;
  }
  if (!files || Object.keys(FILE_NAMES).some((k) => typeof files[k] !== "string")) files = { ...sample };
  showFile();
  await readFiles(current);
});
