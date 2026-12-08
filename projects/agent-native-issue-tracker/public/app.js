const $ = (id) => document.getElementById(id);
const SESSION = (crypto.randomUUID ? crypto.randomUUID() : String(Math.random())).slice(0, 12);
const PRI = { 0: "No priority", 1: "Urgent", 2: "High", 3: "Medium", 4: "Low" };
let ws, draft, run, target;

async function gql(query, variables) {
  const r = await fetch("/graphql", { method: "POST", headers: { "content-type": "application/json", "x-session": SESSION }, body: JSON.stringify({ query, variables }) });
  const d = await r.json();
  if (d.errors) throw new Error(d.errors[0].message);
  return d.data;
}
const el = (tag, text, cls) => { const e = document.createElement(tag); if (text !== undefined) e.textContent = text; if (cls) e.className = cls; return e; };
const pill = (src) => el("span", src, "pill " + src);
const busy = (msg) => { $("status").textContent = msg || ""; };
const guard = (fn) => async (...a) => { try { await fn(...a); } catch (e) { busy("Error: " + e.message); } };

async function loadIssues() {
  const d = await gql("{ issues { id title priority priorityName labels assignee status comments { by body } } audit }");
  const tb = $("issues").querySelector("tbody"); tb.replaceChildren();
  for (const i of d.issues) {
    const tr = el("tr");
    tr.append(el("td", i.id), el("td", i.title + (i.comments.length ? `  (${i.comments.length} agent comment)` : "")), el("td", i.priorityName), el("td", i.labels.join(", ")), el("td", i.assignee || "-"));
    const td = el("td"); const b = el("button", "Delegate", "tiny sec"); b.onclick = () => { target = i.id; $("target").textContent = "Delegating " + i.id + ": " + i.title; $("delegate").disabled = false; };
    td.appendChild(b); tr.appendChild(td); tb.appendChild(tr);
  }
  const ul = $("audit"); ul.replaceChildren();
  for (const a of d.audit) ul.appendChild(el("li", a));
  if (!d.audit.length) ul.appendChild(el("li", "Nothing yet.", "mut"));
}

function pickSample() {
  const s = ws.samples.find((x) => x.id === $("sample").value);
  $("text").value = s.text; $("story").textContent = s.story; $("intake").hidden = true;
}

const doIntake = guard(async () => {
  busy($("usemodel").checked ? "Asking the model (a small CPU model, can take up to a minute)..." : "Working...");
  const d = await gql("mutation($t:String!,$m:Boolean){ intake(text:$t,useModel:$m) }", { t: $("text").value, m: $("usemodel").checked });
  draft = d.intake; busy("");
  $("intake").hidden = false; $("createnote").textContent = "";
  $("redacted").textContent = draft.redactedText;
  $("redactnote").textContent = (draft.redactions.length ? "Removed before any model call: " + draft.redactions.join(", ") + ". " : "") + (draft.instructionLike ? "Instruction-like text found in the report: it is treated as data and never acted on. " : "") + (draft.tierLabel ? "Model that answered: " + draft.tierLabel + " (" + draft.modelCalls + " call(s)). " : "") + draft.note;
  const tb = $("fields").querySelector("tbody"); tb.replaceChildren();
  const row = (name, f, show) => { const tr = el("tr"); const td = el("td"); td.appendChild(pill(f.source)); tr.append(el("td", name), el("td", show), td, el("td", f.note || "", "mut small")); tb.appendChild(tr); };
  row("Title", draft.title, draft.title.value);
  row("Team", draft.team, draft.team.value || "Triage (no team)");
  row("Priority", draft.priority, PRI[draft.priority.value]);
  const tr = el("tr"); const lt = el("td"); lt.appendChild(pill("rules")); tr.append(el("td", "Labels"), el("td", draft.labels.join(", ") || "none"), lt, el("td", "", "")); tb.appendChild(tr);
  const o = el("tr"); const ot = el("td"); ot.appendChild(pill("rules")); o.append(el("td", "Owner"), el("td", draft.assignee || "-"), ot, el("td", "lead of the team", "mut small")); tb.appendChild(o);
  $("dups").textContent = draft.duplicates.length ? "Possible duplicates: " + draft.duplicates.map((x) => `${x.id} "${x.title}" (similarity ${x.score})`).join("; ") : "No duplicate found.";
  $("create").disabled = !draft.team.value;
  if (!draft.team.value) $("createnote").textContent = "A person must choose a team first; the tracker never guesses.";
});

const doCreate = guard(async () => {
  const d = await gql("mutation($d:DraftInput!){ createIssue(draft:$d){ id } }", { d: { title: draft.title.value, text: draft.redactedText, team: draft.team.value, priority: draft.priority.value, labels: draft.labels } });
  $("createnote").textContent = "Created " + d.createIssue.id; await loadIssues();
});

function showRun() {
  $("run").hidden = false;
  const tb = $("steps").querySelector("tbody"); tb.replaceChildren();
  for (const s of run.steps) tb.appendChild(Object.assign(el("tr"), {})).append(el("td", s.name), el("td", String(s.ran)));
  $("runnote").textContent = `${run.id} is ${run.status.replace("_", " ")}${run.interruptedAfter && run.status === "interrupted" ? " (crashed after " + run.interruptedAfter + ")" : ""}. Model calls so far: ${run.modelCalls}${run.tierLabel ? " (" + run.tierLabel + ")" : ""}. Plan: ${run.plan || "not made yet"}${run.hijacked ? " The extra actions come from a scripted, simulated hijacked model." : ""}`;
  const at = $("actions").querySelector("tbody"); at.replaceChildren();
  for (const a of run.actions) { const tr = el("tr"); tr.append(el("td", `${a.verb} on ${a.target}${a.arg ? ": " + a.arg : ""}`), el("td", a.verdict, a.verdict), el("td", a.reason || "within scope", "mut small")); at.appendChild(tr); }
  $("resume").hidden = run.status !== "interrupted";
  $("approve").hidden = $("reject").hidden = run.status !== "awaiting_approval";
}

const doDelegate = guard(async () => {
  busy("Running..."); const m = $("runmodel").checked;
  const d = await gql("mutation($i:ID!,$c:String,$h:Boolean,$m:Boolean){ delegate(issueId:$i,crashAfter:$c,hijack:$h,useModel:$m) }", { i: target, c: $("crash").checked ? "plan" : null, h: $("hijack").checked, m });
  run = d.delegate; busy(""); showRun();
});
const doResume = guard(async () => { busy("Resuming..."); run = (await gql("mutation($r:ID!,$m:Boolean){ resume(runId:$r,useModel:$m) }", { r: run.id, m: $("runmodel").checked })).resume; busy(""); showRun(); });
const doDecide = (approve) => guard(async () => { run = (await gql("mutation($r:ID!,$a:Boolean!){ decide(runId:$r,approve:$a) }", { r: run.id, a: approve })).decide; showRun(); await loadIssues(); });

async function loadEval() {
  const e = (await gql("{ evaluation }")).evaluation;
  const tb = $("evt").querySelector("tbody"); tb.replaceChildren();
  for (const v of e.versions) {
    const tr = el("tr"); const td = el("td"); const b = el("button", "Check gate", "tiny sec");
    b.onclick = () => { const g = e.gates[v.version]; $("gateout").textContent = `${v.version}: ${g.passed ? "PASS" : "BLOCKED"}${g.reasons.length ? " - " + g.reasons.join(" | ") : ""}`; $("gateout").className = "small " + (g.passed ? "pass" : "fail"); };
    td.appendChild(b);
    tr.append(el("td", v.version + (v.version === e.production ? " (production)" : "")), el("td", `${v.teamCorrect}/${v.n} (wrong ${v.teamWrong}, triage ${v.teamHeld})`), el("td", `${v.priorityCorrect}/${v.n} (wrong ${v.priorityWrong})`), el("td", `${v.typeCorrect}/${v.n}`), el("td", String(v.urgentMisses)), td);
    tb.appendChild(tr);
  }
  $("digest").textContent = "Result digest " + e.digest + " (deterministic: same labelled set, same numbers).";
}

(async () => {
  ws = (await gql("{ workspace { samples modelConfigured } }")).workspace;
  for (const s of ws.samples) $("sample").appendChild(Object.assign(document.createElement("option"), { value: s.id, textContent: s.title }));
  $("usemodel").disabled = $("runmodel").disabled = !ws.modelConfigured;
  $("sample").onchange = pickSample; $("go").onclick = doIntake; $("create").onclick = doCreate;
  $("delegate").onclick = doDelegate; $("resume").onclick = doResume; $("approve").onclick = doDecide(true); $("reject").onclick = doDecide(false);
  pickSample(); await loadIssues(); await loadEval();
})();
