const $ = (s) => document.querySelector(s);
// All server and model text goes in through textContent, never innerHTML.
const el = (tag, text, cls) => { const e = document.createElement(tag); if (text !== undefined) e.textContent = text; if (cls) e.className = cls; return e; };
const post = async (url, body) => {
  const r = await fetch(url, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  return r.json();
};
const modelNote = (m) => el("small", `Model: ${m.model}${m.label ? " — " + m.label : ""}`);

async function busy(button, label, fn) {
  const old = button.textContent;
  button.disabled = true; button.textContent = label;
  try { await fn(); } catch (e) { alert("Request failed: " + e.message); }
  finally { button.disabled = false; button.textContent = old; }
}

async function review(pr) {
  const rep = await post("/api/lint", { files: pr.files });
  const words = { block: "BLOCKED: cannot merge", review: "NEEDS REVIEW", pass: "PASS: safe to merge" };
  $("#verdict").textContent = `${words[rep.verdict]} (${rep.findings.length} findings)`;
  $("#verdict").className = "verdict " + rep.verdict;
  $("#about").textContent = "Description: " + pr.about;
  $("#files").replaceChildren(...pr.files.map((f) => {
    const box = el("div"), own = rep.findings.filter((x) => x.file === f.path);
    box.append(el("h3", f.path), el("pre", f.content));
    const ul = el("ul");
    own.forEach((x) => { const li = el("li"); li.append(el("b", `${x.severity} ${x.rule} line ${x.line}: `, x.severity), `${x.message}. `, el("small", x.fix)); ul.append(li); });
    box.append(own.length ? ul : el("div", "No findings.", "good"));
    if (own.some((x) => x.severity === "critical" || x.severity === "high")) {
      const b = el("button", "Ask the model for a least-privilege fix"), out = el("div", undefined, "fix");
      b.onclick = () => busy(b, "Model is writing (can take a minute on the free CPU tier)…", () => propose({ ...f, about: pr.about }, out));
      box.append(b, out);
    }
    return box;
  }));
}

async function propose(file, out) {
  const r = await post("/api/fix", file);
  const nodes = [el("div", r.accepted ? `ACCEPTED: nothing blocking is left and every resource is kept (${r.after.findings.length} lesser findings remain).` : r.model ? "REJECTED by the rules:" : "NO PROPOSAL:", "verdict " + (r.accepted ? "pass" : "block"))];
  if (!r.accepted) { const ul = el("ul"); (r.reasons || []).forEach((x) => ul.append(el("li", x))); nodes.push(ul); }
  if (r.accepted && r.after.findings.length) nodes.push(el("small", "Still to review: " + r.after.findings.map((x) => `${x.rule} ${x.message}`).join("; ")));
  if (r.proposal) nodes.push(el("pre", r.proposal));
  if (r.model) nodes.push(modelNote(r.model));
  if (!r.accepted) nodes.push(el("div", "Nothing is applied. Pull request #102 shows the reviewed least-privilege version."));
  out.replaceChildren(...nodes);
}

$("#pod").value = JSON.stringify({ apiVersion: "v1", kind: "Pod", metadata: { name: "debug" }, spec: { hostNetwork: true, containers: [{ name: "shell", image: "busybox:latest", securityContext: { privileged: true } }] } }, null, 2);
$("#admit").onclick = (e) => busy(e.target, "Checking…", async () => {
  const out = $("#admitOut"); out.hidden = false;
  let object;
  try { object = JSON.parse($("#pod").value); } catch { out.textContent = "The pod is not valid JSON."; return; }
  const r = await post("/admit", { apiVersion: "admission.k8s.io/v1", kind: "AdmissionReview", request: { uid: "demo-1", object } });
  out.textContent = JSON.stringify(r.response, null, 2);
  out.className = r.response.allowed ? "good" : "bad";
});

async function showGrant(g, error) {
  const box = $("#grant"), nodes = [el("div", `Request ${g.id}: ${g.status.toUpperCase()}`, "verdict " + g.status)];
  if (error) nodes.push(el("div", error, "bad"));
  const i = g.intent;
  nodes.push(el("div", `Read as: namespace ${i.namespace || "(none)"} · resources ${(i.resources || []).join(", ") || "(none)"} · verbs ${(i.verbs || []).join(", ") || "(none)"} · ${i.hours} h`));
  (g.notes || []).forEach((n) => nodes.push(el("div", "• " + n, "medium")));
  nodes.push(g.model ? modelNote(g.model) : el("small", "Parsed by: " + g.parsed_by));
  if (g.manifest) nodes.push(el("pre", g.manifest));
  const actions = { pending: [["Approve as the requester", "approve", g.requester], ["Approve as on-call lead", "approve", "lead@example.com"], ["Deny", "deny", "lead@example.com"]], active: [["Revoke now", "revoke", "lead@example.com"]] }[g.status] || [];
  const row = el("div", undefined, "row");
  actions.forEach(([label, action, actor]) => {
    const b = el("button", label);
    b.onclick = () => busy(b, "…", async () => { const r = await post(`/api/jit/${g.id}/${action}`, { actor }); await showGrant(r.grant, r.error); });
    row.append(b);
  });
  box.replaceChildren(...nodes, row);
  const events = await (await fetch("/api/audit")).json();
  $("#audit").hidden = false;
  $("#audit").textContent = "Hash-chained audit log\n" + events.filter((e) => e.grant === g.id).map((e) => `${e.at.slice(11, 19)}Z  ${e.actor}  ${e.what}  [${e.prev || "start"} → ${e.hash}]`).join("\n");
}

$("#request").onclick = (e) => busy(e.target, "Model is reading the request…", async () => {
  const g = await post("/api/jit", { requester: $("#who").value, text: $("#ask").value });
  if (g.error) { alert(g.error); return; }
  await showGrant(g);
});
document.querySelectorAll("[data-ask]").forEach((b) => (b.onclick = () => ($("#ask").value = b.dataset.ask)));

(async () => {
  const prs = await (await fetch("/api/samples")).json();
  prs.forEach((pr) => {
    const b = el("button", pr.title, "ghost");
    b.onclick = () => { document.querySelectorAll("#prs button").forEach((x) => x.classList.toggle("on", x === b)); review(pr); };
    $("#prs").append(b);
  });
  $("#prs button").click();
  const ev = await (await fetch("/api/eval")).json();
  const rows = [["Class", "Passed"], ...ev.classes.map((c) => [c.class, `${c.passed}/${c.cases}`]), ["Gate", ev.passed ? "green" : "RED"]];
  $("#eval").replaceChildren(...rows.map((r, i) => { const tr = el("tr"); r.forEach((v) => tr.append(el(i ? "td" : "th", v))); return tr; }));
})();
