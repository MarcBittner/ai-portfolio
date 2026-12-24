const $ = (id) => document.getElementById(id);
const STORE = "module-bump-desk";
const STATUS = { held: "Hold", ready: "Re-plan needed", waiting: "Waits", cleared: "May apply" };
const IMPACT = { data: "holds data", address: "holds an address", service: "running service", routine: "routine", unknown: "type not known here" };

const fresh = () => ({ files: null, decisions: {}, replanned: {}, replanFiles: {}, selected: null });
let state = fresh();
let result = null;
let running = null; // the request on its way; a newer choice replaces it

// Only choices on the sample survive a page reload. Uploaded plans can hold secrets and are never stored.
function remember() {
  try {
    if (state.files) sessionStorage.removeItem(STORE);
    else sessionStorage.setItem(STORE, JSON.stringify(state));
  } catch { /* storage may be blocked; the app works without it */ }
}
function recall() {
  try {
    const old = JSON.parse(sessionStorage.getItem(STORE) || "null");
    if (old && typeof old.decisions === "object" && typeof old.replanned === "object") state = { ...fresh(), ...old, files: null };
  } catch { /* unreadable: start fresh */ }
}

// Everything shown comes from plan files, so text is only ever set as text.
function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (value === undefined || value === null || value === false) continue;
    if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else if (key === "class") node.className = value;
    else node.setAttribute(key, value === true ? "" : value);
  }
  node.append(...children.flat().filter((c) => c !== null && c !== undefined && c !== false));
  return node;
}
const code = (text) => el("code", {}, text);
const plural = (n, one, many = one + "s") => `${n} ${n === 1 ? one : many}`;
const planLine = (c) => `Plan: ${c.add} to add, ${c.change} to change, ${c.destroy} to destroy.`;

function body() {
  const { files, decisions, replanned, replanFiles } = state;
  return JSON.stringify({ files, decisions, replanned, replanFiles });
}
async function post(path, stop = new AbortController()) {
  const timer = setTimeout(() => stop.abort(new Error("The server took longer than 30 seconds. Try again.")), 30_000);
  try {
    return await answerOf(await fetch(path, {
      method: "POST", headers: { "content-type": "application/json" }, body: body(), signal: stop.signal,
    }));
  } finally { clearTimeout(timer); }
}
async function answerOf(answer) {
  if (!answer.ok) {
    const detail = (await answer.json().catch(() => ({}))).detail;
    throw new Error(typeof detail === "string" ? detail : `The request was refused (${answer.status}).`);
  }
  return answer;
}
function fail(error) {
  $("error").hidden = !error;
  $("error").textContent = error ? (error instanceof TypeError ? "The server did not answer. Try again." : error.message) : "";
  if (error) $("error").scrollIntoView({ block: "nearest" });
}
async function ask(path) {
  running?.abort(new Error("replaced"));
  const mine = running = new AbortController();
  document.body.setAttribute("aria-busy", "true");
  try {
    const next = await (await post(path, mine)).json();
    if (running !== mine) return false;
    result = next;
    state.replanned = result.replanned;
    if (!result.units[state.selected]) state.selected = firstToRead();
    fail(null);
    remember();
    render();
    return true;
  } catch (error) {
    if (running === mine) { fail(error); if (!result) renderNoAnswer(); }
    return false;
  } finally {
    if (running === mine) { running = null; document.body.removeAttribute("aria-busy"); }
  }
}
function renderNoAnswer() {
  $("headline").replaceChildren(el("h1", {}, "The plans could not be loaded."),
    el("button", { class: "primary", onclick: () => ask("/api/analyse") }, "Try again"));
}
function open(path, look = true) {
  state.selected = path;
  remember();
  render();
  // On a phone the unit is below the list, so go there. Beside the list nothing moves.
  if (look && matchMedia("(max-width: 860px)").matches) $("unit").scrollIntoView({ block: "start" });
}
function firstToRead() {
  const units = result.waves.flat().map((p) => result.units[p]);
  return (units.find((u) => u.status === "held") || units.find((u) => u.status === "ready") || units[0]).path;
}

function decide(unit, change) {
  const before = structuredClone(state);
  const d = (state.decisions[unit] ||= { pairs: {}, pins: [], accepted: [] });
  change(d);
  $("procedure").hidden = true;
  const now = state;
  ask("/api/analyse").then((ok) => { if (!ok && !running && state === now) { state = before; render(); } });
}
const toggle = (list, item) => (list.includes(item) ? list.filter((x) => x !== item) : [...list, item]);

// ---------- headline ----------
function renderHeadline() {
  const t = result.totals;
  const done = t.cleared === t.units;
  const ready = Object.values(result.units).filter((u) => u.canReplan);
  const title = done
    ? `${t.units === 1 ? "This unit" : `All ${t.units} units`} may apply. No live object is lost by accident.`
    : t.destroy
      ? `As first planned, this module version destroys ${plural(t.destroy, "live object")}${t.data ? `, and ${t.data} of them hold data` : ""}.`
      : `This module version destroys nothing. ${t.cleared} of ${plural(t.units, "unit")} may apply.`;
  const parts = [];
  if (t.renamed) parts.push(`${t.renamed} are only renamed in code, and a moved block keeps them.`);
  if (t.asked) parts.push(t.openQuestions ? `${t.openQuestions} cannot be told apart by code, so a person must decide.` : `${t.asked} were paired by a person.`);
  if (t.forced) parts.push(t.openForced ? `${t.openForced} would still be replaced after the move.` : `${plural(t.forced, "replacement")} settled.`);
  if (t.gone) parts.push(`${t.gone} ${t.gone === 1 ? "has" : "have"} no new address at all.`);
  $("headline").replaceChildren(
    el("h1", {}, title),
    el("p", { class: "lede" }, parts.join(" "), ` Cleared to apply: ${t.cleared} of ${plural(t.units, "unit")}.`),
    nextStep(ready),
    el("div", { class: "row" },
      result.source === "sample" && !done && el("button", { class: ready.length ? "primary" : null, id: "replan", disabled: !ready.length, onclick: replan },
        ready.length ? `Re-plan ${ready.map((u) => u.name).join(", ")}` : "Re-plan: nothing is ready"),
      el("button", { id: "download", class: done ? "primary" : null, onclick: download }, "Download the change"),
      el("button", { id: "show-procedure", onclick: showProcedure }, "Read the method of procedure")),
    el("p", { class: "sub" }, result.source === "upload"
      ? "Terraform does not run here. Apply the units that may apply, plan the next ones, and add each second plan to its unit."
      : "A re-plan loads the output that Terraform 1.9.8 gave for exactly these moves and inputs, recorded after the units before it were applied."),
  );
}
function nextStep(ready) {
  const held = result.waves.flat().map((p) => result.units[p]).find((u) => u.status === "held");
  if (held) {
    const why = held.questions.some((q) => !q.chosen) ? "say which live object is which."
      : held.checks.length ? "see which check failed." : "read why it is on hold.";
    return el("p", { class: "next" }, el("b", {}, "Next: "),
      el("button", { class: "link", onclick: () => open(held.path) }, `open ${held.name}`), ` and ${why}`);
  }
  if (!ready.length) return "";
  return el("p", { class: "next" }, el("b", {}, "Next: "), result.source === "sample"
    ? "press Re-plan, and check what Terraform says about these moves."
    : `append the change to ${ready.map((u) => u.name).join(", ")}, plan again, and add the second plan there.`);
}
async function replan() {
  const known = { ...state.replanned };
  if (!(await ask("/api/replan"))) return;
  const planned = result.waves.flat().filter((p) => state.replanned[p] && state.replanned[p] !== known[p]);
  const failed = planned.find((p) => result.units[p].status === "held");
  open(failed || planned[0] || state.selected, Boolean(failed));
}
async function download() {
  try {
    const blob = await (await post("/api/package")).blob();
    const link = el("a", { href: URL.createObjectURL(blob), download: "module-release.zip" });
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 5000);
    fail(null);
  } catch (error) { fail(error); }
}
async function showProcedure() {
  try {
    const { text } = await (await post("/api/procedure")).json();
    $("procedure").replaceChildren(el("h2", {}, "Method of procedure"), el("pre", { tabindex: "0" }, text),
      el("button", { onclick: () => { $("procedure").hidden = true; } }, "Close"));
    $("procedure").hidden = false;
    $("procedure").scrollIntoView({ block: "start" });
    fail(null);
  } catch (error) { fail(error); }
}

// ---------- unit list ----------
function atStake(u) {
  const rows = [...u.gone, ...u.moves, ...u.questions];
  for (const impact of ["data", "address", "service"]) {
    const row = rows.find((r) => r.impact === impact);
    if (row) return row.loses;
  }
  return "";
}
function renderUnits() {
  $("units").replaceChildren(...result.waves.flatMap((wave, i) => [
    el("p", { class: "wave" }, `Wave ${i + 1}${i ? ": plans on the outputs of the wave before" : ": depends on nothing"}`),
    ...wave.map((path) => {
      const u = result.units[path];
      const counts = u.replanCounts || u.counts;
      return el("button", {
        class: `unit-row ${u.status}`, "aria-current": String(path === state.selected),
        onclick: () => open(path),
      },
      el("span", { class: "top" }, el("b", {}, u.name), el("span", { class: `tag ${u.status}` }, STATUS[u.status])),
      el("span", { class: "mono" }, counts ? `+${counts.add} ~${counts.change} -${counts.destroy}` : "no plan", u.replanCounts ? " (re-plan)" : ""),
      u.status !== "cleared" && atStake(u) && el("span", { class: "sub" }, `At stake: ${atStake(u)}`));
    }),
  ]));
}

// ---------- one unit ----------
function verdict(u) {
  const lines = u.status === "cleared"
    ? [el("p", {}, u.checks.length ? "Terraform's second plan passed every check. This unit may be applied." : "Nothing live is deleted, and no move is missing. This unit may be applied.")]
    : u.status === "waiting"
      ? [el("p", {}, `Waits for ${u.blockedBy.map((b) => result.units[b].name).join(", ")}. Its inputs are outputs of those units, so a plan made now would be out of date.`)]
      : u.status === "ready"
        ? [el("p", {}, u.moves.length
            ? "The change below should keep every live object. That is a prediction. Only a second plan from Terraform clears the unit."
            : "Nothing here needs to move. Plan it again, because the units before it have changed.")]
        : u.checks.length
          ? [el("p", {}, `Do not apply. Terraform finished the second plan, but this check failed: ${u.checks.filter((c) => !c.ok).map((c) => c.name.toLowerCase()).join("; ")}.`)]
          : [el("ul", {}, u.reasons.map((r) => el("li", {}, r)))];
  if (u.status === "waiting" && u.reasons.length) lines.push(el("p", {}, `Also open: ${u.reasons.join(" ")}`));
  if (u.stale) lines.push(el("p", {}, "The last re-plan was made for a different change. Plan again."));
  if (u.missingRecording) lines.push(el("p", {}, result.source === "sample"
    ? "There is no recorded Terraform run for this combination of choices, so the unit stays closed."
    : "Add the second plan of this unit below."));
  return el("div", { class: `verdict ${u.status}` }, lines);
}

function questions(u) {
  return u.questions.map((q) => el("fieldset", {},
    el("legend", {}, "Which live object becomes ", code(q.target), "?"),
    el("p", { class: "sub" }, `Nothing in this unit's plan tells the options apart. The wrong pick gives a clean plan and the wrong object. At stake: ${q.loses}.`),
    q.options.map((o) => el("label", { class: "option" },
      el("input", {
        type: "radio", name: q.target, value: o.address, checked: q.chosen === o.address,
        onchange: () => decide(u.path, (d) => {
          for (const [target, source] of Object.entries(d.pairs)) if (source === o.address) delete d.pairs[target];
          d.pairs[q.target] = o.address;
        }),
      }),
      el("span", {}, code(o.address), " ", code(o.handle),
        el("small", {}, o.usedBy.length ? `Used today by ${o.usedBy.join("; ")}${o.moreUsers ? ` and ${o.moreUsers} more` : ""}` : "No other uploaded plan uses it.")))),
    q.hint && q.hint.source !== q.chosen && el("div", { class: "note" },
      el("p", {}, el("b", {}, "Suggested: "), code(q.hint.source), `. ${q.hint.sentence}`),
      el("button", {
        onclick: () => decide(u.path, (d) => {
          for (const other of u.questions) {
            if (other.hint) d.pairs[other.target] = other.hint.source;
          }
        }),
      }, "Use the suggested pairs")),
  ));
}

function forced(u) {
  if (!u.forced.length) return [];
  return [el("h3", {}, "Still replaced after the move"), ...u.forced.map((f) => el("fieldset", {},
    el("legend", {}, code(f.live)),
    el("p", {}, code(f.attribute || "unknown"), " goes from ", code(f.before), " to ", code(f.after),
      `. AWS cannot change that on a live object, so Terraform deletes it and makes an empty one. Lost: ${f.loses}. ${f.guard}`),
    el("div", { class: "row" },
      f.variable && el("button", {
        class: f.pinned ? null : "primary",
        onclick: () => decide(u.path, (d) => { d.pins = toggle(d.pins, `${f.address} ${f.attribute}`); }),
      }, f.pinned ? `Undo: let ${f.variable} change` : `Keep ${f.variable} = ${f.before}`),
      !f.pinned && el("button", { onclick: () => decide(u.path, (d) => { d.accepted = toggle(d.accepted, f.live); }) },
        f.accepted ? "Undo: do not replace it" : "Replace it on purpose")),
    el("p", { class: "sub" }, f.pinned
      ? `The input stays at the live value in this release. Changing it needs its own ticket with a copy and a cutover.`
      : f.variable
        ? `The value comes from the input ${f.variable}. Keeping it takes the replacement out of this release.`
        : "The value is set inside the module, so no input of this unit can keep it. Fix the module, or replace on purpose.")))];
}

function gone(u) {
  if (!u.gone.length) return [];
  return [el("h3", {}, "Leaves Terraform, with no new address"), ...u.gone.map((g) => el("fieldset", {},
    el("legend", {}, code(g.address)),
    el("p", {}, `Lost: ${g.loses}. ${g.guard}`),
    el("button", { onclick: () => decide(u.path, (d) => { d.accepted = toggle(d.accepted, g.address); }) },
      g.accepted ? "Undo: keep it" : g.forgotten ? "Let it go on purpose" : "Delete it on purpose")))];
}

function moves(u) {
  if (!u.moves.length) return [];
  const LEFT = { nothing: "", update: "Then changed in place.", mocked: "One value is a mock, so not judged yet.", forced: "Still replaced, see above." };
  return [el("h3", {}, `Same live object, new address (${u.moves.length})`),
    el("div", { class: "scroll", tabindex: "0" }, el("table", {},
      el("thead", {}, el("tr", {}, ["Terraform would delete and create", "Why it is the same object", "What a delete costs"].map((h) => el("th", {}, h)))),
      el("tbody", {}, u.moves.map((m) => el("tr", {},
        el("td", { class: "mono pair" }, el("span", { class: "minus" }, `- ${m.from}`), el("span", { class: "plus" }, `+ ${m.to}`)),
        el("td", {}, `${m.why}.`, !u.checks.length && LEFT[m.leaves] ? ` ${LEFT[m.leaves]}` : ""), el("td", {}, `${m.loses} (${IMPACT[m.impact]})`))))))];
}

function notes(u) {
  const out = [];
  if (u.mocks.length && !u.checks.length) {
    out.push(el("div", { class: "note" }, el("p", {}, el("b", {}, "This plan was made on mock values.")),
      u.mocks.map((m) => el("p", {}, "Input ", code(m.input), " is ", code(m.value), ` because ${result.units[m.unit]?.name || m.unit} has no output `, code(m.output), " in its state yet.")),
      u.mockedAttributes.length ? el("p", {}, `Not judged until the next plan: ${u.mockedAttributes.map((a) => `${a.address} ${a.attribute}`).join(", ")}.`) : null));
  }
  const changes = [...u.updates.filter((x) => x.attribute).map((x) => ({ ...x, note: "in place" })), ...u.routine.map((x) => ({ ...x, note: `routine: ${x.loses}` }))];
  if (changes.length && !u.replanUpdates.length) out.push(changeTable("Real changes in this version", changes));
  return out;
}
function changeTable(title, rows) {
  return el("div", {}, el("h3", {}, title), el("div", { class: "scroll", tabindex: "0" }, el("table", {},
    el("thead", {}, el("tr", {}, ["Address", "Argument", "Live", "New", "How"].map((h) => el("th", {}, h)))),
    el("tbody", {}, rows.map((r) => el("tr", {}, el("td", { class: "mono" }, r.address), el("td", { class: "mono" }, r.attribute),
      el("td", { class: "mono" }, r.before), el("td", { class: "mono" }, r.after), el("td", {}, r.note)))))));
}

function second(u) {
  const out = [];
  if (u.checks.length) {
    const moved = u.moves.length;
    out.push(el("h3", {}, "Terraform's second plan"),
      el("p", { class: "mono" }, u.replanCounts.add + u.replanCounts.change + u.replanCounts.destroy === 0 ? `No changes to live objects. ${plural(moved, "address", "addresses")} moved.` : planLine(u.replanCounts)),
      el("ul", { class: "checks" }, u.checks.map((c) => el("li", {},
        el("span", { class: `mark ${c.ok ? "ok" : "no"}` }, c.ok ? "Pass" : "Fail"), el("b", {}, c.name), c.detail))));
    if (u.aftermath.length) {
      out.push(el("div", { class: "note" }, el("p", {}, el("b", {}, "What applying it anyway leads to. "), "The next plans, recorded from Terraform after this pairing was applied:"),
        el("ul", {}, u.aftermath.map((a) => el("li", {}, el("b", {}, `${result.units[a.unit].name}: `), a.sentence)))));
    }
    if (u.replanUpdates.length) out.push(changeTable("What the second plan still changes", u.replanUpdates.map((r) => ({ ...r, note: r.action === "replace" ? "replaced" : "in place" }))));
  }
  if (result.source === "upload" && u.counts) {
    const input = el("input", { type: "file", accept: ".json", onchange: async (event) => {
      const file = event.target.files[0];
      if (!file) return;
      const before = structuredClone(state);
      state.replanFiles[u.path] = await file.text();
      state.replanned[u.path] = u.fingerprint;
      if (!(await ask("/api/analyse"))) state = before;
    } });
    if (u.canReplan || u.checks.length) out.push(el("p", {}, el("label", { class: "file" }, u.checks.length ? "Add a newer second plan" : "Add the second plan of this unit", input)));
  }
  return out;
}

function fix(u) {
  if (!u.fix) return [];
  const label = el("button", { onclick: async () => {
    try { await navigator.clipboard.writeText(u.fix); label.textContent = "Copied"; } catch { label.textContent = "Select the text to copy it"; }
  } }, "Copy");
  return [el("h3", {}, "The change for this unit"), el("p", { class: "sub" }, "Append to ", u.path.includes("/") ? code(`${u.path}/terragrunt.hcl`) : "the terragrunt.hcl of this unit", ". Terragrunt writes it as moved.tf when it plans."),
    el("pre", { tabindex: "0" }, u.fix), label];
}

function renderUnit() {
  const u = result.units[state.selected];
  $("unit").replaceChildren(
    el("button", { class: "link back", onclick: () => $("units").scrollIntoView({ block: "start" }) }, "Back to all units"),
    el("h2", {}, code(u.path)),
    el("p", { class: "mono" }, u.counts ? `First ${planLine(u.counts).replace("Plan", "plan")}` : "No plan given"),
    el("p", { class: "sub" }, u.dependsOn.length ? `Reads outputs of ${u.dependsOn.map((d) => result.units[d].name).join(", ")}.` : "Reads no other unit."),
    verdict(u), ...second(u), ...questions(u), ...forced(u), ...gone(u), ...notes(u), ...moves(u), ...fix(u),
  );
}

function render() {
  $("source").textContent = result.source === "sample" ? "Sample: document exchange, prod, module catalog v1 to v2 (invented)" : "Your own plans";
  renderHeadline();
  renderUnits();
  renderUnit();
}

// ---------- own plans ----------
let picked = {};
async function pick(event) {
  const wanted = [...event.target.files].filter((f) => {
    const path = f.webkitRelativePath || f.name;
    return !path.includes(".terragrunt-cache") && !path.includes("/.terraform/") && (f.name.endsWith(".json") || f.name === "terragrunt.hcl");
  });
  picked = {};
  let size = 0;
  for (const f of wanted) size += f.size;
  if (size > 5_500_000) { $("picked").textContent = "These files are larger than 5.5 MB together. Choose fewer units."; return; }
  for (const f of wanted) picked[f.webkitRelativePath || f.name] = await f.text();
  $("picked").textContent = `${plural(wanted.length, "file")} chosen`;
}
async function check() {
  const files = { ...picked };
  const text = $("paste").value.trim();
  if (text) files["pasted-plan.json"] = text;
  if (!Object.keys(files).length) { fail(new Error("Choose files or paste a plan first.")); return; }
  const before = state;
  state = { ...fresh(), files };
  if (await ask("/api/analyse")) { $("intake").hidden = true; $("procedure").hidden = true; window.scrollTo(0, 0); }
  else state = before;
}
async function example() {
  try {
    $("paste").value = (await (await fetch("/api/sample-plan")).json()).text;
    fail(null);
  } catch (error) { fail(error); }
}

$("own").onclick = () => { $("intake").hidden = !$("intake").hidden; if (!$("intake").hidden) $("paste").focus(); };
$("cancel").onclick = () => { $("intake").hidden = true; fail(null); };
$("folder").onchange = pick;
$("files").onchange = pick;
$("check").onclick = check;
$("example").onclick = example;
$("reset").onclick = () => {
  state = fresh();
  picked = {};
  $("paste").value = ""; $("folder").value = ""; $("files").value = ""; $("picked").textContent = "";
  $("intake").hidden = true; $("procedure").hidden = true;
  ask("/api/analyse");
};
recall();
ask("/api/analyse");
