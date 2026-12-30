const $ = (id) => document.getElementById(id);
const el = (tag, props = {}, ...kids) => {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...kids);
  return node;
};
const TUNED = [
  { channel: "board_temp", kind: "above", limit: 45, hold: 5, severity: "critical" },
  { channel: "bus_voltage", kind: "below", limit: 26, hold: 5, severity: "critical" },
  { channel: "board_temp", kind: "rise", limit: 3.5, hold: 5, severity: "warning" },
  { channel: "link_margin", kind: "silent", limit: 20, hold: 0, severity: "warning" },
];
let fleet, rules, result, previous;
let states = {};
const clock = (s) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
const label = (channel) => fleet.channels[channel][0];

function select(options, value, onchange, name) {
  const node = el("select", { ariaLabel: name }, ...options.map(([v, t]) => el("option", { value: v, textContent: t })));
  node.value = value;
  node.onchange = () => onchange(node.value);
  return node;
}

function drawRules() {
  $("rules").replaceChildren(...rules.map((rule, i) => {
    const number = (key, name) => el("label", {}, name, el("input", {
      type: "number", step: "any", value: rule[key],
      oninput: (e) => { rule[key] = e.target.value === "" ? null : Number(e.target.value); },
    }));
    return el("fieldset", {},
      el("legend", { textContent: `Rule ${i + 1}` }),
      select(Object.entries(fleet.channels).map(([k, v]) => [k, v[0]]), rule.channel, (v) => { rule.channel = v; }, "Channel"),
      select(Object.entries(fleet.kinds), rule.kind, (v) => { rule.kind = v; }, "Condition"),
      number("limit", "Limit"),
      number("hold", "Must last (s)"),
      select(fleet.severities.map((s) => [s, s]), rule.severity, (v) => { rule.severity = v; }, "Severity"),
      el("button", { className: "quiet", textContent: "Remove", onclick: () => { rules.splice(i, 1); drawRules(); } }),
    );
  }));
}

async function run() {
  $("error").textContent = "";
  $("run").disabled = true;
  try {
    const response = await fetch("api/run", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ rules }) });
    const body = await response.json();
    if (!response.ok) throw new Error(body.error);
    previous = result && result.score;
    result = body;
    drawScore();
    drawIssues();
    drawCharts();
    $("prom").textContent = body.prometheus;
  } catch (error) {
    $("error").textContent = error.message;
  } finally {
    $("run").disabled = false;
  }
}

function drawScore() {
  const s = result.score;
  const tile = (value, text) => el("div", { className: "tile" }, el("b", { textContent: value }), text);
  $("score").replaceChildren(
    el("div", { className: "tiles" },
      tile(`${s.caught} of ${s.faults.length}`, "planted faults caught"),
      tile(String(s.false_issues), "false issues"),
      tile(String(result.alerts), "alerts, in " + result.issues.length + " issues")),
    el("ul", {}, ...s.faults.map((f) => el("li", { className: f.delay === null ? "bad" : "good", textContent: `${f.unit}: ${f.name}. ${f.delay === null ? "MISSED." : `Alerted ${f.delay} s after onset.`}` }))),
    el("p", { className: "muted", textContent: previous ? `Run before: ${previous.caught} caught, ${previous.false_issues} false.` : "" }),
  );
}

function drawIssues() {
  if (!result.issues.length) return $("issues").replaceChildren(el("p", { textContent: "No rule fired." }));
  $("issues").replaceChildren(...result.issues.map((issue) => {
    const state = states[issue.id] || { status: "open", cause: "" };
    const moved = issue.moved.map((m) => `${label(m.channel)} ${m.silent ? "went silent" : "left its usual band"} at ${clock(m.since)}`);
    const card = el("article", { className: `${issue.severity} ${state.status}` },
      el("h3", { textContent: `${issue.unit} · ${clock(issue.start)} · ${issue.severity} · ${state.status}` }),
      el("p", { textContent: issue.alerts.map((a) => `${label(a.channel)} (rule ${a.rule + 1}) at ${clock(a.start)}`).slice(0, 6).join("; ") + (issue.alerts.length > 6 ? ` and ${issue.alerts.length - 6} more` : "") }),
      el("p", { textContent: moved.length ? `Where to look first: ${moved.join(", then ")}.` : "No lasting change on any channel: probably a glitch." }),
    );
    const set = (status, cause = state.cause) => { states[issue.id] = { status, cause }; drawIssues(); };
    const view = el("button", { className: "quiet", textContent: "Show telemetry", onclick: () => { $("unit").value = issue.unit; drawCharts(); $("chartsBox").scrollIntoView(); } });
    if (state.status === "open") card.append(el("button", { textContent: "Acknowledge", onclick: () => set("acknowledged") }), view);
    else if (state.status === "acknowledged") {
      const cause = el("input", { placeholder: "Cause and what was done", maxLength: 200, ariaLabel: "Cause" });
      const warn = el("p", { className: "bad" });
      card.append(el("label", {}, "Cause", cause), el("button", { textContent: "Resolve", onclick: () => (cause.value.trim() ? set("resolved", cause.value.trim()) : (warn.textContent = "Write the cause before resolving.")) }), view, warn);
    } else card.append(el("p", { textContent: `Cause: ${state.cause}` }), el("button", { className: "quiet", textContent: "Reopen", onclick: () => set("open", "") }), view);
    return card;
  }));
}

function drawCharts() {
  const unit = $("unit").value;
  const svg = (tag, attrs) => {
    const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
    return node;
  };
  $("charts").replaceChildren(...Object.entries(fleet.channels).map(([channel, [name, unitName]]) => {
    const series = fleet.data[unit][channel];
    const values = series.filter((v) => v !== null);
    const low = Math.min(...values), high = Math.max(...values);
    const y = (v) => 96 - ((v - low) / (high - low || 1)) * 92;
    let path = "", gap = true;
    series.forEach((v, t) => {
      if (v === null) gap = true;
      else { path += `${gap ? "M" : "L"}${t} ${y(v).toFixed(1)}`; gap = false; }
    });
    const chart = svg("svg", { viewBox: "0 0 600 100", preserveAspectRatio: "none", role: "img", "aria-label": `${name} on ${unit}` });
    for (const issue of result ? result.issues.filter((i) => i.unit === unit) : [])
      for (const a of issue.alerts.filter((a) => a.channel === channel))
        chart.append(svg("rect", { x: a.start, y: 0, width: Math.max((a.end ?? 600) - a.start, 3), height: 100, class: "mark" }));
    chart.append(svg("path", { d: path }));
    return el("figure", {}, el("figcaption", { textContent: `${name}: ${low} to ${high} ${unitName}` }), chart);
  }));
}

const STEPS = [
  ["rulesBox", "Two simple limits are loaded: temperature and voltage, firing on a single bad sample. Press Next to replay them.", null],
  ["resultBox", "Both limits fire on one-sample glitches (false issues) and neither sees the lost link. Next loads a tuned set and replays.", () => run()],
  ["resultBox", "Now a limit must last 5 s, a rate rule sees the heating early and a silence rule sees the lost link.", async () => { rules = structuredClone(TUNED); drawRules(); await run(); }],
  ["issuesBox", "Alerts on one unit are one issue, with the channels that moved first. Acknowledge one, then resolve it with a cause.", null],
  ["chartsBox", "Red bands show when a rule was firing. Pick a unit to compare.", () => { $("unit").value = "unit-b"; drawCharts(); }],
  ["exportBox", "The rules as a Prometheus rule file. That is the end of the tour.", null],
];
let step = -1;
async function show(next) {
  document.querySelectorAll(".lit").forEach((n) => n.classList.remove("lit"));
  step = next;
  if (step < 0 || step >= STEPS.length) { $("tour").hidden = true; return; }
  const [target, text, action] = STEPS[step];
  if (action) await action();
  $("tour").hidden = false;
  $("tourText").textContent = `Step ${step + 1} of ${STEPS.length}. ${text}`;
  $("tourNext").textContent = step === STEPS.length - 1 ? "Finish" : "Next";
  $(target).classList.add("lit");
  $(target).scrollIntoView();
}

function reset() {
  rules = structuredClone(fleet.rules);
  states = {};
  result = previous = null;
  drawRules();
  drawCharts();
  $("score").textContent = "Press Replay the pass.";
  $("issues").replaceChildren(el("p", { className: "muted", textContent: "Alerts on one unit close together become one issue." }));
  $("prom").textContent = "Replay first.";
  $("error").textContent = "";
}

(async () => {
  fleet = await (await fetch("api/fleet")).json();
  $("unit").append(...Object.keys(fleet.data).map((u) => el("option", { value: u, textContent: u })));
  $("unit").onchange = drawCharts;
  $("run").onclick = run;
  $("add").onclick = () => { rules.push({ channel: "wheel_speed", kind: "above", limit: 3200, hold: 5, severity: "warning" }); drawRules(); };
  $("tuned").onclick = () => { rules = structuredClone(TUNED); drawRules(); };
  $("reset").onclick = () => { show(-1); reset(); };
  $("tourStart").onclick = () => { reset(); show(0); };
  $("tourNext").onclick = () => show(step + 1);
  $("tourEnd").onclick = () => show(-1);
  reset();
})();
