const $ = (id) => document.getElementById(id);
const KEY = "identity-rule-rollout";
const RULES = ["follow_repairs", "label_is_housing", "hold_bad_digit"];
const SAYS = { go: "Switch", hold: "Hold", hours: "Wait", worse: "Do not switch" };
let state = null, last = null, open = null, only = null, turn = 0;

function h(tag, props = {}, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (k in el && !k.startsWith("aria")) el[k] = v;
    else el.setAttribute(k, v);
  }
  el.append(...kids.flat().filter((x) => x !== null && x !== undefined && x !== ""));
  return el;
}
const many = (n, one, more = one + "s") => `${n} ${n === 1 ? one : more}`;
const go = (id) => $(id).scrollIntoView({ behavior: "smooth", block: "start" });
// On a phone each row becomes a card, so every cell carries its column name.
function cards(table) {
  const heads = [...table.tHead.rows[0].cells].map((c) => c.textContent);
  for (const row of table.tBodies[0].rows) [...row.cells].forEach((c, i) => {
    c.dataset.h = heads[i]; c.replaceChildren(h("div", {}, [...c.childNodes]));
  });
}
const usd = (n) => "$" + n.toLocaleString("en-US", { maximumFractionDigits: 2 });
const time = (s) => new Date(s + "Z").toLocaleString("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", timeZone: "UTC" });
const day = (s) => new Date(s + "T00:00Z").toLocaleDateString("en-GB", { weekday: "short", day: "numeric", month: "short", timeZone: "UTC" }).replace(",", "");
const group = (x) => x.replace(/^(\d{2})(\d{6})(\d{6})(\d+)$/, "$1 $2 $3 $4");

function save() { try { localStorage.setItem(KEY, JSON.stringify(state)); } catch { /* private mode: the page works without memory */ } }

function show(list, errors) {
  list.hidden = !errors.length;
  list.replaceChildren(...errors.map((e) => h("li", {}, e)));
}

async function send(path, body) {
  let res;
  try {
    res = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body), signal: AbortSignal.timeout(20000) });
  } catch {
    throw ["The server did not answer. Your input is still here. Change a field or press the button again."];
  }
  if (res.ok) return res;
  const got = await res.json().catch(() => ({}));
  throw got.errors || [`The server refused this (${res.status}).`];
}

async function review(next = state) {
  const mine = ++turn;
  try {
    const got = await (await send("api/review", next)).json();
    if (mine !== turn) return false;
    state = next; last = got;
    for (const name of got.assumed) state.partners.push({ name, notice_days: 10, told_on: null, ask_before_withdrawal: false, agreed: false });
    show($("errors"), []);
    document.body.querySelectorAll(".stale").forEach((x) => x.classList.remove("stale"));
    save(); render(got.assumed);
    return true;
  } catch (errors) {
    if (mine !== turn) return false;
    if (!Array.isArray(errors)) throw errors;
    if (next === state) {
      show($("errors"), [...errors, ...(last ? ["The answer below is from before this change."] : [])]);
      if (last) $("answer").classList.add("stale");
      $("errors").scrollIntoView({ block: "nearest" });
    }
    throw errors;
  }
}
const quietly = (p) => p.catch((e) => { if (!Array.isArray(e)) throw e; });

function change(edit) { edit(state); renderTerms(); quietly(review()); }

function nextSteps(g) {
  const out = [];
  if (g.verdict !== "hold") return out;
  for (const name of g.told_needed) {
    const p = state.partners.find((x) => x.name === name);
    if (!p.told_on) out.push(h("span", {}, `${name}:`), h("button", { type: "button", onclick: () => change(() => { p.told_on = state.today; }) }, "Mark as told today"));
  }
  for (const name of new Set(g.withdraw.map((c) => c.partner))) {
    const p = state.partners.find((x) => x.name === name);
    if (p.ask_before_withdrawal && !p.agreed) out.push(h("span", {}, `${name}:`), h("button", { type: "button", onclick: () => change(() => { p.agreed = true; }) }, "Mark as agreed"));
  }
  if (g.earliest > state.release && g.told_needed.every((n) => state.partners.find((x) => x.name === n).told_on)) {
    out.push(h("button", { type: "button", onclick: () => change((s) => { s.release = g.earliest; fill(); }) }, `Move release to ${day(g.earliest)}`));
  }
  return out;
}

function renderNext() {
  const hold = last.groups.find((g) => g.verdict === "hold"), worse = last.groups.some((g) => g.verdict === "worse");
  const ready = last.groups.filter((g) => g.verdict === "go").flatMap((g) => g.partners);
  const short = last.groups.find((g) => g.verdict === "hours");
  const all = h("button", { type: "button", onclick: () => change((s) => { RULES.forEach((r) => { s.rule[r] = true; }); fill(); }) }, "Try all three");
  const off = RULES.some((r) => !state.rule[r]);
  const kids = worse ? ["This rule splits phones that are whole today.", all]
    : short ? [`${short.partners.join(" + ")}: ${short.reasons[0]}`, h("button", { type: "button", onclick: () => { $("hours").focus(); } }, "Change the hours")]
    : hold ? [hold.reasons[0], ...nextSteps(hold)]
    : ready.length ? [`The script for ${ready.join(", ")} is ready.`, h("button", { type: "button", onclick: () => go("backfill") }, "Go to the backfill")]
    : off ? ["This rule changes nothing.", all] : [];
  $("next").hidden = !kids.length;
  $("next").replaceChildren(h("b", {}, "Next step"), ...kids.map((k) => typeof k === "string" ? h("span", {}, k) : k));
}

function why(g) {
  if (g.verdict !== "go") return g.reasons;
  const saved = g.per_week ? `Stops about ${usd(Math.round(g.per_week))} a week in wrong credits.` : "";
  const told = g.told_needed.length ? "Notice is given in time." : "";
  const agreed = g.withdraw.length ? "No agreement is missing." : "";
  return [[told, agreed, saved].filter(Boolean).join(" ")];
}

function groupRow(g) {
  const td = (name, cls, ...kids) => h("td", { "data-h": name, className: cls }, h("div", {}, ...kids));
  const credits = [g.paid_twice.length && `${g.paid_twice.length} paid twice`, g.owed.length && `${g.owed.length} refused but owed`].filter(Boolean);
  return h("tr", {},
    td("Advice", "", h("span", { className: "tag " + g.verdict }, SAYS[g.verdict])),
    td("Partners", "who", g.partners.join(" + ")),
    td("Changed phones", "num", h("button", { type: "button", onclick: () => { only = g.partners; pick(g.phones[0]); go("phones"); } }, `Show ${many(g.phones.length, "phone")}`)),
    td("Certificates", "num", g.withdraw.length ? `${g.withdraw.length} to withdraw` : "none to withdraw", g.gained.length ? h("small", { className: "quiet" }, `${g.gained.length} now proven`) : ""),
    td("Credits", "num", credits.length ? h("p", {}, credits.join(", ")) : "none wrong", g.money ? `${usd(g.money)} in all` : ""),
    td("Work", "num", `${+(g.minutes / 60).toFixed(2)} h`),
    td("Why, and the next step", "why", why(g).map((r) => h("p", {}, r)), h("div", { className: "row" }, nextSteps(g))));
}

function renderGroups() {
  const heads = ["Advice", "Partners", "Changed phones", "Certificates", "Credits", "Work", "Why, and the next step"];
  $("groups").replaceChildren(h("thead", {}, h("tr", {}, heads.map((x) => h("th", {}, x)))), h("tbody", {}, last.groups.map(groupRow),
    last.unchanged.length ? h("tr", {}, h("td", { "data-h": "Advice" }, h("span", { className: "tag go" }, "No effect")), h("td", { "data-h": "Partners", className: "who" }, last.unchanged.join(", ")), h("td", { colSpan: 5, className: "why" }, "Every event keeps its record number.")) : ""));
  const m = last.minutes;
  $("groupnote").textContent = `From ${last.events} events over ${many(last.days, "day")}. Dollars a week are the wrong credits divided by ${last.days < 7 ? "one week" : `${last.days} days, times 7`}. Work counts ${m.withdraw} minutes for a certificate, ${m.money} for a credit and ${m.held} for a held event. Switching uses ${last.hours_used} h of ${state.hours} h. Partners in one row share a changed phone, so they switch together.`;
}

function facts(p) {
  const f = [];
  for (const c of p.withdraw) f.push(`Certificate in event ${c.event} loses its proof. The passed test behind it was on another phone, before a board swap, or followed by a failed test.`);
  for (const c of p.gained) f.push(`Certificate in event ${c.event} is now proven by a passed test on the same phone.`);
  for (const c of p.paid_twice) f.push(`${c.partner} paid ${usd(c.amount)} in event ${c.event} for a phone that already had a credit.`);
  for (const c of p.owed) f.push(`${c.partner} refused ${usd(c.amount)} in event ${c.event}. The earlier credit was for another phone.`);
  for (const c of p.held) f.push(`Event ${c.event}: ${c.why}`);
  return f;
}

function pick(id) { open = id; renderPhones(); }

function renderPhones() {
  const chosen = only && last.groups.find((g) => g.partners.join() === only.join());
  if (!chosen) only = null;
  const all = chosen ? last.phones.filter((x) => chosen.phones.includes(x.id)) : last.phones;
  $("filter").hidden = !only;
  if (only) $("filter").replaceChildren(h("span", {}, `Only ${only.join(" + ")}, ${many(all.length, "phone")}.`), h("button", { type: "button", onclick: () => { only = null; renderPhones(); } }, `Show all ${last.phones.length}`));
  $("phonecount").textContent = last.phones.length ? `The live rule makes ${last.records_live} records of this log, the new rule ${last.records_new}. ${many(last.phones.length, "case")} differ${last.phones.length === 1 ? "s" : ""}. Yellow marks an event that moves to another record.` : "No event moves to another record.";
  $("phonelist").hidden = !all.length;
  const p = all.find((x) => x.id === open) || all[0];
  if (!p) { $("phone").replaceChildren(); return; }
  open = p.id;
  const from = $("phonelist").scrollTop;
  $("phonelist").replaceChildren(...all.map((x) => h("button", { type: "button", "aria-pressed": String(x === p), onclick: () => pick(x.id) }, h("b", {}, x.title), h("small", {}, `${x.partners.join(", ")}: ${x.records}`))));
  $("phonelist").scrollTop = from;
  const names = [...new Set(p.events.flatMap((e) => [e.live, e.new]).filter(Boolean))];
  const rec = (r) => r ? h("span", { className: "rec c" + (names.indexOf(r) % 4) }, r) : h("span", { className: "tag hold" }, "held");
  const what = (e) => ({ repair: ["board swap, took out ", h("span", { className: "imei" }, group(e.old_imei || ""))], test: `test, ${e.result}`, credit: `credit ${usd(e.amount)}`, refused: `credit of ${usd(e.amount)} refused`, scrap: "dismantled" }[e.kind] || e.kind);
  $("phone").replaceChildren(
    h("h3", {}, `${p.title}: ${p.records}`), h("ul", {}, facts(p).map((f) => h("li", {}, f))),
    h("div", { className: "scroll" }, h("table", { className: "stack" }, h("thead", {}, h("tr", {}, ["Event", "Partner", "What happened", "IMEI and how it was read", "Live record", "New record", "Reason under the new rule"].map((x) => h("th", {}, x)))),
      h("tbody", {}, p.events.map((e) => h("tr", { className: e.live !== e.new ? "moved" : "" },
        h("td", { className: "cell num" }, e.id, h("small", {}, time(e.at))), h("td", {}, e.partner), h("td", {}, what(e)),
        h("td", { className: "cell" }, h("span", { className: "imei" }, group(e.imei)), h("small", {}, e.kind === "repair" ? "board put in" : e.read)),
        h("td", {}, rec(e.live), e.live_problem ? h("small", { className: "flag" }, e.live_problem) : ""),
        h("td", {}, rec(e.new), e.new_problem ? h("small", { className: "flag" }, e.new_problem) : ""), h("td", {}, e.why)))))));
  cards($("phone").querySelector("table"));
}

function renderVariants() {
  const rules = {
    "Live rule": ["Try the live rule", false, false, false], "Repairs only": ["Try repairs only", true, false, false],
    "Labels only": ["Try labels only", false, true, false], "Check digit only": ["Try check digit only", false, false, true],
    "All three": ["Try all three", true, true, true],
  };
  const use = (v) => {
    if (v.selected) return "shown above";
    const [label, ...on] = rules[v.name];
    return h("button", { type: "button", onclick: () => change((s) => { RULES.forEach((r, i) => { s.rule[r] = on[i]; }); fill(); go("question"); }) }, label);
  };
  $("variants").replaceChildren(h("thead", {}, h("tr", {}, ["Rule", "Contradictions left", "Second records", "After dismantling", "Wrong check digit", "Events moved", "Held for a person", "Try it"].map((x) => h("th", {}, x)))),
    h("tbody", {}, last.variants.map((v) => h("tr", { className: v.selected ? "sel" : "" }, h("td", {}, v.name), ...["contradictions", "second_records", "after_scrap", "bad_digit", "moved", "held"].map((k) => h("td", { className: "num" }, String(v[k]))), h("td", {}, use(v))))));
  cards($("variants"));
}

function renderTerms(assumed = []) {
  const p = state.partners;
  const input = (x, key, type, label) => {
    const el = h("input", { type, "aria-label": `${label}, ${x.name}`, onchange: () => {
      if (!el.checkValidity()) { el.reportValidity(); return; }
      x[key] = type === "checkbox" ? el.checked : type === "number" ? Number(el.value) : el.value || null;
      quietly(review());
    } });
    if (type === "checkbox") el.checked = x[key]; else el.value = x[key] ?? "";
    if (type === "number") { el.min = 0; el.max = 90; el.required = true; }
    return h("td", {}, el);
  };
  $("terms").replaceChildren(h("thead", {}, h("tr", {}, ["Partner", "Working days of notice", "Told on", "Ask before withdrawing certificates", "Has agreed"].map((x) => h("th", {}, x)))),
    h("tbody", {}, p.map((x) => h("tr", {}, h("td", { className: "who" }, x.name, assumed.includes(x.name) ? h("small", { className: "quiet" }, " assumed terms") : ""),
      input(x, "notice_days", "number", "Working days of notice"), input(x, "told_on", "date", "Told on"), input(x, "ask_before_withdrawal", "checkbox", "Ask before withdrawing"), input(x, "agreed", "checkbox", "Has agreed")))));
  cards($("terms"));
}

function render(assumed = []) {
  $("question").textContent = `Which partners can switch to the new identity rule on ${day(state.release)}?`;
  $("answer").textContent = last.answer;
  $("preview").hidden = true;
  const ready = last.groups.filter((g) => g.verdict === "go").flatMap((g) => g.partners);
  $("sql").disabled = $("undo").disabled = !ready.length;
  $("backfillnote").textContent = ready.length ? `A PostgreSQL script for ${ready.join(", ")}. It first checks that the records still look as they did in this review. If a reviewed event differs, or a newer event sits on the same records, it stops and changes nothing.` : "No partner may switch yet, so there is no script.";
  renderNext(); renderGroups(); renderPhones(); renderVariants();
  if (assumed.length) renderTerms(assumed);
}

function fill() {
  $("today").value = state.today; $("release").value = state.release; $("hours").value = state.hours;
  for (const r of RULES) $(r).checked = state.rule[r];
}

async function sql(undo) {
  try {
    const text = await (await send("api/backfill", { ...state, undo })).text();
    $("preview").textContent = text; $("preview").hidden = false;
    const a = h("a", { href: URL.createObjectURL(new Blob([text], { type: "application/sql" })), download: undo ? "undo-identity-rule.sql" : "switch-identity-rule.sql" });
    a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 5000);
  } catch (e) { if (!Array.isArray(e)) throw e; show($("errors"), e); $("errors").scrollIntoView({ block: "center" }); }
}

async function useLog() {
  const text = $("log").value;
  $("uselog").disabled = true;
  try {
    const names = new Set(text.split(/\r?\n/).slice(1).map((l) => l.split(",")[2]?.trim()));
    const kept = state.partners.filter((p) => names.has(p.name));
    open = null;
    if (await review({ ...state, events: text, partners: kept })) {
      show($("logerrors"), []); renderTerms(last.assumed); $("question").scrollIntoView({ behavior: "smooth", block: "center" });
    }
  } catch (e) { if (!Array.isArray(e)) throw e; show($("logerrors"), e); } finally { $("uselog").disabled = false; }
}

async function sample() {
  const res = await fetch("api/sample");
  if (!res.ok) throw new Error("sample");
  return res.json();
}

async function start(fresh) {
  let kept = null;
  try { kept = fresh ? null : JSON.parse(localStorage.getItem(KEY)); } catch { /* unreadable memory counts as none */ }
  try {
    const ok = kept && typeof kept.events === "string" && Array.isArray(kept.partners) && kept.rule;
    state = ok ? kept : await sample();
    open = only = null;
    fill(); $("log").value = state.events; show($("logerrors"), []); renderTerms();
    try { await review(); } catch (e) { if (ok && Array.isArray(e) && !last && !e[0].startsWith("The server did not")) { localStorage.removeItem(KEY); await start(true); } }
    if (!last) $("answer").textContent = "No answer yet.";
  } catch {
    $("answer").textContent = "The server did not answer. Press “Reset sample data” to try again.";
  }
}

for (const id of ["today", "release", "hours"]) $(id).addEventListener("change", () => {
  if (!$(id).checkValidity() || !$(id).value) { $(id).reportValidity(); return; }
  state[id] = id === "hours" ? Number($(id).value) : $(id).value;
  quietly(review());
});
for (const id of RULES) $(id).addEventListener("change", () => { state.rule[id] = $(id).checked; quietly(review()); });
$("plan").addEventListener("submit", (e) => e.preventDefault());
$("reset").addEventListener("click", () => start(true));
$("sql").addEventListener("click", () => sql(false));
$("undo").addEventListener("click", () => sql(true));
$("uselog").addEventListener("click", useLog);
$("file").addEventListener("change", async () => {
  const f = $("file").files[0];
  if (!f) return;
  if (f.size > 500_000) { show($("logerrors"), ["The file is over 500 KB. Use a shorter period."]); return; }
  $("log").value = await f.text(); $("file").value = ""; useLog();
});
start(false);
