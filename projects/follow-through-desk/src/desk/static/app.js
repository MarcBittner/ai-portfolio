const $ = (id) => document.getElementById(id);
const el = (tag, props = {}, ...kids) => {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...kids.filter(Boolean));
  return node;
};
let sample, result, chores, edits = {}, approved = {}, latest = 0, pending;

const body = () => ({
  note: $("note").value,
  note_date: $("note-date").value,
  team: $("team").value.split(",").map((s) => s.trim()).filter(Boolean),
  edits,
  approved,
});

async function post(url, data) {
  const res = await fetch(url, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(data) });
  if (!res.ok) {
    const problem = await res.json().catch(() => ({}));
    throw new Error(problem.error || `The request failed (${res.status}).`);
  }
  return res.headers.get("content-type").includes("json") ? res.json() : res.text();
}

const run = () => (pending = plan());

async function plan() {
  const mine = ++latest;
  $("error").textContent = "";
  if (!$("note").value.trim()) return fail("note: paste a note first, or put the sample back.");
  if (!$("note-date").value) return fail("note_date: pick the day the note was written.");
  try {
    const next = await post("/api/plan", body());
    if (mine !== latest) return;
    result = next;
  } catch (e) {
    return fail(e.message);
  }
  draw();
}

function fail(text) {
  $("error").textContent = text;
  $("results").hidden = true;
}

function change(id, key, value) {
  edits[id] = { ...edits[id], [key]: value };
  run();
}

function draw() {
  $("results").hidden = false;
  $("hook-out").hidden = true;
  $("model").replaceChildren();
  $("copied").textContent = "";
  $("stuck").replaceChildren(...(result.bottlenecks.length
    ? result.bottlenecks.map((b) => el("li", {}, el("strong", { textContent: b.kind + ". " }), b.text))
    : [el("li", { textContent: "Nothing is in the way." })]));
  const focused = document.activeElement && document.activeElement.dataset.key;
  $("items").replaceChildren(...(result.items.length ? result.items.map(card) : [el("p", { textContent: "No work found in this note." })]));
  if (focused) document.querySelector(`[data-key="${focused}"]`)?.focus();
  $("not-work-count").textContent = `${result.not_work.length} lines read as background, not work`;
  $("not-work").replaceChildren(...result.not_work.map((t) => el("li", { textContent: t })));
  $("brief").textContent = result.brief;
  $("messages").replaceChildren(...result.messages.map(message));
}

function card(item) {
  const owner = el("select", { onchange: (e) => change(item.id, "owner", e.target.value) });
  owner.dataset.key = item.id + "-owner";
  for (const name of ["", ...result.team]) owner.append(el("option", { value: name, textContent: name || "No owner" }));
  owner.value = item.owner;
  const due = el("input", { type: "date", value: item.due, onchange: (e) => change(item.id, "due", e.target.value) });
  due.dataset.key = item.id + "-due";
  const done = el("input", { type: "checkbox", checked: item.done, onchange: (e) => change(item.id, "done", e.target.checked) });
  done.dataset.key = item.id + "-done";
  return el("article", { className: "card" + (item.done ? " done" : "") },
    el("strong", { textContent: item.title }),
    el("div", { className: "hint", textContent: item.area + (item.waiting_on ? ` · waiting on ${item.waiting_on}` : "") }),
    el("div", { className: "row" },
      el("label", {}, "Owner", owner),
      el("label", {}, "Due", due),
      el("label", { className: "check" }, done, "Done")),
    el("blockquote", { textContent: item.source }));
}

function message(m) {
  const button = el("button", {
    className: m.approved ? "ghost" : "",
    textContent: m.approved ? `Withdraw approval for ${m.owner}` : `Approve for ${m.owner}`,
    onclick: () => {
      if (m.approved) delete approved[m.owner];
      else approved[m.owner] = m.stamp;
      run();
    },
  });
  button.dataset.key = "approve-" + m.owner;
  return el("article", { className: "card" + (m.approved ? " approved" : "") },
    el("strong", { textContent: m.approved ? `${m.owner}: approved` : `${m.owner}: waiting for you` }),
    el("pre", { textContent: m.text }),
    button);
}

async function copy(text, what) {
  try {
    await navigator.clipboard.writeText(text);
    $("copied").textContent = `${what} copied.`;
  } catch {
    $("copied").textContent = `Copying is blocked here; the ${what} is shown below.`;
    $("model").replaceChildren(el("pre", { textContent: text }));
  }
}

async function askModel() {
  const out = $("model");
  out.replaceChildren(el("p", { textContent: "Asking a model…" }));
  let reply;
  try {
    reply = await post("/api/model", body());
  } catch (e) {
    return out.replaceChildren(el("p", { textContent: e.message }));
  }
  if (!reply.ok) return out.replaceChildren(el("p", { textContent: reply.why }));
  const added = reply.kept.filter((k) => k.new);
  out.replaceChildren(
    el("p", { textContent: `The model cited the note correctly for ${reply.kept.length} tasks; ${reply.refused.length} were thrown out.` }),
    el("p", { textContent: added.length ? "Cited, and not on the list above. Check them yourself:" : "It found nothing the rules had missed." }),
    el("ul", {}, ...added.map((k) => el("li", { textContent: `${k.task} — "${k.quote}"` }))),
    el("ul", {}, ...reply.refused.map((k) => el("li", { textContent: `Thrown out: ${k.task} (${k.why})` }))));
}

function choreRow(chore, index) {
  const field = (label, key, type) => {
    const input = el("input", { type, value: chore[key], oninput: (e) => { chore[key] = e.target.value; rankSoon(); } });
    if (type === "number") Object.assign(input, { min: 0, inputMode: "decimal" });
    return el("label", {}, label, input);
  };
  const check = el("input", { type: "checkbox", checked: chore.needs_check, onchange: (e) => { chore.needs_check = e.target.checked; rank(); } });
  return el("div", { className: "card" },
    el("div", { className: "row" }, field("Chore", "name", "text")),
    el("div", { className: "row" },
      field("Times a week", "per_week", "number"),
      field("Minutes each", "minutes", "number"),
      field("Hours to automate", "build_hours", "number"),
      el("label", { className: "check" }, check, "A person checks it"),
      el("button", { className: "ghost", textContent: "Remove", onclick: () => { chores.splice(index, 1); drawChores(); } })));
}

function drawChores() {
  $("chores").replaceChildren(...chores.map(choreRow));
  rank();
}

let timer;
const rankSoon = () => { clearTimeout(timer); timer = setTimeout(rank, 300); };

async function rank() {
  let ranked;
  try {
    ranked = (await post("/api/chores", { chores })).chores;
  } catch (e) {
    $("first").textContent = e.message;
    return $("ranking").replaceChildren();
  }
  const top = ranked[0];
  $("first").textContent = top && top.payback_weeks !== null
    ? `Start with "${top.name}": it pays back its ${top.build_hours} build hours in ${top.payback_weeks} weeks.`
    : "Add a chore that takes time to see which to start with.";
  $("ranking").replaceChildren(el("ol", {}, ...ranked.map((c) => el("li", {
    textContent: `${c.name}: ${c.hours_now} h a week now, ${c.hours_saved} h saved, ` +
      (c.payback_weeks === null ? "never pays back" : `pays back in ${c.payback_weeks} weeks, ${c.first_year_hours} h net in a 48 week year`),
  }))));
}

const steps = [
  ["s-note", "A rough note", "This is how direction arrives: half sentences, names, dates in words. Edit it or paste your own, then press Make the work list."],
  ["s-stuck", "Friction first", "One person has too much this week, one task waits on a date that may be late, and something has no owner."],
  ["s-list", "Every item cites its line", "Each task shows the words it came from. Give the vendor agreement an owner and watch the list above change."],
  ["s-brief", "Upward", "The brief is counted from the list, so it cannot say more than the list does."],
  ["s-follow", "Outward, with a yes", "Approve a message. Then show what would be sent: only approved ones are there."],
  ["s-chores", "Remove the chore", "Change the hours and see which automation to build first."],
];
let step = -1;

function show(n) {
  document.querySelector(".lit")?.classList.remove("lit");
  step = n;
  $("tour").hidden = n < 0;
  if (n < 0) return;
  const [target, title, text] = steps[n];
  $("tour-title").textContent = title;
  $("tour-text").textContent = text;
  $("tour-count").textContent = `${n + 1} of ${steps.length}`;
  $("tour-next").textContent = n === steps.length - 1 ? "Finish" : "Next";
  $(target).classList.add("lit");
  $(target).scrollIntoView({ block: "start", behavior: "smooth" });
}

function restore() {
  edits = {};
  approved = {};
  $("note").value = sample.note;
  $("note-date").value = sample.note_date;
  $("team").value = sample.team.join(", ");
  chores = sample.chores.map((c) => ({ ...c }));
  run();
  drawChores();
}

$("make").onclick = () => { edits = {}; approved = {}; run(); };
$("reset").onclick = restore;
$("csv").onclick = async () => copy(await post("/api/export.csv", body()), "CSV");
$("copy-brief").onclick = () => copy(result.brief, "brief");
$("ai").onclick = askModel;
$("hook").onclick = async () => {
  await pending;
  const sent = await post("/api/export.json", body());
  $("hook-out").textContent = sent.messages.length ? JSON.stringify(sent, null, 2) : "Nothing: no message is approved yet.";
  $("hook-out").hidden = false;
};
$("add-chore").onclick = () => {
  chores.push({ name: "New chore", per_week: 1, minutes: 30, build_hours: 4, needs_check: false });
  drawChores();
};
$("tour-start").onclick = () => show(0);
$("tour-next").onclick = () => show(step + 1 < steps.length ? step + 1 : -1);
$("tour-close").onclick = () => show(-1);

fetch("/api/sample").then((r) => r.json()).then((s) => { sample = s; restore(); })
  .catch(() => fail("The page could not load its sample. Reload to try again."));
