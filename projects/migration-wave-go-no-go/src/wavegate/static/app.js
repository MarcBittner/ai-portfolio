const KEY = "wave-go-no-go";
const EXCEPTABLE = new Set(["ING-ALL", "BUCKET-PUBLIC", "IAM-PROJECT", "SA-KEY", "SQL-OPEN", "KMS", "PERIMETER", "AUDIT", "FW-ADMIN", "SEGMENT", "VM-IP", "GKE-ID", "GKE-API", "IMG-TAG", "DEFAULT-SA", "ACCESS"]);
const THREATS = { S: "Spoofing", T: "Tampering", R: "Repudiation", I: "Information disclosure", D: "Denial of service", E: "Elevation of privilege" };
const $ = (id) => document.getElementById(id);

let sample; // register, stages and blank register from the server
let state; // { stage, register, own, asked }; asked is the own export whose plan was agreed
let view; // the last answer
let ticket = 0;
const trail = []; // earlier states, for the back button

function h(tag, props, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(props || {})) {
    if (k === "class") el.className = v;
    else if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (v === true) el.setAttribute(k, "");
    else if (v !== false && v != null) el.setAttribute(k, v);
  }
  el.append(...kids.flat(3).filter((k) => k != null && k !== false && k !== ""));
  return el;
}

const day = (iso, long) => new Date(iso + "T12:00:00").toLocaleDateString("en-GB", long ? { weekday: "long", day: "numeric", month: "long" } : { day: "numeric", month: "short", year: "numeric" });
const money = (n) => "$" + Math.round(n).toLocaleString("en-US");
const num = (n) => String(Math.round(n * 10) / 10);
const count = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;
const plus = (iso, days) => { const d = new Date(iso + "T12:00:00Z"); d.setUTCDate(d.getUTCDate() + days); return d.toISOString().slice(0, 10); };
const list = (names) => (names.length < 2 ? names.join("") : names.slice(0, -1).join(", ") + " and " + names.at(-1));
const chip = (kind, text) => h("span", { class: "chip " + kind }, text);

const errorBox = $("error");

function fail(message) {
  // An open dialog covers the rest of the page, so the message goes inside it.
  ($("dialog").open ? $("dialog") : document.body).append(errorBox);
  errorBox.textContent = message;
  errorBox.hidden = false;
  clearTimeout(fail.timer);
  fail.timer = setTimeout(() => (errorBox.hidden = true), 9000);
}

async function call(path, body) {
  let res;
  try {
    res = await fetch(path, body && { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  } catch {
    throw new Error("The server did not answer. Your inputs are still here; try again.");
  }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : `The server answered ${res.status}.`);
  return data;
}

const exported = (s) => s.own ?? sample.stages[s.stage].export;

/** Ask for advice on a changed copy of the state, and keep the copy only when the server accepts it. */
async function change(edit) {
  const next = { ...state, register: structuredClone(state.register) };
  edit(next);
  const mine = ++ticket;
  $("app").classList.add("busy");
  try {
    const answer = await call("/api/advise", { export: exported(next), register: next.register });
    if (mine !== ticket) return false;
    const moved = trail.length && !next.back && (next.stage !== state.stage || next.own !== state.own);
    delete next.back;
    state = next;
    view = answer;
    if (moved || !trail.length) history[moved ? "pushState" : "replaceState"]({ at: trail.length }, "");
    if (moved || !trail.length) trail.push(state);
    else trail[history.state?.at ?? 0] = state;
    if (!state.own) sessionStorage.setItem(KEY, JSON.stringify({ stage: state.stage, register: state.register }));
    errorBox.hidden = true;
    draw();
    return true;
  } catch (e) {
    if (mine === ticket) {
      fail(e.message);
      if (view) draw();
    }
    return false;
  } finally {
    if (mine === ticket) $("app").classList.remove("busy");
  }
}

function reviewed(s, work) {
  const known = new Set(s.register.designs.map((d) => d.workload));
  s.register.designs.push(...work.filter((w) => w.design && !known.has(w.design.workload)).map((w) => w.design));
}

function agree() {
  const work = view.plan.work;
  change((s) => {
    const known = new Set(work.map((w) => w.id));
    s.register.agreed = [...s.register.agreed.filter((a) => !known.has(a.id)), ...work.map((w) => ({ id: w.id, text: w.change, closes: w.closes }))];
    if (s.own) return void (s.asked = s.own); // the reviews count once the next export is loaded
    reviewed(s, work);
    go(s, s.stage + 1);
  });
}

function go(s, stage) {
  const start = s.own ? sample.register.as_of : plus(s.register.as_of, -sample.stages[s.stage].day);
  s.stage = stage;
  s.own = null;
  if (stage === 0) {
    const agreed = new Set(s.register.agreed.map((a) => a.id));
    s.register.designs = s.register.designs.filter((d) => !agreed.has(`REVIEW|${d.workload}`));
    s.register.agreed = [];
  }
  s.register.as_of = plus(start, sample.stages[stage].day);
}

function steps() {
  const back = (n) => { if (n.own) n.register = structuredClone(sample.register); };
  const items = sample.stages.map((s, i) => h("button", { "aria-current": !state.own && state.stage === i ? "step" : false, onclick: () => change((n) => { back(n); go(n, i); }) }, `${i + 1}. ${s.label}`));
  items.push(h("button", { "aria-current": state.own ? "step" : false, onclick: ownExport }, "Use your own export"));
  return h("nav", { class: "steps", "aria-label": "Export being checked" }, items);
}

function verdict() {
  const now = view.workloads.filter((w) => w.now === "go").length;
  const all = view.workloads.length;
  const plan = view.plan;
  const better = plan.ship.length > now || (plan.work.length && plan.ship.length >= now);
  const waits = view.workloads.filter((w) => w.plan === "hold");
  const top = view.marginal[0];
  const built = view.kind === "state";
  const asked = state.own && state.asked === state.own;
  const agreed = built && !asked ? view.agreed : [];
  const reopened = agreed.filter((a) => a.state !== "confirmed");
  const buttons = [];
  const last = !state.own && state.stage === sample.stages.length - 1;
  if (asked) buttons.push(h("button", { onclick: ownExport }, "Load the next export"));
  else if (plan.work.length && !last) buttons.push(h("button", { onclick: agree }, state.own ? "Agree this plan" : built ? "Agree the repair and check Friday" : "Agree this plan and check the build"));
  if (built) buttons.push(h("button", { class: asked || (plan.work.length && !last) ? "quiet" : "", onclick: signOff }, "Sign the decision"));
  if (!plan.work.length && !built && !state.own) buttons.push(h("button", { onclick: () => change((s) => go(s, 1)) }, "Check Wednesday's state"));
  return h("section", { class: "card wide" },
    h("p", { class: "lead" }, h("strong", null, "For the head of security architecture: "), "which workloads of this Google Cloud wave may cut over, judged on the Terraform and not on the review form. ",
      state.own ? "" : "Start with the plan, then press the green button to check what was really built."),
    steps(),
    h("div", { class: "verdict" },
      h("div", null,
        h("p", { class: "big" }, `${now} of ${all} workloads may cut over on ${day(view.cutover, true)}.`, better && plan.work.length ? ` ${plan.ship.length} can, with ${num(plan.hours)} hours of work.` : ""),
        h("p", { class: "more" },
          waits.length ? `Waiting: ${waits.map((w) => `${w.name}. ${w.plan_reason}`).slice(0, 2).join(" ")}${waits.length > 2 ? ` And ${waits.length - 2} more.` : ""} ` : "Nothing has to wait. ",
          top ? h("strong", null, `${count(top.extra, "more hour")} a week of ${top.discipline} would bring in ${list(top.adds) || "more value"} and save ${money(top.saves)}.`) : "")),
      h("div", { class: "act" }, buttons)),
    agreed.length ? h("div", { class: "note" + (reopened.length ? "" : " ok") },
      reopened.length ? h("strong", null, `${count(reopened.length, "agreed change")} did not do the job. `) : h("strong", null, agreed.length === 1 ? "The agreed change is in the export." : `All ${agreed.length} agreed changes are in the export.`),
      reopened.map((a) => h("div", null, `${a.text}: ${a.state}. ${a.detail}`)),
      reopened.length ? h("div", { class: "sub" }, `${agreed.length - reopened.length} of ${agreed.length} are confirmed.`) : "") : "",
    built && !state.own && !agreed.length ? h("div", { class: "note" }, "No plan was agreed, so there is nothing to compare this state with. Go to 1. Terraform plan and agree it first.") : "",
    asked ? h("div", { class: "note ok" }, h("strong", null, `Plan agreed: ${count(state.register.agreed.length, "change")}. `), "When the work is done, load the next export. Each change is then checked in it.") : "",
    !plan.verified ? h("div", { class: "note" }, "The planner could not prove a safe plan for this export, so it proposes none.") : "",
    !plan.exact && plan.verified ? h("p", { class: "sub" }, "This export has too many ways to combine the work to try them all. The plan fits the hours, but a better one may exist.") : "",
    view.truncated ? h("div", { class: "note" }, "There are more paths than this check lists. Export fewer workloads at a time.") : "");
}

const PATH_WORD = { combined: ["hold", "Nobody approved this combination"], unapproved: ["hold", "Not approved"], review: ["exc", "Needs a design review"], exception: ["exc", "Covered by one exception"], designed: ["go", "As designed"] };

function route(p) {
  const bad = p.verdict !== "designed" && p.verdict !== "exception";
  const bits = [h("div", { class: "node" }, "Internet")];
  p.hops.forEach((hop, i) => {
    const e = state.register.exceptions.find((x) => x.id === hop.exception);
    bits.push(h("div", { class: "hop " + hop.status, title: hop.address },
      h("div", { class: "above" }, e ? [chip("exc", e.id), h("span", { class: "sub" }, `ends ${day(e.expires)}`)] : hop.status === "unapproved" ? chip("hold", "not approved") : chip("plain", "in the design")),
      h("div", { class: "bar" }), h("div", { class: "below" }, hop.text.split(/(?=[A-Z])/).flatMap((t) => [h("wbr"), t]))));
    const end = i === p.hops.length - 1;
    bits.push(h("div", { class: "node" + (end ? " end" + (bad ? "" : " fine") : "") }, hop.to));
  });
  return h("div", { class: "route" }, bits);
}

function paths() {
  const groups = new Map();
  for (const p of view.paths) {
    const k = `${p.entry}>${p.target}`;
    groups.set(k, [...(groups.get(k) || []), p]);
  }
  const ordered = [...groups.values()];
  const bad = ordered.filter(([p]) => p.verdict === "combined" || p.verdict === "unapproved");
  const show = bad[0] || ordered[0];
  const block = (g) => {
    const p = g.find((x) => !view.workloads.some((w) => w.name === x.hops.at(-2)?.to)) || g[0];
    return [h("p", null, chip(...PATH_WORD[p.verdict]), " ", h("strong", null, `${p.entry} to ${p.what}`), p.exploited.length ? [" ", chip("hold", `${p.exploited[0]} is exploited in the wild`)] : ""), route(p), g.length > 1 ? h("p", { class: "sub" }, `Same start and end by ${count(g.length - 1, "other route")}: via ${list([...new Set(g.filter((x) => x !== p).map((x) => x.hops.at(-2)?.to || x.entry))])}.`) : ""];
  };
  if (!show) return h("section", { class: "card" }, h("h2", null, "Paths from the internet to data"), h("p", null, "None in this export. No public entry leads to restricted data or to the data center."));
  const lead = show[0];
  const parts = lead.exceptions.map((id) => state.register.exceptions.find((e) => e.id === id)).filter(Boolean);
  const why = lead.verdict === "combined"
    ? [parts.map((e) => `${e.id} was accepted on ${day(e.approved)} by the ${e.owner || "owner"}. `), h("strong", null, "Each one is valid by itself. Together they let anyone on the internet reach the data."), " The rule: one path may use one exception."]
    : lead.verdict === "unapproved" ? (view.kind === "state" ? "This is live. Holding a cutover does not close it, so the data behind it has to wait too." : "At least one step is in no approved design.")
    : "Every step on this path was reviewed.";
  const rest = ordered.filter((g) => g !== show);
  return h("section", { class: "card" }, h("h2", null, lead.verdict === "combined" ? "The path nobody approved" : bad.length ? "An open path to data" : "Paths from the internet to data"),
    block(show), h("p", null, why),
    rest.length ? h("details", { style: "margin-top:10px" }, h("summary", null, `${count(rest.length, "other path")} from the internet`), rest.map((g) => h("div", { class: "item" }, block(g)))) : "");
}

const OLD = "Old system, a week";

function wave() {
  const now = view.kind === "state" ? "As built" : "As it stands";
  const rows = view.workloads.map((w) => h("tr", null,
    h("td", { class: "first" }, h("button", { class: "link", onclick: () => detail(w.name) }, w.name), h("div", { class: "sub" }, [w.about, w.source && `from ${w.source}`].filter(Boolean).join(", "))),
    h("td", { "data-label": now }, chip(w.now, w.now === "go" ? "Go" : "Hold"), w.reasons.map((r) => h("div", { title: r.detail }, r.text))),
    h("td", { "data-label": "With the plan" }, chip(w.plan, w.plan === "go" ? "Go" : "Hold"), h("div", { class: "sub" }, w.plan_reason)),
    h("td", { class: "num", "data-label": OLD }, money(w.weekly_cost)),
    h("td", { "data-label": "Your call" }, h("select", { "aria-label": `Your call on ${w.name}`, onchange: (e) => setCall(w.name, e.target.value) }, [["auto", "Let the plan decide"], ["must", "Must go"], ["hold", "Hold"]].map(([v, t]) => h("option", { value: v, selected: w.call === v }, t))))));
  return h("section", { class: "card" }, h("h2", null, `${view.wave}: each workload`), h("p", { class: "sub" }, "Open a workload to see its threat model checked against the export."),
    h("div", { class: "box" }, h("table", { class: "wave stacks" }, h("thead", null, h("tr", null, h("th", null, "Workload"), h("th", null, now), h("th", null, "With the plan"), h("th", { class: "num" }, OLD), h("th", null, "Your call"))), h("tbody", null, rows))));
}

function entry(s, name) {
  let w = s.register.workloads.find((x) => x.name === name);
  if (!w) s.register.workloads.push((w = { name, about: "", source: "", weekly_cost: 0, needs: [], call: "auto" }));
  return w;
}
const setCall = (name, value) => change((s) => (entry(s, name).call = value));

function work() {
  const items = view.plan.work;
  return h("section", { class: "card" }, h("h2", null, `Work before ${day(view.cutover, true)}`),
    items.length ? h("div", { class: "box" }, h("table", { class: "work stacks" }, h("thead", null, h("tr", null, h("th", null, "Specialist"), h("th", { class: "num" }, "Hours"), h("th", null, "Change"))),
      h("tbody", null, items.map((w) => h("tr", null, h("td", { "data-label": "Specialist" }, w.discipline), h("td", { class: "num", "data-label": "Hours" }, num(w.hours)),
        h("td", null, w.change, h("div", { class: "mono sub" }, w.address), w.closes.map((c) => h("div", null, chip("go", "closes the path"), " " + c.replace(">", " to "))), h("details", null, h("summary", null, "Terraform"), h("pre", null, w.terraform)))))))) : h("p", { class: "sub" }, "No work is planned. What can go needs no change."));
}

function team() {
  return h("section", { class: "card" }, h("h2", null, "Team hours before cutover"), h("p", { class: "sub" }, `${count(view.working_days, "weekday")} from ${day(view.as_of, true)}, holidays not taken out. Change what each can give a week.`),
    view.team.map((t) => h("div", { class: "meter" }, h("strong", null, t.discipline),
      h("div", { class: "track" }, h("div", { class: "fill" + (t.available && t.used / t.available > 0.85 ? " full" : ""), style: `width:${t.available ? Math.min(100, (100 * t.used) / t.available) : 0}%` })),
      h("input", { type: "number", min: 0, max: 200, step: 1, value: num(t.per_week), "aria-label": `${t.discipline} hours a week`, onchange: (e) => { const v = Number(e.target.value); if (e.target.value === "" || !(v >= 0 && v <= 200)) return fail("Hours a week must be from 0 to 200."), draw(); change((s) => (s.register.team.find((x) => x.discipline === t.discipline).hours_per_week = v)); } }),
      h("div", { class: "txt" }, `${num(t.used)} of ${num(t.available)} h planned`))));
}

function gains() {
  return h("section", { class: "card" }, h("h2", null, "What more hours would buy"),
    view.marginal.length ? view.marginal.map((m) => h("div", { class: "gain" }, h("strong", null, `${m.discipline}, ${m.extra} h more a week`), h("div", null, `${m.adds.length ? `Brings in ${list(m.adds)}` : "Swaps workloads"}${m.drops.length ? `, drops ${list(m.drops)}` : ""}. Saves ${money(m.saves)}.`),
      h("button", { class: "quiet small", onclick: () => change((s) => (s.register.team.find((x) => x.discipline === m.discipline).hours_per_week += m.extra)) }, `Add the hours`)))
      : h("p", { class: "sub" }, view.plan.hold.length ? "Up to 8 more hours a week from any one specialist would not bring in more." : "Nothing. Every workload can already go."));
}

function dates() {
  return h("section", { class: "card" }, h("h2", null, "When to cut over"), h("p", { class: "sub" }, `Cost of running the old systems after the planned date. What misses this cutover waits for ${day(state.register.next_wave)}.`),
    h("div", { class: "box" }, h("table", null, h("thead", null, h("tr", null, h("th", null, "Date"), h("th", { class: "num" }, "Go"), h("th", { class: "num" }, "Cost"), h("th", null, ""))),
      h("tbody", null, view.dates.map((d) => h("tr", null, h("td", null, day(d.cutover), d.hold.length ? h("div", { class: "sub" }, `holds ${d.hold.length > 3 ? count(d.hold.length, "workload") : list(d.hold)}`) : "", d.lapsed.length ? h("div", { class: "sub" }, `${list(d.lapsed)} will have expired`) : ""), h("td", { class: "num" }, d.go), h("td", { class: "num" }, money(d.cost)), h("td", null, d.current ? chip("plain", "chosen") : h("button", { class: "quiet small", onclick: () => change((s) => (s.register.cutover = d.cutover)) }, "Try")))))),
      h("label", { class: "sub" }, "Another date ", h("input", { type: "date", value: view.cutover, min: view.as_of, onchange: (e) => e.target.value && change((s) => (s.register.cutover = e.target.value)) }))));
}

function exceptions() {
  const rows = state.register.exceptions.map((e) => {
    const problem = view.workloads.flatMap((w) => w.findings).find((f) => f.exception === e.id);
    const joined = view.paths.some((p) => p.verdict === "combined" && p.exceptions.includes(e.id));
    const status = e.withdrawn ? chip("plain", "Withdrawn") : !problem ? chip("plain", "Not needed") : problem.problem ? chip("hold", "Does not hold") : joined ? chip("exc", "Valid alone") : chip("go", "Valid");
    return h("tr", null, h("td", null, h("strong", null, e.id), h("div", { class: "mono sub" }, e.rule)), h("td", null, e.reason, h("div", { class: "sub" }, e.owner), e.control ? h("div", { class: "sub" }, `Promised: ${e.control.text}`) : ""),
      h("td", { "data-label": "Status" }, status, h("div", { class: "sub" }, !e.withdrawn && problem?.problem)),
      h("td", { "data-label": "Expires" }, h("input", { type: "date", value: e.expires, "aria-label": `${e.id} expires`, onchange: (ev) => ev.target.value && change((s) => (s.register.exceptions.find((x) => x.id === e.id).expires = ev.target.value)) })),
      h("td", null, h("button", { class: "quiet small", onclick: () => change((s) => { const x = s.register.exceptions.find((y) => y.id === e.id); x.withdrawn = !x.withdrawn; }) }, e.withdrawn ? "Restore" : "Withdraw")));
  });
  return h("section", { class: "card wide" }, h("h2", null, "Exception register"), h("p", { class: "sub" }, `An exception counts if it has an owner, outlasts the cutover, runs ${state.register.max_exception_days} days at most, and any control it promised is in the export.`),
    rows.length ? h("div", { class: "box" }, h("table", { class: "exceptions stacks" }, h("thead", null, h("tr", null, ["Exception", "Why it was accepted", "Status", "Expires", ""].map((t) => h("th", null, t)))), h("tbody", null, rows))) : h("p", null, "None yet. Open a workload to record one against a finding."));
}

function coverage() {
  const lines = [];
  if (view.watch.length) lines.push(h("p", null, "Flaws that may wait: ", view.watch.map((w) => `${w.flaw} in ${w.package} on ${w.workload}, CVSS ${w.cvss}, ${w.known_exploited ? "exploited but not public" : "not known to be exploited"}, fix due ${day(w.due)}`).join("; "), "."));
  if (view.unscanned.length) lines.push(h("p", null, `No scan on file for ${list(view.unscanned)}.`));
  if (view.custom_roles.length) lines.push(h("p", null, `Custom roles are not expanded: ${list(view.custom_roles)}.`));
  lines.push(h("p", { class: "sub" }, `The rules read ${view.read} of ${view.resources} resources in this export.`, view.not_read.length ? ` No rule reads ${view.not_read.length > 8 ? `${view.not_read.slice(0, 8).join(", ")} and ${view.not_read.length - 8} more types` : list(view.not_read)}.` : ""));
  return h("section", { class: "card" }, h("h2", null, "Known, and not blocking"), lines);
}

function draw() {
  const open = [...document.querySelectorAll("#app details")].map((d) => d.open && d.querySelector("summary").textContent);
  $("wave").textContent = `${view.wave}. Planned from ${day(view.as_of, true)}, cutover ${day(view.cutover, true)}.${state.own ? "" : " Invented data."}`;
  $("app").replaceChildren(verdict(), h("div", { class: "stack" }, paths(), wave(), work()), h("div", { class: "stack" }, team(), gains(), dates(), coverage()), exceptions());
  for (const d of document.querySelectorAll("#app details")) if (d.querySelector("summary").textContent !== "Terraform" && open.includes(d.querySelector("summary").textContent)) d.open = true;
}

function dialog(title, ...kids) {
  $("dialog").replaceChildren(h("div", { class: "head" }, h("h2", null, title), h("button", { class: "quiet small", onclick: () => $("dialog").close() }, "Close")), ...kids.flat(3).filter(Boolean));
  if (!$("dialog").open) $("dialog").showModal();
}

function exceptionForm(save) {
  const owner = h("input", { type: "text", required: true, maxlength: 120, placeholder: "Role of the person" });
  const reason = h("input", { type: "text", required: true, maxlength: 400 });
  return h("details", null, h("summary", null, "Record an exception"),
    h("form", { class: "fields", onsubmit: (e) => { e.preventDefault(); if (!owner.value.trim() || !reason.value.trim()) return fail("An exception needs a person who accepts the risk, and a reason."); save(owner.value.trim(), reason.value.trim()); } },
      h("label", null, "Who accepts the risk", owner), h("label", null, "Why", reason),
      h("div", null, h("button", { class: "small" }, "Save the exception"), h("span", { class: "sub" }, " It ends 30 days after the cutover."))));
}

function detail(name) {
  const w = view.workloads.find((x) => x.name === name);
  const redo = async (edit) => (await change(edit)) && detail(name);
  const nextId = () => { let n = 201; while (state.register.exceptions.some((e) => e.id === `EX-${n}`)) n++; return `EX-${n}`; };
  const record = (f, owner, reason) => redo((s) => s.register.exceptions.push({ id: nextId(), rule: f.rule, address: f.address, reason, owner, approved: s.register.as_of, expires: plus(s.register.cutover, 30), withdrawn: false, control: null }));
  const covered = (f) => state.register.exceptions.some((e) => !e.withdrawn && e.rule === f.rule && e.address === f.address);
  const d = w.design;
  const word = { met: ["go", "Built"], missed: ["hold", "Not built"], excepted: ["exc", "Exception"] };
  dialog(w.name,
    h("p", { class: "sub" }, [w.about, w.source && `from ${w.source}`, w.needs.length && `needs ${list(w.needs)}`].filter(Boolean).join(", ")),
    h("h3", null, "Threat model against the export"),
    d ? [h("p", { class: "sub" }, `Design approved ${day(d.approved)}. ${d.public ? "Public by design. " : ""}May read: ${list(d.access) || "no restricted data"}.${d.onprem.length ? ` In the data center: ${list(d.onprem)}.` : ""}`),
      d.conditions.map((c) => h("div", { class: "item" }, chip(...word[c.state]), " ", h("strong", null, THREATS[c.threat]), `: ${c.text}`, h("div", { class: "mono sub" }, c.evidence)))] : h("p", null, "No approved design on file."),
    h("h3", null, "Findings"),
    w.findings.length ? w.findings.map((f) => h("div", { class: "item" }, f.open ? chip("hold", "Open") : chip("exc", f.exception), " ", h("strong", null, f.title), h("div", null, f.problem || f.why), h("div", { class: "mono sub" }, `${f.address}: ${f.evidence}`), h("div", { class: "sub" }, f.refs),
      h("div", { class: "act" },
        f.open && EXCEPTABLE.has(f.rule) && !covered(f) ? exceptionForm((owner, reason) => record(f, owner, reason)) : "",
        f.open && f.draft ? h("button", { class: "quiet small", onclick: () => redo((s) => s.register.designs.push(f.draft)) }, "Approve the design as exported") : ""))) : h("p", null, "None."));
}

async function signOff() {
  try {
    const signed = await call("/api/sign", { export: exported(state), register: state.register });
    const url = URL.createObjectURL(new Blob([signed.memo], { type: "text/markdown" }));
    dialog("Decision for the record", h("p", { class: "sub" }, `${count(signed.go.length, "workload")} may go, ${signed.hold.length} on hold.`), h("pre", { style: "white-space:pre-wrap" }, signed.memo), h("p", { style: "margin-top:12px" }, h("a", { href: url, download: "cutover-decision.md" }, "Download as Markdown")));
  } catch (e) {
    fail(e.message);
  }
}

function ownExport() {
  const text = h("textarea", { placeholder: '{"format_version": "1.2", "planned_values": …', spellcheck: "false" });
  const file = h("input", { type: "file", accept: ".json,application/json", onchange: async () => file.files[0] && (file.files[0].size > 5_500_000 ? fail("The export is over 5.5 MB. Export one wave at a time.") : (text.value = await file.files[0].text())) });
  const register = h("textarea", { spellcheck: "false" });
  register.value = JSON.stringify(state.own ? state.register : sample.blank, null, 2);
  const check = async () => {
    let own, reg;
    try { own = text.value.trim() ? JSON.parse(text.value) : state.own; } catch { return fail("The export is not valid JSON. Use terraform show -json, not terraform plan -json."); }
    try { reg = JSON.parse(register.value); } catch { return fail("The register is not valid JSON."); }
    if (!own || typeof own !== "object") return fail("Paste an export or choose a file first.");
    if (await change((s) => { Object.assign(s, { own, register: reg }); if (state.asked && state.asked === state.own && own !== state.own) reviewed(s, view.plan.work); })) $("dialog").close();
  };
  dialog("Check your own export",
    h("p", null, "Run ", h("code", null, "terraform plan -out=wave.plan && terraform show -json wave.plan"), " and paste the result, or export a state with ", h("code", null, "terraform show -json"), ". Each top-level module is read as one workload. The server checks it and keeps nothing. A state can hold secrets, so remove them first."),
    h("p", { style: "margin:8px 0 12px" }, "No export at hand? ", h("a", { href: "/api/exports/plan.json", download: "plan.json" }, "Download the sample plan"), ", change a value and load it back."),
    h("div", { class: "fields" }, h("label", null, "Export file", file), h("label", null, "Or paste the JSON", text),
      h("details", null, h("summary", null, "Register: team, costs, designs, exceptions, scans"), register, h("p", null, h("button", { class: "quiet small", onclick: () => (register.value = JSON.stringify(sample.register, null, 2)) }, "Fill in the sample register"))),
      h("div", null, h("button", { onclick: check }, "Check this export"))));
}

// The second click of a double click would land on whatever button the new screen puts in the same place.
document.addEventListener("click", (e) => { if (e.detail > 1 && e.target.closest("button")) { e.preventDefault(); e.stopPropagation(); } }, true);

addEventListener("popstate", (e) => {
  $("dialog").close();
  const old = trail[e.state?.at];
  if (old) change((s) => Object.assign(s, structuredClone({ stage: old.stage, register: old.register }), { own: old.own, asked: old.asked, back: true }));
});

$("reset").addEventListener("click", async () => {
  sessionStorage.removeItem(KEY);
  if (await start()) scrollTo(0, 0);
});

async function start(saved) {
  try {
    sample = await call("/api/sample");
  } catch (e) {
    if (!view) $("app").replaceChildren(h("p", { class: "loading" }, e.message, " ", h("button", { onclick: () => start(saved) }, "Try again")));
    else fail(e.message);
    return false;
  }
  const fresh = { stage: 0, own: null, register: sample.register };
  state = saved || fresh;
  if (await change(() => {})) return true;
  if (saved) return start();
  return false;
}

let saved = null;
try { saved = JSON.parse(sessionStorage.getItem(KEY)); } catch { /* a broken entry is the same as none */ }
start(saved && sample !== null && Number.isInteger(saved.stage) && saved.stage >= 0 && saved.stage < 3 && saved.register ? { ...saved, own: null } : null);
