const NAMES = {
  kube: "Kubernetes: kubectl get node,pod -o json",
  host: "Cloud host: aws ec2 describe-instance-status",
  lease: "Signer lease record",
  status: "/status of two sentries and the standby",
  metrics: "Sentry /metrics",
  chain: "Slashing params and signing info",
  old_state: "Old priv_validator_state.json",
  report: "Standby SEV-SNP report (hex)",
  policy: "Key release policy",
};
const SOURCE = { pod: "kube", host: "host", lease: "lease", height: "status", sync: "status", attestation: "report" };
const WORD = { stop: "Do not start", wait: "Wait", go: "May start" };
const PROVES = { yes: ["Yes", "go"], later: ["Later", "wait"], no: ["No", "stop"] };

const $ = (id) => document.getElementById(id);
const el = (tag, props = {}, ...children) => {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children.filter((c) => c !== null && c !== undefined));
  return node;
};
const count = (n) => Math.round(n).toLocaleString("en-US");
const span = (s) => {
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), r = Math.round(s % 60);
  return h ? `${h} h ${m} min` : m ? `${m} min ${r} s` : `${r} s`;
};
const time = (iso) => iso.slice(11, 19);

let incidents = [];
let bundles = {};
let current = "";
let verdicts = {};
let picked = null;
let turn = 0;
let shown = "kube";
let untouched = "";

async function call(path, body) {
  let r;
  try {
    r = await fetch(path, body && { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  } catch {
    throw new Error("The server did not answer. Try again in a few seconds.");
  }
  if (r.ok) return r.headers.get("content-type").includes("json") ? r.json() : r.text();
  const detail = (await r.json().catch(() => ({}))).detail;
  throw new Error(typeof detail === "string" ? detail : `Request failed (${r.status})`);
}

function fail(e) {
  $("error").textContent = e?.message ?? "";
  $("error").hidden = !e;
}

function drawIncidents() {
  $("incidents").replaceChildren(...incidents.map((i) => {
    const v = verdicts[i.case];
    const b = el("button", { type: "button", onclick: () => open(i.case) },
      el("strong", {}, bundles[i.case]?.validator ?? i.validator), i.title,
      el("small", {}, el("span", { className: `word ${v}` }, WORD[v]), ` · ${i.now.slice(0, 10)}`));
    if (i.case === current) b.setAttribute("aria-current", "true");
    return el("li", {}, b);
  }));
}

function drawVerdict(d) {
  const n = d.network, b = d.budget, box = $("stakes");
  $("verdict").className = d.verdict;
  const seen = n ? (n.halted ? `The chain has stood still for ${span(n.quiet_s)}.`
    : `No signature for ${count(n.tip - n.last_signed)} blocks, ${span((n.tip - n.last_signed) * n.block_s)}.`) : "";
  const stake = (title, big, small) => el("div", {}, el("span", {}, title), el("b", {}, big), el("span", {}, small));
  box.replaceChildren();
  $("verdict").replaceChildren(
    el("p", { className: "ask" }, `${d.validator} at ${time(d.now)} UTC. ${seen}`),
    el("p", { className: `headline ${d.verdict}` }, d.headline),
    el("p", { className: "reason" }, d.reason));
  if (d.cost && n) {
    box.append(el("div", { className: "stakes" },
      stake("If two copies sign", `${count(d.cost.double_sign)} tokens`, "and the key is tombstoned for good"),
      stake("If it is jailed for downtime", `${count(d.cost.downtime)} tokens`, "and it can return after the jail time"),
      stake("Voting power online without it", n.online_pct, n.needs_this_validator
        ? "not above two thirds: no blocks without this vote" : "above two thirds: the chain keeps going")));
  }
  box.hidden = !box.children.length && !b;
  if (!b) return;
  if (b.left === null || !b.jail_at) {
    box.append(el("p", { className: "budget ends" }, b.note || "The jail deadline is years away."));
    return;
  }
  const used = b.missed_by_safe_at;
  const bar = el("div", { className: "track" });
  if (used !== null) bar.append(el("i", { style: `width:${Math.min(100, (100 * used) / Math.max(1, b.left))}%` }));
  box.append(el("div", { className: "budget" },
    el("strong", {}, `Time to wait: ${count(b.left)} more blocks until the downtime jail`), bar,
    el("div", { className: "ends" },
      el("span", {}, used !== null ? `Waiting until ${time(d.safe_at)} uses ${count(used)} blocks`
        : d.fenced_at ? "The old signer is silent, nothing to wait for" : "No end in sight yet: nothing makes the old signer stop"),
      el("span", {}, `Jail at ${time(b.jail_at)} UTC`))));
}

function drawSteps(d) {
  const start = d.verdict === "go" ? el("li", {}, el("button", { type: "button", className: "primary", onclick: async () => {
    await writeScript();
    $("takeover").scrollIntoView({ behavior: "smooth" });
  } }, "Write the takeover script"), el("div", {}, el("p", {}, "The start as a shell script, further down this page."))) : "";
  $("steps").replaceChildren(start, ...d.next.map((s, i) => el("li", {},
    el("button", { type: "button", className: i === 0 && s.action !== "minute" ? "primary" : "", onclick: (e) => act(s.action, e.target) }, s.label),
    el("div", {}, el("p", {}, s.why), s.command ? el("code", {}, s.command) : null))));
  if (!d.next.length) $("steps").append(el("li", {}, "Nothing helps this key."));
}

function drawChecks(d) {
  const head = el("tr", {}, ...["Source", "What it says", "Proven?", "Why", ""].map((t) => el("th", { scope: "col" }, t)));
  const rows = d.checks.map((c) => el("tr", {},
    el("th", { scope: "row" }, c.label, " ", el("small", { className: "hint" }, c.group)),
    el("td", {}, el("span", { className: "mono" }, c.says)),
    el("td", { className: "proven" }, el("span", { className: `word ${PROVES[c.state][1]}` }, PROVES[c.state][0])),
    el("td", {}, c.why),
    el("td", {}, el("button", { type: "button", ariaLabel: `Open evidence: ${c.label}`, onclick: () => {
      $("which").value = SOURCE[c.id];
      switchArtefact();
      $("evidence").scrollIntoView({ behavior: "smooth" });
    } }, "Open"))));
  $("checks").replaceChildren(el("div", { className: "scroll" }, el("table", {}, el("thead", {}, head), el("tbody", {}, ...rows))));
}

function drawExample(row) {
  if (!row?.example) return $("example").replaceChildren();
  const x = row.example;
  $("example").replaceChildren(
    el("h2", {}, `How it goes wrong: ${row.label}`),
    el("ol", { className: "story" }, ...x.story.map((s) => el("li", {}, el("span", { className: "mono" }, s.at), el("span", {}, s.text)))),
    el("div", { className: "votes" }, ...x.votes.map((v) => el("div", { className: "vote" },
      el("p", {}, el("strong", {}, `${v.by}: ${v.type} for ${v.block}`)),
      el("p", { className: "mono" }, v.signed_text),
      el("p", { className: "mono sig" }, `Ed25519 ${v.signature}`)))),
    el("p", { className: "hint" }, "Same height, same round, same step, two answers. Both signatures are valid for the public key ",
      el("code", {}, `${x.public_key.slice(0, 16)}…`), ". Anyone who holds both can report them."));
}

function drawRehearsal(r, now) {
  const starts = r.axis === "standby starts";
  $("rehearsal-hint").textContent = `Each plan is tried at ${r.rows[0].total} moments on a small simulated chain, with the first proposal on time and late. ` +
    (starts ? "Each square is one moment at which the standby starts." : "Each square is one moment at which the old host comes back, with its clock as slow as allowed.");
  const later = new Date(Date.parse(now) + (r.rows[0].total - 1) * r.step_s * 1000).toISOString();
  const rows = r.rows.map((p) => {
    const result = p.bad ? `Double sign at ${p.bad} of ${p.total}` : p.halted ? `Still halted at ${p.halted} of ${p.total}` : "No double sign";
    const cells = el("span", { className: "cells" }, ...p.cells.map((c) => el("i", { className: c })));
    const b = el("button", { type: "button", className: "plan", disabled: !p.example, onclick: () => { picked = p.id; drawRehearsal(r, now); } },
      el("span", {}, p.label, p.gate ? el("em", {}, "What this gate asks for") : null), cells,
      el("span", { className: `word ${p.bad ? "stop" : p.halted ? "wait" : "go"}` }, result));
    if (p.example) b.setAttribute("aria-pressed", String(p.id === picked));
    return b;
  });
  $("rehearsal").replaceChildren(
    el("div", { className: "scroll" }, el("div", { className: "plans" }, ...rows,
      el("div", { className: "axis" }, el("span", {}, starts ? "Standby starts at" : "Old host comes back at"),
        el("div", {}, el("span", {}, time(now)), el("span", {}, time(later)))))),
    el("p", { className: "key" }, el("span", {}, el("i", { className: "double" }), "two different votes signed"),
      el("span", {}, el("i", { className: "halted" }), "no block is ever made"), el("span", {}, el("i"), "clean"),
      r.rows.some((p) => p.example) ? el("span", {}, "Press a red plan to see the two votes.") : null));
  drawExample(r.rows.find((p) => p.id === picked));
}

function showArtefact() {
  shown = $("which").value;
  const b = bundles[current], a = b.artefacts[shown] ?? { captured_at: b.now, text: "" };
  $("validator").value = b.validator;
  $("now").value = b.now;
  $("captured").value = a.captured_at;
  $("text").value = a.text;
  untouched = typed();
}

const answerNow = () => `The answer is now: ${document.querySelector(".headline").textContent}.`;
const typed = () => JSON.stringify(["validator", "now", "captured", "text"].map((id) => $(id).value));

async function readTyped() {
  const next = structuredClone(bundles[current]), which = shown;
  const edited = { captured_at: $("captured").value.trim(), text: $("text").value };
  next.validator = $("validator").value.trim();
  next.now = $("now").value.trim();
  next.artefacts[which] = edited;
  const kept = [next.validator, next.now];
  if (await change(next)) return true;
  $("which").value = shown = which;
  [$("validator").value, $("now").value] = kept;
  $("captured").value = edited.captured_at;
  $("text").value = edited.text;
  return false;
}

// An edit is read before another artefact is shown, so it cannot get lost on the way.
async function switchArtefact() {
  const to = $("which").value;
  if (typed() === untouched) return showArtefact();
  if (await readTyped()) {
    $("which").value = to;
    showArtefact();
    $("applied").textContent = `Your edit is read. ${answerNow()}`;
  }
}

async function refresh() {
  const mine = ++turn, bundle = bundles[current];
  $("script-out").replaceChildren();
  $("applied").textContent = "";
  showArtefact();
  const d = await call("/api/decide", bundle);
  if (mine !== turn) return;
  verdicts[current] = d.verdict;
  drawIncidents();
  drawVerdict(d);
  drawSteps(d);
  drawChecks(d);
  // The last rehearsal belongs to other evidence and must not stand under this verdict.
  $("rehearsal-hint").textContent = "Running every plan…";
  $("rehearsal").replaceChildren();
  $("example").replaceChildren();
  try {
    const r = await call("/api/rehearse", bundle);
    if (mine === turn) drawRehearsal(r, bundle.now);
  } catch (e) {
    if (mine !== turn) return;
    $("rehearsal-hint").textContent = e.message;
  }
}

async function change(next) {
  const before = bundles[current];
  bundles[current] = next;
  try {
    await refresh();
    fail(null);
    return true;
  } catch (e) {
    bundles[current] = before;
    fail(e);
    return false;
  }
}

async function act(action, button) {
  button.disabled = true;
  const sent = bundles[current];
  try {
    const next = await call(`/api/act/${action}`, sent);
    if (bundles[current] === sent) await change(next);
  } catch (e) {
    fail(e);
  } finally {
    button.disabled = false;
  }
}

async function open(key) {
  try {
    bundles[key] ??= await call(`/api/incidents/${key}`);
    current = key;
    picked = null;
    if (location.hash !== `#${key}`) history.pushState(null, "", `#${key}`);
    await refresh();
    fail(null);
  } catch (e) {
    fail(e);
  }
}

async function reset() {
  try {
    incidents = await call("/api/incidents");
    bundles = {};
    verdicts = Object.fromEntries(incidents.map((i) => [i.case, i.verdict]));
    const wanted = current || location.hash.slice(1);
    const key = incidents.some((i) => i.case === wanted) ? wanted : incidents[0].case;
    history.replaceState(null, "", `#${key}`);
    await open(key);
  } catch (e) {
    fail(e);
  }
}

$("which").append(...Object.entries(NAMES).map(([value, text]) => el("option", { value }, text)));
$("which").addEventListener("change", switchArtefact);
$("reset").addEventListener("click", reset);
$("apply").addEventListener("click", async () => {
  if (await readTyped()) $("applied").textContent = `Read. ${answerNow()}`;
});
$("download").addEventListener("click", () => {
  const url = URL.createObjectURL(new Blob([JSON.stringify(bundles[current], null, 2)], { type: "application/json" }));
  el("a", { href: url, download: `${bundles[current].validator}-evidence.json` }).click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
});
$("load").addEventListener("change", async (e) => {
  const file = e.target.files[0];
  e.target.value = "";
  if (!file) return;
  try {
    const loaded = JSON.parse(await file.text());
    if (!loaded?.artefacts || typeof loaded.artefacts !== "object") throw new Error("no artefacts in it");
    if (await change(loaded)) $("applied").textContent = `${file.name} is read. ${answerNow()}`;
  } catch (err) {
    fail(new Error(`${file.name} is not an evidence file: ${err.message}`));
  }
});
async function writeScript() {
  const mine = turn;
  let out;
  try {
    out = el("pre", { tabIndex: 0 }, await call("/api/script", bundles[current]));
  } catch (e) {
    out = el("p", { className: "refused" }, e.message);
  }
  if (mine === turn) $("script-out").replaceChildren(out);
}
$("script").addEventListener("click", writeScript);
addEventListener("popstate", () => {
  const key = location.hash.slice(1);
  if (key !== current && incidents.some((i) => i.case === key)) open(key);
});
await reset();
