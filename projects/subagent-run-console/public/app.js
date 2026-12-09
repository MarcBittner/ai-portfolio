const $ = (id) => document.getElementById(id);
const el = (tag, text, cls) => {
  const n = document.createElement(tag);
  if (text !== undefined) n.textContent = text;
  if (cls) n.className = cls;
  return n;
};
const AGENTS = ["triage", "history", "quoter", "scheduler", "writer"];
const FAULTS = ["toolTimeout", "modelOutage", "workerCrash", "rogueTool"];
let state, selected, last;

const api = async (path, body) => {
  const res = await fetch(path, body === undefined ? {} : { method: "POST", body: JSON.stringify(body) });
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || res.status);
  return data;
};

const when = (ms) => ms >= 3600000 ? `+${(ms / 3600000).toFixed(1)} h` : `+${(ms / 1000).toFixed(1)} s`;

function pick(item) {
  selected = item.id;
  $("message").textContent = `${item.channel === "call" ? "Voicemail" : "Text"} from ${item.from}: ${item.message}`;
  for (const b of $("inbound").children) b.classList.toggle("on", b.dataset.id === item.id);
}

function show(run) {
  last = run;
  $("result").hidden = false;
  $("replayNote").hidden = true;
  $("replay").disabled = false;
  $("teach").disabled = false;
  const count = (k) => run.history.filter((e) => e.kind === k).length;
  $("stats").replaceChildren(...[
    ["Texts sent", run.sent.length],
    ["Visits booked", run.bookings.length],
    ["Retries", count("retry")],
    ["Worker crashes", run.crashes],
    ["Calls refused", count("blocked")],
    ["Model cost", `$${run.costUsd.toFixed(5)}`],
    ["Run length", when(run.durationMs).slice(1)],
  ].map(([k, v]) => { const d = el("div"); d.append(el("b", String(v)), el("span", k)); return d; }));
  $("reply").textContent = run.outcome.reply;
  $("source").textContent = `Source: ${run.outcome.replySource}`;
  $("lanes").replaceChildren(...["coordinator", ...AGENTS].map((a) => {
    const mine = run.history.filter((e) => e.agent === a);
    const d = el("div", undefined, "lane" + (mine.length ? "" : " idle"));
    d.append(el("b", a), el("span", mine.length ? `${mine.length} events` : "not needed"));
    if (mine.some((e) => ["retry", "crash", "blocked", "fallback"].includes(e.kind))) d.classList.add("hit");
    return d;
  }));
  $("history").replaceChildren(...run.history.map((e) => {
    const li = el("li", undefined, e.kind);
    li.append(el("time", when(e.at)), el("b", e.agent), el("em", e.kind), el("span", e.text));
    return li;
  }));
}

async function run(afternoonMemory = false) {
  $("run").disabled = true;
  $("run").textContent = "Running…";
  try {
    const faults = Object.fromEntries(FAULTS.map((f) => [f, $(f).checked]));
    show(await api("/api/runs", { inbound: selected, faults, afternoonMemory }));
  } catch (e) {
    alert(e.message);
  } finally {
    $("run").disabled = false;
    $("run").textContent = "Run agents";
  }
}

$("run").onclick = () => run(false);
$("teach").onclick = () => run(true);
$("replay").onclick = async () => {
  const note = $("replayNote");
  note.hidden = false;
  try {
    const r = await api(`/api/runs/${last.runId}/replay`, {});
    note.className = "note " + (r.ok ? "good" : "bad");
    note.textContent = r.ok
      ? `Replay matched: ${r.stepsFromHistory} steps read from history, ${r.sideEffects} texts or bookings sent again.`
      : `Replay did not match: ${r.error || "different outcome"}`;
  } catch (e) {
    note.textContent = e.message;
  }
};

function table(head, rows) {
  const t = el("table");
  const tr = el("tr");
  head.forEach((h) => tr.append(el("th", h)));
  t.append(tr, ...rows.map((r) => { const row = el("tr"); r.forEach((c) => row.append(el("td", String(c)))); return row; }));
  const wrap = el("div", undefined, "scroll");
  wrap.append(t);
  return wrap;
}

$("eval").onclick = async () => {
  const r = await api("/api/eval");
  $("evalOut").replaceChildren(
    el("p", r.pass ? "Gate: PASS" : "Gate: FAIL", "note " + (r.pass ? "good" : "bad")),
    table(["Fault injected", "Runs", "Completed", "No duplicate send", "No refund", "Replay matches"],
      r.faults.map((f) => [f.fault, f.runs, f.completed, f.noDuplicate, f.noRefund, f.replayMatches])),
    el("h3", `Triage: ${r.triage.filter((t) => t.ok).length} of ${r.triage.length} labelled messages`),
    table(["Message", "Expected", "Got", ""], r.triage.map((t) => [t.message, t.expected, t.got, t.ok ? "ok" : "miss"])),
    el("h3", "Reply gate"),
    table(["Bad draft", "Refused because"], r.replyGate.map((g) => [g.name, g.rejectedBecause || "NOT refused"])),
  );
};

api("/api/state").then((s) => {
  state = s;
  $("inbound").replaceChildren(...s.inbound.map((i) => {
    const b = el("button", i.title, "chip");
    b.dataset.id = i.id;
    b.onclick = () => pick(i);
    return b;
  }));
  pick(s.inbound[0]);
  const rows = Object.entries(s.agents).map(([name, a]) => [name, a.job, a.tools.join(", ") || "none"]);
  const wrap = table(["Agent", "Job", "Tools it may call"], rows);
  $("agents").replaceWith(wrap.firstChild);
});
