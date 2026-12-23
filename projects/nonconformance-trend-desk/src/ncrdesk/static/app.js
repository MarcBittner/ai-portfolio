const $ = (s) => document.querySelector(s);
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const get = async (url, options) => {
  const r = await fetch(url, options);
  if (!r.ok) throw new Error(`${r.status} from ${url}`);
  return r.headers.get("content-type").includes("json") ? r.json() : r.text();
};

function chart(data) {
  const W = 960, H = 230, L = 34, B = 22, weeks = data.weeks;
  const top = Math.max(...weeks.map((w) => Math.max(w.rate, w.limit))) * 1.1;
  const x = (i) => L + (i * (W - L - 8)) / (weeks.length - 1);
  const y = (v) => H - B - (v / top) * (H - B - 8);
  const line = (key) => weeks.map((w, i) => `${x(i)},${y(w[key])}`).join(" ");
  const ticks = [0, 0.5, 1].map((t) => {
    const v = top * t;
    return `<line x1="${L}" x2="${W}" y1="${y(v)}" y2="${y(v)}" stroke="#e5e8ec"/><text x="0" y="${y(v) + 4}" font-size="12">${v.toFixed(1)}</text>`;
  });
  const months = weeks.map((w, i) => (i % 9 ? "" : `<text x="${x(i)}" y="${H - 4}" font-size="12">${w.week.slice(0, 7)}</text>`));
  const dots = weeks.map((w, i) => `<circle cx="${x(i)}" cy="${y(w.rate)}" r="${w.signal ? 4.5 : 2.5}" fill="${w.signal ? "#b3261e" : "#2f6fb0"}"><title>Week of ${w.week}: ${w.findings} findings in ${w.units} units</title></circle>`);
  return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Control chart">${ticks.join("")}${months.join("")}
    <polyline fill="none" stroke="#7a8691" stroke-dasharray="6 4" points="${line("limit")}"/>
    <polyline fill="none" stroke="#2f6fb0" stroke-width="1.5" points="${line("rate")}"/>${dots.join("")}</svg>`;
}

const hits = (list) => list.length
  ? list.map((h) => `<div class="hit"><b>${h.ncr_id}</b> ${h.part_number}, ${h.opened}, similarity ${h.similarity}<br>
      &ldquo;${esc(h.description)}&rdquo;<br><b>Root cause:</b> ${esc(h.root_cause)}<br><b>Corrective action:</b> ${esc(h.corrective_action)}</div>`).join("")
  : "<p>No closed record is close enough. Treat it as new.</p>";

async function investigate(id, row) {
  const d = await get(`/api/issues/${id}`);
  document.querySelectorAll("#issues tr").forEach((tr) => tr.classList.toggle("sel", tr === row));
  const box = $("#detail");
  box.hidden = false;
  box.innerHTML = `<h2>Investigation: ${esc(d.label)}</h2>${chart(d.chart)}
    <h3>Where recent records concentrate</h3>
    <div class="chips">${d.suspects.map((s) => `<span>${s.field}: <b>${esc(s.value)}</b> ${Math.round(s.share * 100)}%</span>`).join("")}</div>
    <h3>What closed similar records</h3>${hits(d.history)}
    <h3>Latest records</h3>
    <div class="scroll"><table><thead><tr><th>Record</th><th>Opened</th><th>Part</th><th>Rev</th><th>Status</th><th>Description</th></tr></thead>
    <tbody>${d.records.map((r) => `<tr><td>${r.ncr_id}</td><td>${r.opened}</td><td>${r.part_number}</td><td>${r.revision}</td><td>${r.status}</td><td>${esc(r.description)}</td></tr>`).join("")}</tbody></table></div>
    <p><button id="draft">Draft investigation report</button></p><pre id="report" hidden></pre>`;
  $("#draft").onclick = async () => {
    $("#report").textContent = await get(`/api/issues/${id}/report`);
    $("#report").hidden = false;
  };
  box.scrollIntoView({ behavior: "smooth" });
}

async function start() {
  const o = await get("/api/overview");
  $("#chart").innerHTML = chart(o.chart);
  $("#issues tbody").innerHTML = o.issues.map((i) => `<tr><td>${esc(i.label)}</td><td><span class="tag ${i.risk}">${i.risk}</span></td>
    <td>${i.recent}</td><td>${i.prior}</td><td>${i.open}</td><td>${i.part}</td><td><button data-id="${i.id}">Investigate</button></td></tr>`).join("");
  document.querySelectorAll("[data-id]").forEach((b) => (b.onclick = () => investigate(b.dataset.id, b.closest("tr"))));
  const c = o.checks;
  $("#checks").innerHTML = `<p>${c.used} of ${c.loaded} records used. Held back before analysis:</p>
    <div class="scroll"><table><thead><tr><th>Record</th><th>Part</th><th>Rev</th><th>Problem</th></tr></thead>
    <tbody>${c.rejected.map((r) => `<tr><td>${r.ncr_id}</td><td>${r.part_number}</td><td>${r.revision}</td><td>${r.problem}</td></tr>`).join("")}</tbody></table></div>
    <p>Grouping: ${c.groups} groups, silhouette ${c.silhouette} (from -1 to 1, higher means tighter groups). Groups are a starting point for an engineer, not a verdict.</p>`;
}

$("#search").onclick = async () => {
  const text = $("#finding").value.trim();
  if (text.length < 3) return void ($("#matches").textContent = "Type at least a few words.");
  $("#matches").innerHTML = hits(await get("/api/similar", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text }) }));
};
start().catch((e) => ($("#chart").textContent = `Could not load: ${e.message}`));
