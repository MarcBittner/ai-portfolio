const $ = (id) => document.getElementById(id);
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
let ref, rows = [], latest = [], notes = [];

async function call(url, body) {
  const res = await fetch(url, body && { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  const data = await res.json();
  if (!res.ok) throw Object.assign(new Error("request failed"), { detail: data.detail });
  return data;
}

function show(tab) {
  for (const b of document.querySelectorAll("nav button")) b.setAttribute("aria-selected", b.dataset.tab === tab);
  for (const s of document.querySelectorAll("section")) s.hidden = s.id !== tab;
  if (tab === "roadmap") loadRoadmap();
}

const options = (map, chosen, blank) =>
  (blank ? `<option value="">${blank}</option>` : "") +
  Object.entries(map).map(([k, v]) => `<option value="${k}"${String(k) === String(chosen) ? " selected" : ""}>${esc(v)}</option>`).join("");

function addNote() {
  const text = $("more").value.trim();
  if (!text) return;
  if (notes.length >= 12) {
    $("source").textContent = "Twelve notes is the limit.";
    return;
  }
  notes.push(text);
  $("more").value = "";
  showNotes();
}

function showEmployer() {
  const e = ref.employers[$("employer").value];
  $("about").textContent = e.about;
  notes = [...e.notes];
  showNotes();
}

function showNotes() {
  $("notes").innerHTML = notes.map((n) => `<li>${esc(n)}</li>`).join("");
  rows = [];
  $("source").textContent = "";
  $("problems").innerHTML = "";
  $("pathway").hidden = true;
  $("rows").innerHTML = '<tr><td colspan="6">Run “Find capability needs” on tab 1 first.</td></tr>';
}

async function drawRows() {
  latest = (await call("/api/blueprint", { rows })).rows.map((r, i) => ({ ...rows[i], ...r }));
  $("rows").innerHTML = latest.map((r, i) => `<tr data-i="${i}">
    <td><b>${esc(ref.capabilities[r.capability].name)}</b><div class="muted">Note ${r.note}: “${esc(r.quote)}”${r.read_by === "model" ? " (read by the model)" : ""}</div>${r.second ? `<div class="muted">The model reads this as ${esc(ref.capabilities[r.second.capability].name)}. <button data-second="1">Use that reading</button></div>` : ""}</td>
    <td><select data-f="population" aria-label="Group for note ${r.note}">${options(ref.populations, r.population)}</select></td>
    <td><select data-f="level" aria-label="Level for note ${r.note}">${options(ref.levels, r.level)}</select></td>
    <td><span class="tag ${r.status}">${r.status}</span><div class="muted">${esc(r.experience)}${r.experience ? ". " : ""}${esc(r.why)}</div></td>
    <td><select data-f="decision" aria-label="Decision for note ${r.note}">${options(ref.decisions, r.decision, r.status === "Covered" ? "Use as is" : "Choose…")}</select></td>
    <td><textarea class="measure" data-f="measure" rows="3" maxlength="300" aria-label="Success measure for note ${r.note}">${esc(r.measure)}</textarea></td></tr>`).join("");
}

async function extract() {
  const button = $("extract"), key = $("employer").value;
  button.disabled = true;
  $("source").textContent = "Reading the notes… a small model can take up to 45 seconds.";
  try {
    const out = await call("/api/discover", { notes });
    if (key !== $("employer").value) return;
    rows = out.requirements.map((r) => ({ ...r, decision: "", measure: "" }));
    $("problems").innerHTML = "";
    $("pathway").hidden = true;
    await drawRows();
    $("source").textContent = `${rows.length} needs found. Read by: ${out.source}.` + (out.unread.length ? ` Not read: note ${out.unread.join(", ")}.` : "");
    show("blueprint");
  } catch {
    $("source").textContent = "Could not reach the server. Try again.";
  } finally {
    button.disabled = false;
  }
}

async function approve() {
  if (!rows.length) return;
  $("pathway").hidden = true;
  try {
    const out = await call("/api/blueprint/approve", { rows });
    $("problems").innerHTML = "";
    $("pathway").innerHTML = `<h2>Approved pathway</h2><div class="wrap"><table><thead><tr><th>Group</th>${ref.tiers.map((t) => `<th>${t}</th>`).join("")}</tr></thead><tbody>${out.pathway
      .map((p) => `<tr><th>${esc(p.population)}</th>${ref.tiers.map((t) => `<td>${p.tiers[t].map(esc).join("<br>") || "–"}</td>`).join("")}</tr>`)
      .join("")}</tbody></table></div><h2 style="margin-top:12px">We will call it a success when</h2><ul>${out.measures.map((m) => `<li>${esc(m)}</li>`).join("")}</ul>`;
    $("pathway").hidden = false;
  } catch (err) {
    $("problems").innerHTML = Array.isArray(err.detail)
      ? `<p><b>Not approved yet:</b></p><ul>${err.detail.map((d) => `<li>${esc(d)}</li>`).join("")}</ul>`
      : "<p>Could not approve. Try again.</p>";
  }
}

function suggest() {
  rows.forEach((r, i) => {
    const status = latest[i].status;
    if (!r.decision && status !== "Covered") r.decision = status.toLowerCase();
    if (!r.measure) r.measure = ref.capabilities[r.capability].measure;
  });
  drawRows();
}

async function loadRoadmap() {
  const q = [...document.querySelectorAll("#weights input")].map((i) => `${i.name}=${i.value}`).join("&");
  const items = await call(`/api/roadmap?${q}`);
  $("items").innerHTML = items.map((i, n) => `<tr><td>${n + 1}</td><td>${esc(i.action)}</td><td>${i.score}</td><td>${i.employers}</td><td>${i.rivals}</td><td>${i.value}</td></tr>`).join("");
}

(async () => {
  ref = await call("/api/reference");
  $("employer").innerHTML = options(Object.fromEntries(Object.entries(ref.employers).map(([k, e]) => [k, e.name])));
  showEmployer();
  $("weights").innerHTML = [["demand", "Employer demand", 3], ["edge", "Differentiation", 2], ["value", "Commercial value", 2], ["evidence", "Gap or weak evidence", 2]]
    .map(([n, label, v]) => `<label>${label} <input type="range" name="${n}" min="0" max="5" value="${v}"> <output>${v}</output></label>`).join("");
  $("weights").addEventListener("input", (e) => { e.target.nextElementSibling.textContent = e.target.value; loadRoadmap(); });
  const portfolio = await call("/api/portfolio");
  $("evidence").innerHTML = portfolio.map((p) => `<tr><td>${esc(p.title)}</td><td>${p.enrolled}</td><td>${p.completed}%</td><td>+${p.gain}</td><td>${p.used}%</td><td>${p.rating}</td><td><span class="tag ${p.call}">${p.call}</span><div class="muted">${p.why}</div></td></tr>`).join("");
  $("employer").addEventListener("change", showEmployer);
  $("add").addEventListener("click", addNote);
  $("more").addEventListener("keydown", (e) => { if (e.key === "Enter") addNote(); });
  $("rows").addEventListener("click", async (e) => {
    if (!e.target.dataset.second) return;
    const r = rows[e.target.closest("tr").dataset.i];
    Object.assign(r, r.second, { second: null, decision: "", measure: "" });
    $("pathway").hidden = true;
    await drawRows();
  });
  $("extract").addEventListener("click", extract);
  $("approve").addEventListener("click", approve);
  $("suggest").addEventListener("click", suggest);
  for (const b of document.querySelectorAll("nav button")) b.addEventListener("click", () => show(b.dataset.tab));
  $("rows").addEventListener("change", async (e) => {
    const f = e.target.dataset.f, r = rows[e.target.closest("tr").dataset.i];
    r[f] = f === "level" ? Number(e.target.value) : e.target.value;
    $("pathway").hidden = true;
    if (f === "population" || f === "level") r.decision = "";
    if (f !== "measure") await drawRows();
  });
})();
