const NAMES = { rules: "Detection rules (Sigma with tests)", sources: "Contract and log sources", cuts: "Candidate filters" };
const STATUS = { lost: "STOPS FIRING", noisy: "TURNS NOISY", unproven: "NOT PROVEN", failing: "ALREADY BROKEN", holds: "STILL FIRES" };
const ORDER = ["lost", "noisy", "unproven", "failing", "holds"];

const $ = (id) => document.getElementById(id);
const fmt = (n) => Math.round(n).toLocaleString("en-US");
const usd = (n) => (n < 0 ? "-$" : "$") + fmt(Math.abs(n));
const some = (n, what) => `${n} ${what}${n === 1 ? "" : "s"}`;
let state, latest, good, sample, sequence = 0;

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
  let response, data;
  try {
    response = await fetch(path, { method: "POST", headers: { "content-type": "application/json" },
      body: JSON.stringify(payload()), signal: AbortSignal.timeout(20000) });
    data = await response.json();
  } catch {
    throw new Error("The server did not answer. Try again in a moment");
  }
  if (!response.ok) throw new Error(data.error || "The server could not work this out");
  return data;
}

async function refresh() {
  const mine = ++sequence;
  busy(true);
  try {
    const data = await call(state.mode === "plan" ? "/api/plan" : "/api/review");
    if (mine !== sequence) return false;
    latest = data;
    state.selected = data.result.selected;
    state.tier = data.tier;
    state.growth = data.growth_pct;
    good = { ...state };
    $("error").hidden = true;
    $("record").hidden = true;
    render(data);
    return true;
  } catch (e) {
    if (mine !== sequence) return false;
    if (latest) {
      state = { ...good };
      render(latest);
      fail(`${e.message}. The page still shows the last result that worked.`);
    } else {
      $("verdict").textContent = "No result yet.";
      fail(`${e.message}, with Reset sample data.`);
    }
    return false;
  } finally {
    if (mine === sequence) busy(false);
  }
}

function fail(text) {
  $("error").textContent = text;
  $("error").hidden = false;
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

  const who = state.mode === "plan" ? "The planned cut" : state.mode === "table" ? "The proposed cut" : "Your selection";
  const box = $("verdict");
  box.className = `verdict ${verdict.state}`;
  const notes = [`${who} brings ${fmt(result.gb_before)} GB/day to ${fmt(result.gb_per_day)}; ` +
    `the ${fmt(data.tier)} tier with ${data.growth_pct}% growth needs ${fmt(data.target_gb)} or less.`];
  if (verdict.reasons.length) notes.push(`Why: ${verdict.reasons.join("; ")}.`);
  if (data.plan) notes.push(planNote(data));
  box.replaceChildren(h("strong", {}, verdict.headline), ...notes.map((n) => h("div", {}, n)));

  const count = (status) => result.rules.filter((r) => r.status === status).length;
  const aside = [[count("failing"), "already broken today"], [count("unproven"), "without a test case"]]
    .filter(([n]) => n).map(([n, what]) => `${n} ${what}`).join(", ");
  const stat = (value, label) => h("div", { class: "stat" }, h("b", {}, value), h("span", {}, label));
  $("stats").replaceChildren(
    stat(`${fmt(result.gb_per_day)} GB/day`, `indexed after the cut, was ${fmt(result.gb_before)}, limit ${fmt(data.target_gb)}`),
    stat(usd(money.saving_usd), verdict.reaches_target
      ? `saved a year if you sign ${fmt(data.tier)}${money.archive_usd ? ` (after ${usd(money.archive_usd)} for the archive)` : ""}`
      : `not available yet: this volume does not fit the ${fmt(data.tier)} tier`),
    stat(`${count("holds")} of ${result.rules.length}`, `detections proven to still fire${aside ? ` (${aside})` : ""}`),
    stat(String(result.techniques_dark.length), "ATT&CK techniques left with no working detection" +
      (result.techniques_dark.length ? `: ${result.techniques_dark.join(", ")}` : "")));

  const open = new Set([...document.querySelectorAll("#rules details[open]")].map((d) => d.dataset.title));
  const sorted = [...result.rules].sort((a, b) => ORDER.indexOf(a.status) - ORDER.indexOf(b.status) || b.weight - a.weight);
  const cards = (list) => list.map((r) => ruleCard(r, data, open.has(r.title)));
  const holds = sorted.filter((r) => r.status === "holds");
  const group = $("holds");
  $("rules").replaceChildren(...cards(sorted.filter((r) => r.status !== "holds")),
    h("details", { id: "holds", open: group ? group.open : matchMedia("(min-width: 901px)").matches },
      h("summary", {}, `${some(holds.length, "detection")} proven to still fire`), ...cards(holds)));

  const chosen = new Set(result.selected);
  $("cuts").replaceChildren(...data.cuts.map((c) => h("tr", {},
    h("td", {}, h("label", { class: "tick" }, h("input", { type: "checkbox", checked: chosen.has(c.id),
      onchange: (e) => toggle(c.id, e.target.checked) }),
      h("span", {}, c.title, h("span", { class: "meta" }, `${c.source} · ${c.action}`)))),
    h("td", { class: "num" }, fmt(c.saves_gb)),
    h("td", { class: "meta" }, [c.retention ? "retention rule" : null, ...c.blinds,
      ...c.not_cleared.map((n) => `${n} (no test, so not proven)`)].filter(Boolean).join("; ") || "nothing"))));
  $("sources").replaceChildren(...result.sources.map((s) => h("tr", {},
    h("td", {}, s.name, s.retain ? h("div", { class: "meta" }, "records must be kept") : null),
    h("td", { class: "num" }, fmt(s.before)), h("td", { class: "num" }, fmt(s.after)))));
}

function planNote(data) {
  const { plan } = data;
  const floor = plan.lowest_tier_without_loss
    ? `The lowest tier you can sign without losing a working detection is ${fmt(plan.lowest_tier_without_loss)}`
    : "No tier in the contract can be reached without losing a detection";
  const text = `${floor}: filters that lose nothing stop at ${fmt(plan.lowest_gb_without_loss)} GB/day.`;
  return plan.met ? text : `${text} Even the deepest allowed cut does not fit this tier.`;
}

function ruleCard(r, data, open) {
  const head = h("summary", {}, h("span", { class: `tag ${r.status}` }, STATUS[r.status]), r.title);
  const meta = `${r.level} · ${r.techniques.join(", ") || "no technique"} · ${r.source}`;
  const body = [h("div", { class: "meta" }, meta)];
  if (r.note) body.push(h("div", {}, r.note));
  const e = r.evidence;
  if (r.status === "lost" && e && e.keep > 0 && e.keep < 1) {
    const chance = r.probability < 0.001 ? "under 0.1%" : `${(r.probability * 100).toFixed(1)}%`;
    body.push(h("div", {}, `${e.needs ? `The rule needs ${e.needs}. ` : ""}On average ${e.expected_events} of the ` +
      `test's ${some(e.events_in_test, "event")} get through, so the chance it still fires is ${chance}.`));
  }
  if (e) {
    const acted = e.cuts.map((id) => data.cuts.find((c) => c.id === id));
    const names = acted.map((c) => c.title);
    const what = e.removed_fields.length ? `removes ${e.removed_fields.join(", ")}`
      : e.keep === 0 ? (acted.at(-1).action === "archive" ? "sends this event to the archive, where no rule runs" : "drops this event") : `keeps 1 in ${Math.round(1 / e.keep)} events like this one`;
    body.push(h("div", {}, `"${names.join('" and "')}" ${what}. ` +
      (e.events_in_test === 1 ? "The test event:" : `One of the ${e.events_in_test} test events:`)),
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
  setTimeout(() => URL.revokeObjectURL(link.href), 10000);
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
    $("error").hidden = true;
  } catch (e) {
    if (mine === sequence) fail(`${e.message}. No change record was written.`);
  } finally {
    if (mine === sequence) busy(false);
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
        else if (picked) fail(`${picked.name} is larger than 200 KB. It was not loaded.`);
        e.target.value = "";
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
  else fail("Volume growth must be a number from 0 to 200. The page still shows the last result that worked.");
};
$("replay").onclick = async () => {
  state = { files: Object.fromEntries(Object.keys(NAMES).map((k) => [k, $(`text-${k}`).value])),
    selected: null, tier: null, growth: null, mode: "table" };
  if (await refresh()) scrollTo(0, 0);
};

fetch("/api/sample").then((r) => r.json()).then((data) => { sample = data; start(); })
  .catch(() => { $("verdict").textContent = "The server did not answer. Reload the page."; });
