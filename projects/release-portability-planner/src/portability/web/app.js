const $ = (id) => document.getElementById(id);
const KEEP = "release-portability-planner";
const SHORT = { image: "registry", storage: "storage class", shared: "shared disk", ingress: "ingress class", lb: "load balancer", crd: "monitoring rule", security: "pod security", egress: "outside calls", region: "region", api: "API version", sidecar: "sidecar", node: "machine type", identity: "cloud identity" };
const STATE = { today: "Installs today", opens: "Opens with this plan", later: "Not in these days", decision: "Needs a decision", none: "No known fix" };
let input = null, plan = null, site = null, problem = null, asked = 0, offline = false, justApproved = "";

function el(tag, attrs, ...kids) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
    else if (k === "class") node.className = v;
    else if (k in node && !k.includes("-")) node[k] = v;
    else node.setAttribute(k, v);
  }
  node.append(...kids.flat().filter((x) => x !== null && x !== undefined && x !== false));
  return node;
}
const button = (text, go, cls = "") => el("button", { type: "button", class: cls, onclick: go }, text);
const count = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;
const names = (list) => list.length < 2 ? list.join("") : `${list.slice(0, -1).join(", ")} and ${list.at(-1)}`;
const money = (k) => `$${k.toLocaleString("en-US")}k`;
/** Jump there at once: a smooth scroll over a long page can end in the wrong place. */
const show = (node, block = "nearest") => node.scrollIntoView({ block });
const errors = (box, list) => { box.hidden = !list.length; box.replaceChildren(...list.map((x) => el("li", {}, x))); if (list.length) show(box); };
const table = (id, heads, rows) => $(id).replaceChildren(el("thead", {}, el("tr", {}, heads.map((x) => el("th", {}, x)))), el("tbody", {}, rows));
const remember = () => { try { localStorage.setItem(KEEP, JSON.stringify(input)); } catch { /* private window: nothing is remembered */ } };

class Refused extends Error { constructor(list, offline = false) { super(list[0]); this.list = list; this.offline = offline; } }

async function call(path, body) {
  let res;
  try {
    res = await fetch(`api/${path}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body), signal: AbortSignal.timeout(45000) });
  } catch { throw new Refused(["The server did not answer. Your input is still here. Try again."], true); }
  if (res.ok) return res;
  throw new Refused((await res.json().catch(() => ({}))).errors || [`The server refused this (${res.status}).`]);
}

/** Plan with `next`; it becomes the current input only when the server accepts it. */
async function replan(next, box = $("errors")) {
  const mine = ++asked;
  try {
    const got = await (await call("plan", next)).json();
    if (mine !== asked) return false;
    input = next; plan = got;
    errors($("errors"), got.dropped); errors($("ownerrors"), []); $("answer").classList.remove("dim");
    remember(); draw();
    return true;
  } catch (e) {
    if (!(e instanceof Refused)) throw e;
    offline = e.offline;
    if (mine === asked) { errors(box, [...e.list, plan ? "The plan on this page is still the one from before." : null].filter(Boolean)); if (box === $("errors")) $("answer").classList.add("dim"); }
    return false;
  }
}

function chips(s) {
  const asking = new Set(s.findings.filter((f) => f.way === "decision" || f.way === "none").map((f) => f.kind));
  return s.kinds.map((k) => el("span", { class: `chip ${asking.has(k) ? "ask" : s.missing.includes(k) ? "left" : "done"}` }, SHORT[k]));
}

function drawTop() {
  const total = plan.sites.length, open = plan.opened.length, today = plan.sites.filter((s) => s.state === "today").length;
  $("question").textContent = `One release, ${count(total, "site")}, ${count(plan.days, "engineer day")}. What do we fix first?`;
  $("answer").textContent = open === total && today === total ? "Nothing. The release installs at every site today."
    : plan.chosen.length ? `Do these ${count(plan.chosen.length, "item")} in ${count(plan.days_used, "day")}. The release then installs at ${open} of ${total} sites instead of ${today}.`
    : `No site opens in ${count(plan.days, "day")}. The release installs at ${today} of ${total} sites.`;
  const c = plan.common_first;
  $("compare").textContent = !plan.chosen.length ? "" : c.value < plan.value
    ? `Starting with the most common blockers would spend ${count(c.days, "day")} and reach ${c.opened.length} sites: ${money(c.value)} of contracts a year instead of ${money(plan.value)}.`
    : `With these days, starting with the most common blockers reaches the same ${money(plan.value)} of contracts a year, for ${count(c.days, "day")}.`;
}

function drawNext() {
  const undecided = plan.sites.filter((s) => s.state === "decision").sort((a, b) => b.value - a.value)[0];
  const more = plan.next;
  const gain = more ? more.value - plan.value : 0;
  const box = $("next");
  box.hidden = false;
  const done = justApproved ? el("span", { class: "ok" }, `Approved for ${justApproved}.`) : null;
  const fill = (...kids) => box.replaceChildren(...(done ? [done] : []), ...kids);
  justApproved = "";
  if (undecided && undecided.value >= gain) {
    const kinds = [...new Set(undecided.findings.filter((f) => f.way === "decision").map((f) => SHORT[f.kind]))];
    fill(el("b", {}, "Next step"), el("span", {}, `${undecided.name} (${money(undecided.value)}) cannot be planned until somebody decides about: ${names(kinds)}.`), button(`Open the decision`, () => { choose(undecided.name, true); }, "main"));
  } else if (more) {
    fill(el("b", {}, "Next step"), el("span", {}, `${more.days} days in all would also open ${names(more.opens)}, worth ${money(gain)} a year.`), button("Plan with these days", () => replan({ ...input, days: more.days }), "main"));
  } else if (plan.opened.length > 0) {
    fill(el("b", {}, "Next step"), el("span", {}, "Every site that can open is in the plan."), button("Download overlays", download, "main"));
  } else box.hidden = true;
}

function drawSites() {
  const td = (h, cls, ...kids) => el("td", { "data-h": h, class: cls }, ...kids);
  table("sites", ["State", "Site", "Contract a year", "Blockers", ""], plan.sites.map((s) => el("tr", { class: site === s.name ? "picked" : "" },
    td("State", "", el("span", { class: `state s-${s.state}` }, STATE[s.state])),
    td("Site", "site", el("div", {}, el("b", {}, s.name), el("small", {}, `${s.platform}${s.platform ? ", " : ""}Kubernetes ${s.kubernetes}`))),
    td("Contract", "n", money(s.value)), td("Blockers", "", el("div", {}, s.kinds.length ? chips(s) : "none")),
    td("", "n", button(s.findings.length ? `Show ${count(s.findings.length, "problem")}` : "Show site", () => choose(s.name))))));
}

function drawWork() {
  const td = (h, cls, ...kids) => el("td", { "data-h": h, class: cls }, ...kids);
  table("work", ["In the plan", "Work", "Days", "Sites it blocks", "Sites that open with it"], plan.work.map((w) => {
    const days = el("input", { type: "number", min: 0, max: 1000, step: 0.5, value: w.days, required: true, "aria-label": `Days for: ${w.title}`,
      onchange: () => days.reportValidity() && replan({ ...input, costs: { ...input.costs, [w.kind]: Number(days.value) } }) });
    return el("tr", {}, td("In the plan", "", w.chosen ? el("span", { class: "chip done" }, "yes") : "no"),
      td("Work", "site", el("div", {}, el("b", {}, w.title), el("small", {}, SHORT[w.kind]))), td("Days", "n", days), td("Blocks", "n", count(w.blocks, "site")),
      td("Opens", "", w.serves.join(", ") || (w.chosen ? "" : "none in this plan")));
  }));
}

const WAY = { routine: "Routine patch", none: "No known fix. Needs a change in the software." };

function drawSite() {
  const s = plan.sites.find((x) => x.name === site), box = $("siteview");
  box.hidden = !s;
  if (!s) return;
  const td = (h, ...kids) => el("td", { "data-h": h }, ...kids);
  const how = (f) => f.way === "decision" ? button("Decide", () => decide(f))
    : f.way === "approved" ? el("div", {}, "Approved patch ", button("Withdraw approval", () => replan({ ...input, approvals: input.approvals.filter((a) => !(a.site === s.name && a.finding === f.key)) }))) : el("div", {}, WAY[f.way], f.confirm ? el("small", {}, f.confirm) : null);
  const ready = s.state === "opens" || s.state === "today";
  const text = el("pre", { hidden: true, tabIndex: 0 });
  const overlay = button("Show this site's overlay", async () => {
    try { const got = await (await call("overlay-text", { ...input, site: s.name })).json(); text.textContent = `# ${got.path}\n${got.text}`; text.hidden = false; } catch (e) { if (!(e instanceof Refused)) throw e; errors($("errors"), e.list); }
  });
  box.replaceChildren(el("h2", {}, `${s.name}: ${count(s.findings.length, "problem")}`),
    el("p", { class: "note" }, ready && s.findings.length ? `After ${count(s.patches, "patch").replace("patchs", "patches")} the same checks find ${s.left_after} problems. They read the files and start nothing, so the notes under Fix are for a person at the site.` : s.missing.length && s.state === "later" ? `Still missing from the plan: ${names(s.missing.map((k) => SHORT[k]))}.` : ""),
    s.findings.length ? el("div", { class: "scroll" }, el("table", { class: "cards" }, el("thead", {}, el("tr", {}, ["Resource", "What goes wrong", "Where", "Fix"].map((x) => el("th", {}, x)))),
      el("tbody", {}, s.findings.map((f) => el("tr", {}, td("Resource", el("div", { class: "res" }, f.resource.split("/").slice(1).join("/"), el("small", {}, f.resource.split("/")[0]), el("small", {}, SHORT[f.kind]))), td("Problem", f.says), td("Where", el("code", {}, f.path || "whole resource")), td("Fix", how(f))))))) : el("p", {}, "This site takes the release as it is."),
    ready ? el("div", { class: "row" }, overlay) : "", text);
}

function choose(name, decision = false) {
  site = name; problem = null; $("patchview").hidden = true;
  drawSites(); drawSite();
  const f = decision && plan.sites.find((s) => s.name === name).findings.find((x) => x.way === "decision");
  if (f) decide(f); else show($("siteview"), "start");
}

function shortcut(f) {
  const target = { kind: f.resource.split("/")[0], name: f.resource.split("/").slice(1).join("/") };
  return [{ target, ops: f.kind === "shared"
    ? [{ op: "remove", path: `${f.path}/persistentVolumeClaim` }, { op: "add", path: `${f.path}/emptyDir`, value: {} }]
    : [{ op: "remove", path: f.path }] }];
}

function decide(f) {
  problem = f;
  const where = site, box = $("patchview");
  const area = el("textarea", { rows: 17, spellcheck: false, id: "patch", "aria-label": "Patch as JSON", placeholder: "Propose a patch, or write one here as JSON." });
  const result = el("div", { "aria-live": "polite" }), author = el("p", { class: "note" }, "A patch can be approved only when all checks pass.");
  let judged = null, by = "";
  const approve = button("Approve this patch", async () => {
    const next = { ...input, approvals: [...input.approvals.filter((a) => !(a.site === where && a.finding === f.key)), { site: where, finding: f.key, patches: judged, by }] };
    justApproved = where;
    if (!await replan(next)) justApproved = "";
    else { box.hidden = true; show(document.querySelector("main"), "start"); }
  }, "main");
  approve.disabled = true;
  const verdict = (got) => {
    approve.disabled = !got.ok;
    result.replaceChildren(el("p", { class: "verdict" }, got.ok ? "All checks pass. The decision is yours." : "Refused. It cannot be approved."),
      el("ul", { class: "checks" }, got.checks.map((c) => el("li", { class: c.ok ? "" : "no" }, c.name, c.says ? `: ${c.says}` : ""))));
    show(result.parentElement);
  };
  const busy = async (work) => {
    const all = [...box.querySelectorAll("button")]; all.forEach((b) => { b.disabled = true; }); judged = null;
    try { await work(); } catch (e) { if (!(e instanceof Refused)) throw e; result.replaceChildren(el("ul", { class: "errors" }, e.list.map((x) => el("li", {}, x)))); }
    finally { all.forEach((b) => { if (b !== approve) b.disabled = false; }); }
  };
  const test = (patches, who, note) => busy(async () => {
    const got = await (await call("judge", { ...input, site: where, finding: f.key, patches })).json();
    judged = patches; by = who; author.textContent = note; verdict(got);
  });
  const propose = button("Propose a patch", () => busy(async () => {
    author.textContent = "Working on it…";
    const got = await (await call("propose", { ...input, site: where, finding: f.key })).json();
    if (!got.patches) { author.textContent = `${got.note} There is no fixed recipe either. Write a patch and check it.`; result.replaceChildren(); return; }
    area.value = JSON.stringify(got.patches, null, 1); judged = got.patches; by = got.by;
    author.textContent = got.source === "model" ? `Written by a language model (${got.by}) and checked by code.` : `Written by a fixed recipe, not by a model. ${got.note}`;
    verdict(got);
  }), "main");
  const check = button("Check this patch", () => {
    if (!area.value.trim()) { result.replaceChildren(el("p", { class: "verdict" }, "There is no patch yet. Propose one or write one.")); return; }
    let patches;
    try { patches = JSON.parse(area.value); } catch { judged = null; approve.disabled = true; result.replaceChildren(el("p", { class: "verdict" }, "This is not valid JSON.")); return; }
    test(patches, "a person", "Written by you and checked by code.");
  });
  const cheat = button("Try a shortcut", () => { const p = shortcut(f); area.value = JSON.stringify(p, null, 1); test(p, "sample shortcut", f.kind === "shared" ? "A sample shortcut: a temporary folder instead of the shared disk." : "A sample shortcut: only delete the setting."); });
  area.addEventListener("input", () => { judged = null; approve.disabled = true; author.textContent = "Changed. Check it again."; result.replaceChildren(); });
  box.replaceChildren(el("div", { class: "panel" }, el("h3", {}, `Decision for ${where}: ${SHORT[f.kind]}`),
    el("p", {}, f.says, " A fix changes what the software does here, so it needs your approval."),
    el("div", { class: "row" }, propose, cheat, check), el("div", { class: "patch" }, el("div", {}, area), el("div", {}, author, result, el("div", { class: "row" }, approve)))));
  box.hidden = false;
  show(box, "start");
}

function draw() {
  $("days").value = input.days;
  drawTop(); drawNext(); drawSites(); drawWork(); drawSite();
  if (problem) { problem = null; $("patchview").hidden = true; }
  $("files").replaceChildren();
  const ready = plan.opened.length;
  $("download").disabled = !ready;
  $("overlaynote").textContent = ready ? `A zip with the release as base, one Kustomize overlay and one Argo CD application for each of the ${count(ready, "site")}, and a change record with every patch you approved. Put your own Git address in the applications. They do not sync by themselves.` : "No site opens, so there is no overlay.";
}

async function download() {
  $("download").disabled = true;
  try {
    const res = await call("overlays", input);
    const link = el("a", { href: URL.createObjectURL(await res.blob()), download: "overlays.zip" });
    link.click(); setTimeout(() => URL.revokeObjectURL(link.href), 5000);
    $("files").replaceChildren(...JSON.parse(res.headers.get("x-files")).map((x) => el("li", {}, x)));
    show($("files"));
  } catch (e) { if (!(e instanceof Refused)) throw e; errors($("errors"), e.list); } finally { $("download").disabled = !plan?.opened.length; }
}

async function begin(fresh) {
  let kept = null;
  try { kept = fresh ? null : JSON.parse(localStorage.getItem(KEEP)); } catch { /* unreadable memory counts as none */ }
  const usable = kept && typeof kept.release === "string" && typeof kept.sites === "string" && Array.isArray(kept.approvals);
  let first = kept;
  if (!usable) {
    try { first = await (await fetch("api/sample")).json(); } catch { $("answer").textContent = "The server did not answer. Press “Reset sample data” to try again."; return; }
  }
  site = null; problem = null; $("patchview").hidden = true;
  $("release").value = first.release; $("sitestext").value = first.sites;
  if (await replan(first) || plan) return;
  // Without an answer the kept input stays. Only input that the server refuses is replaced by the sample.
  if (offline) $("answer").textContent = "The server did not answer. Reload the page to try again.";
  else if (usable) { try { localStorage.removeItem(KEEP); } catch { /* nothing kept */ } await begin(true); }
}

$("budget").addEventListener("submit", (e) => e.preventDefault());
$("days").addEventListener("change", () => $("days").reportValidity() && replan({ ...input, days: Number($("days").value) }));
$("reset").addEventListener("click", () => begin(true));
$("download").addEventListener("click", download);
$("own").addEventListener("click", async () => {
  $("own").disabled = true; site = null;
  const ok = await replan({ ...input, release: $("release").value, sites: $("sitestext").value, approvals: [] }, $("ownerrors"));
  $("own").disabled = false;
  if (ok) show(document.querySelector("main"), "start");
});
begin(false);
