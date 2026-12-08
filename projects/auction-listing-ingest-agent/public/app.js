const sid = localStorage.sid || (localStorage.sid = Math.random().toString(36).slice(2));
const $ = (s) => document.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const api = async (path, body) => {
  const r = await fetch("/api/" + path, { method: body ? "POST" : "GET", headers: { "x-session": sid, "content-type": "application/json" }, body: body ? JSON.stringify(body) : undefined });
  const j = await r.json();
  if (!r.ok) throw new Error(j.error || r.status);
  return j;
};
const usd = (n) => "$" + Number(n).toLocaleString("en-US");
let state, selected = null, brokenFeed = null, proposal = null;

async function load() {
  state = await api("state");
  $("#feeds").innerHTML = state.feeds.map((f) => `
    <div class="card" data-feed="${f.feed}"><b>${esc(f.label)}</b>
      <span class="badge ${f.status}">${f.status}</span> mapping v${f.version} · ${f.listings} listings
      <div class="hint">${esc(f.report?.message ?? "")}</div></div>`).join("");
  $("#scenarios").innerHTML = state.scenarios.map((s) => `
    <label class="scn"><input type="radio" name="sc" value="${s.id}" ${selected === s.id ? "checked" : ""}>
      <div><b>${esc(s.title)}</b><br><small>${esc(s.story)}</small></div></label>`).join("") +
    `<button id="receive" class="primary" ${selected ? "" : "disabled"}>Receive feed</button>`;
  document.querySelectorAll("input[name=sc]").forEach((el) => el.onchange = () => { selected = el.value; $("#receive").disabled = false; });
  $("#receive").onclick = receive;
  $("#catalogCount").textContent = `${state.catalog.length} vehicles merged from ${state.feeds.reduce((a, f) => a + f.listings, 0)} listings`;
  $("#catalog").innerHTML = "<tr><th>Vehicle</th><th>Price</th><th>Miles</th><th>Chassis</th><th>Seen in</th><th>Note</th></tr>" +
    state.catalog.map((c) => `<tr><td>${c.year} ${esc(c.make)} ${esc(c.model)} ${esc(c.trim)}</td><td class="num">${usd(c.price_usd)}</td><td class="num">${c.mileage_mi.toLocaleString()}</td>
      <td>${esc(c.chassis_id) || "<i>none</i>"}</td><td>${c.sources.map((s) => `<span class="tag">${esc(s.feed.replace("-", " "))}</span>`).join("")}</td>
      <td>${c.merged_by === "fuzzy" ? "merged without a chassis number" : c.sources.length > 1 && c.price_spread_pct ? `prices differ ${c.price_spread_pct}%` : ""}</td></tr>`).join("");
  $("#audit").innerHTML = state.audit.map((a) => `<li><code>${a.at}</code> ${esc(a.feed)} · <b>${esc(a.action)}</b> · ${esc(a.detail)}</li>`).join("") || "<li>nothing yet</li>";
}

async function receive() {
  const r = await api("receive", { scenario: selected });
  $("#preview").hidden = false;
  $("#preview").textContent = r.preview + " …";
  const rep = r.report;
  const bad = rep.verdict === "broken";
  $("#receiveReport").innerHTML = `<div class="msg ${bad ? "bad" : "ok"}"><b>${bad ? "Feed halted." : "Feed accepted."}</b> ${esc(rep.message)}
    ${rep.missingPaths.length ? `<br>Missing fields: <code>${rep.missingPaths.map(esc).join(", ")}</code>` : ""}
    ${rep.newFields.length ? `<br>Unmapped new fields: <code>${rep.newFields.map(esc).join(", ")}</code>` : ""}
    ${rep.quarantined.length ? `<br>Example rejection: ${esc(rep.quarantined[0].reasons.join("; "))}` : ""}</div>`;
  brokenFeed = bad ? rep.feed : null;
  proposal = null; $("#proposal").innerHTML = "";
  $("#healSection").hidden = !bad;
  await load();
}

$("#heal").onclick = async () => {
  $("#heal").disabled = true;
  $("#proposal").innerHTML = `<div class="msg">Working…</div>`;
  try {
    proposal = await api("heal", { feed: brokenFeed, useModel: $("#useModel").checked });
    renderProposal();
  } catch (e) { $("#proposal").innerHTML = `<div class="msg bad">${esc(e.message)}</div>`; }
  $("#heal").disabled = false;
};

function renderProposal() {
  const p = proposal;
  const m = p.model;
  const changes = p.fields.filter((f) => f.evidence !== "retained");
  const modelLine = !m.asked ? "Model not asked: code resolved everything it could, or there was nothing left to ask about."
    : m.error ? `Model asked and failed: ${esc(m.error)}. Nothing was guessed.`
    : `Model asked on tier <b>${esc(m.tier)}</b>${m.tier !== "free" && m.label ? ` (${esc(m.label)})` : ""}. Accepted: ${m.accepted.join(", ") || "none"}.${m.rejected.length ? ` Rejected by code: ${esc(m.rejected.join("; "))}.` : ""}`;
  const cls = p.status === "ready" ? "ok" : p.status === "abstain" ? "bad" : "warn";
  const words = { ready: "Ready for approval", needs_review: "Needs a careful look before approval", abstain: "The agent abstains" }[p.status];
  $("#proposal").innerHTML = `<div class="msg ${cls}"><span class="badge ${p.status}">${p.status}</span> <b>${words}</b>
    <br>Replay on the received records: ${p.replay.valid} of ${p.replay.total} pass validation.
    ${p.reasons.map((r) => `<br>• ${esc(r)}`).join("")}</div>
    <div class="tablewrap"><table><tr><th>Field</th><th>Was</th><th>Now</th><th>Transform</th><th>Evidence</th><th>First values</th><th>Why</th></tr>
    ${changes.map((f) => `<tr><td>${f.target}</td><td>${esc(f.from?.path ?? "–")}</td><td><b>${esc(f.to.path)}</b></td><td>${f.to.transform}</td><td>${f.evidence}</td><td>${esc(f.sample)}</td><td>${esc(f.note)}</td></tr>`).join("") || "<tr><td colspan=7>no field changes</td></tr>"}</table></div>
    <p class="hint">${modelLine}</p>
    <button id="approve" class="primary" ${p.status === "abstain" ? "disabled" : ""}>Approve and re-ingest</button> <button id="reject">Reject</button>`;
  $("#approve").onclick = () => decide(true);
  $("#reject").onclick = () => decide(false);
}

async function decide(approve) {
  const r = await api("decide", { id: proposal.id, approve });
  $("#proposal").innerHTML += `<div class="msg ${approve ? "ok" : ""}">${approve ? esc(r.report.message) : "Rejected. The feed stays halted."}</div>`;
  if (approve) brokenFeed = null;
  document.querySelectorAll("#approve,#reject").forEach((b) => b.disabled = true);
  await load();
}

$("#reset").onclick = async () => { await api("reset", {}); selected = null; brokenFeed = null; $("#healSection").hidden = true; $("#preview").hidden = true; $("#receiveReport").innerHTML = ""; await load(); };

document.querySelectorAll(".tab").forEach((t) => t.onclick = async () => {
  document.querySelectorAll(".tab").forEach((x) => x.classList.toggle("on", x === t));
  $("#pipeline").hidden = t.dataset.tab !== "pipeline";
  $("#eval").hidden = t.dataset.tab !== "eval";
  if (t.dataset.tab === "eval" && !$("#evalTable").innerHTML) {
    const r = await api("eval");
    $("#evalTable").innerHTML = "<tr><th>Drift class</th><th>Cases</th><th>Healed</th><th>Abstained</th><th>Wrong</th><th>As expected</th></tr>" +
      r.perClass.map((c) => `<tr><td>${esc(c.label)}</td><td class="num">${c.n}</td><td class="num">${c.healed}</td><td class="num">${c.abstained}</td><td class="num"><b>${c.wrong}</b></td><td class="num">${c.pass}/${c.n}</td></tr>`).join("");
    $("#evalTotal").innerHTML = `<b>${r.total.pass} of ${r.total.n}</b> as expected · wrong fixes: <b>${r.total.wrong}</b> · catalog merge: ${r.dedupe.vehicles} vehicles → ${r.dedupe.merged} listings, ${r.dedupe.falseMerges} false merges.`;
  }
});

load();
