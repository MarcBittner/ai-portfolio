const $ = (id) => document.getElementById(id);
let samples = {}, state = { notes: "", client: "the client", answers: {}, chosen: null, people: 1 };
let token = null, result = null, seq = 0;

function el(tag, text, props) {
  const n = Object.assign(document.createElement(tag), props || {});
  if (text !== undefined) n.textContent = text;
  return n;
}

async function post(path, body) {
  const r = await fetch(path, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || "The server did not answer.");
  return r;
}

function revoke() {
  token = null;
  $("copy").disabled = true;
  $("sow").hidden = true;
  $("approval").textContent = "Not approved. No scope of work exists yet.";
}

async function refresh() {
  const mine = ++seq;
  revoke();
  try {
    const r = await (await post("api/analyse", state)).json();
    if (mine !== seq) return;
    result = r;
    $("error").textContent = "";
    $("out").hidden = false;
    state.chosen = r.chosen;
    draw();
  } catch (e) {
    if (mine !== seq) return;
    $("error").textContent = e.message;
    $("out").hidden = true;
  }
}

function answer(line, key, value) {
  const a = state.answers[line] || (state.answers[line] = {});
  if (value === null) delete a[key]; else a[key] = value;
  refresh();
}

function number(t, key, label, max) {
  const wrap = el("label", label + " ", { className: t[key] === null && t.hours === null ? "gap" : "" });
  const input = el("input", undefined, { type: "number", min: 0.1, max, step: "any", value: t[key] === null ? "" : t[key] });
  input.addEventListener("change", () => {
    const v = input.value === "" ? null : Math.min(max, Number(input.value));
    answer(t.line, key, v > 0 ? v : null);
  });
  wrap.append(input);
  return wrap;
}

function draw() {
  const r = result;
  $("summary").textContent = `${r.tasks.length} tasks found, ${r.hours_today} hours of work a month. First build: ${r.chosen.length} task(s), about ${r.hours_saved} hours saved a month, ${r.days} build days, ${r.weeks} week(s).`;
  $("tasks").replaceChildren(...r.tasks.map((t) => {
    const inside = r.chosen.includes(t.line);
    const box = el("input", undefined, { type: "checkbox", id: "pick" + t.line, checked: inside, disabled: t.lane === "person" });
    box.addEventListener("change", () => {
      state.chosen = box.checked ? [...r.chosen, t.line] : r.chosen.filter((n) => n !== t.line);
      refresh();
    });
    const pick = el("div", undefined, { className: "pick" });
    pick.append(box, el("label", `Line ${t.line}: ${t.text}`, { htmlFor: box.id }));
    const lane = el("select");
    for (const [k, v] of Object.entries(r.lanes)) lane.append(el("option", v, { value: k, selected: k === t.lane }));
    lane.addEventListener("change", () => answer(t.line, "lane", lane.value));
    const laneWrap = el("label", "Who does it ");
    laneWrap.append(lane);
    const fields = el("div", undefined, { className: "fields" });
    fields.append(number(t, "volume", "Times a month", 100000), number(t, "minutes", "Minutes each", 480), laneWrap);
    const why = t.answered.includes("lane") ? "You chose who does it." : `Sorted on the word "${t.why}".`;
    const hours = t.hours === null ? "Hours unknown, not counted." : `${t.hours} hours a month, ${t.saved} saved.`;
    const d = el("div", undefined, { className: "task" + (inside ? " in" : "") });
    d.append(pick, fields, el("small", `${hours} ${why}`));
    return d;
  }));
  const asks = [...r.questions.map((q) => q.ask + (q.blocks ? " (needed before approval)" : "")), ...r.assumptions];
  $("questions").replaceChildren(...(asks.length ? asks : ["Nothing open."]).map((a) => el("li", a)));

  const scope = r.tasks.filter((t) => r.chosen.includes(t.line));
  const list = (items) => { const u = el("ul"); u.append(...items.map((x) => el("li", x))); return u; };
  $("viewClient").replaceChildren(
    el("p", scope.length ? `In about ${r.weeks} week(s) these jobs get shorter. Anything that sends or pays waits for one of your people.` : "Tick at least one task to see a plan."),
    list(scope.map((t) => `${t.text} → ${r.lanes[t.lane].toLowerCase()}`)));
  $("viewBuild").replaceChildren(
    el("p", `${r.days} build days at 4 a week for each engineer. These day counts are planning assumptions, not measurements.`),
    list(r.parts.map((p) => `${p.what}: ${p.days} days`)),
    el("h3", "Done means"), list(r.tests),
    el("p", `Time saved is assumed at ${r.rates.auto.saved * 100}% where software does the task and ${r.rates.approve.saved * 100}% where a person approves it.`));
}

function tab(build) {
  $("viewClient").hidden = build;
  $("viewBuild").hidden = !build;
  $("tabClient").setAttribute("aria-selected", String(!build));
  $("tabBuild").setAttribute("aria-selected", String(build));
}

function load(key) {
  const s = samples[key];
  $("notes").value = s.notes;
  state = { notes: s.notes, client: s.client, answers: {}, chosen: null, people: Number($("people").value) };
  for (const b of $("samples").children) b.setAttribute("aria-pressed", String(b.dataset.key === key));
  return refresh();
}

const STEPS = [
  ["s-notes", "Start with what was said on the call. A made-up property repair firm is loaded. You can switch sample or type your own."],
  ["s-tasks", "Each line with work in it becomes a task, with its hours and who should do it. The word that decided it is shown."],
  ["s-ask", "Missing numbers are never guessed. They become questions for the client."],
  ["s-plan", "One plan, two readings: plain words for the client, days and pass bars for engineers."],
  ["s-approve", "Type your name and approve. Change anything afterwards and the approval is withdrawn."],
];
let step = 0;
function tour(n) {
  document.querySelectorAll(".lit").forEach((e) => e.classList.remove("lit"));
  if (n < 0 || n >= STEPS.length) {
    $("tour").hidden = true;
    document.body.classList.remove("touring");
    return;
  }
  step = n;
  const [id, text] = STEPS[n];
  $("tour").hidden = false;
  document.body.classList.add("touring");
  $("tourText").textContent = `${n + 1} of ${STEPS.length}. ${text}`;
  $("tourBack").disabled = n === 0;
  $("tourNext").textContent = n === STEPS.length - 1 ? "Finish" : "Next";
  $(id).classList.add("lit");
  $(id).scrollIntoView({ block: "start" });
}

$("tourStart").addEventListener("click", async () => { if ($("out").hidden) await load("maintenance"); tour(0); });
$("tourNext").addEventListener("click", () => tour(step + 1));
$("tourBack").addEventListener("click", () => tour(step - 1));
$("tourEnd").addEventListener("click", () => tour(-1));
$("tabClient").addEventListener("click", () => tab(false));
$("tabBuild").addEventListener("click", () => tab(true));
$("people").addEventListener("change", () => { state.people = Number($("people").value); refresh(); });
$("read").addEventListener("click", () => {
  const notes = $("notes").value;
  if (notes !== state.notes) state = { ...state, notes, client: "the client", answers: {}, chosen: null };
  refresh();
});
$("notes").addEventListener("input", () => { if (token) revoke(); });
$("approver").addEventListener("input", () => { if (token) revoke(); });
$("approve").addEventListener("click", async () => {
  const mine = seq, body = { ...state, approver: $("approver").value };
  try {
    if ($("notes").value !== state.notes) throw new Error("The notes changed. Press Read the notes first.");
    const t = (await (await post("api/approve", body)).json()).token;
    const text = await (await post("api/statement", { ...body, token: t })).text();
    if (mine !== seq) return;
    token = t;
    $("sow").textContent = text;
    $("sow").hidden = false;
    $("copy").disabled = false;
    $("approval").textContent = `Approved by ${body.approver.trim()}. The scope of work is below.`;
  } catch (e) {
    revoke();
    $("approval").textContent = e.message;
  }
});
$("copy").addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText($("sow").textContent);
    $("copy").textContent = "Copied";
  } catch {
    $("copy").textContent = "Select the text below to copy";
  }
});

fetch("api/samples").then((r) => r.json()).then((s) => {
  samples = s;
  for (const [key, v] of Object.entries(s)) {
    const b = el("button", v.client.replace(" (made up)", ""), { type: "button" });
    b.dataset.key = key;
    b.addEventListener("click", () => load(key));
    $("samples").append(b);
  }
  load("maintenance");
});
