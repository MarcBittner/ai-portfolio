const $ = (s) => document.querySelector(s);
const esc = (x) => String(x ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const money = (x) => "$" + Math.round(x).toLocaleString("en-US");
const KEY = "plant-cutoff-1";
const TITLES = { leave: "Leave it connected", unplug: "Pull the plug", smallest: "Smallest safe cut" };
let input, at = "02:10", a = null, pick = "smallest", error = "", busy = false, files = false, note = false, turn = 0;

const list = (x) => (x.length < 2 ? x.join("") : x.slice(0, -1).join(", ") + " and " + x.at(-1));
const many = (n, one, more = one + "s") => `${n} ${n === 1 ? one : more}`;
const opt = (k) => a.options.find((o) => o.key === k);
const pol = (id) => `policy ${id}${a.policies[id] ? ` (${a.policies[id]})` : ""}`;
function clock(h) {
  const [hh, mm] = at.split(":").map(Number), m = Math.round(hh * 60 + mm + h * 60), d = Math.floor(m / 1440);
  return `${String(Math.floor(m / 60) % 24).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}${d ? ` +${d}d` : ""}`;
}
function hours(h) {
  const m = Math.round(h * 60);
  return m < 60 ? `${m} min` : m % 60 ? `${Math.floor(m / 60)} h ${m % 60} min` : `${m / 60} h`;
}
function say(text) { $("#say").textContent = text; clearTimeout(say.t); say.t = setTimeout(() => ($("#say").textContent = ""), 3500); }
function save() { try { sessionStorage.setItem(KEY, JSON.stringify({ input, at })); } catch { /* the page works without it */ } }

async function call(path, body) {
  let r;
  try { r = await fetch(path, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body), signal: AbortSignal.timeout(20000) } : { signal: AbortSignal.timeout(20000) }); } catch (e) { if (e.name === "TimeoutError") throw new Error("The server did not answer within 20 seconds. Your entries are kept."); throw new Error("No connection to the server. Your entries are kept. Try again in a moment."); }
  const data = await r.json().catch(() => null);
  if (!r.ok || !data) throw new Error(data?.error || `The server answered with fault ${r.status}. Try again in a moment.`);
  return data;
}
async function work(next = input) {
  const mine = ++turn;
  busy = true; draw();
  try {
    const r = await call("api/answer", next);
    if (mine !== turn) return false;
    a = r; input = next; error = ""; save();
  } catch (e) {
    if (mine !== turn) return false;
    error = e.message;
  }
  busy = false; draw();
  return !error;
}

function hosts() {
  const nets = {};
  for (const s of a.systems) (nets[a.segments[s.name]] ||= []).push(s);
  return Object.entries(nets).map(([net, rows]) => `<div class="net">${esc(net)}</div>` + rows.map((s) => {
    const v = input.incident.states[s.name] || "";
    return `<label class="host"><b>${esc(s.name)}</b><span class="small soft">${esc(s.what)}</span><select class="${v}" data-host="${esc(s.name)}" data-key="h-${esc(s.name)}"><option value="">Clean</option><option value="suspected" ${v === "suspected" ? "selected" : ""}>Suspected</option><option value="confirmed" ${v === "confirmed" ? "selected" : ""}>Confirmed</option></select></label>`;
  }).join("")).join("");
}
function choice(o) {
  const safe = !o.plant_reached.length, down = o.lines.filter((l) => l.down_hours > 0);
  const cut = o.key === "leave" ? "No policy changes." : o.key === "unplug" ? `Switches off ${many(o.cut.length, "policy", "policies")}: every one between IT and the plant.` : o.cut.length ? `Changes ${many(o.cut.length, "policy", "policies")}: ${o.cut.join(", ")}.` : "No policy has to change.";
  const shut = Object.entries(input.incident.states).filter(([, v]) => v === "confirmed").map(([k]) => k);
  const rest = a.already_inside.length ? "Rest of the plant out of reach" : "Plant out of reach", marked = Object.keys(input.incident.states).length;
  const also = o.key === "smallest" && shut.length ? ` Shuts out ${esc(list(shut))}.` : "";
  return `<div class="choice ${o.key === pick ? "on" : ""} ${safe ? (o.key === "smallest" ? "good" : "") : "bad"}"><h3>${TITLES[o.key]} ${o.key === "smallest" && marked ? '<span class="tag green">Advised</span>' : ""}</h3>
    <div>${safe ? '<span class="tag green">' + rest + "</span>" : `<span class="tag red">${many(o.plant_reached.length, "plant system")} in reach</span>`}</div>
    ${o.at_stake ? `<div><div class="fig">${money(o.at_stake)}</div><span class="small soft">at stake if the malware gets in, to rebuild ${esc(list(o.lines_hit.map((l) => `${l.line} (${hours(l.rebuild_hours)})`)))}</span></div>` : `<div><div class="fig">${money(o.loss)}</div><span class="small soft">lost production in ${hours(a.clean_hours)}</span></div>`}
    <div class="small">${down.length ? "Stops: " + down.map((l) => `${esc(l.line)} ${hours(l.down_hours)}`).join(", ") + "." : o.at_stake ? "No connection is lost." : "No line stops."}${o.at_stake && o.loss ? ` ${money(o.loss)} lost production on top.` : ""}</div>
    <div class="small soft">${cut}${also}</div><button data-pick="${o.key}" data-key="p-${o.key}" ${o.key === pick ? 'aria-pressed="true"' : ""}>${o.key === pick ? "Shown below" : `Show ${TITLES[o.key].toLowerCase()}`}</button></div>`;
}
function advice() {
  const s = opt("smallest"), u = opt("unplug"), l = opt("leave"), out = [];
  if (!Object.keys(input.incident.states).length) return "Mark a system as suspected or confirmed to start.";
  if (!l.plant_reached.length) out.push(`The malware has no way into the ${a.already_inside.length ? "rest of the " : ""}plant through this firewall on the ports it spreads on.`);
  else {
    const e = l.entry, last = e.at(-1);
    out.push(`<b>Do not leave it.</b> The shortest way in: ${esc(e[0].from)} ${e.map((x) => `→ ${esc(x.to)} (${x.policy === null ? "same network" : esc(pol(x.policy)) + ", " + esc(a.ports[x.port])})`).join(" ")}.`);
    if (last) out.push(s.loss < u.loss ? `<b>Do not pull the plug either.</b> The smallest cut keeps the plant out of reach as well and saves ${money(u.loss - s.loss)} of production.` : "Pulling the plug costs the same as the smallest cut, but it switches off more.");
  }
  const kept = s.lost.length ? `Still lost with the smallest cut: ${s.lost.map(esc).join(", ")}.` : "";
  if (kept) out.push(kept);
  if (a.already_inside.length) out.push(`<b>Already in the plant:</b> ${a.already_inside.map(esc).join(", ")}. A firewall cannot stop malware inside one network. Unplug the marked systems at the switch.`);
  if (s.stopped.length) out.push(`<b>Down in all three choices:</b> ${esc(list(s.stopped))}, because a system of its own is confirmed.`);
  const by = s.closes.map((x) => `${esc(list(x.from))} to ${esc(list(x.to))} (policy ${esc(x.policy)})`);
  if (by.length) out.push(`<b>Not in the dollars:</b> the smallest cut also closes ${ports()} from ${by.join(", ")}${s.kept.length ? `, except ${esc(list(s.kept))}` : ""}. Tell the people who work there.`);
  return out.join(" ");
}
const ports = () => esc(list([...new Set(Object.values(a.ports))]));
function lead() {
  const s = opt("smallest"), u = opt("unplug"), l = opt("leave");
  if (!Object.keys(input.incident.states).length) return "Nothing is marked. Mark an infected system below.";
  const shut = Object.entries(input.incident.states).filter(([, v]) => v === "confirmed").map(([k]) => k), also = shut.length ? ` Shut out ${esc(list(shut))} at the firewall.` : "";
  if (!l.plant_reached.length) return `<b>Answer: no other cut is needed to protect the ${a.already_inside.length ? "rest of the " : ""}plant.${also}</b> The malware has no way there on the ports it spreads on.`;
  return `<b>Answer: change ${many(s.cut.length, "policy", "policies")}, ${s.loss < u.loss ? "do not pull the plug" : "it costs no more than pulling the plug"}.${also}</b> Lost production ${money(s.loss)}. Pulling the plug: ${money(u.loss)}. Leaving it: ${many(l.plant_reached.length, "plant system")} in reach.`;
}
function timeline(o) {
  const end = a.clean_hours, step = end <= 12 ? 2 : end <= 36 ? 6 : end <= 96 ? 12 : 48, marks = [];
  for (let h = 0, i = 0; h < end; h += step, i++) marks.push(`<span class="${i % 2 || h / end > 0.7 ? "odd" : ""}" style="left:${(h / end) * 100}%">${clock(h)}</span>`);
  return `<div class="time"><div class="t"><span></span><div class="axis">${marks.join("")}</div><span class="small soft">Lost</span></div>${o.lines.map((l) => `<div class="t"><span><b>${esc(l.line)}</b><br><span class="small soft">${money(l.cost_per_hour)}/h</span></span><div class="lane">${l.down.map(([x, y]) => `<i class="${y - x < end / 3 ? "thin" : ""}" style="left:${(x / end) * 100}%;width:${((y - x) / end) * 100}%" title="Down ${clock(x)} to ${clock(y)}">${y - x > end / 12 ? `<span>down ${clock(x)}</span>` : ""}</i>`).join("")}</div><span>${money(l.down_hours * l.cost_per_hour)}</span></div>`).join("")}</div>${o.plant_reached.length ? '<p class="small" style="margin-top:8px">Green counts lost connections only. If the malware gets in, these lines stop too.</p>' : ""}`;
}
function map(o) {
  const nets = {};
  for (const s of a.systems) (nets[a.segments[s.name]] ||= []).push(s);
  const plant = Object.values(nets).flat().filter((s) => s.zone === "ot").map((s) => a.segments[s.name]);
  const first = o.entry.length ? o.entry : null;
  return `<div class="map">${Object.entries(nets).map(([n, rows]) => `<div class="seg ${plant.includes(n) ? "plant" : ""}"><b>${esc(n)}</b>${plant.includes(n) ? ' <span class="small soft">plant</span>' : ""}${rows.map((s) => {
    const hit = o.reached.includes(s.name), st = input.incident.states[s.name];
    return `<div class="${hit ? "hit" : ""}">${esc(s.name)} ${st || (hit ? "in reach" : "out of reach")}</div>`;
  }).join("")}</div>`).join("")}</div>
  ${first ? `<p class="small"><b>Way in:</b> ${esc(first[0].from)} ${first.map((x) => `→ ${esc(x.to)} by ${x.policy === null ? "the shared network" : `${esc(pol(x.policy))} on ${esc(a.ports[x.port])}, tcp/${x.port}`}`).join(" ")}</p>` : ""}
  ${o.still_open.length ? `<p class="small"><b>Still open into the plant</b> from systems in reach, on ports outside the list: ${o.still_open.map((x) => `${esc(pol(x.policy))} on ${esc(x.ports.join(", "))}`).join("; ")}. Watch these.</p>` : ""}
  <p class="small soft">In reach means: by ${ports()}, or on the same network. Those are the ways this page counts as spreading.</p>`;
}
function tasks(o) {
  const t = o.tasks.map((x) => `<tr><td data-l="Who" class="nw">Person ${x.who}</td><td><b>${esc(x.do)}</b><br><span class="small soft">for ${esc(x.line)}: ${esc(x.need.toLowerCase())}</span></td><td data-l="Start">${clock(x.start)}</td><td data-l="Done">${clock(x.done)}</td><td data-l="Line stops at">${clock(x.due)} ${x.done > x.due + 1e-9 ? '<span class="tag red">too late</span>' : '<span class="tag green">in time</span>'}</td></tr>`).join("");
  return `<div class="panel"><h2>By hand, in this order</h2>${t ? `<table class="cards"><thead><tr><th>Who</th><th>Job</th><th>Start</th><th>Done</th><th>Line stops at</th></tr></thead><tbody>${t}</tbody></table>` : `<p>${o.lost.length ? "No manual job helps here." : "Nothing to do by hand: the plant loses no connection it needs."}</p>`}${o.helpless.length ? `<p class="small" style="margin-top:8px"><b>Nobody or nothing to bridge:</b> ${o.helpless.map(esc).join(", ")}.</p>` : ""}</div>`;
}
function restore(o) {
  const r = o.restore.map((x) => `<tr><td data-l="System"><b>${esc(x.system)}</b></td><td>${x.need ? esc(x.need) : "The system itself"}, ${esc(x.line)}</td><td data-l="Back by">${x.by === null ? "can wait" : x.by >= a.clean_hours ? "after the cleaning" : x.by === 0 ? "<b>now, line is down</b>" : `<b>${clock(x.by)}</b>`}</td>${x.by === null ? "<td></td>" : `<td data-l="Then per hour">${money(x.cost_per_hour)}</td>`}</tr>`).join("");
  return `<div class="panel"><h2>Bring back first</h2>${r ? `<table class="cards"><thead><tr><th>System</th><th>Connection</th><th>Back by</th><th>Then per hour</th></tr></thead><tbody>${r}</tbody></table>` : "<p>No connection of the plant is lost.</p>"}</div>`;
}
function change(o) {
  if (!o.change) return "";
  return `<section class="panel"><div class="row end"><h2>The firewall change</h2><div class="row"><button class="go" data-do="copy">Copy the change</button><button data-do="copyback">Copy the way back</button></div></div>
    <p class="small soft">FortiOS commands for the loaded config. This text was run on a copy of that config and the result judged again: ${o.plant_reached.length ? many(o.plant_reached.length, "plant system") + " in reach" : "no clean plant network in reach"}. ${o.key === "smallest" ? `${o.switched_off.length ? `Policy ${o.switched_off.join(", ")} carries nothing the plant sheet asks for, so it is switched off. ` : ""}${o.kept.length ? `Kept open on purpose: ${o.kept.map(esc).join(", ")}. ` : ""}` : ""}Nothing is sent to a device. Sessions that are already open are not looked at: check them on the firewall.</p><pre tabindex="0">${esc(o.change)}</pre><details><summary>The way back</summary><pre tabindex="0">${esc(o.rollback)}</pre></details></section>`;
}
function noteText(o) {
  const st = Object.entries(input.incident.states), L = [];
  L.push(`DECISION at ${at}: ${TITLES[o.key]}.`, `Seen: ${st.length ? st.map(([k, v]) => `${k} ${v}`).join(", ") : "nothing yet"}. Cleaning is expected to take ${hours(a.clean_hours)}.`);
  L.push(o.plant_reached.length ? `Risk: ${o.plant_reached.join(", ")} can be reached. Rebuild would cost ${money(o.at_stake)}.` : `${a.already_inside.length ? `Malware is marked in ${list(a.already_inside)}. The rest of the plant` : "The plant"} is out of reach over the ports the malware spreads on.`);
  if (o.closes.length) L.push(`Also closed: ${o.closes.map((x) => `${list(x.from)} to ${list(x.to)}`).join(", ")} for ${list([...new Set(Object.values(a.ports))])}.`);
  L.push(`Lost production: ${money(o.loss)}.`, "", "PLANT MANAGER");
  for (const l of o.lines) L.push(l.down.length ? `- ${l.line}: down ${l.down.map(([x, y]) => `${clock(x)} to ${clock(y)}`).join(", ")}.` : `- ${l.line}: keeps running.`);
  L.push("", "ON CALL");
  if (o.cut.length) L.push(`- Firewall: ${o.key === "unplug" ? "switch off" : "change"} policies ${o.cut.join(", ")}.`);
  if (o.key === "smallest" && st.some(([, v]) => v === "confirmed")) L.push(`- Firewall: shut out ${list(st.filter(([, v]) => v === "confirmed").map(([k]) => k))}.`);
  for (const t of o.tasks) L.push(`- Person ${t.who}, ${clock(t.start)}: ${t.do}. Done ${clock(t.done)}.`);
  if (!o.cut.length && !o.tasks.length) L.push("- Nothing.");
  const back = o.restore.filter((x) => x.by !== null && x.by < a.clean_hours);
  if (back.length) L.push("", "BRING BACK FIRST", ...back.map((x) => `- ${x.system} for ${x.line} ${x.by === 0 ? "now, down at" : `by ${clock(x.by)}, then`} ${money(x.cost_per_hour)} an hour.`));
  return L.join("\n");
}
function filesPanel() {
  return `<section class="panel" id="files"><div class="row end"><h2>Your config and plant sheet</h2><button data-do="closefiles">Close</button></div>
    <p class="small soft">Paste a FortiOS config (interfaces, addresses, services, policies; IPv4, one VDOM) and say what the plant needs. Take out secrets first; this page does not need them. The text is used for the answer and not stored on the server.</p>
    <div class="duo"><div><label for="f-config"><b>Firewall config</b></label> <input type="file" id="f-file" aria-label="Load a config file"><textarea id="f-config" rows="20" spellcheck="false">${esc(input.config)}</textarea></div><div><label for="f-sheet"><b>Plant sheet</b></label><textarea id="f-sheet" rows="22" spellcheck="false">${esc(input.sheet)}</textarea></div></div>
    <p class="row"><button class="go" data-do="use">Judge this config</button></p></section>`;
}
function draw() {
  const key = document.activeElement?.dataset?.key, open = [...document.querySelectorAll("details")].map((d) => d.open);
  const typed = $("#f-config") && { c: $("#f-config").value, s: $("#f-sheet").value };
  let h = error ? `<div class="error" role="alert">${esc(error)}${/[.?!]$/.test(error) ? "" : "."} ${a ? "The answer below is the last good one. " : ""}${a && files ? "" : '<button data-do="retry">Try again</button>'}</div>` : "";
  if (a) {
    const o = opt(pick), st = Object.keys(input.incident.states), ot = a.already_inside.length;
    h += `<section class="top"><div class="panel"><h1>${ot ? "Malware on the plant side. What do you cut?" : "Malware on the IT side. Do you cut the plant off?"}</h1><p class="lead">${lead()}</p><p>Mark what is infected. The answer changes at once, from the firewall policies and what each line needs.</p>
      <div class="hosts">${hosts()}</div>
      <div class="row"><label>Now <input type="time" value="${esc(at)}" data-set="at" data-key="at"></label><label>Hours to clean <input class="n" type="number" min="1" max="336" value="${a.clean_hours}" data-set="clean_hours" data-key="ch"></label><label>People on site <input class="n" type="number" min="0" max="10" value="${input.incident.staff}" data-set="staff" data-key="st"></label></div></div>
      <div><div class="choices">${a.options.map(choice).join("")}</div><p class="say">${advice()}</p>
      ${a.warnings.length ? `<div class="say" style="border-color:#c98a00"><b>Check first</b><ul class="small">${a.warnings.map((w) => `<li>${esc(w)}</li>`).join("")}</ul></div>` : ""}
      <div class="panel" style="margin-top:16px"><div class="row end"><h2>${TITLES[pick]}: the lines from ${esc(at)}</h2><button data-do="note" data-key="note">Write the call note</button></div>${timeline(o)}</div></div></section>
      ${note ? `<section class="panel" id="note"><div class="row end"><h2>Call note</h2><div class="row"><button data-do="copynote">Copy the note</button><button data-do="closenote">Close</button></div></div><pre class="note">${esc(noteText(o))}</pre></section>` : ""}
      <section class="duo">${tasks(o)}${restore(o)}</section>
      <section class="panel"><h2>${TITLES[pick]}: where the malware can get to</h2>${st.length ? map(o) : "<p>Nothing is marked.</p>"}</section>${change(o)}`;
  }
  if (files && input) h += filesPanel();
  $("#app").innerHTML = h || "<p>Reading the firewall config.</p>";
  if (typed && $("#f-config")) { $("#f-config").value = typed.c; $("#f-sheet").value = typed.s; }
  document.querySelectorAll("details").forEach((d, i) => { d.open = !!open[i]; });
  $("#app").classList.toggle("busy", busy);
  if (key) document.querySelector(`[data-key="${CSS.escape(key)}"]`)?.focus({ preventScroll: true });
}
const show = (id) => $(id)?.scrollIntoView({ behavior: "smooth", block: "start" });
async function copy(text) { try { await navigator.clipboard.writeText(text); say("Copied."); } catch { say("The browser did not allow copying. Mark the text and copy it."); } }
async function reset() {
  const s = await call("api/sample");
  a = null; pick = "smallest"; at = "02:10"; files = note = false; error = ""; $("#app").innerHTML = "";
  await work(s);
}
const todo = {
  async reset() { await reset(); if (!error) say("Sample data is back."); },
  async retry() { if (a) await work(); else await start(); },
  files() { files = true; draw(); show("#files"); }, closefiles() { files = false; draw(); },
  async use() {
    const ok = await work({ config: $("#f-config").value, sheet: $("#f-sheet").value, incident: { ...input.incident, states: {} } });
    if (ok) { files = false; draw(); say("Read. Now mark what is infected."); }
    scrollTo(0, 0);
  },
  note() { note = true; draw(); show("#note"); }, closenote() { note = false; draw(); },
  copy: () => copy(opt(pick).change), copyback: () => copy(opt(pick).rollback), copynote: () => copy(noteText(opt(pick))),
};
document.addEventListener("click", async (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  if (b.dataset.pick) { pick = b.dataset.pick; draw(); } else if (b.dataset.do) {
    try { await todo[b.dataset.do](); } catch (x) { error = x.message; busy = false; draw(); }
  }
});
document.addEventListener("change", async (e) => {
  const el = e.target, d = el.dataset;
  if (el.id === "f-file" && el.files[0]) {
    if (el.files[0].size > 1_000_000) { say("That file is over one million characters."); el.value = ""; return; }
    $("#f-config").value = await el.files[0].text(); return;
  }
  if (d.set === "at") { if (el.value) { at = el.value; save(); } draw(); return; }
  if (!d.host && !d.set) return;
  if (d.set && (el.value === "" || !el.checkValidity())) { say(`Enter a whole number from ${el.min} to ${el.max}.`); el.value = el.defaultValue; return; }
  const incident = structuredClone(input.incident);
  if (d.host) { if (el.value) incident.states[d.host] = el.value; else delete incident.states[d.host]; } else incident[d.set] = +el.value;
  input = { ...input, incident };
  work();
});
async function start() {
  try {
    let kept; try { kept = JSON.parse(sessionStorage.getItem(KEY)); } catch { /* start fresh */ }
    if (kept?.input?.config) { at = kept.at; input = kept.input; if (await work()) return; }
    await reset();
  } catch (x) { error = x.message; draw(); }
}
start();
