const STEPS = ["1. Points and controller", "2. Submittal review", "3. Checkout and punch list"];
let state, eqId = "CRAH-01", step = 0;

const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const badge = (cls, text) => `<span class="tag ${cls}">${esc(text)}</span>`;
const table = (head, rows) =>
  `<table><thead><tr>${head.map((h) => `<th>${h}</th>`).join("")}</tr></thead><tbody>${rows.join("")}</tbody></table>`;
const row = (cells) => `<tr>${cells.map((c) => `<td>${c}</td>`).join("")}</tr>`;

async function call(path, body) {
  const res = await fetch(path, body === undefined ? {} : {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  });
  const json = await res.json();
  if (!res.ok) {
    $("error").textContent = typeof json.detail === "string" ? json.detail : "Request failed";
    return;
  }
  $("error").textContent = "";
  state = json;
  render();
}

function pointsView(eq) {
  const points = eq.points.map((p) => row([
    `<code>${esc(p.object)}</code>`, esc(p.name), p.kind, esc(p.protocol || p.signal),
    p.need ? `${p.need[0]} to ${p.need[1]} ${esc(p.need[2])}` : "", p.clause,
  ]));
  let fit = "<p>No controller selected.</p>";
  if (eq.fit) {
    fit = `<p class="verdict">${esc(eq.fit.model)} ${eq.fit.ok ? badge("ok", "Fits") : badge("reject", "Does not fit")}</p>` +
      table(["I/O", "Used", `With ${state.spare_percent}% spare`, "Capacity"],
        eq.fit.rows.map((r) => row([r.label, r.used, r.with_spare, r.ok ? r.capacity : badge("reject", r.capacity)]))) +
      `<p>Network: ${esc(eq.fit.protocols.join(", ") || "none")}</p>` +
      eq.fit.problems.map((p) => `<p>${badge("reject", p)}</p>`).join("");
  }
  const options = state.controllers.map((c) => row([
    `<button data-model="${c.model}">Select ${c.model}</button>`, esc(c.label),
    `${c.ui} UI / ${c.ao} AO / ${c.bo} BO`, esc(c.protocols.join(", ")),
  ]));
  return `<div class="split"><section><h2>Sequence of operations</h2>${eq.sequence.map((s) => `<p><b>${s[0]}</b> ${esc(s[1])}</p>`).join("")}</section>
    <section><h2>Points schedule (${eq.points.length})</h2>${table(["Object name", "Description", "Type", "Signal / protocol", "Design range", "Clause"], points)}</section></div>
    <div class="split"><section><h2>Selection check</h2><p><button class="primary" id="smallest">Pick smallest fit</button></p>${fit}</section>
    <section><h2>DDC controllers</h2>${table(["", "Use", "I/O", "Protocols"], options)}</section></div>`;
}

function reviewView(eq) {
  const r = eq.review;
  const cls = r.disposition === "Approved" ? "ok" : r.disposition === "Approved as noted" ? "note" : "reject";
  const other = r.revision === "A" ? "B" : "A";
  const findings = r.findings.map((f) => row([
    `<code>${esc(f.tag)}</code>`, badge(f.severity, f.severity === "reject" ? "Reject" : "Note"), esc(f.finding), esc(f.comment),
  ]));
  const lines = r.lines.map((l) => row([
    `<code>${esc(l.tag)}</code>`, esc(l.name), l.part ? esc(l.part) : "<i>not submitted</i>",
    badge(l.status === "ok" ? "ok" : l.status, l.status === "ok" ? "Matches" : l.status === "note" ? "Note" : "Reject"),
  ]));
  return `<section><p class="verdict">Vendor submittal, revision ${r.revision}: ${badge(cls, r.disposition)}</p>
    <p class="actions"><button class="primary" id="revision" data-rev="${other}">${other === "B" ? "Load vendor resubmittal (rev B)" : "Back to revision A"}</button>
    <a class="btn" href="/api/equipment/${eq.id}/comments.csv">Download review comments (CSV)</a></p>
    ${findings.length ? table(["Point", "", "Finding", "Comment to vendor"], findings) : "<p>No findings.</p>"}</section>
    <section><h2>Submitted devices against the schedule</h2>${table(["Point", "Description", "Submitted", ""], lines)}</section>`;
}

function checkoutView(eq) {
  const p = state.progress;
  const points = eq.points.map((pt) => {
    const c = pt.checkout;
    return row([
      `<code>${esc(pt.tag)}</code>`, esc(pt.name),
      c ? badge(c.result === "Pass" ? "ok" : "reject", c.result) : badge("idle", "Not tested"),
      `<input aria-label="Field note for ${esc(pt.tag)}" data-note="${esc(pt.tag)}" maxlength="200" placeholder="Field note" value="${esc(c?.note)}">`,
      `<span class="actions"><button data-check="Pass" data-tag="${esc(pt.tag)}">Pass</button><button data-check="Fail" data-tag="${esc(pt.tag)}">Fail</button></span>`,
    ]);
  });
  const punch = p.punch.map((i) => row([`<code>${esc(i.equipment)}.${esc(i.tag)}</code>`, esc(i.name), esc(i.note)]));
  return `<section><h2>Point-to-point checkout: ${esc(eq.id)}</h2>${table(["Point", "Description", "Result", "Field note", ""], points)}</section>
    <div class="split"><section><h2>Progress report</h2><pre id="report">${esc(p.text)}</pre>
    <p>${p.ready_for_acceptance ? badge("ok", "Ready for client acceptance") : badge("note", "Not ready for acceptance")}</p></section>
    <section><h2>Punch list (${p.punch.length})</h2>${punch.length ? table(["Point", "Description", "Field note"], punch) : "<p>No open items.</p>"}</section></div>`;
}

function render() {
  const eq = state.equipment.find((e) => e.id === eqId);
  $("equipment").innerHTML = state.equipment.map((e) =>
    `<button data-eq="${e.id}" aria-current="${e.id === eqId}">${e.id}<small>${esc(e.title)}</small></button>`).join("");
  $("steps").innerHTML = STEPS.map((s, i) => `<button data-step="${i}" aria-current="${i === step}">${s}</button>`).join("");
  $("main").innerHTML = [pointsView, reviewView, checkoutView][step](eq);
}

document.addEventListener("click", (ev) => {
  const b = ev.target.closest("button");
  if (!b) return;
  const base = `/api/equipment/${eqId}`;
  const d = b.dataset;
  if (b.id === "reset") call("/api/reset", {});
  else if (b.id === "smallest") call(`${base}/smallest-fit`, {});
  else if (b.id === "revision") call(`${base}/submittal`, { revision: d.rev });
  else if (d.eq) { eqId = d.eq; render(); }
  else if (d.step) { step = Number(d.step); render(); }
  else if (d.model) call(`${base}/controller`, { model: d.model });
  else if (d.check) {
    const note = document.querySelector(`[data-note="${d.tag}"]`).value;
    call(`${base}/points/${d.tag}/checkout`, { result: d.check, note });
  }
});

call("/api/state");
