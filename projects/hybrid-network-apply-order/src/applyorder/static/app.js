const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const min = (n) => `${+Number(n).toFixed(1)} min`;
const names = (list) => (list.length < 2 ? list.join("") : `${list.slice(0, -1).join(", ")} and ${list.at(-1)}`);

// `draft` is the list of plans being put together. It becomes `plans` once it gives an answer.
const s = { draft: {}, plans: {}, site: "", edits: [], view: "best", order: null, run: null, picked: null, sample: true, open: new Set(), data: null };
let turn = 0;
let good = {}; // the inputs behind the answer on the page

// ---- talking to the server

/** Drops what the server does not need, and every value Terraform marks as sensitive. */
function trim(plan) {
  if (!plan || typeof plan !== "object" || !Array.isArray(plan.resource_changes)) return plan;
  const hide = (value, marks) => {
    if (marks === true) return null;
    if (Array.isArray(value)) return value.map((v, i) => hide(v, marks?.[i]));
    if (value && typeof value === "object") return Object.fromEntries(Object.entries(value).map(([k, v]) => [k, hide(v, marks?.[k])]));
    return value;
  };
  // The configuration carries no marks, so of its constants only the ones that identify a network rule stay.
  const refs = (node) => {
    if (Array.isArray(node)) return node.map(refs);
    if (!node || typeof node !== "object") return {};
    if (Array.isArray(node.references)) return { references: node.references };
    return Object.fromEntries(Object.entries(node).flatMap(([k, v]) => {
      if (v && typeof v === "object" && "constant_value" in v) return /cidr|port|protocol|priority|prefix/.test(k) ? [[k, { constant_value: v.constant_value }]] : [];
      return [[k, refs(v)]];
    }));
  };
  const module = (m) => ({
    resources: (m?.resources ?? []).map((r) => ({ address: r.address, depends_on: r.depends_on, expressions: refs(r.expressions) })),
    outputs: Object.fromEntries(Object.entries(m?.outputs ?? {}).map(([k, o]) => [k, { expression: refs(o.expression) }])),
    module_calls: Object.fromEntries(Object.entries(m?.module_calls ?? {}).map(([k, c]) => [k, { expressions: refs(c.expressions), module: module(c.module) }])),
  });
  const prior = (m) => ({ resources: (m?.resources ?? []).map(({ address, depends_on }) => ({ address, depends_on })), child_modules: (m?.child_modules ?? []).map(prior) });
  return {
    errored: plan.errored,
    resource_changes: plan.resource_changes.map(({ address, mode, type, name, index, change }) => ({
      address, mode, type, name, index,
      change: { actions: change?.actions, before: hide(change?.before, change?.before_sensitive), after: hide(change?.after, change?.after_sensitive), after_unknown: change?.after_unknown },
    })),
    configuration: plan.configuration && { root_module: module(plan.configuration.root_module) },
    prior_state: { values: { root_module: prior(plan.prior_state?.values?.root_module) } },
  };
}

const reach = (...args) => fetch(...args).catch(() => { throw new Error("The server did not answer. Check the connection and press the button again."); });

async function post(path, extra = {}) {
  const res = await reach(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ plans: s.plans, site: s.site, edits: s.edits, ...extra }) });
  if (res.ok) return res;
  const body = await res.json().catch(() => ({}));
  throw new Error(body.error ?? `The server answered ${res.status}. Try again.`);
}

/** Asks for a fresh answer. On an error the last good answer and its inputs stay as they were. */
async function solve(change = {}) {
  const mine = ++turn;
  const { run, view } = s;
  Object.assign(s, change);
  document.body.classList.add("busy");
  try {
    const data = await (await post("/api/solve", { order: s.order, run: s.run?.failed ? { done: s.run.done, failed: s.run.failed } : null })).json();
    if (mine !== turn) return;
    s.data = data;
    s.draft = s.plans;
    good = { plans: s.plans, site: s.site, edits: s.edits, order: s.order, sample: s.sample };
    $("error").hidden = true;
    draw();
  } catch (err) {
    if (mine !== turn) return;
    Object.assign(s, good, { run, view });
    fail(err.message);
    if (s.data) { drawPlans(); drawEdits(s.data); }
  } finally {
    if (mine === turn) document.body.classList.remove("busy");
  }
}

function fail(message) {
  $("error").firstElementChild.textContent = message;
  $("error").hidden = false;
}

/** While other plans are on their way, a press on the page would still act on the old ones. */
async function whileClosed(work) {
  document.querySelector("main").inert = true;
  document.body.classList.add("busy");
  try {
    await work();
  } finally {
    document.querySelector("main").inert = false;
    document.body.classList.remove("busy");
  }
}

async function loadSample() {
  try {
    const { plans, site } = await (await reach("/api/sample")).json();
    $("site").value = site;
    s.picked = null;
    await solve({ plans: Object.fromEntries(Object.entries(plans).map(([k, v]) => [k, trim(v)])), site, edits: [], order: null, run: null, view: "best", sample: true });
  } catch {
    fail("The sample could not be loaded. Reload the page.");
  }
}

// ---- drawing

const shown = () => (s.view === "yours" && s.data.yours) || (s.view === "usual" ? s.data.usual : s.data.best);
const wsClass = (ws) => (ws === "site" ? "site" : ws.startsWith("az") ? "azure" : ws.startsWith("aws") ? "aws" : "");
const wsName = (ws) => (ws === "site" ? "By hand" : ws === "aws" ? "AWS" : ws === "azure" ? "Azure" : ws);
const label = (id) => `${wsName(s.data.changes[id].workspace)}: ${s.data.changes[id].address}`;

function draw() {
  const d = s.data;
  $("title").textContent = `Change: ${d.title}`;
  drawAnswer(d);
  drawTabs(d);
  drawGrid(d);
  drawPath(d);
  drawEdits(d);
  drawLive(d);
  drawPlans();
  $("blind").innerHTML = d.blind.length ? `<h3>Not checked</h3><ul>${d.blind.map((b) => `<li>${esc(b)}</li>`).join("")}</ul>` : "";
}

function drawPlans() {
  $("plans").innerHTML = Object.entries(s.draft).map(([name, p]) => {
    const n = p.resource_changes.filter((c) => !["no-op", "read"].includes(c.change?.actions?.[0])).length;
    return `<li><b>${esc(name)}</b> ${p.resource_changes.length} resources, ${n} to change <button class="plain" data-drop="${esc(name)}">Remove</button></li>`;
  }).join("") || "<li>No plans in the list.</li>";
  $("waiting").hidden = s.draft === s.plans;
}

function drawAnswer(d) {
  const on = s.edits.length > 0, stop = d.verdict.kind === "stop";
  const rung = (view, minutes, text, extra = "") => `<button class="${minutes ? "bad" : "good"}" data-rung="${view}" ${s.run ? "disabled" : ""} ${extra}><b>${min(minutes)}</b><span>${text}</span></button>`;
  $("answer").innerHTML = `<div><h1>${esc(d.verdict.line)}</h1><p>${esc(d.verdict.detail)}</p></div>
    ${stop ? "" : `<div class="ladder" aria-label="Longest outage for one kind of traffic">
      ${rung("usual", d.usual.worst, "down, one workspace at a time")}
      ${rung("best", d.best.worst, on ? "down, best order with the edits on" : "down, best order as written")}
      ${!on && d.advice.length ? rung("advice", d.with_advice, `down, with ${d.advice.length === 1 ? "one edit" : `${d.advice.length} edits`}`) : ""}
    </div>`}`;
}

const hasFix = (d) => d.verdict.kind !== "stop" && d.advice.length > 0 && !(d.advice.length === s.edits.length && d.advice.every((e) => s.edits.includes(e)));

function drawTabs(d) {
  const tab = (view, text) => `<button data-view="${view}" aria-pressed="${s.view === view}" ${s.run && s.view !== view ? "disabled" : ""}>${text}</button>`;
  $("tabs").innerHTML = tab("best", "Best order") + tab("usual", "One workspace at a time") + (d.yours ? tab("yours", "Your order") : "") + `<button class="plain" id="download">Download runbook</button>`;
  const o = shown();
  const bar = $("runbar");
  if (o.broken.length) bar.innerHTML = `<span class="reason bad">This order cannot be run. ${esc(label(o.broken[0].id))} needs ${esc(label(o.broken[0].needs))} first.</span>`;
  else if (!s.run) bar.innerHTML = `<button id="start">Start the run</button>${hasFix(d) ? `<button id="advice">Use the smallest fix</button>` : ""}<span class="meta">Mark each step as it is done. If one fails, you get the way out.</span>`;
  else {
    const left = o.steps.length - s.run.done.length;
    const early = o.steps[s.run.done.length]?.phase === "before";
    bar.innerHTML = `<b>${left ? `Running: ${s.run.done.length} of ${o.steps.length} done` : "All steps are done"}</b>${early && !s.run.failed ? `<button id="skip">Mark all steps before the window as done</button>` : ""}<button class="plain" id="stop">End the run</button>`;
  }
}

function drawGrid(d) {
  const o = shown();
  const titles = { before: "Before the window: moves none of the listed traffic, can be done by day", window: `Maintenance window: about ${min(o.window)}`, after: "After the window: moves none of the listed traffic", any: "Moves none of the listed traffic" };
  const head = `<thead><tr><th>Step</th>${d.flows.map((f) => `<th scope="col">${esc(f.name)}<small>${esc(f.proto)} ${f.port}</small></th>`).join("")}</tr></thead>`;
  const running = s.run ? o.steps[s.run.done.length]?.phase : null;
  const folded = (phase) => (phase === "before" || phase === "after") && phase !== running && !s.open.has(phase);
  const span = (phase) => { const at = o.steps.flatMap((x, n) => (x.phase === phase ? [n + 1] : [])); return at.length > 1 ? `Steps ${at[0]} to ${at.at(-1)}` : `Step ${at[0]}`; };
  let last = "";
  const rows = o.steps.map((step, n) => {
    const c = d.changes[step.id];
    const state = !s.run ? "" : n < s.run.done.length ? "done" : n === s.run.done.length ? (s.run.failed ? "failed" : "next") : "";
    const cells = d.flows.map((f, k) => {
      const after = d.traces[step.after[k]], during = step.during.length ? d.traces[step.during[k]] : null;
      const off = d.always_down.includes(f.name);
      const kind = off ? "off" : !after.up ? "down" : step.counted[k] ? "half" : "ok";
      const text = off ? "not working today" : !after.up ? "down" : step.counted[k] ? `back after ${min(step.counted[k])}` : "ok";
      const trace = kind === "half" && during && !during.up ? step.during[k] : step.after[k];
      const pressed = s.picked && s.picked.step === step.id && s.picked.flow === k;
      return `<td data-name="${esc(f.name)}"><button class="cell ${kind}" data-cell="${esc(step.id)}" data-flow="${k}" data-trace="${trace}" data-mid="${trace !== step.after[k] ? 1 : ""}" aria-pressed="${!!pressed}">${text}</button></td>`;
    }).join("");
    const why = step.why ? `Not before ${esc(d.changes[step.why.after].address)}. ${step.why.flow ? `Sooner, ${esc(step.why.flow)} would be down. ` : ""}${esc(step.why.why)}` : "";
    const stop = step.stop === "no" ? `<span class="danger">Do not stop here.</span>` : step.stop === "cut" ? `<span class="danger">Some traffic stays down from here on.</span>` : step.stop === "bypass" ? "Nothing is down, but the bypass is on." : "";
    const toggle = ["before", "after"].includes(step.phase) && step.phase !== running ? `<button class="plain" data-fold="${step.phase}" aria-expanded="${!folded(step.phase)}">${folded(step.phase) ? "Show" : "Hide"}</button>` : "";
    const phase = step.phase !== last ? `<tr class="phase ${step.phase}"><td colspan="${d.flows.length + 1}">${toggle} ${step.phase === "any" ? "" : `${span(step.phase)}. `}${titles[step.phase]}</td></tr>` : "";
    last = step.phase;
    if (folded(step.phase)) return phase;
    return `${phase}<tr class="${state}"><td><div class="step"><span class="num">${n + 1}</span><div>
      <span class="tag ${wsClass(c.workspace)}">${esc(wsName(c.workspace))}</span><span class="addr">${esc(c.address).replace(/([._])/g, "$1<wbr>")}</span>
      <div class="meta">${c.gap_inside ? "replace: deleted, then made again" : esc(c.action)}, ${min(c.minutes)}. ${stop} ${c.no_way_back ? `<span class="danger">No way back:</span> ${esc(c.no_way_back)}.` : ""} ${c.unchecked ? `<span class="danger">Not checked:</span> ${esc(c.unchecked)}.` : ""}</div>
      ${c.note ? `<div class="meta">${esc(c.note)}.</div>` : ""}${why ? `<div class="meta">${why}.</div>` : ""}
      ${state === "next" ? `<div class="act"><button data-done="1">Done</button><button class="plain" data-failed="${esc(step.id)}">This step failed</button></div>` : ""}
      ${s.run ? "" : `<span class="move"><button class="plain" data-move="${n}" data-by="-1" aria-label="Move step ${n + 1} up" ${n ? "" : "disabled"}>↑</button><button class="plain" data-move="${n}" data-by="1" aria-label="Move step ${n + 1} down" ${n < o.steps.length - 1 ? "" : "disabled"}>↓</button></span>`}</div></div></td>${cells}</tr>`;
  }).join("");
  const foot = `<tfoot><tr><td>Total outage</td>${d.flows.map((f, k) => `<td data-name="${esc(f.name)}" class="${o.down[f.name] > f.allowed || !d.traces[d.end[k]].up ? "over" : ""}">${d.traces[d.start[k]].up && !d.traces[d.end[k]].up ? "for good" : min(o.down[f.name])}<small>allowed ${min(f.allowed)}</small></td>`).join("")}</tr></tfoot>`;
  $("grid").innerHTML = head + `<tbody>${rows}</tbody>` + foot;
  $("legend").textContent = `Each cell is the traffic after that step. Press one to see its path. Minutes are estimates from site.yaml, with ${min(d.gap)} between steps. Use the arrows to try an order of your own.`;
}

/** Where a trace has been, as places on the drawing. */
function places(path, d) {
  const out = [];
  for (const h of path) {
    const at = h.where.startsWith("AWS") ? "aws" : h.where.startsWith("Azure") ? "azure" : h.where.startsWith(d.site) ? "site" : null;
    if (at && out.at(-1) !== at) out.push(at);
  }
  return out;
}

function drawing(t, d) {
  const at = { azure: [70, 40], aws: [310, 40], site: [190, 150] };
  const line = (path, dy, style) => {
    const p = places(path, d);
    return p.length > 1 ? `<polyline points="${p.map((k) => `${at[k][0] + (k === "site" ? dy : 0)},${at[k][1] + dy}`).join(" ")}" fill="none" ${style} marker-end="url(#tip)"/>` : "";
  };
  const box = (k, name) => `<rect x="${at[k][0] - 56}" y="${at[k][1] - 19}" width="112" height="38" rx="4" fill="#fff" stroke="#14222e"/><text x="${at[k][0]}" y="${at[k][1] + 5}" text-anchor="middle" font-size="14" font-weight="600" fill="#14222e">${esc(name.slice(0, 14))}</text>`;
  const lostAt = t.up ? null : t.code === "one_way" ? "site" : places(t.back.length ? t.back : t.forward, d).at(-1);
  const cross = lostAt ? `<g stroke="#b3261e" stroke-width="5"><path d="M${at[lostAt][0] + 50} ${at[lostAt][1] - 28}l18 18m0 -18l-18 18"/></g>` : "";
  return `<svg viewBox="0 0 380 178" role="img" aria-label="Request: ${places(t.forward, d).join(" to ") || "none"}. Reply: ${places(t.back, d).join(" to ") || "none"}.">
    ${line(t.forward, -7, 'stroke="#0a5ea8" stroke-width="3"')}${line(t.back, 8, 'stroke="#5b4b8a" stroke-width="3" stroke-dasharray="7 5"')}
    ${box("azure", "Azure")}${box("aws", "AWS")}${box("site", d.site)}${cross}</svg>
    <p class="hint">Solid: request. Dashed: reply.${lostAt ? " Red cross: where it is lost." : ""}</p>`;
}

function pick(d) {
  const o = shown();
  const find = (id, k) => {
    const step = o.steps.find((x) => x.id === id);
    if (!step) return null;
    const mid = d.traces[step.after[k]].up && step.counted[k] && step.during.length && !d.traces[step.during[k]].up;
    return { step: id, flow: k, trace: mid ? step.during[k] : step.after[k], mid: !!mid };
  };
  if (s.picked && s.picked.flow < d.flows.length) {
    const same = find(s.picked.step, s.picked.flow);
    if (same) return same;
  }
  const cut = d.flows.findIndex((_, k) => d.traces[d.start[k]].up && !d.traces[d.end[k]].up);
  if (cut >= 0) return find(o.steps.at(-1).id, cut);
  for (const step of o.steps) for (let k = 0; k < d.flows.length; k++) if (!d.traces[step.after[k]].up && !d.always_down.includes(d.flows[k].name)) return find(step.id, k);
  const move = o.steps.find((x) => x.phase === "window") ?? o.steps[0];
  return find(move.id, 0);
}

function drawPath(d) {
  s.picked = pick(d);
  const { step, flow, trace, mid } = s.picked;
  document.querySelectorAll(".cell").forEach((b) => b.setAttribute("aria-pressed", b.dataset.cell === step && +b.dataset.flow === flow));
  const f = d.flows[flow], t = d.traces[trace];
  const hops = (path, cls) => `<ul class="hops ${cls}">${path.map((h) => `<li><b>${esc(h.where)}</b> ${esc(h.detail)}</li>`).join("")}</ul>`;
  $("path").innerHTML = `<h2>${esc(f.name)}</h2><p class="meta">${esc(f.from)} to ${esc(f.to)}, ${esc(f.proto)} ${f.port}. ${mid ? "While" : "After"} step ${shown().steps.findIndex((x) => x.id === step) + 1}${mid ? " runs, with the old one gone and the new one not there yet" : ""}.</p>
    ${drawing(t, d)}<div class="reason ${t.up ? "" : "bad"}">${esc(t.reason)}.</div>
    <details><summary>Every hop</summary>${t.forward.length ? `<h3>Request</h3>${hops(t.forward, "")}` : ""}${t.back.length ? `<h3>Reply</h3>${hops(t.back, "back")}` : ""}</details>`;
}

function drawEdits(d) {
  if (d.verdict.kind === "stop") {
    const cut = d.flows.flatMap((f, k) => (d.traces[d.start[k]].up && !d.traces[d.end[k]].up ? [`<li><b>${esc(f.name)}</b>: ${esc(d.traces[d.end[k]].reason)}.</li>`] : []));
    $("edits").innerHTML = `<h2>Fix this first</h2><ul>${cut.join("")}</ul><p>Change the plans or the firewall steps and load them again. The order comes after that.</p>`;
    return;
  }
  if (!d.edits.length) {
    $("edits").innerHTML = `<h2>What would make it better</h2><p>${d.best.worst ? "None of the edits this tool knows would shorten the outage." : "Nothing to do."}</p>`;
    return;
  }
  const title = (id) => d.edits.find((e) => e.id === id)?.title ?? id;
  const split = s.sample && s.edits.some((e) => e.startsWith("split:"));
  $("edits").innerHTML = `<h2>What would make it better</h2>
    ${d.edits.map((e) => `<div class="edit"><label><input type="checkbox" data-edit="${esc(e.id)}" ${e.on ? "checked" : ""} ${s.run ? "disabled" : ""}> <span>${esc(e.title)}</span></label><p>${esc(e.why)}</p><details><summary>What to write</summary><pre>${esc(e.code)}</pre></details></div>`).join("")}
    <div class="scroll"><table><thead><tr><th>With</th><th>Longest outage</th></tr></thead><tbody>
    ${d.choices.map((c) => `<tr><td>${c.edits.length ? c.edits.map((e) => esc(title(e))).join(" + ") : "The plans as written"}</td><td>${min(c.worst)}</td></tr>`).join("")}</tbody></table></div>
    ${split ? `<p>The edit is only worked out here until Terraform has planned it.</p><button class="plain" id="recut" ${s.run ? "disabled" : ""}>Load the plan Terraform made after this edit</button>` : ""}`;
}

function drawLive(d) {
  const box = $("live"), r = d.run;
  box.hidden = !(s.run?.failed && r);
  if (box.hidden) return;
  box.className = r.advice;
  const list = r.back?.ids.length ? `<ol>${r.back.ids.map((id) => `<li>Undo <span class="addr">${esc(label(id))}</span></li>`).join("")}</ol>` : "";
  let text;
  if (r.advice === "hold") {
    const bypass = shown().steps[s.run.done.length - 1]?.stop === "bypass";
    text = `<h2>Stop here. Nothing is down.</h2><p>All traffic works with this step missing, so there is no hurry: find the cause, then retry.${bypass ? " The firewall bypass is still on. If you cannot fix this tonight, go back: the last step turns it off." : ""}</p>${r.back?.ids.length ? `<details><summary>If you would rather go back: ${min(r.back.minutes)}</summary>${list}</details>` : ""}`;
  } else if (r.advice === "back") {
    const left = r.slack > 0 ? `You have ${min(r.slack)} to retry before going back would take someone over their limit.` : "Even going back now takes someone to their limit or over it, so do not spend time on a retry.";
    text = `<h2>${r.slack > 0 ? "One retry, then go back" : "Go back now"}</h2><p>${esc(names(r.down_now))} ${r.down_now.length > 1 ? "are" : "is"} down. ${left}</p><p>All traffic is on its old path after ${min(r.back.minutes)}, in this order:</p>${list}`;
  } else {
    text = `<h2>There is no way back</h2><p>${esc(names(r.down_now))} down, and undoing steps does not restore the old path. Fix the failed step.</p>`;
  }
  if (r.stays.length) text += `<p>Stays as it is, because it cannot be put back: ${r.stays.map((id) => esc(label(id))).join(", ")}.</p>`;
  if (!r.seen) setTimeout(() => box.scrollIntoView({ behavior: "smooth", block: "nearest" }));
  r.seen = true;
  box.innerHTML = `${text}<div class="act"><button id="retried">The retry worked</button><button class="plain" id="wentback">We went back: end the run</button></div>`;
}

// ---- what the reader does

const show = () => $("answer").scrollIntoView({ block: "nearest" });
const setEdits = (edits) => solve({ edits, order: null, run: null, view: "best" }).then(show);

document.addEventListener("click", (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  if (b.id === "close") return void ($("error").hidden = true);
  if (!s.data && b.id !== "reset") return;
  const d = b.dataset;
  // The second half of a double click must not mark the next step as well.
  if (e.detail > 1 && (d.done || d.failed || ["skip", "start", "stop", "retried", "wentback"].includes(b.id))) return;
  if (d.cell) {
    s.picked = { step: d.cell, flow: +d.flow };
    drawPath(s.data);
    if (innerWidth <= 1080) $("path").scrollIntoView({ behavior: "smooth", block: "start" });
  } else if (d.fold) {
    s.open.has(d.fold) ? s.open.delete(d.fold) : s.open.add(d.fold);
    drawGrid(s.data);
    drawPath(s.data);
    document.querySelector(`[data-fold="${d.fold}"]`)?.focus();
  } else if (d.view || d.rung) {
    if (d.rung === "advice") return void setEdits(s.data.advice);
    Object.assign(s, { view: d.view ?? d.rung, run: null, picked: null });
    draw();
  } else if (d.move) {
    const ids = shown().steps.map((x) => x.id), n = +d.move, to = n + +d.by;
    [ids[n], ids[to]] = [ids[to], ids[n]];
    solve({ order: ids, view: "yours" });
  } else if (d.done) {
    s.run.done.push(shown().steps[s.run.done.length].id);
    draw();
  } else if (d.failed) solve({ run: { done: s.run.done, failed: d.failed } });
  else if (d.drop) {
    const { [d.drop]: gone, ...plans } = s.draft;
    s.draft = plans;
    drawPlans();
  } else if (b.id === "start") { s.run = { done: [], failed: null }; draw(); }
  else if (b.id === "skip") { s.run.done = shown().steps.filter((x) => x.phase === "before").map((x) => x.id); draw(); }
  else if (b.id === "stop" || b.id === "wentback") { s.run = null; draw(); }
  else if (b.id === "retried") { s.run = { done: [...s.run.done, s.run.failed], failed: null }; draw(); }
  else if (b.id === "advice") setEdits(s.data.advice);
  else if (b.id === "recut") whileClosed(recut);
  else if (b.id === "reset") whileClosed(loadSample);
  else if (b.id === "download") download();
  else if (b.id === "addplan") addPlan();
  else if (b.id === "work") workOut();
});

/** The list of plans and site.yaml as they stand now, from the start. */
const workOut = () => {
  if (s.run) return fail("End the run first. The marks belong to the order on the page.");
  if (!Object.keys(s.draft).length) return fail("There is no plan in the list. Add one first.");
  s.picked = null;
  return solve({ plans: s.draft, site: $("site").value, edits: [], order: null, run: null, view: "best", sample: s.sample && s.draft === s.plans }).then(() => { if (good.site === s.site && $("error").hidden) show(); });
};

document.addEventListener("change", (e) => {
  const id = e.target.dataset?.edit;
  if (id) setEdits(e.target.checked ? [...s.edits, id] : s.edits.filter((x) => x !== id));
});

$("addflow").addEventListener("submit", (e) => {
  e.preventDefault();
  if (s.run) return fail("End the run first. The marks belong to the order on the page.");
  const v = Object.fromEntries(new FormData(e.target));
  const row = `  - {name: ${JSON.stringify(v.name)}, from: ${JSON.stringify(v.from.trim())}, to: ${JSON.stringify(v.to.trim())}, port: ${+v.port}, proto: ${v.proto}, allowed: ${+v.allowed}}`;
  const lines = $("site").value.split("\n"), at = lines.findIndex((l) => /^flows:\s*(#.*)?$/.test(l));
  if (at < 0) return fail("Write the flows in site.yaml as a list below a line that says flows: and add this one there.");
  const next = lines.findIndex((l, n) => n > at && /^\S/.test(l) && !l.startsWith("#"));
  let end = next < 0 ? lines.length : next;
  while (!lines[end - 1].trim()) end--;
  lines.splice(end, 0, row);
  const site = lines.join("\n");
  s.picked = null;
  solve({ plans: s.draft, site, order: null, run: null, view: "best" }).then(() => { if (s.site === site) { $("site").value = site; show(); } });
});

async function addPlan() {
  const file = $("planfile").files[0], name = $("planname").value.trim();
  if (!name) return fail("Give the workspace a name.");
  let doc;
  try {
    doc = JSON.parse(file ? await file.text() : $("plantext").value);
  } catch {
    return fail("That is not JSON. Use the output of: terraform show -json plan.out");
  }
  let plan;
  try {
    plan = trim(doc);
  } catch {
    return fail("That JSON is not a Terraform plan. Use the output of: terraform show -json plan.out");
  }
  if (!Array.isArray(plan?.resource_changes) || !plan.configuration) return fail("That JSON is not a Terraform plan. Use the output of: terraform show -json plan.out");
  s.draft = { ...s.draft, [name]: plan };
  $("planfile").value = $("plantext").value = "";
  $("error").hidden = true;
  drawPlans();
}

async function recut() {
  let plans;
  try {
    ({ plans } = await (await reach("/api/sample?recut=true")).json());
  } catch (err) {
    return fail(err.message);
  }
  s.picked = null;
  await solve({ plans: { ...s.plans, aws: trim(plans.aws) }, edits: s.edits.filter((e) => !e.startsWith("split:")), order: null, run: null, view: "best" }).then(show);
}

async function download() {
  try {
    const o = shown();
    const text = await (await post("/api/runbook", { order: o.steps.map((x) => x.id) })).text();
    const a = Object.assign(document.createElement("a"), { href: URL.createObjectURL(new Blob([text], { type: "text/markdown" })), download: "change-runbook.md" });
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  } catch (err) {
    fail(err.message);
  }
}

whileClosed(loadSample);
