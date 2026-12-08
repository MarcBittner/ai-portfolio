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
const scenario = () => state.scenarios.find((s) => s.id === $("sc").value);

function renderState() {
  const sc = scenario();
  $("story").textContent = sc.story;
  const c = state.clients.find((x) => x.id === sc.clientId);
  $("client").textContent = `${c.name}, authorization ${c.authPeriod}. Provider: ${sc.provider.name} (${sc.provider.cred}), ${sc.date}.`;
  const a = $("auth"); a.replaceChildren();
  for (const cl of state.clients) {
    a.appendChild(el("div", cl.name + ", " + cl.authPeriod, "mut"));
    for (const x of cl.codes) {
      const row = el("div"); const bar = el("span", "", "bar"); const i = el("i");
      i.style.width = (x.limit ? Math.min(100, (100 * x.used) / x.limit) : 100) + "%"; bar.appendChild(i);
      row.append(bar, document.createTextNode(`${x.code} ${x.name}: ${x.used} of ${x.limit} units used`)); a.appendChild(row);
    }
  }
}

function renderClaim() {
  $("result").hidden = false;
  const tb = $("lines").querySelector("tbody"); tb.replaceChildren();
  claim.segments.forEach((s, i) => {
    const tr = el("tr");
    tr.appendChild(el("td", `${s.start}-${s.end}  ${s.text}`));
    tr.appendChild(el("td", String(s.minutes), "n"));
    const td = el("td");
    if (s.source === "rules") td.append(el("span", s.code, "pill rules"));
    else {
      const sel = el("select", undefined, "code");
      const none = el("option", "(not coded)"); none.value = ""; sel.appendChild(none);
      for (const c of state.codes) { const o = el("option", c); o.value = c; sel.appendChild(o); }
      sel.value = codes[i] || "";
      sel.onchange = () => { codes[i] = sel.value || null; $("post").disabled = codes.some((c) => !c); };
      td.append(el("span", s.source === "model" ? "model proposal" : "held for staff", "pill " + (s.source === "model" ? "model" : "held")), document.createTextNode(" "), sel);
      if (s.modelNote) td.append(el("div", s.modelNote, "small mut"));
    }
    tr.appendChild(td);
    tr.appendChild(el("td", s.source === "rules" ? s.why : s.why, "small mut"));
    tb.appendChild(tr);
  });
  const ub = $("units").querySelector("tbody"); ub.replaceChildren();
  const a = claim.adjudication;
  for (const t of a.totals) {
    const tr = el("tr");
    [t.code, t.minutes, t.units, t.authorized, t.denied, usd(t.amountCents)].forEach((x, k) => tr.appendChild(el("td", String(x), k ? "n" : undefined)));
    tr.appendChild(el("td", t.reason, "small " + (t.denied ? "fail" : "mut")));
    ub.appendChild(tr);
  }
  $("totals").textContent = `Billable ${usd(a.amountCents)} for ${a.authorizedUnits} units; ${a.deniedUnits} unit(s) denied (${usd(a.deniedCents)}). ${a.unbilledMinutes} minutes were not billable or not coded.`;
  $("note2").textContent = (a.overlaps.length ? `Lines ${a.overlaps.map(([x, y]) => `${x + 1} and ${y + 1}`).join("; ")} overlap in time: submitting is blocked until the note is fixed. ` : "") + (claim.note || "");
  $("live").disabled = !state.llm || !claim.segments.some((s) => s.code === null);
  $("post").disabled = codes.some((c) => !c) || a.overlaps.length > 0;
  $("postnote").textContent = claim.review.length ? "Lines marked held or model proposal need a code, and your confirmation, before submitting." : "";
}

async function runClaim(useModel) {
  $("status").textContent = useModel ? "asking the model (a small CPU model can take up to a minute)..." : "building...";
  $("run").disabled = $("live").disabled = true;
  try {
    claim = await j("/api/claim", { scenario: $("sc").value, note: $("note").value, useModel });
    codes = claim.segments.map((s) => s.code);
    renderClaim(); $("status").textContent = "";
  } catch (e) { $("status").textContent = "error: " + e.message; }
  finally { $("run").disabled = false; if (claim) $("live").disabled = !state.llm || !claim.segments.some((s) => s.code === null); }
}

async function post() {
  const confirmed = claim.segments.map((s, i) => (s.source === "rules" ? -1 : i)).filter((i) => i >= 0);
  try {
    const r = await j("/api/post", { scenario: $("sc").value, note: $("note").value, codes, confirmed });
    state.clients = r.clients; renderState();
    $("postnote").textContent = r.duplicate ? `Claim ${r.claimId} was already submitted: no authorized units were used a second time.` : `Claim ${r.claimId} submitted. Authorization left is updated below.`;
  } catch (e) { $("postnote").textContent = "error: " + e.message; }
}

function gate(v, ev) {
  const g = ev.gates[v]; const o = $("gateout"); o.replaceChildren();
  o.appendChild(el("b", v + (g.passed ? ": passes the gate" : ": BLOCKED"), g.passed ? "pass" : "fail"));
  g.reasons.forEach((x) => o.appendChild(el("div", "- " + x)));
}

async function loadEval() {
  const ev = await j("/api/eval"); const tb = $("evt").querySelector("tbody"); tb.replaceChildren();
  for (const v of ev.versions) {
    const tr = el("tr");
    [v.version + (v.version === ev.production ? " (production)" : ""), `${v.correct} of ${v.n}`, Math.round(v.reviewRate * 100) + "%", v.wrong, v.minutesBilledInError].forEach((x) => tr.appendChild(el("td", String(x))));
    const td = el("td"); const b = el("button", "Check gate", "sec"); b.onclick = () => gate(v.version, ev); td.appendChild(b); tr.appendChild(td); tb.appendChild(tr);
  }
  $("digest").textContent = "Scores come from code, not a model; digest " + ev.digest + ".";
}

function pick() { $("note").value = scenario().note; renderState(); $("result").hidden = true; }
(async () => {
  state = await j("/api/state");
  for (const s of state.scenarios) { const o = el("option", s.title); o.value = s.id; $("sc").appendChild(o); }
  $("sc").value = "messy-day"; $("sc").onchange = pick;
  $("run").onclick = () => runClaim(false); $("live").onclick = () => runClaim(true); $("post").onclick = post;
  $("reset").onclick = async () => { await j("/api/reset", {}); state = await j("/api/state"); pick(); };
  pick(); loadEval();
})();
