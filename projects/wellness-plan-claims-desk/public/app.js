const $ = (id) => document.getElementById(id);
const SESSION = (crypto.randomUUID ? crypto.randomUUID() : String(Math.random())).slice(0, 12);
const usd = (c) => "$" + (c / 100).toFixed(2);
let state, claim, codes = [];

async function j(url, body) {
  const r = await fetch(url, { method: body ? "POST" : "GET", headers: { "content-type": "application/json", "x-session": SESSION }, body: body ? JSON.stringify(body) : undefined });
  const d = await r.json();
  if (!r.ok) throw new Error(d.error || r.statusText);
  return d;
}
const el = (tag, text, cls) => { const e = document.createElement(tag); if (text !== undefined) e.textContent = text; if (cls) e.className = cls; return e; };

function renderState() {
  const sc = state.scenarios.find((s) => s.id === $("sc").value);
  $("story").textContent = sc.story;
  const m = state.members.find((x) => x.id === sc.memberId);
  $("member").textContent = `${m.pet} on the ${m.plan}. Payments: ${m.standing === "active" ? "up to date" : m.daysPastDue + " days late (grace is " + state.graceDays + " days)"}. Coverage: ${m.coverage.replace("_", " ")}.`;
  const b = $("benefits"); b.replaceChildren();
  for (const mem of state.members) {
    b.appendChild(el("div", `${mem.pet}: ${mem.plan}, ${mem.coverage.replace("_", " ")}`, "mut"));
    const ul = el("div");
    for (const x of mem.benefits) {
      const row = el("div"); const bar = el("span", "", "bar"); const i = el("i"); i.style.width = Math.min(100, (100 * x.used) / x.limit) + "%"; bar.appendChild(i);
      row.append(bar, document.createTextNode(`${x.name}: ${x.used} of ${x.limit} used`)); ul.appendChild(row);
    }
    b.appendChild(ul);
  }
}

function renderClaim() {
  $("result").hidden = false;
  const tb = $("lines").querySelector("tbody"); tb.replaceChildren();
  claim.lines.forEach((l, i) => {
    const p = claim.adjudication.lines[i];
    const tr = el("tr");
    tr.appendChild(el("td", `${l.text}  (${usd(l.unitCents)})`));
    const td = el("td");
    if (l.source === "rules") { td.append(el("span", l.code, "pill rules")); }
    else {
      const sel = el("select", undefined, "code"); sel.dataset.i = i;
      const none = el("option", "(unmapped)"); none.value = ""; sel.appendChild(none);
      for (const c of state.codes) { const o = el("option", c); o.value = c; sel.appendChild(o); }
      sel.value = codes[i] || "";
      sel.onchange = () => { codes[i] = sel.value || null; $("post").disabled = codes.some((c) => !c); };
      td.append(el("span", l.source === "model" ? "model proposal" : "held for staff", "pill " + (l.source === "model" ? "model" : "held")), document.createTextNode(" "), sel);
      if (l.modelNote) td.append(el("div", l.modelNote, "small mut"));
    }
    tr.appendChild(td);
    [p.planCents, p.discountCents, p.memberCents].forEach((c) => tr.appendChild(el("td", usd(c), "n")));
    tr.appendChild(el("td", (l.source === "rules" ? "" : l.why + ". ") + p.reason, "small mut"));
    tb.appendChild(tr);
  });
  const a = claim.adjudication;
  $("totals").textContent = `Invoice ${usd(a.grossCents)}: plan pays ${usd(a.planCents)}, discount ${usd(a.discountCents)}, owner pays ${usd(a.memberCents)}. Coverage ${a.coverage.replace("_", " ")}.`;
  $("note").textContent = claim.note || "";
  const held = claim.review.length;
  $("live").disabled = !state.llm || !claim.lines.some((l) => l.code === null);
  $("post").disabled = codes.some((c) => !c);
  $("postnote").textContent = held ? "Lines marked held or model proposal need a code, and your confirmation, before posting." : "";
}

async function runClaim(useModel) {
  $("status").textContent = useModel ? "asking the model (a small CPU model can take up to a minute)..." : "running...";
  $("run").disabled = $("live").disabled = true;
  try {
    claim = await j("/api/claim", { scenario: $("sc").value, useModel });
    codes = claim.lines.map((l) => l.code);
    renderClaim(); $("status").textContent = "";
  } catch (e) { $("status").textContent = "error: " + e.message; }
  finally { $("run").disabled = false; if (claim) $("live").disabled = !state.llm || !claim.lines.some((l) => l.code === null); }
}

async function post() {
  const confirmed = claim.lines.map((l, i) => (l.source === "rules" ? -1 : i)).filter((i) => i >= 0);
  try {
    const r = await j("/api/post", { scenario: $("sc").value, codes, confirmed });
    state.members = r.members; renderState();
    $("postnote").textContent = r.duplicate ? `Claim ${r.claimId} was already posted: nothing was spent a second time.` : `Claim ${r.claimId} posted. Benefit usage updated below.`;
    claim = { ...claim, adjudication: r.adjudication };
  } catch (e) { $("postnote").textContent = "error: " + e.message; }
}

async function gate(v, ev) {
  const g = ev.gates[v]; const o = $("gateout"); o.replaceChildren();
  o.appendChild(el("b", v + (g.passed ? ": passes the gate" : ": BLOCKED"), g.passed ? "pass" : "fail"));
  g.reasons.forEach((x) => o.appendChild(el("div", "- " + x)));
}

async function loadEval() {
  const ev = await j("/api/eval"); const tb = $("evt").querySelector("tbody"); tb.replaceChildren();
  for (const v of ev.versions) {
    const tr = el("tr");
    [v.version + (v.version === ev.production ? " (production)" : ""), `${v.correct} of ${v.n}`, Math.round(v.reviewRate * 100) + "%", v.wrong, usd(v.wrongCoverageCents)].forEach((x) => tr.appendChild(el("td", String(x))));
    const td = el("td"); const b = el("button", "Check gate", "sec"); b.onclick = () => gate(v.version, ev); td.appendChild(b); tr.appendChild(td); tb.appendChild(tr);
  }
  $("digest").textContent = "Scores come from code, not a model; digest " + ev.digest + ".";
}

(async () => {
  state = await j("/api/state");
  for (const s of state.scenarios) { const o = el("option", s.title); o.value = s.id; $("sc").appendChild(o); }
  $("sc").value = "messy-cat"; $("sc").onchange = () => { renderState(); $("result").hidden = true; };
  $("run").onclick = () => runClaim(false); $("live").onclick = () => runClaim(true); $("post").onclick = post;
  $("reset").onclick = async () => { await j("/api/reset", {}); state = await j("/api/state"); renderState(); $("result").hidden = true; };
  renderState(); loadEval();
})();
