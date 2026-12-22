const $ = (s) => document.querySelector(s);
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const reviewer = () => $("#reviewer").value.trim();
let current = "rewards";

async function api(path, body) {
  const r = await fetch(path, body === undefined ? undefined : {
    method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body),
  });
  const d = await r.json();
  if (!r.ok) throw new Error(typeof d.detail === "string" ? d.detail : "Check the reviewer name and the text you entered.");
  return d;
}

async function act(fn) {
  $("#msg").textContent = "";
  try { await fn(); } catch (e) { $("#msg").textContent = e.message; }
}

function row(i) {
  const source = i.section
    ? `<b>${esc(i.section)}</b><details><summary>Read the section</summary><p>${esc(i.passage)}</p><p class="note">${i.trace.map(esc).join("<br>")}</p></details>`
    : "No section found";
  const action = i.action_status
    ? `<span class="tag ${i.action_status}">${i.action_status}</span> ${esc(i.action)}<div class="note">${esc(i.owner)}, due ${esc(i.due)}</div>` +
      (i.action_status === "open"
        ? `<div class="row"><input data-evidence="${i.id}" placeholder="What was done" aria-label="What was done for ${i.id}"><button class="quiet" data-close="${i.id}">Close action</button></div>`
        : `<div class="note">Done: ${esc(i.evidence)}</div>`)
    : "";
  const review = i.review
    ? `<span class="note">${esc(i.review)}</span>`
    : `<div class="row"><button data-accept="${i.id}">Accept</button><input data-note="${i.id}" placeholder="Reason if you disagree" aria-label="Reason for ${i.id}"><button class="quiet" data-reject="${i.id}">Override</button></div>`;
  return `<tr id="${i.id}"><td><b>${i.id}</b> ${esc(i.title)}<div class="note">Launch file: ${esc(i.launch_says)}</div></td>
    <td>${source}</td><td><span class="tag ${i.finding === "met" ? "met" : "gap"}">${esc(i.finding)}</span></td><td>${action}</td><td>${review}</td></tr>`;
}

async function launches() {
  const all = await api("/api/launches");
  $("#cards").innerHTML = all.map((l) => `<button class="card ${l.id === current ? "on" : ""}" data-launch="${l.id}">
    <b>${esc(l.name)}</b><span class="note">Target ${esc(l.target)} · ${esc(l.markets)}</span><br>
    <span class="tag ${l.signed_by ? "done" : l.ready ? "open" : "gap"}">${l.signed_by ? "signed off" : l.ready ? "ready to sign" : "blocked"}</span>
    ${l.open_actions} open actions, ${l.unreviewed} to review</button>`).join("");
  const l = all.find((x) => x.id === current);
  $("#detail").innerHTML = `<h2>${esc(l.name)}</h2><p>${esc(l.summary)}</p>
    <div class="row"><button id="sign" ${l.signed_by ? "disabled" : ""}>Sign off launch</button>
    <button class="quiet" id="acceptall">Accept all remaining findings</button>
    <span class="note">${l.signed_by ? `Signed off by ${esc(l.signed_by)}` : "Sign-off needs every finding reviewed and every action closed."}</span></div>
    <p></p><div class="scroll"><table><thead><tr><th>Requirement</th><th>Policy section</th><th>Finding</th><th>Action item</th><th>Reviewer decision</th></tr></thead>
    <tbody>${l.items.map(row).join("")}</tbody></table></div>`;
  $("#sign").onclick = () => act(async () => { await api(`/api/launches/${l.id}/sign`, { reviewer: reviewer() }); await launches(); });
  $("#acceptall").onclick = () => act(async () => {
    for (const i of l.items.filter((x) => !x.review)) await api(`/api/requirements/${i.id}/review`, { decision: "accept", reviewer: reviewer() });
    await launches();
  });
}

$("#cards").onclick = (e) => {
  const c = e.target.closest("[data-launch]");
  if (c) { current = c.dataset.launch; act(launches); }
};

$("#detail").addEventListener("click", (e) => {
  const d = e.target.dataset;
  const id = d.accept || d.reject || d.close;
  if (!id) return;
  act(async () => {
    if (d.close) await api(`/api/requirements/${id}/close`, { reviewer: reviewer(), evidence: $(`[data-evidence="${id}"]`).value });
    else await api(`/api/requirements/${id}/review`, {
      decision: d.accept ? "accept" : "reject", reviewer: reviewer(), note: d.accept ? "" : $(`[data-note="${id}"]`).value,
    });
    await launches();
  });
});

const quotes = (list) => list.map((a) => `<blockquote>${esc(a.text)} <b>[${esc(a.section)}]</b></blockquote>`).join("");

async function ask(question) {
  $("#q").value = question;
  const r = await api("/api/ask", { question });
  const past = r.reviewed ? `<h2>Confirmed earlier by ${esc(r.reviewed.reviewer)}</h2>${quotes(r.reviewed.answer)}` : "";
  const body = r.found
    ? `<h2>Answer, quoted from the policy files</h2>${quotes(r.answer)}
       <div class="row"><button id="keep">Confirm this answer</button><button class="quiet" id="draft">Draft in plain words with a language model</button></div><div id="drafted"></div>`
    : `<h2>Not answered</h2><p>The policy files do not support an answer. Send this question to Legal.</p>`;
  $("#answer").innerHTML = `${past}${body}<h2>How it got there</h2><ol>${r.trace.map((t) => `<li>${esc(t)}</li>`).join("")}</ol>
    <div class="scroll"><table><thead><tr><th>Section</th><th>Keyword rank</th><th>Vector rank</th><th>Question words covered</th></tr></thead><tbody>
    ${r.hits.map((h) => `<tr><td><b>${esc(h.id)}</b> ${esc(h.title)}</td><td>${h.keyword_rank ?? "-"}</td><td>${h.vector_rank ?? "-"}</td>
    <td>${h.followed_from ? `followed from ${esc(h.followed_from)}` : Math.round(h.coverage * 100) + "%"}</td></tr>`).join("")}</tbody></table></div>`;
  if (!r.found) return;
  $("#keep").onclick = () => act(async () => {
    await api("/api/keep", { question, reviewer: reviewer() });
    await ask(question);
  });
  $("#draft").onclick = () => act(async () => {
    $("#drafted").textContent = "Drafting, this can take half a minute...";
    const d = await api("/api/draft", { question });
    $("#drafted").innerHTML = !d.available
      ? `<p class="note">No draft: ${esc(d.reason)}. Use the quoted answer above.</p>`
      : `<p class="note">${esc(d.label)}. Each sentence is checked against the section it cites.</p>` +
        d.sentences.map((s) => `<p><span class="tag ${s.supported ? "met" : "gap"}">${s.supported ? "supported" : "rejected: " + esc(s.problem)}</span> ${esc(s.text)}</p>`).join("") +
        (d.passed ? "" : `<p class="note">The draft did not pass, so the quoted answer stands.</p>`);
  });
}

$("#askform").onsubmit = (e) => { e.preventDefault(); act(() => ask($("#q").value)); };
$(".samples").onclick = (e) => { if (e.target.tagName === "BUTTON") act(() => ask(e.target.textContent)); };

const pct = (v) => Math.round(v * 100) + "%";

$("#run").onclick = () => act(async () => {
  const r = await api("/api/benchmark", {});
  const kinds = { direct: "Direct wording", paraphrase: "Everyday wording", multi_section: "Needs two sections", unanswerable: "Not in the files" };
  const lines = [
    ["Right section retrieved", (c) => pct(c.recall)],
    ["Right section cited", (c) => pct(c.cited)],
    ["Right fact in the answer", (c) => pct(c.fact)],
    ["Task success, all questions", (c) => `<b>${pct(c.success)}</b>`],
    ...Object.entries(kinds).map(([k, label]) => [label, (c) => `${c.by_class[k][0]} of ${c.by_class[k][1]}`]),
    ["Median time per question", (c) => `${c.p50_ms} ms`],
  ];
  const best = r.configs.at(-1);
  $("#scores").innerHTML = `<div class="scroll"><table><thead><tr><th>Measure</th>${r.configs.map((c) => `<th>${esc(c.label)}</th>`).join("")}</tr></thead>
    <tbody>${lines.map(([label, f]) => `<tr><td>${label}</td>${r.configs.map((c) => `<td>${f(c)}</td>`).join("")}</tr>`).join("")}</tbody></table></div>
    <h2>Still failing in the last setup</h2><ul>${best.failures.map((f) => `<li>${esc(f.q)} <span class="note">(${esc(kinds[f.class])}, ${f.answered ? "answered" : "declined"})</span></li>`).join("")}</ul>`;
});

async function audit() {
  const a = await api("/api/audit");
  $("#chain").textContent = a.entries.length
    ? `Hash chain ${a.intact ? "intact" : "BROKEN"}, newest first.`
    : "Nothing recorded yet. Accept a finding or close an action.";
  $("#log").innerHTML = `<table><thead><tr><th>Time (UTC)</th><th>Who</th><th>What</th><th>On</th><th>Note</th><th>Hash</th></tr></thead><tbody>
    ${a.entries.map((e) => `<tr><td>${esc(e.at.slice(0, 19).replace("T", " "))}</td><td>${esc(e.who)}</td><td>${esc(e.what)}</td><td>${esc(e.target)}</td><td>${esc(e.note)}</td><td>${esc(e.hash.slice(0, 12))}</td></tr>`).join("")}</tbody></table>`;
}

document.querySelector("nav").onclick = (e) => {
  const tab = e.target.dataset.tab;
  if (!tab) return;
  document.querySelectorAll("nav button").forEach((b) => b.classList.toggle("on", b === e.target));
  document.querySelectorAll("main section").forEach((s) => (s.hidden = s.id !== tab));
  $("#msg").textContent = "";
  if (tab === "audit") act(audit);
  if (tab === "launches") act(launches);
};

$("#reset").onclick = () => act(async () => { await api("/api/reset", {}); current = "rewards"; location.reload(); });

act(launches);
