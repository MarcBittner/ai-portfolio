const $ = (id) => document.getElementById(id);
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const tags = (flags) => flags.map((f) => `<span class="tag ${esc(f.code)}">${esc(f.text)}</span>`).join("");

async function api(path, options) {
  const res = await fetch(path, options);
  const body = await res.json().catch(() => ({ error: res.statusText }));
  if (!res.ok) throw Object.assign(new Error(body.error), { status: res.status });
  return body;
}
const post = (path, body, headers = {}) => api(path, { method: "POST", body, headers });

let selected = 0;

async function loadQueue() {
  const items = await api(`/api/coach/queue?coach=${$("coachPick").value}`);
  $("queueTitle").textContent = `${items.length} members need a coach`;
  $("queue").innerHTML = items.map((i) =>
    `<tr data-id="${i.member_id}" class="${i.member_id === selected ? "sel" : ""}"><td><b>${esc(i.name)}</b><br><span class="muted">#${i.member_id} · ${esc(i.coach)}</span></td><td>${tags(i.flags)}</td></tr>`).join("");
}

async function openMember(id) {
  selected = id;
  const m = await api(`/api/members/${id}`);
  document.querySelectorAll("#queue tr").forEach((r) => r.classList.toggle("sel", Number(r.dataset.id) === id));
  $("detail").innerHTML = `
    <h2>${esc(m.name)}</h2>
    <p class="muted">Member #${m.id} · coach ${esc(m.coach)} · goal: ${esc(m.goal)}</p>
    <p>${tags(m.flags) || "Nothing to flag."}</p>
    <div class="scroll"><table><thead><tr><th>Day</th><th>Sleep</th><th>Steps</th><th>Mood</th><th>Glucose</th><th>Note</th></tr></thead>
    <tbody>${m.days.map((d) => `<tr><td>${esc(d.day.slice(5))}</td><td>${d.sleep_hours}</td><td>${d.steps}</td><td>${d.mood}</td><td>${d.glucose ?? ""}</td><td>${esc(d.note)}</td></tr>`).join("")}</tbody></table></div>
    <div class="row"><button class="main" id="draft">Draft a message</button></div>
    <p class="muted" id="source"></p>
    <textarea id="message" rows="4" maxlength="600" placeholder="Write to ${esc(m.name)}"></textarea>
    <div class="row"><button class="main" id="record">Approve and send</button></div>
    <p id="status">${m.messages.length ? "Last message: " + esc(m.messages[0]) : ""}</p>`;
  $("draft").onclick = async (e) => {
    e.target.disabled = true;
    $("source").textContent = "Writing a draft...";
    try {
      const d = await post(`/api/members/${id}/draft`);
      $("message").value = d.text;
      $("source").textContent = `Draft from: ${d.source}. ${d.note}`;
    } catch (err) { $("source").textContent = err.message; }
    e.target.disabled = false;
  };
  $("record").onclick = async () => {
    try {
      await post(`/api/members/${id}/messages`, JSON.stringify({ body: $("message").value }));
      await openMember(id);
      $("status").textContent = "Recorded (nothing is really sent). This member has left the queue.";
      await loadQueue();
    } catch (err) { $("status").textContent = err.message; }
  };
}

let last = null;
async function sendCheckin(repeat) {
  if (!repeat || !last) {
    last = {
      id: $("mid").value,
      key: crypto.randomUUID ? crypto.randomUUID() : String(Math.random()).slice(2),
      body: JSON.stringify({ sleep_hours: Number($("sleep").value), steps: Number($("steps").value), mood: Number($("mood").value), note: $("note").value }),
    };
  }
  const line = `POST /api/members/${last.id}/checkins\nIdempotency-Key: ${last.key}\n${last.body}\n\n`;
  try {
    const out = await post(`/api/members/${last.id}/checkins`, last.body, { "Idempotency-Key": last.key });
    $("sent").textContent = line + "200 " + JSON.stringify(out) + (out.replayed ? "\nSame key, so nothing was written twice." : "\nSaved.");
    await loadQueue();
  } catch (err) { $("sent").textContent = line + `${err.status ?? ""} ${err.message}`; }
}

function sampleCSV() {
  const at = (h) => new Date(Date.now() - h * 3600e3).toISOString().slice(0, 13) + ":00:00Z";
  return ["member_id,kind,taken_at,value", `3,glucose,${at(2)},112`, `3,heart_rate,${at(2)},64`, `7,weight_kg,${at(5)},81.4`,
    `7,glucose,${at(4)},9000`, `999,glucose,${at(3)},101`, `12,glucose,yesterday,99`].join("\n");
}

$("load").onclick = async () => {
  try {
    const r = await post("/api/import", $("csv").value);
    $("loaded").innerHTML = `<div class="big"><div><b>${r.loaded}</b>rows loaded</div><div><b>${r.duplicates}</b>already stored</div><div><b>${r.rejected.length}</b>rejected</div></div>` +
      (r.rejected.length ? `<div class="scroll"><table><thead><tr><th>Line</th><th>Reason</th></tr></thead><tbody>${r.rejected.map((x) => `<tr><td>${x.line}</td><td>${esc(x.reason)}</td></tr>`).join("")}</tbody></table></div>` : "");
    await loadQueue();
  } catch (err) { $("loaded").textContent = err.message; }
};

$("compare").onclick = async (e) => {
  e.target.disabled = true;
  $("perf").textContent = "Running both, three times each...";
  try {
    const p = await api("/api/perf");
    const q = (n) => `${n} database ${n === 1 ? "query" : "queries"}`;
    $("perf").innerHTML = `<div class="big"><div>One member at a time<b>${p.per_member.ms.toFixed(1)} ms</b>${q(p.per_member.queries)}</div>
      <div>One query for everyone<b>${p.single.ms.toFixed(1)} ms</b>${q(p.single.queries)}</div>
      <div>Same result?<b>${p.same_result ? "Yes" : "No"}</b>${p.queue_rows} queue rows from ${p.members} members and ${p.checkins} check-ins</div></div>
      <h2>PostgreSQL's own plan for the single query</h2><pre>${esc(p.plan.join("\n"))}</pre>`;
  } catch (err) { $("perf").textContent = err.message; }
  e.target.disabled = false;
};

document.querySelector("nav").onclick = (e) => {
  const tab = e.target.dataset.tab;
  if (!tab) return;
  document.querySelectorAll("nav button").forEach((b) => b.classList.toggle("on", b === e.target));
  document.querySelectorAll("main section").forEach((s) => (s.hidden = s.id !== tab));
};
$("queue").onclick = (e) => { const row = e.target.closest("tr"); if (row) openMember(Number(row.dataset.id)); };
$("coachPick").onchange = loadQueue;
$("send").onclick = () => sendCheckin(false);
$("again").onclick = () => sendCheckin(true);
$("reset").onclick = async () => { await post("/api/reset"); location.reload(); };

$("csv").value = sampleCSV();
api("/api/coaches").then((cs) => cs.forEach((c) => $("coachPick").add(new Option(c.name, c.id))));
loadQueue();
