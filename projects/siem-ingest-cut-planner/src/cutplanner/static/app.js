const NAMES = { rules: "Detection rules (Sigma with tests)", sources: "Contract and log sources", cuts: "Candidate filters" };
const STATUS = { lost: "STOPS FIRING", noisy: "TURNS NOISY", unproven: "NOT PROVEN", failing: "ALREADY BROKEN", holds: "STILL FIRES" };
const ORDER = ["lost", "noisy", "unproven", "failing", "holds"];
const HEAD = { blocked: "Do not apply: it breaks a retention rule", short: "This cut does not reach the tier",
  signoff: "Needs a named risk owner: detection is given up", clear: "Clear to apply: every tested detection still fires" };

const $ = (id) => document.getElementById(id);
const fmt = (n) => Math.round(n).toLocaleString("en-US");
const usd = (n) => (n < 0 ? "-$" : "$") + fmt(Math.abs(n));
let state, latest, sample, sequence = 0;

function h(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (k === "onclick" || k === "onchange") node[k] = v;
    else if (v !== false && v != null) node.setAttribute(k, v === true ? "" : v);
  }
  node.append(...children.filter((c) => c != null && c !== false));
  return node;
}

function payload() {
  return { ...(state.files || {}), selected: state.selected, tier: state.tier, growth_pct: state.growth };
}

async function call(path) {
  const response = await fetch(path, { method: "POST", headers: { "content-type": "application/json" },
    body: JSON.stringify(payload()) });
  const data = await response.json().catch(() => ({ error: `The server answered ${response.status}` }));
  if (!response.ok) throw new Error(data.error || `The server answered ${response.status}`);
  return data;
}

async function refresh() {
  const mine = ++sequence;
  busy(true);
  try {
    const data = await call(state.mode === "plan" ? "/api/plan" : "/api/review");
    if (mine !== sequence) return;
    latest = data;
    state.selected = data.result.selected;
    state.tier = data.tier;
    state.growth = data.growth_pct;
    $("error").hidden = true;
    $("record").hidden = true;
    render(data);
  } catch (e) {
    if (mine !== sequence) return;
    $("error").textContent = `${e.message}. The figures below are from the last run that worked.`;
    $("error").hidden = false;
  } finally {
    if (mine === sequence) busy(false);
  }
}

function busy(on) {
  for (const id of ["plan", "table", "write", "replay"]) $(id).disabled = on;
}

function render(data) {
  const { result, verdict, money } = data;
  $("renewal").textContent = `Commit tier to sign (GB/day). Renewal in ${data.renews_in_days} days, ` +
    `today on ${fmt(data.current_tier)}`;
  $("tiers").replaceChildren(...data.tiers.map((t) => h("button", {
    "aria-pressed": String(t.gb === data.tier), title: `${usd(t.usd)} a year`,
    onclick: () => { state.tier = t.gb; refresh(); } }, fmt(t.gb))));
  if (document.activeElement !== $("growth")) $("growth").value = data.growth_pct;

  const who = state.mode === "plan" ? "Planned cut" : state.mode === "table" ? "The cut on the table" : "Your selection";
  const box = $("verdict");
  box.className = `verdict ${verdict.state}`;
  const notes = [`${who} brings ${fmt(result.gb_before)} GB/day to ${fmt(result.gb_per_day)}; ` +
    `the ${fmt(data.tier)} tier with ${data.growth_pct}% growth needs ${fmt(data.target_gb)} or less.`];
  if (verdict.reasons.length) notes.push(`Problems: ${verdict.reasons.join("; ")}.`);
  if (data.plan) notes.push(planNote(data));
  box.replaceChildren(h("strong", {}, HEAD[verdict.state]), ...notes.map((n) => h("div", {}, n)));

  const tested = result.rules.length;
  const held = result.rules.filter((r) => r.status === "holds").length;
  const stat = (value, label) => h("div", { class: "stat" }, h("b", {}, value), h("span", {}, label));
  $("stats").replaceChildren(
    stat(`${fmt(result.gb_per_day)} GB/day`, `indexed after the cut, target ${fmt(data.target_gb)}`),
    stat(usd(money.saving_usd), verdict.reaches_target
      ? `saved a year if you sign ${fmt(data.tier)} (archive ${usd(money.archive_usd)} included)`
      : `not available yet: this volume does not fit the ${fmt(data.tier)} tier`),
    stat(`${held} of ${tested}`, "detections proven to still fire"),
    stat(String(result.techniques_dark.length), "ATT&CK techniques left with no working detection" +
      (result.techniques_dark.length ? `: ${result.techniques_dark.join(", ")}` : "")));

  const open = new Set([...document.querySelectorAll("#rules details[open]")].map((d) => d.dataset.title));
  const sorted = [...result.rules].sort((a, b) => ORDER.indexOf(a.status) - ORDER.indexOf(b.status) || b.weight - a.weight);
  $("rules").replaceChildren(...sorted.map((r) => ruleCard(r, data, open.has(r.title))));

  const chosen = new Set(result.selected);
  $("cuts").replaceChildren(...data.cuts.map((c) => h("tr", {},
    h("td", {}, h("input", { type: "checkbox", checked: chosen.has(c.id), "aria-label": c.title,
      onchange: (e) => toggle(c.id, e.target.checked) })),
    h("td", {}, c.title, h("div", { class: "meta" }, `${c.source} · ${c.action}`)),
    h("td", { class: "num" }, fmt(c.saves_gb)),
    h("td", { class: "meta" }, [c.retention ? "retention rule" : null, ...c.blinds,
      ...c.not_cleared.map((n) => `${n} (no test)`)].filter(Boolean).join("; ") || "nothing"))));
  $("sources").replaceChildren(...result.sources.map((s) => h("tr", {},
    h("td", {}, s.name, s.retain ? h("div", { class: "meta" }, "records must be kept") : null),
    h("td", { class: "num" }, fmt(s.before)), h("td", { class: "num" }, fmt(s.after)))));
}

function planNote(data) {
  const { plan } = data;
  const floor = plan.lowest_tier_without_loss
    ? `The lowest tier you can sign without losing a tested detection is ${fmt(plan.lowest_tier_without_loss)}`
    : "No tier in the contract can be reached without losing a detection";
  const text = `${floor} (cuts that lose nothing stop at ${fmt(plan.lowest_gb_without_loss)} GB/day).`;
  return plan.met ? `${text} This is the set of filters that reaches the target with the least detection given up.`
    : `${text} Even the deepest allowed cut does not reach this tier.`;
}

function ruleCard(r, data, open) {
  const head = h("summary", {}, h("span", { class: `tag ${r.status}` }, STATUS[r.status]), r.title);
  const meta = `${r.level} · ${r.techniques.join(", ") || "no technique"} · ${r.source}`;
  const body = [h("div", { class: "meta" }, meta)];
  if (r.note) body.push(h("div", {}, r.note));
  if (r.status === "lost" && r.evidence && r.evidence.keep > 0) {
    body.push(h("div", {}, `Chance it still fires on that test: ${(r.probability * 100).toFixed(1)}%.`));
  }
  const e = r.evidence;
  if (e) {
    const names = e.cuts.map((id) => (data.cuts.find((c) => c.id === id) || { title: id }).title);
    const what = e.removed_fields.length ? `removes ${e.removed_fields.join(", ")}`
      : e.keep === 0 ? "takes this event away from the rule" : `keeps this event with probability ${e.keep}`;
    body.push(h("div", {}, `"${names.join('" and "')}" ${what}. Test "${e.test}" has ${e.events_in_test} event(s); one of them:`),
      h("pre", {}, JSON.stringify(e.event, null, 1)));
  }
  return h("details", { class: `rule ${r.status}`, "data-title": r.title, open }, head, ...body);
}

function toggle(id, on) {
  const set = new Set(state.selected);
  on ? set.add(id) : set.delete(id);
  state.selected = [...set];
  state.mode = "custom";
  refresh();
}

function download(name, text) {
  const link = h("a", { href: URL.createObjectURL(new Blob([text], { type: "text/plain" })), download: name });
  link.click();
  URL.revokeObjectURL(link.href);
}

async function writeRecord() {
  const mine = sequence;
  busy(true);
  try {
    const out = await call("/api/record");
    if (mine !== sequence) return;
    $("record-text").textContent = out.record;
    $("config-text").textContent = out.config;
    $("dl-record").onclick = () => download("siem-change-record.md", out.record);
    $("dl-config").onclick = () => download("siem-filters.yml", out.config);
    $("record").hidden = false;
    $("record").scrollIntoView({ behavior: "smooth" });
  } catch (e) {
    $("error").textContent = e.message;
    $("error").hidden = false;
  } finally {
    busy(false);
  }
}

function editors() {
  $("editors").replaceChildren(...Object.entries(NAMES).map(([key, label]) => {
    const area = h("textarea", { id: `text-${key}`, spellcheck: "false", "aria-label": label });
    area.value = sample[key];
    const file = h("input", { type: "file", accept: ".yml,.yaml,.txt", "aria-label": `Load file: ${label}`,
      onchange: async (e) => {
        const picked = e.target.files[0];
        if (picked && picked.size <= 200000) area.value = await picked.text();
        else if (picked) { $("error").textContent = `${picked.name} is larger than 200 KB`; $("error").hidden = false; }
      } });
    return h("div", { class: "editor" }, h("span", { class: "label" }, label), file, area);
  }));
}

function start() {
  state = { files: null, selected: null, tier: null, growth: null, mode: "table" };
  editors();
  refresh();
}

$("plan").onclick = () => { state.mode = "plan"; refresh(); };
$("table").onclick = () => { state.mode = "table"; state.selected = null; refresh(); };
$("write").onclick = writeRecord;
$("reset").onclick = () => { $("files").open = false; scrollTo(0, 0); start(); };
$("growth").onchange = () => {
  const value = Number($("growth").value);
  if ($("growth").value !== "" && value >= 0 && value <= 200) { state.growth = value; refresh(); }
};
$("replay").onclick = () => {
  state = { files: Object.fromEntries(Object.keys(NAMES).map((k) => [k, $(`text-${k}`).value])),
    selected: null, tier: null, growth: null, mode: "table" };
  scrollTo(0, 0);
  refresh();
};

fetch("/api/sample").then((r) => r.json()).then((data) => { sample = data; start(); })
  .catch(() => { $("verdict").textContent = "The server did not answer. Reload the page."; });
