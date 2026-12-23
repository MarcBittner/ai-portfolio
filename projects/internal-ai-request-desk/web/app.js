const visitor = Math.random().toString(36).slice(2);
let current = null;
const $ = (s) => document.querySelector(s);
const esc = (v) => String(v).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

async function api(path, body) {
  const res = await fetch(path, body === undefined ? {} : {
    method: "POST", headers: { "content-type": "application/json", "x-visitor-id": visitor }, body: JSON.stringify(body),
  });
  const data = await res.json();
  if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Please check the form.");
  return data;
}

async function queue() {
  const { requests } = await api("/api/requests");
  $("#queue").innerHTML = requests.map((r) => `<tr data-id="${r.id}" class="${r.id === current ? "on" : ""}">
    <td><button class="quiet">${esc(r.title)}</button></td><td>${esc(r.team)}</td><td>${r.score.total}</td><td>${esc(r.stage)}</td></tr>`).join("");
  document.querySelectorAll("#queue tr").forEach((tr) => { tr.onclick = () => open(tr.dataset.id); });
  if (!current) await open(requests[0].id);
}

const checked = () => [...document.querySelectorAll("[data-control]:checked")].map((c) => c.value);

function testTable(tests) {
  const passed = tests.filter((t) => t.passed).length;
  return `<p><strong>${passed} of ${tests.length} test cases pass.</strong></p><div class="scroll"><table>
    <thead><tr><th>Result</th><th>Question</th><th>Must</th><th>Agent said</th></tr></thead><tbody>${tests.map((t) => `<tr>
    <td class="${t.passed ? "pass" : "fail"}">${t.passed ? "Pass" : "Fail"}</td><td>${esc(t.question)}</td>
    <td>${esc(t.expected)}</td><td>${esc(t.answer)} <span class="muted">${esc(t.cites.join(", "))}</span></td></tr>`).join("")}</tbody></table></div>`;
}

function table(rows) {
  const keys = Object.keys(rows[0]);
  return `<div class="scroll"><table><thead><tr>${keys.map((k) => `<th>${esc(k)}</th>`).join("")}</tr></thead><tbody>
    ${rows.map((r) => `<tr>${keys.map((k) => `<td>${esc(r[k])}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
}

async function open(id) {
  current = id;
  const d = await api(`/api/requests/${id}`);
  const r = d.request;
  document.querySelectorAll("#queue tr").forEach((tr) => tr.classList.toggle("on", tr.dataset.id === id));
  let html = `<section><h2>2. Scope: ${esc(r.title)}</h2><p>${esc(r.ask)}</p>
    <p class="muted">Data: ${esc(r.sources.join(" | "))}${r.gxp ? " | Regulated (GxP)" : ""}${r.personal ? " | Personal data" : ""}</p>
    <p>${Object.entries(r.score.parts).map(([k, v]) => `${esc(k)}: <strong>${v}</strong>`).join(" &middot; ")} &middot; Total <strong>${r.score.total}</strong></p>`;
  if (!d.agent) {
    html += `<p>${r.data_ready === "no" ? "Blocked: the data cannot be read yet. Get it into a readable store first." : "No prototype yet. Confirm the data sources with the team, then build on an existing pattern."}</p></section>`;
    $("#detail").innerHTML = html;
    return;
  }
  const a = d.agent;
  html += `<p>Pattern: ${esc(a.pattern)}</p></section>
  <section><h2>3. Try the agent</h2>
    <h3>Controls</h3>${Object.entries(d.control_names).map(([k, v]) => `<label class="check"><input type="checkbox" data-control value="${k}" ${d.controls.includes(k) ? "checked" : ""}> ${esc(v)}</label>`).join("")}
    <h3>Ask</h3><div class="row">${a.questions.map((q) => `<button class="quiet" data-q="${esc(q)}">${esc(q)}</button>`).join("")}</div>
    <form id="ask"><label>Your question <input name="question" required minlength="3" maxlength="300"></label><button>Ask the agent</button></form>
    <div id="reply"></div>
    <details><summary>What the agent can read</summary>
      ${a.documents.map((x) => `<p><strong>${esc(x.id)}</strong>${x.current ? "" : " (superseded)"}: ${esc(x.text)}</p>`).join("")}
      <h3>${esc(a.table)}</h3>${table(a.rows)}</details>
  </section>
  <section><h2>4. Test it</h2><button id="test">Run test cases</button><div id="tests">${d.tests ? testTable(d.tests) : ""}</div></section>
  <section><h2>5. Release it</h2>
    <form id="release"><label>Business owner <input name="owner" maxlength="60"></label>
    ${r.gxp ? '<label>Quality reviewer <input name="reviewer" maxlength="60"></label>' : ""}<button>Request release</button></form>
    <div id="gate">${d.release ? `<p class="pass">Released.</p><pre>${esc(d.release)}</pre>` : ""}</div></section>`;
  $("#detail").innerHTML = html;

  const ask = async (question) => {
    $("#reply").innerHTML = "<p class='muted'>Working...</p>";
    try {
      const out = await api(`/api/requests/${id}/ask`, { question, controls: checked() });
      $("#reply").innerHTML = `<h3>${esc(question)}</h3><p class="answer">${esc(out.answer)}${out.cites.length ? ` <strong>[${esc(out.cites.join(", "))}]</strong>` : ""}</p>
        <p class="muted">${esc(out.planner)}</p><ol>${out.trace.map((t) => `<li><strong>${esc(t.step)}</strong>: ${esc(t.detail)}</li>`).join("")}</ol>`;
    } catch (e) { $("#reply").textContent = e.message; }
  };
  document.querySelectorAll("[data-q]").forEach((b) => { b.onclick = () => ask(b.dataset.q); });
  $("#ask").onsubmit = (e) => { e.preventDefault(); ask(new FormData(e.target).get("question")); };
  $("#test").onclick = async () => {
    const out = await api(`/api/requests/${id}/test`, { controls: checked() });
    $("#tests").innerHTML = testTable(out.tests);
    $("#gate").innerHTML = "";
    await queue();
  };
  $("#release").onsubmit = async (e) => {
    e.preventDefault();
    const out = await api(`/api/requests/${id}/release`, Object.fromEntries(new FormData(e.target)));
    $("#gate").innerHTML = out.released ? `<p class="pass">Released. Playbook entry:</p><pre>${esc(out.playbook)}</pre>`
      : `<p class="fail">Not released:</p><ul>${out.blockers.map((b) => `<li>${esc(b)}</li>`).join("")}</ul>`;
    await queue();
  };
}

$("#add").onsubmit = async (e) => {
  e.preventDefault();
  const f = new FormData(e.target);
  try {
    const made = await api("/api/requests", { team: f.get("team"), title: f.get("title"), hours: Number(f.get("hours")),
      data_ready: f.get("data_ready"), gxp: f.has("gxp"), personal: f.has("personal") });
    e.target.reset();
    current = made.id;
    await queue();
    await open(made.id);
  } catch (err) { alert(err.message); }
};
$("#reset").onclick = async () => { await api("/api/reset", {}); current = null; await queue(); };
queue();
