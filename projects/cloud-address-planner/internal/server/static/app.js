const $ = id => document.getElementById(id);
let scenarios = [];

function el(tag, text, cls) {
  const e = document.createElement(tag);
  if (text !== undefined) e.textContent = text;
  if (cls) e.className = cls;
  return e;
}

async function send(url, body, out) {
  out.replaceChildren(el("p", "Working…", "muted"));
  try {
    const r = await fetch(url, {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)});
    const data = await r.json();
    if (r.ok) { out.replaceChildren(); return data; }
    out.replaceChildren(el("p", data.error, "verdict bad"));
  } catch (e) {
    out.replaceChildren(el("p", "The server did not answer. Try again.", "verdict bad"));
  }
  return null;
}

async function check() {
  const out = $("overlaps");
  const d = await send("api/check", {fleet: $("fleet").value}, out);
  if (!d) return;
  const n = d.overlaps.length;
  out.append(el("p", n ? `${n} overlap${n > 1 ? "s" : ""} in ${d.networks} networks` : `No overlap in ${d.networks} networks`, "verdict " + (n ? "bad" : "good")));
  for (const o of d.overlaps) out.append(el("div", `${o.a} (${o.a_range}) and ${o.b} (${o.b_range}): ${o.effect}`, "row"));
}

async function allocate() {
  const out = $("plan");
  const d = await send("api/allocate", {fleet: $("fleet").value, name: $("name").value.trim(), cloud: $("cloud").value, nodes: Number($("nodes").value), pods_per_node: Number($("ppn").value), growth_percent: Number($("growth").value)}, out);
  if (!d) return;
  out.append(el("p", `Nodes ${d.network.nodes}, pods ${d.network.pods}`, "verdict good"));
  for (const w of d.why) out.append(el("div", w, "row"));
  out.append(el("pre", d.terraform));
  const add = el("button", "Add it to the list", "ghost");
  add.type = "button";
  add.onclick = () => { $("fleet").value = $("fleet").value.replace(/\s*$/, "\n") + d.line + "\n"; add.disabled = true; add.textContent = "Added"; check(); };
  out.append(add);
}

async function trace() {
  const out = $("result");
  const d = await send("api/trace", {path: $("path").value}, out);
  if (!d) return;
  out.append(el("p", d.verdict, "verdict " + (d.delivered ? "good" : "bad")));
  for (const s of d.steps) out.append(el("div", `${s.ok ? "✓" : "✗"} ${s.name}: ${s.note}`, "row " + (s.ok ? "" : "bad")));
  if (d.fix) out.append(el("p", "Fix: " + d.fix));
}

function pick() {
  $("path").value = scenarios.find(s => s.id === $("case").value).text;
  $("result").replaceChildren();
}

const steps = [
  ["s-fleet", "These networks are invented. One of them was added without looking: the check shows which range it collides with, and that the two are already linked.", check],
  ["s-alloc", "A new cluster: 120 nodes with room to grow. The planner counts the provider's reserved addresses, picks free aligned blocks and writes the Terraform.", allocate],
  ["s-trace", "An Azure to Google Cloud connection that hangs. The request arrives, but the reply follows the default route to the internet.", () => { $("case").value = "return"; pick(); return trace(); }],
  ["s-trace", "Pings work and large transfers hang: VXLAN inside IPsec no longer fits the link. Change the packet size to 1377 and trace again.", () => { $("case").value = "mtu"; pick(); return trace(); }],
];
let at = 0;

function show() {
  for (const s of document.querySelectorAll(".lit")) s.classList.remove("lit");
  const [id, text, run] = steps[at];
  $("tour").hidden = false;
  document.body.classList.add("touring");
  $("tour-text").textContent = `${at + 1} of ${steps.length}. ${text}`;
  $("next").textContent = at === steps.length - 1 ? "Finish" : "Next";
  $(id).classList.add("lit");
  run().then(() => $(id).querySelector(".answer").scrollIntoView({behavior: "smooth", block: "nearest"}));
}

function end() {
  $("tour").hidden = true;
  document.body.classList.remove("touring");
  for (const s of document.querySelectorAll(".lit")) s.classList.remove("lit");
}

$("start").onclick = () => { at = 0; show(); };
$("next").onclick = () => { if (++at < steps.length) show(); else end(); };
$("close").onclick = end;
$("check").onclick = check;
$("allocate").onclick = allocate;
$("trace").onclick = trace;
$("case").onchange = pick;

fetch("api/examples").then(r => r.json()).then(d => {
  scenarios = d.scenarios;
  $("fleet").value = d.fleet;
  for (const s of scenarios) { const o = el("option", s.title); o.value = s.id; $("case").append(o); }
  pick();
});
