const $ = (id) => document.getElementById(id);
const SVG = "http://www.w3.org/2000/svg";
let sample, files, checked, result, picked, openRun, tab = "merged", shipAt = null, asked = 0;

function el(tag, props = {}, ...kids) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) key in node ? (node[key] = value) : node.setAttribute(key, value);
  node.append(...kids.filter((k) => k !== null && k !== undefined));
  return node;
}
function draw(tag, props = {}, text) {
  const node = document.createElementNS(SVG, tag);
  for (const [key, value] of Object.entries(props)) node.setAttribute(key, value);
  if (text !== undefined) node.textContent = text;
  return node;
}
// Shop time has no zone, so every value is read and shown as if it were UTC.
const ms = (iso) => Date.parse(iso + "Z");
const iso = (value) => new Date(value).toISOString().slice(0, 19);
const clock = (at) => (typeof at === "number" ? iso(at) : at).slice(11, 16);
const day = (at) => new Date(typeof at === "number" ? at : ms(at))
  .toLocaleDateString("en-GB", { weekday: "short", timeZone: "UTC" });
const when = (at) => `${day(at)} ${clock(at)}`;
function span(s) {
  s = Math.round(s);
  const h = Math.floor(s / 3600), m = Math.floor(s / 60) % 60, r = s % 60;
  return [h && `${h} h`, m && `${m} min`, r && `${r} s`].filter(Boolean).slice(0, 2).join(" ") || "0";
}
const way = (id) => result.ways.find((w) => w.id === id);

async function check({ keep = false } = {}) {
  const turn = ++asked, sent = { ...files };
  $("problem").textContent = $("badinput").textContent = "";
  let answer, body;
  try {
    answer = await fetch("/api/check", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ ...sent, ship_at: shipAt }),
      signal: AbortSignal.timeout(30000),
    });
    body = await answer.json();
  } catch {
    body = { error: "The server did not answer. Your files are still on this page.", down: true };
  }
  if (turn !== asked) return false;
  if (!answer?.ok) {
    $("problem").textContent = $("badinput").textContent = body.error;
    $("verdict").className = "";
    $("verdict").replaceChildren(el("h1", {}, body.down ? "No answer from the server" : "No answer for these files"), el("p", {}, body.error),
      el("p", { className: "soft" }, result ? "The parts below still show the last files that could be read." : ""),
      el("button", { className: "main", type: "button", onclick: () => (body.down ? check({ keep }) : $("editor").scrollIntoView({ block: "center", behavior: "smooth" })) }, body.down ? "Try again" : "Go to the files"));
    return false;
  }
  result = body; checked = sent;
  if (!keep || !way(picked)?.possible) picked = "now";
  if (!result.runs.some((r) => key(r) === openRun)) openRun = null;
  render();
  return true;
}
const key = (r) => `${r.group}[${r.index}]`;

function render() {
  noteEdits();
  $("job").textContent = `${result.job}, ${when(result.now)} shop time`;
  renderVerdict(); renderPicker(); renderChart(); renderStory(); renderWays(); renderPlan(); renderChanges();
  $("editor").value = files[tab];
  for (const button of $("tabs").children) button.setAttribute("aria-selected", button.dataset.file === tab);
  const accept = files.cluster.match(/^\s*max_lost_work:\s*([^\s#]+)/m);
  $("accept").value = accept ? accept[1] : "1h";
  $("shipat").value = (shipAt || result.now).slice(0, 16);
}

function edited() { return checked && Object.keys(files).some((k) => files[k] !== checked[k]); }
function noteEdits() {
  if (edited()) $("problem").textContent = "Edited. The answer above is still for the old text.";
  else $("problem").textContent = "";
}

function renderVerdict() {
  const { level, title, reasons } = result.verdict;
  const buttons = el("div", { className: "row" });
  if (result.fix) {
    buttons.append(el("button", { className: "main", type: "button", onclick: async () => {
      // The fix was made for the text that was checked, so an edit since then is read first.
      if (edited() && !(await check())) return;
      if (!result.fix) return;
      files.merged = result.fix.text; tab = "merged"; await check();
    } }, "Keep controlled parts on cleared nodes"));
  } else if (level === "hold") {
    const best = way(result.recommended);
    buttons.append(el("button", { className: "main", type: "button", onclick: () => { pick(best.id); $("runs").scrollIntoView({ behavior: "smooth" }); } }, `Show: ${best.title}`),
      el("span", {}, `From ${when(best.starts_at)}. ${best.lost ? `${span(best.lost)} runs again` : "Nothing runs again"}, no machine waits${best.idle ? ", if the queue is paused" : ""}.`));
  }
  $("verdict").className = level;
  $("verdict").replaceChildren(
    el("p", { className: "soft" }, `A merge to ${result.job} is ready while ${result.runs.length} simulations are running on the GPU nodes. May it ship?`),
    el("h1", {}, title), el("ul", {}, ...reasons.map((r) => el("li", {}, r))));
  if (result.fix) $("verdict").append(el("p", {}, "The fix adds this to the merged jobspec:"), el("pre", {}, result.fix.line));
  if (buttons.children.length) $("verdict").append(buttons);
  if (result.fix) $("verdict").append(el("p", { className: "soft" }, "This keeps the whole group off the other nodes, parts without export control too. To use those nodes, give controlled parts their own group."));
}

function pick(id) { picked = id; render(); }

function renderPicker() {
  $("picker").replaceChildren(...result.ways.map((w) => {
    const button = el("button", { type: "button", disabled: !w.possible, onclick: () => pick(w.id) }, w.title);
    button.setAttribute("aria-pressed", w.id === picked);
    return button;
  }));
}

function renderChart() {
  const rows = way(picked).runs, runs = result.runs, small = $("chart").clientWidth < 700;
  // On a phone the names go above the bars, so that the whole time span fits the screen.
  const W = small ? Math.max(300, $("chart").clientWidth) : 1120, L = small ? 6 : 190, R = small ? 6 : 16, H = small ? 68 : 46;
  if (!runs.length) return $("chart").replaceChildren(el("p", {}, "The cluster file lists no running simulations."));
  const now = ms(result.now), start = ms(way(picked).starts_at);
  const all = result.ways.flatMap((w) => w.runs);
  const from = Math.min(...runs.map((r) => ms(r.started)), now);
  const to = Math.max(...runs.map((r) => ms(r.needed_by || r.ends)), ...all.map((r) => ms(r.new_end)), start) + 18e5;
  const x = (t) => L + ((t - from) / (to - from)) * (W - L - R);
  const top = 26, strip = top + runs.length * H + (small ? 66 : 34), bottom = strip + 62;
  const svg = draw("svg", { viewBox: `0 0 ${W} ${bottom + 22}`, role: "img", "aria-label": `Timeline of the running simulations for: ${way(picked).title}. The table below has the same numbers.` });
  const defs = draw("defs"), hatch = draw("pattern", { id: "hatch", width: 7, height: 7, patternUnits: "userSpaceOnUse", patternTransform: "rotate(45)" });
  hatch.append(draw("rect", { width: 7, height: 7, fill: "#dc3c3d" }), draw("rect", { width: 2, height: 7, fill: "#f3a9a9" }));
  defs.append(hatch); svg.append(defs);

  const hours = (to - from) / 36e5, every = [1, 2, 3, 6, 12, 24, 48, 96, 240, 720].find((h) => hours / h <= (small ? 5 : 12)) || 8760;
  for (let t = Math.ceil(from / (every * 36e5)) * every * 36e5; t < to; t += every * 36e5) {
    if (small && (x(t) < 30 || x(t) > W - 30)) continue;
    svg.append(draw("line", { x1: x(t), x2: x(t), y1: top, y2: bottom, stroke: "#e3e8ec" }),
      draw("text", { x: x(t), y: 14, "text-anchor": "middle", class: "soft" }, clock(t) === "00:00" || every >= 24 ? when(t) : clock(t)));
  }
  runs.forEach((run, i) => {
    const row = rows.find((r) => key(r) === key(run)), y = top + i * H, mid = y + (small ? 50 : 24);
    const g = draw("g", { class: `run${openRun === key(run) ? " on" : ""}`, tabindex: 0, role: "button", "aria-label": `${run.part}: show the stop` });
    const toggle = () => { openRun = openRun === key(run) ? null : key(run); renderChart(); renderStory(); };
    g.addEventListener("click", toggle);
    g.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); toggle(); $("chart").querySelectorAll("g.run")[i].focus(); } });
    const bar = (a, b, more) => b > a && g.append(draw("rect", { x: x(a), y: mid - 7, width: Math.max(1.5, x(b) - x(a) - 1), height: 14, rx: 2, ...more }));
    const name = run.part.length > 26 ? run.part.slice(0, 25) + "…" : run.part;
    g.append(draw("rect", { class: "hit", x: 0, y: y + 2, width: W, height: H - 4 }),
      draw("text", { x: 4, y: small ? y + 18 : mid - 3 }, name),
      draw("text", { x: 4, y: small ? y + 34 : mid + 12, class: "soft" }, `${run.node}${run.controlled ? ", controlled" : ""}`));
    const began = ms(run.started);
    let end = ms(row.new_end);
    if (row.stops_at) {
      const stop = ms(row.stops_at), safe = stop - row.lost * 1000;
      bar(began, safe, { fill: "#2a78d6" });
      bar(safe, stop, { fill: "url(#hatch)" });
      if (row.fate === "replaced") bar(stop, end, { fill: "#fff", stroke: "#2a78d6", "stroke-width": 1.5 });
      else end = stop;
      if (row.lost && (small || x(stop) - x(safe) > 74)) {
        const mark = draw("text", { x: small ? W - 4 : x(Math.min(stop, start)) - 5, y: small ? y + 18 : mid - 11, "text-anchor": "end" }, `${span(row.lost)} lost`);
        g.append(mark);
      }
    } else {
      bar(began, Math.min(now, end), { fill: "#2a78d6" });
      bar(now, end, { fill: "#fff", stroke: "#2a78d6", "stroke-width": 1.5 });
    }
    if (run.needed_by) {
      const need = x(ms(run.needed_by));
      if (row.late) {
        g.append(draw("line", { x1: need, x2: x(end), y1: mid + 12, y2: mid + 12, stroke: "#dc3c3d", "stroke-width": 2 }),
          draw("text", { x: small ? W - 4 : Math.min(x(end), W - 4), y: small ? y + 34 : mid - 11, "text-anchor": "end" }, `${run.machine || "Next step"} waits ${span(row.late)}`));
      }
      g.append(draw("rect", { x: need - 5, y: mid - 5, width: 10, height: 10, fill: "#14202b", stroke: "#fff", "stroke-width": 2, transform: `rotate(45 ${need} ${mid})` }));
    }
    g.append(draw("title", {}, `${run.part}. Started ${when(run.started)}, due to end ${when(run.ends)}. ${outcome(row)}`));
    svg.append(g);
  });

  const line = result.timeline, most = Math.max(...line.map((p) => p.lost), 1), base = bottom;
  const up = (v) => base - (v / most) * 46;
  if (small) svg.append(draw("text", { x: 4, y: strip - 36, class: "halo" }, `Work lost, by ship time (peak ${span(most)})`));
  else svg.append(draw("text", { x: 4, y: strip + 22 }, "Work lost, by"), draw("text", { x: 4, y: strip + 37 }, "ship time"),
    draw("text", { x: 4, y: strip + 53, class: "soft" }, `peak ${span(most)}`));
  svg.append(
    draw("path", { d: `M${x(ms(line[0].at))} ${base}` + line.map((p) => `L${x(ms(p.at))} ${up(p.lost)}`).join("") + `L${x(ms(line.at(-1).at))} ${base}Z`, fill: "#dc3c3d", "fill-opacity": 0.18 }),
    draw("path", { d: "M" + line.map((p) => `${x(ms(p.at))} ${up(p.lost)}`).join("L"), fill: "none", stroke: "#dc3c3d", "stroke-width": 2 }),
    draw("line", { x1: L, x2: W - R, y1: base, y2: base, stroke: "#9fabb5" }));
  svg.append(draw("line", { x1: x(start), x2: x(start), y1: top - 6, y2: base, stroke: "#14202b", "stroke-width": 1.5, "stroke-dasharray": "4 3", "pointer-events": "none" }),
    draw("text", { x: Math.max(32, Math.min(W - 32, x(start))), y: base + 16, "text-anchor": "middle" }, `ship ${clock(start)}`));
  const hover = draw("line", { y1: strip, y2: base, stroke: "#526170", visibility: "hidden", "pointer-events": "none" });
  const tip = draw("text", { y: strip - 6, "text-anchor": "middle", "pointer-events": "none" });
  const zone = draw("rect", { class: "hit", x: x(now), y: strip - 4, width: Math.max(2, x(ms(line.at(-1).at)) - x(now)), height: base - strip + 4 });
  const nearest = (e) => {
    const box = svg.getBoundingClientRect(), t = from + (((e.clientX - box.left) / box.width) * W - L) / (W - L - R) * (to - from);
    return line.reduce((a, b) => (Math.abs(ms(b.at) - t) < Math.abs(ms(a.at) - t) ? b : a));
  };
  zone.addEventListener("pointermove", (e) => {
    const p = nearest(e), px = x(ms(p.at));
    hover.setAttribute("x1", px); hover.setAttribute("x2", px); hover.setAttribute("visibility", "visible");
    tip.setAttribute("x", small ? W / 2 : Math.max(L + 60, Math.min(W - 170, px)));
    tip.textContent = `Ship ${when(p.at)}: ${span(p.lost)} lost${p.late ? `, machines wait ${span(p.late)}` : ""}`;
  });
  zone.addEventListener("pointerleave", () => { hover.setAttribute("visibility", "hidden"); tip.textContent = ""; });
  zone.addEventListener("click", (e) => tryTime(nearest(e).at));
  svg.append(hover, tip, zone);
  $("chart").replaceChildren(svg);
}

async function tryTime(at) {
  shipAt = at.slice(0, 16) === result.now.slice(0, 16) ? null : at;
  picked = shipAt ? "chosen" : "now";
  await check({ keep: true });
}

const FATE = {
  kept: "Keeps running.",
  finished: "Is done before Nomad reaches it.",
  "no-room": "Keeps running. No node has room for the new version, so Nomad does not stop it.",
  behind: "Keeps running. The rollout is stuck on the run before it.",
  "gave-up": "Keeps running. The first new worker is not healthy before healthy_deadline, so Nomad stops the rollout.",
  "until-promoted": "Keeps running until someone promotes the canary.",
};
function outcome(row) {
  if (FATE[row.fate]) return FATE[row.fate];
  const loss = row.lost ? `loses ${span(row.lost)}` : "loses nothing";
  return row.fate === "stopped" ? `Stopped, ${loss}, and no worker takes over.` : `Replaced, ${loss}, new end ${when(row.new_end)}.`;
}

const CAUSE = {
  "too-short": (r, t) => `The solver needs ${span(t.save_takes)} to save. This process was started with kill_timeout ${span(r.asked)}, and a longer value in the merge does not reach it.`,
  clamped: (r, t) => `The jobspec gives ${span(r.asked)} and the solver needs ${span(t.save_takes)}. The node's max_kill_timeout cuts it to ${span(r.clamp)}.`,
  "wrong-signal": (r, t) => `The solver saves on ${t.saves_on}, but Nomad sends ${r.signal}. It is never told to save.`,
  "never-saves": () => "This solver does not save on any signal.",
};

function renderStory() {
  const run = result.runs.find((r) => key(r) === openRun);
  if (!run) return $("story").replaceChildren();
  const row = way(picked).runs.find((r) => key(r) === openRun);
  const steps = [], add = (at, text, cls) => steps.push(el("li", {}, el("time", {}, at), el("span", { className: cls || "" }, text)));
  if (!row.stops_at) add("", FATE[row.fate]);
  else {
    const t0 = ms(row.stops_at), later = (s) => iso(t0 + s * 1000).slice(11);
    add(later(0), `Nomad sends ${row.signal}. The process has ${span(row.grace)} left.`);
    if (row.saved) add(later(row.dies_after), `The checkpoint is written (${span(run.save_takes)}) and the solver exits by itself.`, "fine");
    else {
      add("", CAUSE[row.cause](row, run));
      add(later(row.dies_after), `Nomad sends SIGKILL. ${span(row.lost)} of solving is gone${t0 - row.lost * 1000 > ms(run.started) ? ", back to the last regular checkpoint" : ", back to the start"}.`, "bad");
    }
    if (row.fate === "replaced") {
      const ending = () => add(when(row.new_end), `New end of the simulation. It was due ${when(run.ends)}.`);
      if (!row.late) ending();
      if (run.needed_by) add(when(run.needed_by), row.late ? `${run.machine || "The next step"} needs the result and waits ${span(row.late)}.` : `${run.machine || "The next step"} needs the result and has it.`, row.late ? "bad" : "fine");
      if (row.late) ending();
    } else add("", "The merge has fewer workers, so none takes over.", "bad");
  }
  $("story").replaceChildren(el("h3", {}, `${run.part} on ${run.node}, ${way(picked).title.toLowerCase()}`), el("ol", {}, ...steps));
}

function table(target, heads, rows) {
  for (const row of rows) [...row.children].forEach((cell, i) => { if (!cell.colSpan || cell.colSpan === 1) cell.dataset.head = heads[i]; });
  target.replaceChildren(el("thead", {}, el("tr", {}, ...heads.map((h) => el("th", {}, h)))), el("tbody", {}, ...rows));
}

function renderWays() {
  table($("ways"), ["Way", "Starts", "Fully live", "Runs again", "GPU-hours", "Machines wait", "Answer"], result.ways.map((w) => {
    const button = el("button", { type: "button", disabled: !w.possible, onclick: () => pick(w.id) }, w.title);
    const answer = w.ok
      ? el("span", { className: "fine" }, (w.id === result.recommended ? "Best way" : "Inside your limits") + (w.idle ? ", if the queue is paused" : ""))
      : el("span", { className: w.possible ? "bad" : "soft" }, w.problems.map((p) => p.replace(/\.$/, "")).join("; "));
    const cells = w.possible ? [when(w.starts_at), w.done_at ? when(w.done_at) : "Not by itself", span(w.lost), (w.lost_gpu / 3600).toFixed(1), span(w.late_total)] : ["–", "–", "–", "–", "–"];
    return el("tr", { className: w.id === picked ? "pick" : "" }, el("td", {}, button), ...cells.map((c) => el("td", { className: c === "–" ? "none" : "" }, c)), el("td", {}, answer));
  }));
}

function copyable(text) {
  const button = el("button", { type: "button", onclick: async () => {
    try { await navigator.clipboard.writeText(text); button.textContent = "Copied"; } catch { button.textContent = "Select the text and copy it"; }
  } }, "Copy");
  return el("div", {}, el("pre", {}, text), button);
}

function renderPlan() {
  const w = way(picked), steps = [], add = (...kids) => steps.push(el("li", {}, ...kids));
  if (w.idle) add(`Now: pause the queue. A worker that finishes before ${when(w.starts_at)} would take the next case, and this forecast cannot count the work lost on it.`);
  const last = (at) => add(`${when(at)}: ship the merge.`, copyable(`nomad job run merged.nomad.hcl`));
  if (w.id === "save-first") {
    if (w.step_one) {
      const old = files.running.split("\n").map((l) => l.trim());
      const fresh = w.step_one.split("\n").map((l) => l.trim()).filter((l) => !old.includes(l));
      add("Now: ship the running jobspec with only this changed. Nomad changes it in place and stops nothing.", el("pre", {}, fresh.join("\n")),
        el("details", {}, el("summary", {}, "Whole file for this step"), copyable(w.step_one)));
    }
    if (w.client_config) add(`Raise the limit in the Nomad client config on ${w.raise_on.join(", ")}.`, copyable(w.client_config));
    add(`Restart the Nomad agent on ${w.restart.join(", ")}. The simulations keep running and pick up the new grace. Without this step they keep the old one. Check first that the systemd unit has KillMode=process and that the client config does not set drain_on_shutdown, or the restart itself stops them.`, copyable("sudo systemctl restart nomad"));
    last(w.starts_at);
  } else if (w.id === "beside") add(w.why);
  else last(w.starts_at);
  $("plan").replaceChildren(el("h3", {}, w.title),
    w.ok ? "" : el("p", { className: "bad" }, `Not advised: ${w.problems.join("; ")}.`), el("ol", {}, ...steps));
}

const EFFECT = { replace: "Kills and replaces the run", "in-place": "Changed in place, the run goes on", stop: "Stops runs", add: "Starts more workers", "other-job": "A different job. The old one goes on" };
function renderChanges() {
  const rows = result.changes.map((c) => el("tr", {}, el("td", {}, c.group || "job"), el("td", {}, c.field), el("td", {}, c.before), el("td", {}, c.after),
    el("td", { className: c.effect === "replace" || c.effect === "stop" ? "bad" : "" }, EFFECT[c.effect] + (c.measured ? "" : " (not measured, assumed)"))));
  if (!rows.length) rows.push(el("tr", {}, el("td", { colSpan: 5 }, "The two jobspecs are the same.")));
  table($("changes"), ["Where", "Field", "Running", "Merged", "Effect on a running simulation"], rows);
  $("notes").replaceChildren(...result.notes.map((n) => el("li", {}, n)));
}

async function renderProof() {
  let data;
  try { data = await (await fetch("/api/evidence", { signal: AbortSignal.timeout(30000) })).json(); } catch {
    $("proof").textContent = "The recorded cases did not load. Reload the page to see them.";
    return;
  }
  const s = data.stops;
  const same = data.plans.filter((p) => p.same).length;
  $("proof").textContent = `Nomad ${data.nomad} planned ${data.plans.length} edits to a running job. The rules on this page give the same answer for ${same}. `
    + `Real processes were stopped too: with a 10 s kill_timeout and a 4 s client limit, one lived ${s.clamped.seconds} s. After a change from 1 s to 3 s in place, it still lived ${s["in-place-first"].seconds} s. After a client restart, ${s["restart-timeout"].seconds} s.`;
  const show = (groups) => Object.entries(groups).map(([g, v]) => `${g}: ` + (Object.entries(v).filter(([, n]) => n).map(([k, n]) => `${n} ${k.replace("_", " ")}`).join(", ") || "nothing")).join("; ");
  table($("cases"), ["Edit", "Nomad's plan", "This gate"], data.plans.map((p) => el("tr", {}, el("td", {}, p.title), el("td", {}, show(p.nomad)), el("td", { className: p.same ? "" : "bad" }, show(p.ours)))));
}

$("editor").addEventListener("input", () => { files[tab] = $("editor").value; noteEdits(); });
$("tabs").addEventListener("click", (e) => {
  if (!e.target.dataset.file) return;
  tab = e.target.dataset.file;
  $("editor").value = files[tab];
  for (const button of $("tabs").children) button.setAttribute("aria-selected", button.dataset.file === tab);
});
$("check").addEventListener("click", async () => {
  shipAt = null;
  if (await check()) scrollTo({ top: 0, behavior: "smooth" });
});
$("inputs").addEventListener("submit", async (e) => {
  e.preventDefault();
  const accept = $("accept").value.replace(/\s/g, "") || "1h", rule = /^([ \t]*max_lost_work:[ \t]*)[^#\n]*?(?=[ \t]*(#|$))/m;
  if (!/^(\d{1,6}(\.\d{1,3})?(ms|[smhd]))+$/.test(accept)) {
    $("badinput").textContent = "Write the solving time as 30m, 1h or 1h30m.";
    return;
  }
  if (rule.test(files.cluster)) files.cluster = files.cluster.replace(rule, (_, head) => head + accept);
  else if (/^policy:/m.test(files.cluster)) files.cluster = files.cluster.replace(/^policy:.*$/m, `policy:\n  max_lost_work: ${accept}`);
  else files.cluster += `\npolicy:\n  max_lost_work: ${accept}\n`;
  const at = $("shipat").value, same = !at || (result && at === result.now.slice(0, 16));
  shipAt = same ? null : at;
  if (shipAt) picked = "chosen";
  await check({ keep: true });
});
$("reset").addEventListener("click", () => {
  files = { ...sample }; shipAt = null; openRun = "solver[1]"; tab = "merged"; check();
});

let width = innerWidth;
addEventListener("resize", () => { if (result && innerWidth !== width) { width = innerWidth; renderChart(); } });

try {
  sample = await (await fetch("/api/sample", { signal: AbortSignal.timeout(30000) })).json();
  files = { ...sample };
  openRun = "solver[1]";
  await check();
  renderProof();
} catch {
  $("verdict").replaceChildren(el("h1", {}, "The sample did not load"), el("p", {}, "The server did not answer. Reload the page to try again."));
}
