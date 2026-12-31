"use strict";
const $ = (id) => document.getElementById(id);
const fresh = () => ({ release: "2.5.0", changed: null, deviations: [], at_window: false, steps: 0 });
let choice = fresh(), result = null, start = null, turn = 0, tourAt = 0;

function el(tag, attrs, ...kids) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) node.setAttribute(k, v);
  node.append(...kids.filter((k) => k !== null));
  return node;
}

async function post(path, body) {
  const r = await fetch(path, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  if (!r.ok) throw new Error((await r.json().catch(() => ({}))).error || "The server did not answer. Try again.");
  return r;
}

async function apply(next) {
  const mine = ++turn;
  $("error").textContent = "";
  try {
    const got = await (await post("/api/run", next)).json();
    if (mine !== turn) return false;
    choice = next;
    result = got;
    draw();
    return true;
  } catch (e) {
    $("error").textContent = e.message;
    return false;
  }
}

const reload = (release, changed) => apply({ ...fresh(), release, changed: changed || null });

function off(id, isOff) { $(id).classList.toggle("off", isOff); }

function draw() {
  const r = result;
  $("release").value = choice.release;
  $("changed").value = choice.changed || "";
  $("note").textContent = start.releases.find((x) => x.id === choice.release).note + " The cluster runs " + r.installed + " now.";
  const tone = { refused: "bad", stopped: "bad", "rolled back": "bad", waiting: "warn", ready: "good", installed: "good" }[r.decision];
  $("verdict").className = "card " + tone;
  $("decision").textContent = r.decision;
  $("why").textContent = r.why;
  $("signature").textContent = r.signature.text;
  $("signature").className = r.signature.ok ? "good" : "bad";
  off("s-pins", !r.pins);
  $("pins").replaceChildren(...(r.pins || []).map((p) => el("div", { class: "item" }, el("span", { class: "tag " + (p.ok ? "good" : "bad") }, p.ok ? "pinned" : "refused"), " " + p.workload + (p.problem ? ": " + p.problem : ""), el("br"), el("code", {}, p.image))));
  if (!r.pins) $("pins").textContent = "Not checked: the bundle was refused at step 1.";
  drawFindings(r);
  const w = r.window;
  off("s-window", !w);
  $("window").textContent = w ? `Allowed: ${w.rule}. Demo clock: ${when(w.now)}. ` + (w.open ? "The window is open." : `The next window opens ${when(w.opens)}.`) : "Not reached.";
  $("to-window").disabled = !w || w.open;
  drawUpgrade(r.upgrade);
  $("poam").disabled = !r.findings;
}

const when = (iso) => new Date(iso).toLocaleString("en-GB", { timeZone: "UTC", weekday: "short", day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" }) + " UTC";

function drawFindings(r) {
  off("s-findings", !r.findings);
  if (!r.findings) { $("findings").textContent = "Not reached."; return; }
  $("findings").replaceChildren(...r.findings.map((f) => {
    const tone = f.status === "stops the release" ? "bad" : f.overdue ? "warn" : "good";
    const box = el("div", { class: "item" },
      el("span", { class: "tag " + tone }, f.status), " ", el("b", {}, f.id), " " + f.title,
      el("div", { class: "small" }, `${f.component} ${f.version} in ${f.workload}; fixed in ${f.fixed}. Due ${f.due}. ${f.rule}.`));
    if (f.deviation) box.append(el("div", { class: "small warn" }, `Deviation until ${f.deviation.until}, accepted by ${f.deviation.approver}: ${f.deviation.reason}`));
    if (f.status === "stops the release") box.append(deviationForm(f));
    return box;
  }));
}

function deviationForm(f) {
  const reason = el("textarea", { id: "dev-reason-" + f.id, maxlength: "300", rows: "2" });
  const approver = el("input", { id: "dev-by-" + f.id, maxlength: "60", autocomplete: "off" });
  const until = el("input", { id: "dev-until-" + f.id, type: "date", value: "2027-01-14" });
  const button = el("button", { type: "button" }, "Record the deviation");
  button.addEventListener("click", () => apply({ ...choice, deviations: [...choice.deviations, { finding: f.id, reason: reason.value, approver: approver.value, until: until.value }] }));
  return el("details", {}, el("summary", {}, "Let it through with a dated deviation"),
    el("label", { for: reason.id }, "Why (20 characters or more)"), reason,
    el("label", { for: approver.id }, "Who accepts it"), approver,
    el("label", { for: until.id }, "Until (30 days at most, the demo's own limit)"), until, el("p", {}, button));
}

function drawUpgrade(u) {
  off("s-upgrade", !u);
  $("step").disabled = $("all").disabled = !u || u.finished;
  if (!u) { $("log").replaceChildren(); $("cluster").replaceChildren(); $("budget").textContent = "Not reached: the release has to pass steps 1 to 4 first."; return; }
  $("log").replaceChildren(...u.log.map((e) => el("li", { class: e.ok ? "good" : "bad", value: String(e.step) }, e.title + ": " + e.note)));
  $("cluster").replaceChildren(el("table", {}, el("tr", {}, ...["Workload", "Pods", "Running", "Digest"].map((t) => el("th", {}, t))),
    ...u.cluster.map((c) => el("tr", {}, el("td", {}, c.workload), el("td", {}, String(c.pods)), el("td", {}, c.version), el("td", {}, el("code", {}, c.digest.slice(0, 19) + "…"))))));
  const b = u.budget;
  $("budget").textContent = `Error budget: ${b.slo} % over ${b.days} days is ${b.minutes} minutes. This upgrade cost ${b.spent} minutes; ${b.left} are left.`;
}

async function download(path, name) {
  $("error").textContent = "";
  try {
    const url = URL.createObjectURL(await (await post(path, choice)).blob());
    const a = el("a", { href: url, download: name });
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  } catch (e) { $("error").textContent = e.message; }
}

const DEVIATION = { finding: "CVE-2021-44228", reason: "Worker has no inbound route; repaired release 2.5.1 is scheduled.", approver: "A. Sample", until: "2027-01-14" };
const TOUR = [
  ["A release with an old flaw", "Release 2.5.0 is correctly signed and pinned, but it carries a flaw that is past its due date. The gate stops it.", "s-findings", () => reload("2.5.0")],
  ["One changed byte", "Change one byte of values.yaml on the way in. The signature check refuses the bundle and names the file.", "s-signature", () => reload("2.5.0", "values.yaml")],
  ["An unpinned image", "Release 2.5.2 names one image by a tag. A tag can point somewhere else tomorrow, so it is refused.", "s-pins", () => reload("2.5.2")],
  ["A dated deviation", "Let 2.5.0 through with a reason, a name and an end date. The finding stays overdue and goes into the list.", "s-findings", async () => (await reload("2.5.0")) && apply({ ...choice, deviations: [DEVIATION] })],
  ["The change window", "The release has passed, but the customer allows changes only in a window. Move the demo clock there.", "s-window", async () => (await reload("2.5.1")) && apply({ ...choice, at_window: true })],
  ["Upgrade, step by step", "Press Run the next step, or run them all. Each workload is checked before the next one starts.", "s-upgrade", async () => { if (choice.release !== "2.5.1" || !choice.at_window) { await reload("2.5.1"); await apply({ ...choice, at_window: true }); } return apply({ ...choice, steps: 6 }); }],
  ["A bad release rolls back", "Release 2.6.0 passes the gate, but its worker never gets healthy. The cluster goes back to the last good digests.", "s-upgrade", async () => (await reload("2.6.0")) && (await apply({ ...choice, at_window: true })) && apply({ ...choice, steps: 6 })],
  ["Take the proof with you", "Download the POA&M list and the evidence pack from this run. SHA256SUMS.txt lets an assessor check each file.", "s-files", () => true],
];

function tour(i) {
  tourAt = Math.min(Math.max(i, 0), TOUR.length - 1);
  const [title, text, spot] = TOUR[tourAt];
  $("tour-title").textContent = `Tour ${tourAt + 1} of ${TOUR.length}: ${title}`;
  $("tour-text").textContent = text;
  document.querySelectorAll(".spot").forEach((n) => n.classList.remove("spot"));
  $(spot).classList.add("spot");
  $("tour-back").disabled = tourAt === 0;
  $("tour-next").disabled = tourAt === TOUR.length - 1;
  $("tour-do").hidden = tourAt === TOUR.length - 1;
}

async function main() {
  start = await (await fetch("/api/start")).json();
  $("parties").textContent = `From ${start.vendor} to ${start.customer}.`;
  $("key").textContent = start.public_key;
  $("gateday").textContent = start.gate_day;
  $("release").replaceChildren(...start.releases.map((r) => el("option", { value: r.id }, r.label)));
  const rules = start.rules, span = (h) => (h < 24 ? `${h} hours` : h === 24 ? "1 day" : `${h / 24} days`);
  $("rule-text").replaceChildren(
    el("p", {}, el("b", {}, "VDR-TFR-PVR, Rev5 Class D: "), "“" + rules.pvr + "”"),
    el("table", {}, el("tr", {}, ...["PAIN", "LEV + IRV", "LEV + NIRV", "NLEV"].map((t) => el("th", {}, t))), ...rules.table.map((row) => el("tr", {}, el("td", {}, "PAIN-" + row.pain), ...row.hours.map((h) => el("td", {}, span(h)))))),
    el("p", { class: "small" }, "PAIN: potential agency impact rating. LEV: likely exploitable. IRV: internet reachable. NIRV, NLEV: not."),
    el("p", {}, el("b", {}, "VDR-TFR-KEV: "), "“" + rules.kev_rule + "”"),
    el("p", { class: "small" }, "Both rules say SHOULD. Stopping a release over a passed date is this demo's own, stricter choice."),
    el("p", { class: "small" }, el("a", { href: rules.address }, "The FedRAMP rule"), " · ", el("a", { href: rules.notice }, "Notice NTC-0014"), " · ", el("a", { href: rules.kev }, `CISA KEV catalogue (due dates read from version ${rules.kev_version})`)));
  $("release").addEventListener("change", (e) => reload(e.target.value));
  $("changed").addEventListener("change", (e) => reload(choice.release, e.target.value));
  $("to-window").addEventListener("click", () => apply({ ...choice, at_window: true }));
  $("step").addEventListener("click", () => apply({ ...choice, steps: choice.steps + 1 }));
  $("all").addEventListener("click", () => apply({ ...choice, steps: 6 }));
  $("poam").addEventListener("click", () => download("/api/poam.csv", "poam.csv"));
  $("pack").addEventListener("click", () => download("/api/evidence.zip", "evidence-pack.zip"));
  $("tour-do").addEventListener("click", async () => { if (await TOUR[tourAt][3]()) $(TOUR[tourAt][2]).scrollIntoView({ behavior: "smooth", block: "center" }); });
  $("tour-next").addEventListener("click", () => tour(tourAt + 1));
  $("tour-back").addEventListener("click", () => tour(tourAt - 1));
  tour(0);
  await reload("2.5.0");
}

main();
