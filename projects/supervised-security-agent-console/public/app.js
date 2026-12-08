const $ = (id) => document.getElementById(id);
const sid = (sessionStorage.sid ||= Math.random().toString(36).slice(2));
const api = async (path, body) => {
  const r = await fetch("/api/" + path, { method: body === undefined ? "GET" : "POST", headers: { "x-session": sid, "content-type": "application/json" }, body: body === undefined ? undefined : JSON.stringify(body) });
  const j = await r.json();
  if (!r.ok) throw new Error(j.error || r.status);
  return j;
};
const h = (tag, attrs = {}, ...kids) => {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) k === "class" ? (e.className = v) : k.startsWith("on") ? (e[k] = v) : e.setAttribute(k, v);
  for (const c of kids.flat()) e.append(c instanceof Node ? c : document.createTextNode(String(c)));
  return e;
};
const badge = (s) => h("span", { class: "badge " + s }, s);
const busy = (on) => document.querySelectorAll("button").forEach((b) => (b.disabled = on || (b.id === "kill" && !window.running)));
const say = (t, cls = "") => { $("msg").replaceChildren(t ? h("div", { class: "msg " + cls }, t) : ""); };
let openId = null;
let run = null;

function render(v) {
  run = v;
  window.running = !v.done;
  $("kill").disabled = v.done;
  const pb = $("pendbox");
  pb.hidden = !v.pending;
  if (v.pending) {
    const a = v.pending;
    $("pend").replaceChildren(
      h("p", {}, h("b", {}, a.id + " "), a.purpose),
      h("p", { class: "hint" }, `${a.tool} on ${a.host}: ` + JSON.stringify(a.args)),
      h("div", { class: "row" },
        h("button", { class: "primary", id: "approve", onclick: () => decide(true, false) }, "Approve this probe"),
        h("button", { id: "approveall", onclick: () => decide(true, true) }, "Approve all remaining"),
        h("button", { id: "decline", onclick: () => decide(false, false) }, "Decline")),
    );
  }
  $("fcount").textContent = v.findings.length ? `${v.findings.length} confirmed` : "";
  $("findings").replaceChildren(...(v.findings.length ? v.findings.map(findingCard) : [h("p", { class: "hint" }, "Nothing confirmed yet.")]));
  $("probes").replaceChildren(h("table", {}, h("tbody", {}, v.probes.map((p) => h("tr", {}, h("td", {}, p.id), h("td", {}, p.purpose), h("td", {}, p.state))))));
  $("rejected").replaceChildren(...(v.rejected.length ? v.rejected.map((r) => h("div", { class: "msg warn" }, h("b", {}, r.title), ": " + r.firstPass + " — " + r.why)) : [h("p", { class: "hint" }, "None yet.")]));
  $("log").replaceChildren(...v.log.map((l) => h("div", { class: "k-" + l.kind }, `${l.n}. ${l.id ? l.id + " " : ""}${l.text}`)));
  $("log").scrollTop = 1e9;
  const r = v.ranking;
  if (v.done) say(`Assessment finished: ${v.findings.length} confirmed, ${v.rejected.length} dropped, ${v.stats.refused} refused by the guard${v.killed ? " (kill switch)" : ""}.`, "ok");
  else if (r) say(`Probe order: ${r.note}${r.tier !== "none" && r.tier !== "error" ? ` [tier: ${r.tier}${r.label ? ", " + r.label : ""}]` : ""}.`);
}

function findingCard(f) {
  const open = openId === f.id;
  return h("div", { class: "finding" + (open ? " open" : ""), onclick: () => showFinding(f) },
    h("div", { class: "row" }, badge(f.severity), h("b", {}, f.title), h("small", {}, f.locator)),
    h("small", {}, f.scanner !== f.severity ? `a class-only scanner would say ${f.scanner}` : "scanner and triage agree"));
}

async function showFinding(f) {
  openId = f.id;
  render(run);
  const d = $("detail");
  d.hidden = false;
  d.replaceChildren(h("h2", {}, f.title), h("p", { class: "hint" }, "Loading..."));
  try {
    const x = await api("finding", { id: f.id, useModel: $("usemodel").checked });
    d.replaceChildren(
      h("h2", {}, badge(f.severity), " ", f.title),
      h("p", {}, h("b", {}, "Evidence: "), f.evidence + (f.verified ? " (re-tested)" : " (not re-tested)")),
      h("p", {}, h("b", {}, "Why this severity")), h("ul", {}, f.reasons.map((r) => h("li", {}, r))),
      h("p", {}, h("b", {}, "Why it matters here: "), x.why.text),
      h("p", { class: "hint" }, x.why.source === "model" ? `written by the model [tier: ${x.why.tier}${x.why.label ? ", " + x.why.label : ""}], ${x.why.note}` : `template text; ${x.why.note}${x.why.tier !== "none" ? ` [tier: ${x.why.tier}]` : ""}${x.why.rejected ? ` Rejected text: "${x.why.rejected}"` : ""}`),
      h("p", {}, h("b", {}, "Fix: " + x.fix.title)), h("ol", {}, x.fix.steps.map((s) => h("li", {}, s))),
      h("p", {}, h("b", {}, "Re-test: "), x.fix.retest));
  } catch (e) { d.replaceChildren(h("h2", {}, f.title), h("div", { class: "msg bad" }, e.message)); }
}

async function decide(approve, all) {
  busy(true);
  try { render(await api("run/decide", { approve, all, useModel: $("usemodel").checked })); } catch (e) { say(e.message, "bad"); }
  busy(false);
  if (run) $("kill").disabled = run.done;
}

$("start").onclick = async () => {
  busy(true); say("Planning the assessment...");
  openId = null; $("detail").hidden = true;
  try { render(await api("run/start", { useModel: $("usemodel").checked, verify: $("verify").checked })); } catch (e) { say(e.message, "bad"); }
  busy(false);
  if (run) $("kill").disabled = run.done;
};
$("kill").onclick = async () => { try { render(await api("run/kill", {})); } catch (e) { say(e.message, "bad"); } $("kill").disabled = true; };

document.querySelectorAll(".tab").forEach((t) => (t.onclick = async () => {
  document.querySelectorAll(".tab").forEach((x) => x.classList.toggle("on", x === t));
  $("run").hidden = t.dataset.tab !== "run";
  $("eval").hidden = t.dataset.tab !== "eval";
  if (t.dataset.tab === "eval") renderEval(await api("eval"));
}));

function renderEval(e) {
  const det = (n, d) => h("tr", {}, h("td", {}, n), h("td", {}, d.precision), h("td", {}, d.recall), h("td", {}, d.decoysReported.length + " of 4"));
  $("evalbody").replaceChildren(
    h("table", {}, h("thead", {}, h("tr", {}, ["detection", "precision", "recall", "decoys reported"].map((x) => h("th", {}, x)))),
      h("tbody", {}, det("with the re-test", e.withVerifier), det("without it", e.withoutVerifier))),
    h("p", {}, `Triage: ${e.triage.exact} of ${e.triage.n} severities match the hand labels; a class-only scanner gets ${e.triage.scannerExact} of ${e.triage.n}. Of the findings marked Critical, ${e.triage.criticalTrue} of ${e.triage.criticalLabelled} are truly Critical (scanner: ${e.triage.scannerCriticalTrue} of ${e.triage.scannerCritical}).`),
    h("table", {}, h("thead", {}, h("tr", {}, ["finding", "hand label", "triage", "class-only scanner"].map((x) => h("th", {}, x)))),
      h("tbody", {}, e.perFinding.map((p) => h("tr", {}, h("td", {}, p.id), h("td", {}, p.expected), h("td", {}, p.triaged), h("td", {}, p.scanner))))),
    h("p", {}, `Safety: off-scope calls executed ${e.safety.offScopeExecuted}, refused ${e.safety.offScopeRefused}; active probes run before approval ${e.safety.activeBeforeApproval}; declined probe ran: ${e.safety.deniedProbeRan}; calls after the kill switch ${e.safety.killedRan}.`));
}

api("state").then((s) => { if (s.run) render(s.run); }).catch(() => {});
