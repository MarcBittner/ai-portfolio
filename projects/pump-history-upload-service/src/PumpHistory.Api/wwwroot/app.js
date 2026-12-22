const $ = id => document.getElementById(id);
const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const label = { queued: "Queued", processed: "Processed", needs_review: "Needs review", dead_letter: "Dead letter" };
const get = async url => (await fetch(url)).json();

async function post(url) {
  const res = await fetch(url, { method: "POST" });
  if (!res.ok) $("msg").textContent = (await res.json().catch(() => ({}))).detail || "Request failed";
  else $("msg").textContent = "";
  await refresh();
}

function chart(points) {
  if (!points.length) return "";
  const t0 = Date.parse(points[points.length - 1].at) - 864e5;
  const x = p => ((Date.parse(p.at) - t0) / 864e5) * 600, top = Math.max(250, ...points.map(q => q.mgdl)), y = v => 150 - (v / top) * 140;
  return `<svg viewBox="0 0 600 165" role="img" aria-label="Glucose readings over the last 24 hours">
    <rect x="0" y="${y(180)}" width="600" height="${y(70) - y(180)}" fill="#d8f0df"/>
    ${points.map(p => `<circle cx="${x(p).toFixed(1)}" cy="${y(p.mgdl).toFixed(1)}" r="1.7" fill="${p.mgdl < 70 ? "#b3261e" : p.mgdl > 180 ? "#b26a00" : "#14622d"}"/>`).join("")}
    <text x="2" y="${y(180) - 3}" font-size="10">180</text><text x="2" y="${y(70) + 11}" font-size="10">70 mg/dL</text>
    <text x="0" y="163" font-size="10">24 h before the last reading</text><text x="600" y="163" font-size="10" text-anchor="end">last reading</text></svg>`;
}

function report(r) {
  const s = r.summary;
  if (!s.readings) return `<p class="note">No readings stored for this patient yet.</p>`;
  const time = at => new Date(at).toISOString().slice(11, 16) + " UTC";
  const gaps = r.gaps.map(g => `<div class="warn"><b>${g.missing} records missing</b> (numbers ${g.fromSeq} to ${g.toSeq}, between ${time(g.after)} and ${time(g.before)}). Ask the patient to upload again.</div>`).join("");
  const figures = s.enough
    ? `<div class="stats"><div><b>${s.inRange}%</b>in range</div><div><b>${s.below}%</b>below 70</div><div><b>${s.above}%</b>above 180</div><div><b>${s.mean}</b>mean mg/dL</div></div>
       <div class="bar"><span style="width:${s.below}%;background:#b3261e"></span><span style="width:${s.inRange}%;background:#2e8b4f"></span><span style="width:${s.above}%;background:#d98e04"></span></div>`
    : `<div class="warn"><b>Time in range is withheld.</b> Sensor coverage is ${s.coveragePercent}%, under the 70% needed.</div>`;
  return `${gaps}${figures}<p class="note">${s.readings} readings, ${s.coveragePercent}% coverage, ${r.bolusUnits} units of bolus insulin, alarms: ${r.alarms}.</p>${chart(r.lastDay)}`;
}

let last = "";
async function refresh() {
  const [rows, rep, parser] = await Promise.all([get("/api/uploads"), get(`/api/patients/${$("patient").value}/report`), get("/api/parser")]);
  const now = JSON.stringify([rows, rep, parser]);
  if (now === last) return;
  last = now;
  $("parser").textContent = "v" + parser.version;
  $("queue").innerHTML = rows.map(u => `<tr><td>${esc(u.patientId)}</td><td><span class="tag ${u.status}">${label[u.status]}</span></td>
    <td>${u.events}</td><td>${u.inserted}</td><td>${u.duplicates}</td><td>${u.conflicts}</td>
    <td class="why">${esc(u.error || (u.conflicts ? "A stored record would change. Kept the stored value." : ""))}</td>
    <td><button data-doc="${u.id}">View document</button>${u.status === "dead_letter" ? ` <button data-replay="${u.id}">Replay</button>` : ""}</td></tr>`).join("")
    || `<tr><td colspan="8">No uploads yet. Press Upload from pump.</td></tr>`;
  $("report").innerHTML = report(rep);
}

$("send").onclick = () => post(`/api/demo/upload?patient=${$("patient").value}&scenario=${$("scenario").value}`);
$("fix").onclick = () => post("/api/demo/parser");
$("reset").onclick = () => { $("doc").hidden = true; post("/api/demo/reset"); };
$("patient").onchange = refresh;
$("queue").onclick = async e => {
  const { doc, replay } = e.target.dataset;
  if (replay) await post(`/api/uploads/${replay}/replay`);
  if (doc) {
    const d = await get(`/api/uploads/${doc}/document`);
    const odd = d.events.find(x => x.unit === "mmol/L");
    $("doc").textContent = JSON.stringify({ ...d, events: [...d.events.slice(0, 3), ...(odd ? ["...", odd] : []), `... ${d.events.length} records in all`] }, null, 2);
    $("doc").hidden = false;
  }
};

(async () => {
  $("patient").innerHTML = (await get("/api/patients")).map(p => `<option value="${p.id}">${p.id} (${p.deviceSerial})</option>`).join("");
  await refresh();
  setInterval(refresh, 1000);
})();
