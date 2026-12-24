"use strict";
const $ = (id) => document.getElementById(id);
const KEY = "patch-weekend-1";
const INPUTS = [
  ["evidence", "Host evidence", "sh collect.sh, once per host, one output after the other", 9],
  ["inventory", "Ansible inventory (INI)", "Set ha_pair=NAME on both halves of a pair and gpus=N on GPU hosts. Put images in [golden_images].", 6],
  ["advisories", "Advisories", "dnf updateinfo list --with-cve --all", 5],
  ["repository", "Kernels and driver modules you can install", "dnf --showduplicates list --available kernel-core kernel-devel-matched 'kmod-nvidia-*'", 5],
  ["scan", "Scan export (CSV)", "Columns: host, cve, package, fixed_version, due", 5],
  ["jobs", "Running jobs (optional)", "squeue -h -t R -o '%i|%j|%u|%S|%e|%N'", 3],
];
const VERDICT = {
  go: ["go", "Patch"], decide: ["ask", "Needs your decision"], hold: ["stop", "Do not patch"], later: ["ask", "Later"],
  rebuild: ["ask", "Rebuild image"], none: ["idle", "Nothing to do"], unknown: ["ask", "Cannot judge"],
  done: ["go", "Done"], failed: ["stop", "Failed"], rolled_back: ["stop", "Rolled back"],
};
const STATE = {
  patch: ["stop", "Open: patch"], reboot: ["stop", "Open: reboot"], restart: ["stop", "Open: restart"],
  closed: ["go", "Closed"], no_fix: ["ask", "Open: no fix yet"], fixed: ["go", "False alarm"], absent: ["go", "False alarm"],
};
const ORDER = ["failed", "rolled_back", "decide", "hold", "unknown", "rebuild", "later", "go", "done", "none"];

let sample, q, plan, open = null, tab = "exceptions", run = 0;

const el = (tag, props = {}, ...kids) => {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (k === "class") e.className = v;
    else if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (v !== null && v !== false) e.setAttribute(k, v);
  }
  e.append(...kids.filter((x) => x !== null && x !== undefined && x !== false));
  return e;
};
const tag = ([c, t]) => el("span", { class: "tag " + c }, t);
const MONTH = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const day = (s) => {
  const d = new Date(s);
  return `${["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"][d.getDay()]} ${d.getDate()} ${MONTH[d.getMonth()]}`;
};
const time = (s) => s.slice(11, 16);
const n = (c, one, many) => `${c} ${c === 1 ? one : many}`;

function fault(text, retry) {
  const e = $("error");
  e.hidden = !text;
  e.replaceChildren(text || "");
  if (retry) e.append(" ", el("button", { type: "button", onclick: retry }, "Try again"));
  if (text) e.scrollIntoView({ block: "nearest" });
}
function save() {
  try { localStorage.setItem(KEY, JSON.stringify(q)); } catch { /* private window or full: the page still works */ }
}
async function call(url, body) {
  const r = await fetch(url, body && { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const j = await r.json().catch(() => null);
  if (r.ok) return j;
  const d = j && j.detail;
  const text = Array.isArray(d) ? d.map((x) => `${x.loc.at(-1)}: ${x.msg}`).join(". ") : d;
  throw Object.assign(new Error(text || "The server did not answer."), { said: Boolean(text) });
}
async function refresh(next) {
  const mine = ++run;
  const want = next || q;
  try {
    const p = await call("api/plan", want);
    if (mine !== run) return false;
    plan = p; q = want; save(); fault(""); draw();
    return true;
  } catch (e) {
    if (mine !== run) return false;
    fault(e.said ? e.message : "The server cannot be reached. Nothing you entered is lost.", e.said ? null : () => refresh(want));
    if (plan) fields();
    return false;
  }
}
const change = (more) => refresh({ ...q, ...more });
const isSample = () => q.evidence === sample.evidence;
const nextStep = () => (isSample() ? sample.steps[q.after.length] : null);

function summary() {
  const t = plan.totals, box = $("summary"), s = nextStep();
  const total = t.hosts, kids = [];
  const ask = plan.hosts.find((h) => h.verdict === "decide");
  if (!plan.read_after) {
    const bits = [];
    if (t.decide) bits.push(`${n(t.decide, "needs", "need")} your decision`);
    if (t.hold) bits.push(`${t.hold} must not be patched`);
    if (t.later) bits.push(`${n(t.later, "goes", "go")} later`);
    if (t.unknown) bits.push(`${t.unknown} cannot be judged`);
    if (t.none) bits.push(`${n(t.none, "needs", "need")} nothing`);
    kids.push(el("p", { class: "lead" }, `${day(plan.start)}: ${t.go} of ${total} hosts can be patched. ${bits.join(", ")}${bits.length ? "." : ""}`));
    if (t.scan_rows) kids.push(el("p", {}, `The scan lists ${n(t.scan_rows, "finding", "findings")}. ${n(t.false_alarms, "is a false alarm", "are false alarms")}, and it misses ${t.missed} that ${t.missed === 1 ? "is" : "are"} real: patched on disk, but the old kernel or library still runs.`));
    if (t.rebuild) kids.push(el("p", {}, "The golden image still carries the old packages, so every new host would start unpatched."));
  } else {
    const bad = plan.hosts.filter((h) => ["failed", "rolled_back"].includes(h.verdict)).map((h) => h.name);
    let lead = `${n(t.done, "host", "hosts")} proved patched.`;
    if (bad.length) lead += ` ${bad.join(", ")} ${t.failed ? "failed" : bad.length > 1 ? "are back on the old kernel" : "is back on the old kernel"}.`;
    if (t.go) lead += ` ${n(t.go, "host is", "hosts are")} still to go.`;
    kids.push(el("p", { class: "lead" }, lead));
    kids.push(el("p", {}, `${t.closed} of ${t.open_before} open findings are closed, counting hosts and the image. ${n(t.exceptions, "exception needs", "exceptions need")} a signature.`));
    const held = plan.hosts.filter((h) => h.gate === "held").map((h) => h.name);
    if (held.length) kids.push(el("p", {}, `Stopped before it could break too: ${held.join(", ")}.`));
  }
  const row = el("div", { class: "next" });
  if (ask) row.append(el("button", { class: "primary", type: "button", onclick: () => show(ask.name) }, `Decide on ${ask.name}`));
  if (s) row.append(el("button", { class: ask ? "" : "primary", type: "button", onclick: (e) => { e.target.disabled = true; change({ after: [...q.after, s.text] }); } }, s.label));
  if (s && !plan.read_after) row.append(el("span", { class: "hint" }, "Plays the sample evidence from the first wave."));
  if (!s && !ask) row.append(el("button", { class: "primary", type: "button", onclick: () => { tab = "exceptions"; papers(); $("papers").scrollIntoView(); } }, "See what to sign"));
  kids.push(row, ...plan.warnings.map((w) => el("div", { class: "warn" }, w)));
  box.replaceChildren(...kids);
}

const GATE = { canary: ["go", "goes first"], waiting: ["idle", "waits for the first host"], released: ["go", "may go"] };
function label(h) {
  if (h.verdict === "go" && GATE[h.gate]) return GATE[h.gate];
  return VERDICT[h.verdict];
}
function fields() {
  for (const f of ["today", "start", "hours", "next"]) $(f).value = q[f];
}
function waves() {
  const by = Object.fromEntries(plan.hosts.map((h) => [h.name, h]));
  $("waves").replaceChildren(...(plan.waves.length ? plan.waves.map((w) => el("div", { class: "wave" },
    el("b", {}, `Wave ${w.n}, ${time(w.start)} to ${time(w.end)}`),
    el("small", {}, w.n === 1 ? "One host of each kind, 90 minutes to watch it" : "45 minutes, a pair is never in one wave"),
    el("ul", {}, ...w.hosts.map((x) => el("li", {}, el("span", {}, x), tag(label(by[x])))))))
    : [el("p", { class: "hint" }, "No host goes in this window.")]));
}

function show(name) {
  open = name; hosts();
  document.getElementById("h-" + name).scrollIntoView({ block: "start" });
}
function hosts() {
  const list = [...plan.hosts].sort((a, b) => ORDER.indexOf(a.verdict) - ORDER.indexOf(b.verdict));
  $("hosts").replaceChildren(...list.map((h) => {
    const on = open === h.name;
    const kernel = h.image ? "golden image" : h.target ? `${short(h.running)} → ${short(h.target)}` : h.running ? `runs ${short(h.running)}` : "no evidence";
    const row = el("button", { class: "row", type: "button", "aria-expanded": on, onclick: () => { open = on ? null : h.name; hosts(); document.querySelector(`[id="h-${h.name}"] .row`).focus({ preventScroll: true }); } },
      el("span", {}, el("b", {}, h.name), el("small", {}, kernel)),
      el("span", {}, tag(VERDICT[h.verdict]), h.verdict === "later" && el("small", {}, `${day(h.later)}, ${time(h.later)}`), h.verdict === "go" && h.wave && el("small", {}, `wave ${h.wave}`)),
      el("span", { class: "why" }, h.reason),
      el("span", { class: "due" }, h.due ? `due ${day(h.due)}${h.late ? ", overdue" : ""}` : ""));
    return el("div", { class: "host", id: "h-" + h.name }, row, on && detail(h));
  }));
}
const short = (k) => (k || "").replace(/^\d+\.\d+\.\d+-/, "").replace(/\.el\d+.*$/, "");

function detail(h) {
  const d = el("div", { class: "detail" });
  if (h.options.length) {
    d.append(el("h3", {}, "Your decision"), el("div", { class: "opts" }, ...h.options.map((o) => el("div", { class: "opt" + (o.best ? " best" : "") + (h.decision === o.id ? " on" : "") },
      el("p", {}, el("b", {}, o.label)), el("p", {}, o.effect), o.best && el("p", {}, `Advised: ${o.why}.`),
      el("div", {}, h.decision === o.id ? el("button", { type: "button", onclick: () => decide(h.name, null) }, "Take back this choice")
        : el("button", { type: "button", class: o.best ? "primary" : "", onclick: () => decide(h.name, o.id) }, "Choose this"))))));
  }
  if (h.unblock) d.append(el("h3", {}, "What gets it moving"), el("p", {}, h.unblock));
  if (h.steps.length) d.append(el("h3", {}, "Steps"), el("ul", {}, ...h.steps.map((s) => el("li", {}, s))));
  if (h.rejected.length) d.append(el("h3", {}, "Kernels turned down"), el("ul", {}, ...h.rejected.map((r) => el("li", {}, el("code", {}, r.kernel), `: ${r.why}`))));
  if (h.findings.length) {
    d.append(el("h3", {}, "Findings"), el("div", { class: "box", tabindex: 0 }, el("table", {},
      el("thead", {}, el("tr", {}, ...["CVE", "Package", "Answer", "In the scan", "Deadline", "Evidence"].map((x) => el("th", {}, x)))),
      el("tbody", {}, ...h.findings.map((f) => el("tr", {}, el("td", { class: "nowrap" }, f.cve), el("td", { class: "nowrap" }, f.package), el("td", {}, tag(STATE[f.state])),
        el("td", {}, f.scanned ? "yes" : f.open ? "no, missed" : "no"), el("td", { class: "nowrap" }, f.due ? day(f.due) : "none"), el("td", { class: "text" }, f.why)))))));
  }
  const facts = [];
  if (h.installed.length) facts.push(`Kernels on disk: ${h.installed.join(", ")}`);
  if (h.gpu || h.driver) facts.push(`GPU driver ${h.driver || "does not answer"}, ${h.dkms ? "built by DKMS" : "module from a package"}`);
  if (h.secure_boot !== null) facts.push(`Secure Boot ${h.secure_boot ? "on" : "off"}`);
  if (h.boot_free !== null) facts.push(`/boot ${h.boot_free} MB free`);
  if (h.pair) facts.push(`Half of the pair "${h.pair}"`);
  if (h.collected) facts.push(`Collected ${day(h.collected)} ${time(h.collected)}`);
  if (facts.length) d.append(el("h3", {}, "From the host"), el("p", {}, facts.join(". ") + "."));
  return d;
}
function decide(name, id) {
  const decisions = { ...q.decisions };
  if (id) decisions[name] = id; else delete decisions[name];
  change({ decisions });
}

function papers() {
  document.querySelectorAll("[data-tab]").forEach((b) => b.setAttribute("aria-selected", b.dataset.tab === tab));
  const box = $("paper");
  if (tab === "exceptions") {
    const x = plan.exceptions;
    box.replaceChildren(x.length ? el("div", { class: "box", tabindex: 0 }, el("table", {},
      el("thead", {}, el("tr", {}, ...["Host", "CVE", "Deadline", "Why it stays open", "Next step"].map((t) => el("th", {}, t)))),
      el("tbody", {}, ...x.map((e) => el("tr", {}, el("td", { class: "nowrap" }, e.host), el("td", { class: "nowrap" }, e.cve), el("td", { class: "nowrap" }, day(e.due)), el("td", { class: "text" }, e.reason), el("td", { class: "text" }, e.milestone))))))
      : el("p", {}, "Nothing misses its deadline as the plan stands."),
    el("p", { class: "hint" }, `Listed when a finding would still be open after its deadline and before the next window on ${day(plan.next)}.`));
    return;
  }
  const text = plan[tab], file = tab === "change" ? "change-record.txt" : "patch.yml";
  const copy = el("button", { type: "button", onclick: async () => {
    try { await navigator.clipboard.writeText(text); copy.textContent = "Copied"; } catch { copy.textContent = "Copy was blocked. Use the download."; }
    setTimeout(() => { copy.textContent = "Copy"; }, 2500);
  } }, "Copy");
  const down = el("button", { type: "button", onclick: () => {
    const a = el("a", { href: URL.createObjectURL(new Blob([text], { type: "text/plain" })), download: file });
    a.click(); URL.revokeObjectURL(a.href);
  } }, `Download ${file}`);
  box.replaceChildren(el("p", { class: "next" }, copy, down), el("pre", { class: tab === "change" ? "wrap" : "", tabindex: 0 }, text));
}

function inputs() {
  $("inputs").replaceChildren(...INPUTS.map(([k, name, how, rows]) => {
    const area = el("textarea", { id: "in-" + k, rows, spellcheck: "false" });
    area.value = q[k];
    const file = el("input", { type: "file", "aria-label": `Load a file into ${name}`, onchange: async () => { if (file.files[0]) area.value = await file.files[0].text(); file.value = ""; } });
    return el("div", { class: "input" }, el("label", { for: "in-" + k }, name), el("div", { class: "hint" }, k === "inventory" || k === "scan" ? how : el("code", {}, how)), area, file);
  }));
}
function draw() {
  summary(); fields(); waves(); hosts(); papers();
  $("undo-after").disabled = !q.after.length;
}

async function begin(fresh) {
  try {
    sample = sample || await call("api/sample");
  } catch {
    fault("The server cannot be reached.", () => begin(fresh));
    return;
  }
  const { steps, ...start } = sample;
  let kept = null;
  if (!fresh) { try { kept = JSON.parse(localStorage.getItem(KEY)); } catch { /* unreadable: start again */ } }
  q = { ...start, ...kept };
  open = null;
  if (!await refresh() && kept && !plan) { q = { ...start }; await refresh(); }
  inputs();
}

$("reset").onclick = () => { tab = "exceptions"; $("own").hidden = true; $("after-text").value = ""; begin(true).then(() => scrollTo(0, 0)); };
$("own-open").onclick = () => { $("own").hidden = false; $("own").scrollIntoView(); };
$("clear-own").onclick = () => INPUTS.forEach(([k]) => { $("in-" + k).value = ""; });
$("run-own").onclick = async () => {
  const next = Object.fromEntries(INPUTS.map(([k]) => [k, $("in-" + k).value]));
  open = null;
  if (await refresh({ ...q, ...next, decisions: {}, after: [] })) $("summary").scrollIntoView();
};
$("read-after").onclick = async () => {
  const t = $("after-text").value;
  if (!t.trim()) { fault("Paste the output of collect.sh first."); return; }
  if (await change({ after: [...q.after, t] })) { $("after-text").value = ""; $("summary").scrollIntoView(); }
};
$("undo-after").onclick = () => change({ after: q.after.slice(0, -1) });
for (const f of ["today", "start", "next"]) $(f).onchange = (e) => (e.target.value ? change({ [f]: e.target.value }) : fields());
$("hours").onchange = (e) => (Number(e.target.value) >= 1 && Number(e.target.value) <= 72 ? change({ hours: Number(e.target.value) }) : (fault("The window is between 1 and 72 hours."), fields()));
document.querySelectorAll("[data-tab]").forEach((b) => { b.onclick = () => { tab = b.dataset.tab; papers(); }; });
begin(false);
