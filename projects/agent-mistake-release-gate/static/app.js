const $ = (id) => document.getElementById(id);
const first = "send-again";
let desk, current = location.hash.slice(1) || first, busy = false;
const notes = {};

function el(tag, props = {}, ...children) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children.filter((c) => c !== null && c !== undefined && c !== false));
  return node;
}

function say(text, done) {
  $("message").className = done ? "done" : "";
  $("message").textContent = text || "";
  $("message").hidden = !text;
}

async function call(path, body, after) {
  if (busy) return;
  busy = true;
  const hadFocus = $("run").contains(document.activeElement);
  render();
  say("");
  try {
    // The model may take 20 seconds; after 30 the line is dead.
    const signal = AbortSignal.timeout(30000);
    const res = await fetch(path, body === undefined ? { signal } : { signal, method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
    const data = await res.json();
    if (res.ok) {
      desk = data;
      if (after) say(after(), true);
    } else {
      say(data.error);
      // Another visitor may have moved the shared desk on, so show what is true now.
      const fresh = await fetch("/api/desk");
      if (fresh.ok) desk = await fresh.json();
    }
  } catch {
    say(desk ? "The server did not answer. Try again." : "The server did not answer. Reload the page.");
  }
  busy = false;
  render();
  if (hadFocus) document.querySelector("#run button.next")?.focus({ preventScroll: true });
}

function liveAnswer() {
  const r = desk.runs.find((x) => x.id === current);
  return `Its answer to this ticket: ${r.answer}.`;
}

function button(text, onclick, next, disabled) {
  return el("button", { textContent: text, onclick, className: next ? "next" : "", disabled: busy || Boolean(disabled) });
}

function table(head, rows) {
  // On a phone each row becomes a card, and every cell carries its own column name.
  for (const row of rows) [...row.children].forEach((c, i) => { c.dataset.label = head[i]; });
  return el("div", { className: "scroll" }, el("table", {}, el("thead", {}, el("tr", {}, ...head.map((h) => el("th", { textContent: h, scope: "col" })))), el("tbody", {}, ...rows)));
}

function cells(first, ...rest) {
  return [el("th", { scope: "row", textContent: first }), ...rest.map((c) => el("td", {}, c))];
}

function nextStep(r) {
  if (!r.case) return "case";
  if (!r.diagnosis) return "diagnosis";
  const open = r.fixes.find((f) => f.report && f.report.pass && !f.stale && !f.live);
  if (r.right) return "";
  if (open) return "release:" + open.id;
  const untried = r.fixes.find((f) => !f.report || f.stale);
  return untried ? "check:" + untried.id : "";
}

function noteSection(r, next) {
  const box = el("textarea", { id: "note", maxLength: 600, value: notes[r.id] ?? r.note, disabled: Boolean(r.case) || busy });
  box.oninput = () => { notes[r.id] = box.value; };
  const parts = [el("h2", {}, el("label", { htmlFor: "note", textContent: "Staff note" })), box];
  if (!r.case) {
    parts.push(button(busy ? "Working" : "Write the test case", () => call(`/api/runs/${r.id}/case`, { note: box.value }), next === "case"));
    parts.push(el("p", { className: "hint", style: "margin:8px 0 0", textContent: "Turns the note into the right answer for each step. Code checks it before it counts." }));
  } else {
    parts.push(el("p", { style: "margin:0" }, el("span", { className: "good", textContent: "Test case added. " }), `Written by: ${r.case.source}. It matches the explorer's record and the written rules, and the agent failed it.`));
    if (r.case.dropped) parts.push(el("p", { className: "warn", style: "margin:6px 0 0", textContent: `The model's draft was not used: ${r.case.dropped}` }));
  }
  return el("section", {}, ...parts);
}

function stepsSection(r, next) {
  const d = r.diagnosis;
  const head = ["Step", "In this run"];
  if (r.case) head.push("Right answer");
  if (d) head.push("Run alone with the right input", "Verdict");
  const rows = r.steps.map((s, i) => {
    const row = [s.did];
    if (d) {
      const x = d.steps[i];
      row.push(x.right, x.isolated, el("span", { className: "verdict " + (x.verdict === "broke here" ? "bad" : x.verdict === "fine" ? "good" : "warn"), textContent: x.verdict[0].toUpperCase() + x.verdict.slice(1) }));
      return el("tr", { className: x.verdict === "broke here" ? "broke" : "" }, ...cells(s.step, ...row));
    }
    if (r.case) row.push(r.case.rows[i]);
    return el("tr", {}, ...cells(s.step, ...row));
  });
  const parts = [el("h2", { textContent: "What the agent did, step by step (version 12)" }), table(head, rows)];
  if (!d) {
    parts.push(el("div", { className: "row", style: "margin-top:12px" }, button("Find the step that broke", () => call(`/api/runs/${r.id}/diagnosis`, {}), next === "diagnosis", !r.case),
      el("span", { className: "hint", textContent: r.case ? "Runs each step again on its own with the right input." : "Needs the test case first." })));
  } else {
    parts.push(el("div", { className: "finding" }, el("p", {}, el("strong", { textContent: `Cause: ${d.cause}. ` }), d.why),
      el("p", { textContent: d.proven ? `Proof: with only that corrected, the agent answers "${d.repaired}".` : `Correcting it gives "${d.repaired}", which is still not right.` })));
  }
  return el("section", {}, ...parts);
}

function fixSection(r, f, next) {
  const g = f.report;
  const parts = [el("h3", { textContent: f.label })];
  if (g) {
    parts.push(el("p", {}, el("strong", { className: g.pass ? "good" : "bad", textContent: f.live && g.pass ? "Passed and released" : g.pass ? "Can be released" : "Blocked" }), f.stale && !f.live ? " in an earlier check. The live version or the test cases have changed since." : ""));
    if (g.reasons.length) parts.push(el("ul", { className: "reasons" }, ...g.reasons.map((x) => el("li", { textContent: x }))));
    parts.push(table(["Test case", "Before", "With this fix", "Result"], g.changes.map((c) => el("tr", {}, ...cells(c.title, c.live, c.next,
      el("span", { className: c.change === "fixed" ? "good" : c.change === "broke" ? "bad" : "warn", textContent: c.change[0].toUpperCase() + c.change.slice(1) }))))));
    parts.push(el("p", { className: "hint", style: "margin-top:10px", textContent: `${g.unchanged} of ${g.total} cases stay right. Explorer calls for all cases: ${g.liveCalls} before, ${g.nextCalls} with this fix.` }));
  }
  if (f.live) parts.push(el("p", { className: "good", style: "margin:0", textContent: "This fix is live." }));
  else {
    const row = el("div", { className: "row" }, button(g ? "Run release check again" : "Run release check", () => call(`/api/runs/${r.id}/fixes/${f.id}/check`, {}), next === "check:" + f.id, !r.case));
    if (g) row.append(button("Release", () => call(`/api/runs/${r.id}/fixes/${f.id}/release`, {}, () => `Version ${desk.version} is live. ${liveAnswer()}`), next === "release:" + f.id));
    parts.push(row);
  }
  return el("section", {}, ...parts);
}

function render() {
  if (!desk) return;
  if (!desk.runs.some((x) => x.id === current)) current = first;
  const r = desk.runs.find((x) => x.id === current);
  const next = nextStep(r);
  $("version").textContent = `Agent version ${desk.version} live, ${desk.passing} of ${desk.cases} test cases right`;
  $("rollback").hidden = !desk.previous;
  $("rollback").textContent = `Roll back to version ${desk.previous}`;
  $("rollback").disabled = $("reset").disabled = busy;
  $("tabs").replaceChildren(...desk.runs.map((x) => {
    const b = button(x.right ? `${x.tab} (fixed)` : x.tab, () => { location.hash = x.id; });
    b.setAttribute("aria-pressed", x.id === current);
    return b;
  }));
  const paid = r.ticket.paidToday ? el("p", { className: "hint", style: "margin:0", textContent: `Already credited to this user today: ${r.ticket.paidToday} USD` }) : null;
  const now = r.case ? el("div", { className: "finding" + (r.right ? " ok" : "") }, el("p", {}, `Version ${desk.version} answers this ticket now: `, el("strong", { textContent: r.answer }), r.right ? ". Right." : ". Still wrong.")) : null;
  $("run").replaceChildren(
    el("h1", { textContent: r.headline }), now ?? "",
    el("div", { className: "pair" }, el("section", {}, el("h2", { textContent: "Ticket" }), el("p", { textContent: r.ticket.text }), paid), noteSection(r, next)),
    stepsSection(r, next),
    el("h2", { style: "margin:24px 0 0", textContent: "Two proposed fixes" }),
    el("p", { className: "hint", style: "margin:2px 0 0", textContent: r.case ? "The release check runs every test case on the live version and on the fixed one." : "Needs the test case first." }),
    el("div", { className: "pair" }, ...r.fixes.map((f) => fixSection(r, f, next))),
  );
  $("log").replaceChildren(...desk.log.map((l) => el("li", {}, el("time", { textContent: l.at }), l.text)));
}

window.addEventListener("hashchange", () => { current = location.hash.slice(1) || first; say(""); render(); });
$("rollback").onclick = () => call("/api/rollback", {}, () => `Back on version ${desk.version}. ${liveAnswer()}`);
$("reset").onclick = () => { for (const k in notes) delete notes[k]; current = first; history.replaceState(null, "", location.pathname); call("/api/reset", {}); };
call("/api/desk");
