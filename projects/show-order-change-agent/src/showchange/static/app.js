const $ = (id) => document.getElementById(id);
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const usd = (v) => `${v < 0 ? "-" : ""}$${Math.abs(Math.round(v)).toLocaleString("en-US")}`;
const day = (iso) => new Date(`${iso}T12:00:00Z`).toLocaleDateString("en-GB", { weekday: "short", day: "numeric", month: "short", timeZone: "UTC" });
const plural = (n, one, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;

const LIMITS = {
  max_value: ["Largest change to the order, $", 1_000_000], max_cost: ["Most it may spend on trucks and partners, $", 1_000_000],
  min_margin: ["Least margin after that cost, %", 100], min_notice: ["Days needed before prep", 60],
};
const FAULTS = { none: "Works", lost_reply: "Books it, but the answer is lost", lost_request: "Never gets the booking", refuse: "Says no" };

const remember = {
  get(k) { try { return localStorage.getItem(k); } catch { return null; } },
  set(k, v) { try { localStorage.setItem(k, v); } catch { /* private window: this tab still works */ } },
};
const visitor = remember.get("soc-visitor") || (crypto.randomUUID?.() ?? `v-${Date.now()}-${Math.floor(Math.random() * 1e9)}`);
remember.set("soc-visitor", visitor);

let resting, cat, world, hasModel = false, open = "R1", tab = "requests", busy = "", replay, draft;
const triedModel = new Set(), reading = new Set();

async function call(method, path, body, again = true) {
  let r;
  try {
    r = await fetch(path, { method, headers: { "content-type": "application/json", "x-workspace": visitor }, body: body && JSON.stringify(body) });
  } catch {
    throw new Error("The server cannot be reached. Try again in a moment.");
  }
  if (r.status === 410 && again) {
    await openWorkspace();
    return call(method, path, body, false);
  }
  const data = await r.json().catch(() => ({ detail: `The server answered ${r.status}` }));
  if (data.world) keep(data);
  if (!r.ok) {
    const text = Array.isArray(data.detail) ? data.detail.map((d) => `${d.loc?.at(-1)}: ${d.msg}`).join(". ") : data.detail;
    throw Object.assign(new Error(text || `The server answered ${r.status}`), { status: r.status });
  }
  return data;
}

function keep(data) {
  world = data.world;
  hasModel = data.model;
  remember.set("soc-world", JSON.stringify(world));
}

// The address holds the screen and the request, so back, forward and reload stay where the visitor was.
const address = () => (tab === "limits" ? "#/limits" : `#/request/${open}`);
function go(change) {
  change();
  if (location.hash !== address()) history.pushState(null, "", address());
}
function follow() {
  const m = /^#\/request\/([\w-]+)$/.exec(location.hash);
  tab = location.hash === "#/limits" ? "limits" : "requests";
  open = m && world.requests.some((r) => r.id === m[1]) ? m[1] : "R1";
}

async function openWorkspace() {
  let snapshot = null;
  try { snapshot = JSON.parse(remember.get("soc-world")); } catch { /* start from the sample */ }
  try {
    return await call("POST", "/api/open", { snapshot }, false);
  } catch (e) {
    if (!snapshot || !e.status) throw e;
    return call("POST", "/api/open", {}, false);  // a copy the server cannot take must not lock the visitor out
  }
}

function say(text, kind = "") {
  $("notice").textContent = text;
  $("notice").className = kind;
  $("notice").hidden = !text;
  clearTimeout(resting);
  resting = setTimeout(() => $("notice").classList.add("rest"), 6000);  // then it no longer covers the page
}

async function doing(name, work) {
  if (busy) return;
  busy = name;
  say("");
  draw();
  try { await work(); } catch (e) { say(e.message, "bad"); }
  busy = "";
  draw();
}

const current = () => world.requests.find((r) => r.id === open) ?? world.requests[0];

function state(r) {
  if (r.status === "done") return ["done", r.run.approved_by.startsWith("The agent") ? "Done by the agent" : "Done, you agreed"];
  if (r.status === "running") return ["stopped", "Stopped half way"];
  if (r.status === "waiting") return ["ask", "Customer was asked"];
  if (r.status === "handed_over") return ["", "With a rep"];
  return { alone: ["alone", "May go alone"], approve: ["approve", "Needs your OK"], ask: ["ask", "Must ask the customer"], blocked: ["blocked", "A rep has to take it"] }[r.plan.verdict];
}

function mailHtml(r) {
  const text = r.text;
  const spots = [];
  r.reading.changes.forEach((c, i) => {
    const rx = new RegExp(c.quote.trim().split(/\s+/).map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("\\s+"), "i");
    const m = rx.exec(text);
    if (m) spots.push([m.index, m.index + m[0].length, i + 1]);
  });
  spots.sort((a, b) => a[0] - b[0]);
  let out = "", at = 0;
  for (const [a, b, n] of spots) {
    if (a < at) {
      if (b > at) { out += `<mark>${esc(text.slice(at, b))}<sup>${n}</sup></mark>`; at = b; }
      continue;
    }
    out += `${esc(text.slice(at, a))}<mark>${esc(text.slice(a, b))}<sup>${n}</sup></mark>`;
    at = b;
  }
  return out + esc(text.slice(at));
}

const itemName = (c) => cat.items[c]?.name ?? c;
const units = (n, c) => `${n} ${n === 1 ? itemName(c) : cat.items[c]?.many ?? c}`;

function changeText(c, order) {
  if (c.op === "dates") return `${{ prep: "Prep day", load_in: "Load-in", ret: "Return" }[c.field]} becomes ${day(c.date)}`;
  const item = c.item ? itemName(c.item) : "of an item it cannot tell";
  const n = c.qty ?? "an unknown number of", what = c.item && c.qty ? units(c.qty, c.item) : `${n} ${item}`;
  if (c.op === "swap") return `Take off ${what}, add ${units(c.to_qty, c.to_item)}`;
  if (c.op === "set") return `${item}: ${order.lines[c.item] ?? 0} becomes ${n}`;
  return `${c.op === "add" ? "Add" : "Take off"} ${what}`;
}

// The order lines this request started from: a finished run has already changed the order.
const before = (r, order) => (r.run ? { lines: Object.fromEntries(r.run.plan.rows.map((x) => [x.item, x.was])) } : order);

function readingCard(r, order) {
  const g = r.reading;
  const who = g.by === "model" ? `Read by a language model (${g.label}), ${plural(g.trace.length, "turn")}, ${g.seconds} s${g.tokens ? `, ${g.tokens.toLocaleString("en-US")} tokens` : ""}`
    : `Read by fixed rules, not by a language model${g.why_rules ? `. ${g.why_rules}` : ""}`;
  return `<section class="card">
    <h2>${esc(r.subject)}</h2>
    <p class="soft">From ${esc(r.sender)}<br>${esc(order.id)}, ${esc(order.show)}. Prep ${day(order.prep)}, load-in ${day(order.load_in)}, return ${day(order.ret)}, from ${cat.depots[order.depot]}</p>
    <div class="mail">${mailHtml(r)}</div>
    <h2>What the agent read</h2>
    ${g.changes.length ? `<div class="scroll"><table><tbody>${g.changes.map((c, i) => `<tr><td>${i + 1}</td><td>${esc(changeText(c, before(r, order)))}${c.note ? `<div class="soft">${esc(c.note)}</div>` : ""}</td></tr>`).join("")}</tbody></table></div>` : `<p>No change it could be sure of.</p>`}
    <p class="soft" style="margin-top:8px">${reading.has(r.id) ? "A language model is reading this email now. Until then you see the fixed rules." : esc(who)}</p>
    ${g.trace.length ? `<details style="margin-top:6px"><summary class="soft">What the model did</summary><ol class="soft">${g.trace.map((t) => `<li>${esc(t)}</li>`).join("")}</ol></details>` : ""}
    ${r.status === "open" && hasModel ? `<div class="row" style="margin-top:8px"><button class="quiet" data-do="read" ${reading.has(r.id) ? "disabled" : ""}>Read again with the model</button></div>` : ""}
  </section>`;
}

function verdictCard(r) {
  const p = r.run?.plan ?? r.plan, [cls, label] = state(r);
  const run = r.run, off = busy ? "disabled" : "";
  let text = p.headline, buttons = "";
  if (r.status === "running") {
    text = `${run.message || "The agent was interrupted."} The steps after it have not started.`;
    buttons = `<button data-do="recover" ${off}>Recover the run</button><span class="soft">Asks the other system by booking key first, then goes on.</span>`;
  } else if (r.status === "done") {
    text = `Done. ${plural(run.steps.length, "step")}: the gear is booked${p.source ? `, ${p.source.trucks.length ? "the truck" : "the partner gear"} is booked` : ""}, the contract is changed and the reply is ready to send.`;
  } else if (r.status === "waiting") {
    text = "The question is in the outbox. Give the customer's answer:";
    buttons = p.questions.map((q) => q.kind === "item"
      ? q.options.map((o) => `<button class="quiet" data-do="answer" data-change="${q.change}" data-item="${o}" ${off}>${esc(itemName(o))}</button>`).join("")
      : `<label>Number<input id="answer-qty" type="number" min="1" value="1" style="width:110px"></label><button data-do="answer" data-change="${q.change}" ${off}>Send this answer</button>`).join("");
  } else if (r.status === "handed_over") {
    text = "Handed to a rep, with everything the agent found. Nothing is booked.";
  } else if (p.verdict === "ask") {
    buttons = `<button data-do="ask" ${off}>Ask the customer</button>`;
  } else if (p.verdict === "blocked") {
    buttons = `<button data-do="hand-over" ${off}>Hand it to a rep</button>`;
  } else {
    buttons = `<button data-do="approve" ${off}>${p.verdict === "alone" ? "Let it run" : "Approve and run"}</button><button class="quiet" data-do="hand-over" ${off}>Hand it to a rep</button>`;
  }
  const figures = p.verdict === "ask" || p.verdict === "blocked" ? "" : `<div class="figures">
    <div><b>${usd(p.value)}</b> <span>change to the order</span></div><div><b>${usd(p.cost)}</b> <span>trucks and partner gear</span></div>
    ${p.cost && p.margin !== null ? `<div><b>${p.margin}%</b> <span>margin left</span></div>` : ""}</div>`;
  return `<section class="card verdict ${cls}"><span class="tag ${cls}">${label}</span>
    <p class="asks"><b>${esc(world.orders[r.order].show)}</b> ${r.reading.changes.length ? `asks: ${esc(r.reading.changes.map((c) => changeText(c, before(r, world.orders[r.order]))).join(". "))}.` : "wrote. No change could be read."}</p>
    <p class="say">${esc(text)}</p>
    ${r.status === "open" && p.changed ? `<div class="changed"><b>What changed since the last plan</b><ul>${p.changed.map((c) => `<li>${esc(c)}</li>`).join("")}</ul></div>` : ""}
    ${figures}<div class="row end">${buttons}</div></section>`;
}

const share = (who, r) => (who === r.order ? "this order" : who.startsWith("SO-") ? `${who} ${world.orders[who]?.show ?? ""}` : who);
function sums(r, p, main) {
  const list = [];
  for (const x of main) {
    if (!x.need || !x.why) continue;
    for (const [d, w] of Object.entries(x.why)) {
      const out = w.out.reduce((n, [, q]) => n + q, 0);
      list.push(`${itemName(x.item)}, ${cat.depots[d]}: ${w.owns} owned${w.out.length ? `, less ${w.out.map(([who, q]) => `${q} for ${share(who, r)}`).join(", ")}` : ""} = ${w.left} free${out ? ` on the fullest day, ${day(w.day)}` : ""}`);
    }
  }
  const paid = p.rows.filter((x) => x.now !== x.was && cat.items[x.item].rate);
  if (paid.length && p.weeks) {
    const terms = paid.map((x, i) => `${x.now < x.was ? (i ? "− " : "−") : i ? "+ " : ""}${Math.abs(x.now - x.was)} × ${usd(cat.items[x.item].rate)}`).join(" ");
    list.push(`Change to the order: (${terms}) a week × ${plural(p.weeks, "week")}${p.discount ? `, less ${p.discount}% discount` : ""} = ${usd(p.value)}`);
  }
  if (p.cost && p.margin !== null) list.push(`Margin left: (${usd(p.value)} − ${usd(p.cost)}) ÷ ${usd(p.value)} = ${p.margin}%`);
  const partner = Object.entries(p.source?.partner ?? {});
  if (partner.length && p.weeks) list.push(`Partner gear: ${partner.map(([c, q]) => `${q} × ${usd(cat.items[c].partner_rate)}`).join(" + ")} a week × ${plural(p.weeks, "week")} = ${usd(p.source.partner_cost)}`);
  if (p.source?.trucks.length) list.push("A truck has one fixed price for each pair of depots, there and back");
  return list.length ? `<details class="sums"><summary>How these numbers are worked out</summary><ul>${list.map((t) => `<li>${esc(t)}</li>`).join("")}</ul></details>` : "";
}

function gearCard(r, order) {
  const p = r.run?.plan ?? r.plan;
  if (!p.rows?.length) return "";
  const main = p.rows.filter((x) => !x.accessory || x.short), acc = p.rows.filter((x) => x.accessory && !x.short && x.now !== x.was);
  const depots = [order.depot, ...Object.keys(cat.depots).filter((d) => d !== order.depot)];
  return `<section class="card"><h2>Where the gear comes from</h2>
    <div class="scroll"><table><thead><tr><th>Item</th><th class="num">Order now</th><th class="num">After</th><th class="num">Needed</th>${depots.map((d, i) => `<th class="num">${cat.depots[d]}${i ? "" : " (home)"}</th>`).join("")}<th class="num">Partner</th></tr></thead>
    <tbody>${main.map((x) => `<tr><td>${esc(itemName(x.item))}</td><td class="num">${x.was}</td><td class="num">${x.now}</td><td class="num">${x.need || ""}</td>
      ${depots.map((d, i) => `<td class="num ${!i && x.short ? "short" : ""}">${x.need ? x.shelf[d] : ""}</td>`).join("")}<td class="num">${x.need ? x.partner_left : ""}</td></tr>`).join("")}</tbody></table></div>
    <p class="soft" style="margin-top:6px">Depot columns show units free on every day, from the truck leaving until the gear is back and checked.${acc.length ? ` Goes with it: ${acc.map((x) => `${x.now > x.was ? "+" : ""}${x.now - x.was} ${esc(cat.items[x.item].many)}`).join(", ")}.` : ""}</p>
    ${sums(r, p, main)}
    ${p.options?.length ? `<h2 style="margin-top:14px">Ways to fill the gap</h2><div class="scroll"><table><thead><tr><th>Way</th><th class="num">Cost</th><th>What it takes</th></tr></thead><tbody>
      ${p.options.map((o, i) => `<tr class="${o.ok && !i ? "pick" : o.ok ? "" : "no"}"><td>${esc(o.name)}</td><td class="num">${usd(o.cost)}</td><td>${o.ok ? [
        ...o.trucks.map((t) => `${cat.depots[t.from]} sends ${Object.entries(t.lines).map(([c, q]) => esc(units(q, c))).join(", ")} on ${day(t.leaves)}, in ${plural(t.cases, "case")}`),
        ...Object.entries(o.partner).map(([c, q]) => `Partner supplies ${esc(units(q, c))}`)].join("; ") : `Not possible: ${esc(o.why_not)}`}</td></tr>`).join("")}</tbody></table></div>` : ""}
  </section>`;
}

function checksCard(r) {
  const p = r.run?.plan ?? r.plan;
  return `<section class="card"><h2>May it go ahead alone?</h2><ul class="checks">${p.rules.map((x) => `<li><span class="${x.ok ? "v" : "x"}" aria-label="${x.ok ? "passes" : "stops it"}">${x.ok ? "✓" : "✕"}</span><b>${x.name}</b><span>${esc(x.text)}</span></li>`).join("")}</ul></section>`;
}

const STEP = { pending: ["", "Not started"], sent: ["stopped", "Interrupted"], done: ["done", "Done"], unknown: ["stopped", "No answer"], refused: ["blocked", "Refused"], undone: ["", "Taken back"] };
const runCard = (run, title) => `<section class="card"><h2>${title}</h2><p class="soft">${esc(run.approved_by)} gave the go-ahead. ${esc(run.message)}</p>
  <ol class="steps">${run.steps.map((s) => `<li><span><span class="tag ${STEP[s.state][0]}">${STEP[s.state][1]}</span></span><div><b>${s.system}</b>: ${esc(s.action)}${s.result ? `<div>${esc(s.result)}</div>` : ""}<code>key ${esc(s.key)}</code></div></li>`).join("")}</ol></section>`;

function testCard(r, order) {
  if (r.status !== "open" || !r.plan.rows?.length) return "";
  const truck = r.plan.source?.trucks[0];
  const item = truck ? Object.keys(truck.lines)[0] : r.plan.rows.find((x) => x.need && !x.accessory)?.item ?? "PRF7";
  const depot = truck?.from ?? order.depot;
  const left = r.plan.rows.find((x) => x.item === item)?.shelf[depot] ?? 1;
  const outside = !!r.plan.source;
  return `<section class="card test"><h2>Make it hard for the agent</h2><p class="soft">${["alone", "approve"].includes(r.plan.verdict) ? `${r.id === "R1" && !r.plan.changed ? "Start here: press" : "Press"} <b>Book it for them</b>, so another rep takes gear this plan counts on. Then press <b>${r.plan.verdict === "alone" ? "Let it run" : "Approve and run"}</b> above.${outside ? " Or let the next booking system fail." : ""}` : "Let another rep book gear for the same days."}</p><div class="row end">
    <label>Another rep takes<input id="rival-qty" type="number" min="1" value="${Math.max(1, left - 4)}" style="width:84px"></label>
      <label>Item<select id="rival-item">${Object.entries(cat.items).map(([c, i]) => `<option value="${c}" ${c === item ? "selected" : ""}>${esc(i.name)}</option>`).join("")}</select></label>
      <label>Depot<select id="rival-depot">${Object.entries(cat.depots).map(([c, n]) => `<option value="${c}" ${c === depot ? "selected" : ""}>${n}</option>`).join("")}</select></label>
      <button class="quiet" data-do="rival" ${busy ? "disabled" : ""}>Book it for them</button>
    ${outside ? `<label>The next outside system the agent calls<select id="fault">${Object.entries(FAULTS).map(([k, v]) => `<option value="${k}" ${k === world.fault ? "selected" : ""}>${v}</option>`).join("")}</select></label>` : ""}</div></section>`;
}

function recordsCard(r) {
  const outside = Object.values(world.external).filter((x) => x.order === r.order), contracts = world.addenda.filter((a) => a.order === r.order);
  const mails = world.outbox.filter((m) => m.key.startsWith(`${r.id}-`));
  if (!outside.length && !contracts.length && !mails.length) return "";
  return `<section class="card"><h2>What the systems hold for ${esc(r.order)}</h2>${r.status === "running" ? `<p class="soft">You can see this. The agent cannot, until it asks.</p>` : ""}
    ${outside.length ? `<div class="scroll"><table><thead><tr><th>Outside booking</th><th>For</th><th class="num">Cost</th></tr></thead><tbody>${outside.map((x) => `<tr class="${x.cancelled ? "no" : ""}"><td>${esc(x.ref)}${x.cancelled ? " (cancelled)" : ""}</td><td>${esc(x.text)}</td><td class="num">${usd(x.cost)}</td></tr>`).join("")}</tbody></table></div>` : ""}
    ${contracts.map((a) => `<h2 style="margin-top:12px">Contract addendum ${esc(a.ref)}</h2><div class="scroll"><table><thead><tr><th>Line</th><th class="num">Was</th><th class="num">Is</th></tr></thead><tbody>${a.rows.map((x) => `<tr><td>${esc(x[0])}</td><td class="num">${esc(x[1])}</td><td class="num">${esc(x[2])}</td></tr>`).join("")}</tbody></table></div><p class="soft">${usd(a.value)} on the order. Agreed by: ${esc(a.approved_by)}</p>`).join("")}
    ${mails.map((m) => `<h2 style="margin-top:12px">${esc(m.kind)}, in the outbox (not sent)</h2><p class="soft">To ${esc(m.to)}</p><div class="letter">${esc(m.text)}</div>`).join("")}</section>`;
}

function pasteForm() {
  const first = Object.values(world.orders)[0];
  return `<details class="card" id="paste" ${draft ? "open" : ""}><summary>Paste your own email</summary><div class="form">
    <label>Order<select id="own-order">${Object.values(world.orders).map((o) => `<option value="${esc(o.id)}" ${draft?.order === o.id ? "selected" : ""}>${esc(o.id)} ${esc(o.show)}</option>`).join("")}</select></label>
    <label>From<input id="own-sender" value="${esc(draft?.sender ?? first.contact)}"></label>
    <label>Email<textarea id="own-text" maxlength="3000" placeholder="Please add 12 beams and drop the hazers.">${esc(draft?.text ?? "")}</textarea></label>
    <button data-do="paste" ${busy ? "disabled" : ""}>Plan this email</button></div></details>`;
}

function drawRequests() {
  const r = current(), order = world.orders[r.order];
  const n = world.requests.filter((x) => x.status === "open").length;
  $("requests").innerHTML = `<aside class="stack"><div>
      <button data-do="work" ${busy || !n ? "disabled" : ""}>Work through the inbox</button>
      <p class="soft" style="margin-top:6px">Does what its limits allow, asks what it must ask, leaves the rest to you.</p>
      <ul class="inbox">${world.requests.map((x) => { const [c, l] = state(x); return `<li><button data-open="${x.id}" ${x.id === r.id ? "aria-current=true" : ""}><b>${esc(x.subject)}</b><span class="soft">${esc(world.orders[x.order].show)}</span><span class="tag ${c}">${l}</span></button></li>`; }).join("")}</ul></div>
      ${pasteForm()}</aside>
    <div class="stack case">${verdictCard(r)}${testCard(r, order)}<div class="pair ${r.run ? "ran" : ""}"><div class="stack">${readingCard(r, order)}${r.run ? checksCard(r) : ""}</div>
      <div class="stack">${r.run ? runCard(r.run, "What the agent did, step by step") : ""}${recordsCard(r)}${gearCard(r, order)}${r.run ? "" : checksCard(r)}${r.past_runs.toReversed().map((x) => runCard(x, "Earlier run, taken back")).join("")}</div></div></div>`;
}

function drawLimits() {
  if (!replay) { $("limits").innerHTML = `<p class="load">Replaying the week…</p>`; return; }
  const a = replay.advice, l = replay.limits, inUse = Object.keys(LIMITS).every((k) => l[k] === world.limits[k]);
  const bad = replay.rows.filter((x) => x.mistake);
  const headline = `${replay.alone} of ${replay.rows.length} requests would go through alone. ${bad.length ? `A rep lead would have stopped ${bad.length} of them: ${bad.map((x) => `“${x.subject}”`).join(", ")}.` : replay.alone ? "A rep lead would have let them through too." : "A person sees every one."}`;
  const advice = a ? `${a.name}: change ${a.was.toLocaleString("en-US")} to ${a.value.toLocaleString("en-US")}. ${a.mistakes < replay.mistakes ? `That leaves ${plural(a.mistakes, "mistake")} instead of ${replay.mistakes}.` : `That saves ${replay.spent - a.spent} more minutes and keeps mistakes at ${a.mistakes}.`}`
    : bad.length ? "No single limit repairs this. Go back to the standard limits." : "No single limit saves more time without a mistake.";
  $("limits").innerHTML = `<div class="stack"><section class="card verdict ${bad.length ? "blocked" : "alone"}"><span class="tag ${bad.length ? "blocked" : "alone"}">${inUse ? "Limits in use" : "Limits on trial"}</span>
      <p class="say">${esc(headline)}</p>
      <div class="figures"><div><b>${replay.minutes} min</b> <span>by hand</span></div><div><b>${replay.spent} min</b> <span>with the agent</span></div><div><b>${replay.needless}</b> <span>held without need</span></div><div><b>${replay.read_right} of ${replay.rows.length}</b> <span>emails read right by the fixed rules</span></div></div>
      <form id="limit-form"><div class="limits-grid">${Object.entries(LIMITS).map(([k, [label, max]]) => `<label>${label}<input name="${k}" type="number" required min="0" max="${max}" step="1" value="${l[k]}"></label>`).join("")}</div>
      <div class="row"><button type="submit" ${busy ? "disabled" : ""}>Replay the week</button><button type="button" class="quiet" data-do="use" ${busy || inUse ? "disabled" : ""}>Use these limits</button><button type="button" class="quiet" data-do="standard" ${busy ? "disabled" : ""}>Standard limits</button></div></form></section>
    <section class="card"><h2>Best single change</h2><div class="row"><span>${esc(advice)}</span>${a ? `<button class="quiet" data-do="try" ${busy ? "disabled" : ""}>Try it</button>` : ""}</div></section>
    <section class="card"><h2>The sample week, request by request</h2><div class="scroll"><table><thead><tr><th>Request</th><th>The agent</th><th>Held by</th><th>What a rep lead says</th><th class="num">By hand</th><th class="num">With agent</th></tr></thead><tbody>
      ${replay.rows.map((x) => { const t = { alone: ["alone", "Goes alone"], approve: ["approve", "Needs an OK"], ask: ["ask", "Asks the customer"], blocked: ["blocked", "Goes to a rep"] }[x.verdict]; return `<tr class="${x.mistake ? "wrong" : ""}"><td><b>${esc(x.subject)}</b><div class="soft">${esc(x.show)}</div></td><td><span class="tag ${t[0]}">${t[1]}</span></td><td>${esc(x.verdict === "approve" ? x.held_by.join(", ") : "")}</td><td>${x.must_see ? "Must be seen" : "Fine alone"}. ${esc(x.why)}${x.mistake ? ". <b>The agent would have done it anyway</b>" : ""}</td><td class="num">${x.minutes}</td><td class="num">${x.spent}</td></tr>`; }).join("")}</tbody></table></div>
      <p class="soft" style="margin-top:8px">At any limit the agent still stops for rigging, a price request, an unknown sender, words it does not know, and a cost that brings no income. The minutes by hand are invented, and an approval counts as 4 minutes. Twelve requests show the trade, not a forecast.</p></section></div>`;
}

function draw() {
  if (!world || !cat) return;
  for (const id of ["requests", "limits"]) $(id).hidden = id !== tab;
  for (const b of document.querySelectorAll("[data-tab]")) {
    if (b.dataset.tab === tab) b.setAttribute("aria-current", "page"); else b.removeAttribute("aria-current");
  }
  if (tab === "requests") drawRequests(); else drawLimits();
}

async function readWithModel(force) {
  const r = current();
  if (!hasModel || r.status !== "open" || (!force && (r.reading.by === "model" || r.reading.changes.some((c) => c.note.startsWith("The customer")) || triedModel.has(r.id + r.text)))) return;
  triedModel.add(r.id + r.text);
  // A slow model must not lock the page: the plan from the fixed rules can be used meanwhile.
  reading.add(r.id);
  draw();
  try { await call("POST", `/api/requests/${r.id}/read`, { by: "model" }); } catch (e) { if (force) say(e.message, "bad"); }
  reading.delete(r.id);
  draw();
}

// The inbox can be longer than the screen, and what it opens is at the top.
const toCase = () => { if (document.querySelector(".case").getBoundingClientRect().top < 0) $("requests").scrollIntoView(); };

const runReplay = (limits) => doing("replay", async () => { replay = await call("POST", "/api/replay", limits); });

const actions = {
  approve: (r) => call("POST", `/api/requests/${r.id}/approve`, { fingerprint: r.plan.fingerprint }),
  recover: async (r) => { await call("POST", `/api/requests/${r.id}/recover`); 
    const found = current().run.steps.some((s) => s.result.includes("Not booked again"));
    say(found ? "Recovered. The first booking was there, so it was not made again." : "Recovered. The step had not been done, so it was done now.", "good");
  },
  ask: (r) => call("POST", `/api/requests/${r.id}/ask`),
  "hand-over": (r) => call("POST", `/api/requests/${r.id}/hand-over`),
  answer: (r, b, form) => call("POST", `/api/requests/${r.id}/answer`, { change: Number(b.dataset.change), item: b.dataset.item ?? null, qty: b.dataset.item ? null : form.answer }),
  rival: async (r, b, form) => { const d = await call("POST", `/api/requests/${r.id}/rival`, form.rival); say(`${d.detail}.`); },
  work: async () => {
    const d = await call("POST", "/api/work");
    const parts = [`${plural(d.done.length, "request")} done alone`, `${plural(d.asked.length, "question")} written`, `${d.waiting} left for you`];
    if (d.stopped.length) parts.push(`${d.stopped.length} stopped half way`);
    say(`${parts.join(", ")}.`, "good");
  },
  paste: async (r, b, form) => {
    draft = form.own;
    const d = await call("POST", "/api/requests", form.own);
    go(() => { open = d.id; });
    draft = undefined;
  },
};

document.addEventListener("click", async (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  if (b.dataset.tab) {
    go(() => { tab = b.dataset.tab; });
    say("");
    draw();
    if (tab === "limits" && !busy) await runReplay(world.limits);
  } else if (b.dataset.open) {
    if (busy) return;
    go(() => { open = b.dataset.open; });
    say("");
    draw();
    toCase();
    await readWithModel(false);
  } else if (b.id === "jump") {
    if (tab !== "requests") { go(() => { tab = "requests"; }); draw(); }
    document.querySelector("aside").scrollIntoView();
  } else if (b.id === "reset") {
    await doing("reset", async () => { await call("POST", "/api/reset"); go(() => { open = "R1"; }); draft = replay = undefined; triedModel.clear(); say("The sample week is back as it was.", "good"); });
    if (tab === "limits") await runReplay(world.limits);
  } else if (b.dataset.do === "read") await readWithModel(true);
  else if (b.dataset.do === "try") await runReplay({ ...replay.limits, [replay.advice.limit]: replay.advice.value });
  else if (b.dataset.do === "standard") await runReplay(cat.limits);
  else if (b.dataset.do === "use") {
    await doing("use", async () => { await call("PUT", "/api/limits", replay.limits); say("In use. Every open request was judged again.", "good"); });
  } else if (b.dataset.do) {
    // Drawing replaces the inputs, so their values are taken first.
    const form = {
      answer: Number($("answer-qty")?.value) || null,
      rival: { qty: Number($("rival-qty")?.value), item: $("rival-item")?.value, depot: $("rival-depot")?.value },
      own: { order: $("own-order")?.value, sender: $("own-sender")?.value.trim(), text: $("own-text")?.value },
    };
    await doing(b.dataset.do, () => actions[b.dataset.do](current(), b, form));
    if (["rival", "work"].includes(b.dataset.do)) return;  // the message says it, and the next press is right here
    toCase();
    if (b.dataset.do === "paste" && !draft) { await readWithModel(false); }
  }
});

document.addEventListener("change", (e) => {
  if (e.target.id === "fault") doing("fault", () => call("PUT", "/api/fault", { fault: e.target.value }));
  if (e.target.id === "own-order") { $("own-sender").value = world.orders[e.target.value].contact; keepDraft(); }
});
// The form is drawn anew after each action, so what a visitor typed is kept here.
const keepDraft = () => { draft = { order: $("own-order").value, sender: $("own-sender").value, text: $("own-text").value }; };
document.addEventListener("input", (e) => { if (e.target.closest("#paste")) keepDraft(); });
document.addEventListener("toggle", (e) => { if (e.target.id === "paste") { if (e.target.open) keepDraft(); else draft = undefined; } }, true);
document.addEventListener("submit", (e) => {
  e.preventDefault();
  if (e.target.id === "limit-form") runReplay(Object.fromEntries([...new FormData(e.target)].map(([k, v]) => [k, Number(v)])));
});

addEventListener("popstate", async () => {
  if (!world) return;
  follow();
  say("");
  draw();
  if (tab === "limits" && !replay && !busy) await runReplay(world.limits);
});

try {
  cat = await (await fetch("/api/catalogue")).json();
  $("today").textContent = `Invented data. Today is ${cat.today}`;
  await openWorkspace();
  follow();
  draw();
  if (tab === "limits") await runReplay(world.limits); else await readWithModel(false);
} catch (e) {
  say(e.message, "bad");
}
