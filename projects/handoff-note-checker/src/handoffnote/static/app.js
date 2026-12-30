const $ = id => document.getElementById(id);
const el = (tag, text, cls) => { const e = document.createElement(tag); if (text !== undefined) e.textContent = text; if (cls) e.className = cls; return e; };
let calls = [];

async function api(path, body) {
  const r = await fetch(path, body ? {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)} : undefined);
  if (!r.ok) throw new Error(r.status === 422 ? "The transcript is empty or longer than 4,000 characters." : "The server answered " + r.status + ". Try again.");
  return r.json();
}

function table(head, rows) {
  const t = el("table"), h = t.createTHead().insertRow();
  head.forEach(x => h.append(el("th", x)));
  const b = t.createTBody();
  rows.forEach(r => { const tr = b.insertRow(); r.forEach(x => { const td = tr.insertCell(); td.append(x); if (head[tr.cells.length - 1].endsWith("words")) td.className = "words"; }); });
  return t;
}

function load() {
  const c = calls.find(c => c.id === $("pick").value);
  $("text").value = c.text;
}

async function run() {
  $("run").disabled = true;
  try {
    const r = await api("/api/run", {transcript: $("text").value, version: $("version").value, invent: $("invent").checked, timeout: $("timeout").checked});
    const n = $("note");
    n.replaceChildren();
    if (!r.note) n.append(el("p", "No note: nothing the caller said could be recorded. A person takes the whole call.", "bad"));
    else {
      n.append(table(["Fact", "Value", "Caller's words"], r.note.facts.map(f => [f.field, f.value, f.quote])));
      if (r.note.checks.length) n.append(el("h3", "Limits (made up), computed by code"), table(["Check", "Result", "Limit", ""], r.note.checks.map(c => [c.name, c.result, c.limit, el("span", c.ok ? "within" : "outside", c.ok ? "good" : "bad")])));
      if (r.note.ask.length) n.append(el("p", "Still to ask: " + r.note.ask.join(", ") + "."));
      n.append(el("p", "Credit decision: " + r.note.decision, "note"));
    }
    $("steps").replaceChildren(...r.steps.map(s => {
      const li = el("li", undefined, s.error ? "refused" : "");
      li.append(el("strong", s.tool + (s.input.field ? " " + s.input.field + " = " + s.input.value : "")), el("span", (s.error ? "Refused: " : "") + s.result));
      return li;
    }));
    $("raw").textContent = JSON.stringify(r.messages, null, 2);
  } catch (e) { $("note").replaceChildren(el("p", e.message, "bad")); }
  $("run").disabled = false;
}

async function evals() {
  $("evals").disabled = true;
  try {
    const r = await api("/api/evals");
    const fields = Object.keys(r.v2.fields), cell = x => x ? x[0] + " of " + x[1] : "none";
    $("report").replaceChildren(
      el("p", r.verdict + ": " + r.v1.right + " of " + r.v1.total + " figures right before, " + r.v2.right + " of " + r.v2.total + " after, on " + r.calls + " calls.", r.verdict.startsWith("SHIP") ? "good" : "bad"),
      table(["Field", "Version 1", "Version 2"], fields.map(f => [f, cell(r.v1.fields[f]), cell(r.v2.fields[f])])),
      el("h3", "Version 1 misses"),
      table(["Call", "Field", "Right", "Read"], r.v1.misses.map(m => [m.call, m.field, m.want || "nothing", m.got || "nothing"])));
  } catch (e) { $("report").replaceChildren(el("p", e.message, "bad")); }
  $("evals").disabled = false;
}

const tour = [
  ["s-call", "Each call is made up. Pick one, or type your own figures into it."],
  ["s-note", "Press Write the note. Every figure stands beside the words the caller used."],
  ["s-loop", "Tick the invented income box and write the note again: code refuses the figure and the model has to try again."],
  ["s-eval", "Run both versions. The older one keeps a price the caller corrected, and the test catches it."]];
let at = -1;
function step(i) {
  document.querySelectorAll(".lit").forEach(e => e.classList.remove("lit"));
  at = i;
  if (i < 0 || i >= tour.length) { $("tour").hidden = true; return; }
  const s = $(tour[i][0]);
  s.classList.add("lit");
  s.scrollIntoView({block: "start"});
  $("tour-text").textContent = (i + 1) + " of " + tour.length + ". " + tour[i][1];
  $("tour-next").textContent = i === tour.length - 1 ? "Finish" : "Next";
  $("tour").hidden = false;
}

$("tour-start").onclick = () => step(0);
$("tour-next").onclick = () => step(at + 1);
$("tour-end").onclick = () => step(-1);
$("pick").onchange = load;
$("run").onclick = run;
$("evals").onclick = evals;
api("/api/calls").then(c => {
  calls = c;
  $("pick").replaceChildren(...c.map(x => new Option(x.title, x.id)));
  $("pick").value = "buy-2";
  load();
});
