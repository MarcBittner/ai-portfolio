const $ = (id) => document.getElementById(id);

function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function table(head, rows) {
  const box = el("div", undefined, "scroll");
  const t = el("table");
  const add = (cells, tag) => {
    const tr = el("tr");
    cells.forEach((c) => tr.append(el(tag, c)));
    t.append(tr);
  };
  add(head, "th");
  rows.forEach((r) => add(r, "td"));
  box.append(t);
  return box;
}

async function api(path, body) {
  const response = await fetch(path, body === undefined ? {} : {
    method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
  });
  return { status: response.status, data: await response.json() };
}

let today, result, loaded = false;
const chosen = () => document.querySelector("input[name=column]:checked").value;

async function start() {
  today = (await api("/api/today")).data;
  const held = today.held;
  const who = held.label.toLowerCase();
  $("title").textContent = `The ${who} renamed a date column. Which new one is right?`;
  $("lead").textContent = `Goes in: this morning's ${who} file and the ${held.rowWord} we already hold. Comes out: which new column is the old one, shown by ${held.rowWord} the ${who} has sent before.`;
  for (const f of today.files) {
    const li = el("li");
    li.append(el("span", `${f.label}: ${f.rows} ${f.rowWord} · ${f.owner} looks after it`));
    li.append(el("span", f.status === "held" ? "held" : "✓ loaded", f.status === "held" ? "tag is-held" : "tag"));
    $("files").append(li);
  }
  const kind = held.bothDates ? "date columns" : "columns";
  const filled = held.bothFilled ? " Both are filled" : " They are not filled in every row";
  const count = held.came.length === 2 ? "Two" : String(held.came.length);
  $("held").textContent = `The column ${held.gone} is gone. ${count} new ${kind} came: ${held.came.join(" and ")}.${filled}${held.bothDates ? ", both are real dates." : "."}`;
  $("legend").textContent = `Load as the ${held.fieldName}:`;
  for (const column of held.choices) {
    const label = el("label");
    const input = el("input");
    input.type = "radio";
    input.name = "column";
    input.value = column;
    input.checked = column === held.defaultChoice;
    input.addEventListener("change", () => { $("loaded").replaceChildren(); follow(); });
    label.append(input, column);
    $("options").append(label);
  }
  $("load").textContent = `Load the ${who}'s file`;
  $("compare").disabled = false;
  count_();
}

async function compare() {
  result = (await api("/api/compare", {})).data;
  $("exceptions").replaceChildren();
  for (const e of result.exceptions) {
    const why = e.corrected
      ? `marked as ${e.word} by the ${today.held.label.toLowerCase()}, so it is not counted against the column`
      : "not marked, so it counts against the column";
    $("exceptions").append(el("p", `The one in which ${result.supported} differs: patient ${e.patient}, we hold ${e.held}, the file says ${e.sent}. It is ${why}.`));
  }
  const word = today.held.rowWord;
  $("rule").textContent = `${result.telling} of the repeated ${word} can tell the columns apart` +
    (result.notTelling ? `; in the other ${result.notTelling} both hold the same date` : "") +
    (result.corrected ? `, and ${result.corrected} marked as corrected is set apart` : "") +
    `. A column is accepted when at least ${result.leastTelling} rows can tell, it matches at least ${result.leastPercent} percent of them and no other column does. Both limits are this demo's own choice.`;
  $("question").replaceChildren();
  if (result.question) {
    $("question").append(el("p", `Ask: ${result.question.text}`));
    if (result.question.rows.length) $("question").append(table(["Record", "Today's file"], result.question.rows.map((r) => [r.record, r.values.join(", ")])));
  }
  $("why").textContent = today.held.why ?? "";
  $("result").hidden = false;
  follow();
  $("result").scrollIntoView({ behavior: "smooth", block: "start" });
}

// Everything that depends on the visitor's choice.
function follow() {
  if (!result) return;
  const column = chosen();
  $("verdict").textContent = !result.supported ? result.verdict
    : column === result.supported ? `${column} is the old column under a new name. Load it as the ${result.fieldName}.`
    : `${column} is not the old column. ${result.supported} is.`;
  $("lines").replaceChildren(...result.candidates.map((c) =>
    el("li", `${c.column}: same as our records in ${c.same} of ${c.repeated} repeated ${today.held.rowWord}.`, c.column === column ? "chosen" : "")));
  const picked = result.candidates.find((c) => c.column === column);
  const line = $("consequence");
  line.hidden = picked.olderAsNewest === null;
  if (!line.hidden) {
    line.textContent = `With ${column}, ${picked.olderAsNewest} patients would show an older result as their newest.`;
    line.className = picked.olderAsNewest ? "consequence bad" : "consequence";
  }
}

async function load() {
  const column = chosen();
  $("load").disabled = true;
  const { status, data } = await api("/api/load", { column, loaded: loaded && column === result.supported });
  $("load").disabled = false;
  const box = $("loaded");
  box.replaceChildren();
  if (status === 409) {
    const refused = el("div", undefined, "refused");
    const message = loaded ? `Not loaded with ${column}: our records speak against it. The file stays as it was loaded with ${result.supported}.` : data.message;
    refused.append(el("p", message), table(["Patient", "We hold", `${column} says`], data.rows.map((r) => [r.patient, r.held, r.sent])));
    box.append(refused);
    return;
  }
  if (status !== 200) {
    box.append(el("p", data.message ?? "That did not work. Nothing was loaded.", "refused"));
    return;
  }
  loaded = true;
  box.append(el("p", `${data.alreadyLoaded ? "Already loaded." : "Loaded."} ${data.added} ${data.rowWord} added, ${data.updated} updated, ${data.total} now held.`, "consequence"));
  box.append(el("p", `The file's settings are now version ${data.config.version}, with who, when and the counts. The one changed line:`));
  box.append(el("pre", `before  ${data.config.before}\nafter   ${data.config.after}`));
  const link = el("a", `Download ${data.config.name}`);
  link.href = URL.createObjectURL(new Blob([data.config.json], { type: "application/json" }));
  link.download = data.config.name;
  box.append(link);
  const held = $("files").querySelector(".is-held");
  if (held) { held.textContent = "✓ loaded"; held.className = "tag"; }
}

async function count_() {
  const score = (await api("/api/count")).data;
  const total = score.kinds.reduce((n, k) => n + k.files, 0);
  const meaning = score.kinds.find((k) => k.name === "same name, new meaning");
  $("same-test").textContent = `All ${today.files.length} files get this test each morning. In ${meaning.files} made-up files a column kept its name and changed its meaning: a check of names and types let ${meaning.wrong[0]} of them through, this test let ${meaning.wrong[2]} through.`;

  const body = $("count-body");
  body.replaceChildren(el("p", `${total} made-up file changes, ${score.kinds.length} kinds. What was done to each file was written down before the checks saw it.`));
  body.append(table(["Way of checking", "Wrong column loaded", "Stopped though it could be settled", "Loaded right", "Held right"],
    score.ways.map((w) => [w.name, w.wrong, w.stopped, w.loadedRight, w.heldRight])));
  body.append(el("p", "“Wrong column loaded” includes loading a file in which no column held the old meaning.", "small"));
  body.append(table(["Kind of change (wrong / stopped)", "Layout", "Closest name", "This demo"],
    score.kinds.map((k) => [`${k.name} (${k.files})`, ...[0, 1, 2].map((i) => `${k.wrong[i]} / ${k.stopped[i]}`)])));
  const errors = (k, i) => k.wrong[i] + k.stopped[i];
  const even = score.kinds.filter((k) => errors(k, 2) >= errors(k, 0)).map((k) => k.name);
  body.append(el("p", `No better than the plain layout check on: ${even.join("; ")}.`));
  body.append(el("p", score.mistakes.length ? "This demo's own mistakes:" : "This demo made no mistake on these files."));
  const list = el("ul");
  score.mistakes.forEach((m) => list.append(el("li", `File ${m.file}, ${m.partner.toLowerCase()}, ${m.kind}: ${m.what}.`)));
  body.append(list);
}

const steps = () => [
  ["compare", "Press “Compare with what we already have”."],
  ["options", `Choose ${result?.supported ?? "the other column"} and watch the line about patients.`],
  ["load", `Press “${$("load").textContent}”.`],
  ["loaded", "Read the one changed line. That is the record of the change."],
];
let step = 0;

async function showStep() {
  if (step > 0 && !result) await compare();
  if (step === 3 && !loaded && result.supported) {
    document.querySelector(`input[value="${result.supported}"]`).checked = true;
    follow();
    await load();
  }
  const [id, text] = steps()[step];
  $("tour").hidden = false;
  $("tour-text").textContent = `${step + 1} of 4. ${text}`;
  $("tour-next").textContent = step === 3 ? "Close" : "Next";
  $(id).scrollIntoView({ block: "center", behavior: "smooth" });
}

$("compare").addEventListener("click", compare);
$("load").addEventListener("click", load);
$("reset").addEventListener("click", () => { window.scrollTo(0, 0); location.reload(); });
$("tour-start").addEventListener("click", () => { step = 0; showStep(); });
$("tour-next").addEventListener("click", () => {
  if (step === 3) { $("tour").hidden = true; return; }
  step += 1;
  showStep();
});
start().catch(() => { $("held").textContent = "This morning's files could not be read. Reload the page."; });
