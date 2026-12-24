const $ = (id) => document.getElementById(id);
const BOXES = ["A-outer", "A-inner", "B-inner", "B-outer"];
const ORDERS = { near: "Box by box, near end first", far: "Box by box, far end first", safe: "Safe order" };
const SVG = "http://www.w3.org/2000/svg";

let lab;        // the reader's input, exactly as it is sent
let result;     // the last check of it
let plan;       // orders for it
let walk;       // the order on screen, played
let order = [];
let shown = "far";
let power = null;
let view = { box: "B-outer", mode: "view", line: 0 };
let turn = 0;
let plays = 0;
let busy = 0;
let toastTimer;

function h(tag, props = {}, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (k in el && k !== "list") el[k] = v;
    else if (v !== undefined && v !== false) el.setAttribute(k, v);
  }
  el.append(...kids.flat().filter((x) => x !== null && x !== undefined && x !== false));
  return el;
}
function s(tag, props, text) {
  const el = document.createElementNS(SVG, tag);
  for (const [k, v] of Object.entries(props)) el.setAttribute(k, v);
  if (text) el.textContent = text;
  return el;
}
const site = (x) => lab.sites[x === "A" ? 0 : 1];
const host = (b) => result.boxes[b].host;
const state = (up) => h("span", { className: up ? "up" : "down" }, up ? "up" : "down");

async function call(path, body) {
  let r;
  try {
    r = await fetch(`/api/${path}`, body && {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
    });
  } catch {
    throw new Error("The server did not answer. Your input is still here: try again in a few seconds.");
  }
  if (!r.ok) {
    const d = await r.json().catch(() => ({}));
    throw new Error(typeof d.detail === "string" ? d.detail : `The server answered ${r.status}. Try again.`);
  }
  return r;
}
const json = async (path, body) => (await call(path, body)).json();

function toast(text, ms) {
  clearTimeout(toastTimer);
  $("toast").textContent = text;
  $("toast").hidden = !text;
  if (ms) toastTimer = setTimeout(() => { $("toast").hidden = true; }, ms);
}
const count = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;

async function guard(work) {
  busy += 1;
  const slow = setTimeout(() => toast("Working…"), 300);
  try {
    $("error").hidden = true;
    return await work();
  } catch (e) {
    $("error").textContent = e.message;
    $("error").hidden = false;
    return undefined;
  } finally {
    clearTimeout(slow);
    busy -= 1;
    if (!busy && $("toast").textContent === "Working…") toast("");
  }
}

// Checks a candidate input. Only an input that can be read replaces the one on screen.
async function check(next, say = true) {
  const mine = ++turn;
  await guard(async () => {
    const [r, p] = await Promise.all([json("check", next), json("plan", next)]);
    const names = shown === "own" ? "safe" : shown;
    const w = await json("walk", { solution: next, order: p.orders[names] });
    if (mine !== turn) return;
    [lab, result, plan, walk, order, shown, power] = [next, r, p, w, p.orders[names], names, null];
    if (view.line > lab.boxes[view.box].config.split("\n").length) view.line = 0;
    try { sessionStorage.setItem("lab", JSON.stringify(lab)); } catch { /* A full or closed store only costs the reload. */ }
    draw();
    const fails = result.rules.filter((x) => x.status === "fail").length;
    if (say) toast(`Checked. ${fails ? `${fails} of ${result.rules.length} tests fail.` : "No test fails."}`, 4000);
  });
  if (lab) controls();
  else $("verdict").replaceChildren(h("h1", {}, "The sample did not load."), h("p", {}, "Press Reset sample data to try again."));
}
const copy = () => structuredClone(lab);

function controls() {
  $("as-of").value = lab.as_of;
  $("seat").replaceChildren(...["A", "B"].map((x) => h("option", { value: x, selected: lab.seat === x }, site(x))));
}

function draw() {
  controls();
  drawVerdict();
  drawPicture();
  drawRules();
  drawEvidence();
  drawPlan();
  drawInputs();
}

function drawVerdict() {
  const t = result.tunnels;
  const fails = result.rules.filter((r) => r.status === "fail").length;
  const checks = result.rules.filter((r) => r.status === "check").length;
  const both = t.outer.up && t.inner.up;
  const now = both ? "Both tunnels are up." : t.outer.up ? "The inner tunnel is down." : "Both tunnels are down.";
  const say = fails ? `${both ? " And yet this solution is" : " This solution is"} not ready to register.`
    : checks ? " Nothing fails, but some points need your eyes." : " Every test passes. Ready for the tests on the devices.";
  const dark = ["A", "B"].filter((x) => !(result.cold[x].tunnels.outer && result.cold[x].tunnels.inner));
  const days = result.ends && Math.round((Date.parse(result.ends) - Date.parse(lab.as_of)) / 864e5);
  $("verdict").replaceChildren(
    h("h1", {}, now + say),
    h("p", {},
      fails ? `${fails} of ${result.rules.length} tests ${fails === 1 ? "fails" : "fail"}. ` : "",
      checks ? `${checks} to check by hand. ` : "",
      both && dark.length ? `If the power goes at ${dark.map(site).join(" or ")}, the solution does not come back by itself. ` : "",
      both && !dark.length ? "After a power cut at either site both tunnels come back. " : "",
      days > 0 && h("span", {}, `The first CRL or certificate runs out in ${count(days, "day")}. `,
        h("button", { className: "link", onclick: () => check({ ...copy(), as_of: result.ends }) }, `Check that day (${result.ends})`))),
    both ? "" : h("ul", {}, [...new Set([...t.outer.faults, ...t.inner.faults])].map((f) => h("li", {}, f))));
}

function drawPicture() {
  const up = power ? result.cold[power].tunnels : { outer: result.tunnels.outer.up, inner: result.tunnels.inner.up };
  const weak = (t) => up[t] && !result.tunnels[t].approved;
  const suite = (t) => up[t] ? result.tunnels[t].ike[0] + (weak(t) ? ", not approved" : "") : "no session";
  const g = s("svg", { viewBox: "0 0 1000 196", role: "img",
    "aria-label": `Outer tunnel ${up.outer ? "up" : "down"}, inner tunnel ${up.inner ? "up" : "down"}` });
  const zone = (x, w, fill, ink, text) => g.append(s("rect", { x, y: 0, width: w, height: 196, fill }),
    s("text", { x: x + w / 2, y: 22, "text-anchor": "middle", fill: ink, "font-size": 13, "font-weight": 600 }, text));
  zone(0, 122, "#f3d3ce", "#7c1b14", `Red, ${site("A")}`);
  zone(122, 180, "#d9dde2", "#3c434b", "Gray");
  zone(302, 396, "#23262b", "#e8eaed", "Black");
  zone(698, 180, "#d9dde2", "#3c434b", "Gray");
  zone(878, 122, "#f3d3ce", "#7c1b14", `Red, ${site("B")}`);
  const pipe = (x, w, y, high, ok, good) => g.append(s("rect", { x, y, width: w, height: high, rx: high / 2,
    fill: ok ? good : "none", stroke: ok ? good : "#ff7a6e", "stroke-width": 2, "stroke-dasharray": ok ? "none" : "9 7" }));
  pipe(340, 320, 74, 56, up.outer, "#6d7682");
  pipe(150, 700, 95, 14, up.inner, "#e2574c");
  const label = (y, name, t, dy) => g.append(s("text", { x: 500, y, "text-anchor": "middle", "font-size": 14,
    fill: up[t] ? "#fff" : "#ff9c92", "font-weight": 600 }, `${name} ${up[t] ? "up" : "DOWN"}`),
  s("text", { x: 500, y: y + dy, "text-anchor": "middle", "font-size": 13, fill: weak(t) ? "#ffc766" : "#c9ced6" }, suite(t)));
  label(43, "Outer tunnel", "outer", 18);
  label(153, "Inner tunnel", "inner", 18);
  for (const [b, x] of [["A-inner", 122], ["A-outer", 302], ["B-outer", 698], ["B-inner", 878]]) {
    const name = host(b).length > 16 ? `${host(b).slice(0, 15)}…` : host(b);
    g.append(s("rect", { x: x - 60, y: 70, width: 120, height: 64, rx: 6, fill: "#fff", stroke: "#4a525b", "stroke-width": 1.5 }),
      s("text", { x, y: 97, "text-anchor": "middle", "font-size": 14, "font-weight": 600, fill: "#1c2024" }, name),
      s("text", { x, y: 116, "text-anchor": "middle", "font-size": 12, fill: "#59616b" }, result.boxes[b].vendor));
  }
  $("map").replaceChildren(g);
  $("tunnels").replaceChildren(...["outer", "inner"].map((t) => h("div", { className: `pipe ${t}` },
    `${t === "outer" ? "Outer" : "Inner"} tunnel `, state(up[t]), h("br"), suite(t))));
  const dark = ["A", "B"].filter((x) => !(result.cold[x].tunnels.outer && result.cold[x].tunnels.inner));
  $("power").replaceChildren(
    power ? "" : h("span", {}, dark.length ? "Start here:" : "Test it:"),
    ...(dark.length === 1 && dark[0] === "B" ? ["B", "A"] : ["A", "B"]).map((x) => h("button", { className: !power && dark.length && x === dark[0] ? "main" : "", ariaPressed: String(power === x), onclick: () => { power = x; drawPicture(); } },
      `Cut power at ${site(x)}`)),
    power ? h("button", { onclick: () => { power = null; drawPicture(); } }, "Back to today") : "");
  const cold = power && result.cold[power];
  $("events").replaceChildren(cold ? h("ol", {
    className: `events ${cold.tunnels.outer && cold.tunnels.inner ? "good" : ""}` }, cold.events.map((e) => h("li", {}, e))) : "",
  cold && !(cold.tunnels.outer && cold.tunnels.inner) && order.length + plan.orders.safe.length ? h("button", { className: "main next",
    onclick: () => $("fix").scrollIntoView({ behavior: "smooth" }) }, "Go to the order of changes") : "");
}

function drawRules() {
  const finding = (f) => f.box
    ? h("button", { className: "finding", ariaPressed: String(view.box === f.box && view.line === f.line && f.line > 0),
      onclick: () => { view = { box: f.box, mode: "view", line: f.line }; drawRules(); drawEvidence();
        if (innerWidth <= 820) $("evidence").scrollIntoView({ behavior: "smooth" }); } },
    h("code", {}, `${host(f.box)}${f.line ? `:${f.line}` : ""}`), ` ${f.text}`)
    : h("div", { className: "finding" }, f.text);
  const word = { fail: "Fail", check: "Check" };
  const open = [...result.rules].filter((r) => r.status !== "pass").sort((a, b) => (a.status === "check") - (b.status === "check"));
  const pass = result.rules.filter((r) => r.status === "pass");
  $("rules").replaceChildren(
    ...open.map((r) => h("div", { className: "rule" },
      h("div", {}, h("span", { className: `tag ${r.status}` }, word[r.status]), h("div", {}, h("b", {}, r.title), " ", h("small", {}, r.ref))),
      r.findings.map(finding))),
    pass.length ? h("details", { className: "passed" }, h("summary", {}, `${pass.length} tests pass`),
      pass.map((r) => h("div", { className: "rule" }, h("div", {}, h("span", { className: "tag pass" }, "Pass"),
        h("div", {}, h("b", {}, r.title), " ", h("small", {}, r.ref)))))) : "");
}

function drawEvidence() {
  const box = lab.boxes[view.box];
  const tabs = h("div", { className: "row" }, BOXES.map((b) => h("button", { ariaPressed: String(b === view.box),
    onclick: () => { view = { ...view, box: b, line: 0 }; drawEvidence(); drawRules(); } }, host(b))));
  const modes = h("div", { className: "row" },
    [["view", "Read"], ["config", "Edit configuration"], ["pem", "Certificates"]].map(([m, text]) =>
      h("button", { ariaPressed: String(view.mode === m), onclick: () => { view = { ...view, mode: m }; drawEvidence(); } }, text)));
  const parts = [tabs, h("p", {}), modes];
  if (view.mode === "view") {
    const bad = new Set(result.rules.flatMap((r) => r.findings).filter((f) => f.box === view.box).map((f) => f.line));
    const lines = box.config.split("\n").map((ln, i) => h("div", {
      className: `${bad.has(i + 1) ? "hit" : ""} ${view.line === i + 1 ? "now" : ""}` }, h("i", {}, String(i + 1)), ln));
    const pane = h("div", { className: "code", tabIndex: 0, ariaLabel: `Configuration of ${host(view.box)}` }, lines);
    const typed = h("textarea", { rows: 3, id: "typed", spellcheck: false, value: view.typed ?? "",
      placeholder: result.boxes[view.box].vendor.startsWith("Cisco") ? "interface Tunnel10\n ip mtu 1390" : "set interfaces st0 unit 0 family inet mtu 1340" });
    const said = h("div", { ariaLive: "polite" });
    parts.push(pane, h("div", { className: "typed" }, h("label", { htmlFor: "typed" }, `Your own change on ${host(view.box)}`), typed,
      h("p", {}), h("div", { className: "row" },
        h("button", { onclick: () => tryTyped(typed.value, said, false) }, "Try it"),
        h("button", { onclick: () => tryTyped(typed.value, said, true) }, "Apply to the lab")), said));
    $("evidence").replaceChildren(...parts);
    if (view.line) pane.scrollTop = Math.max(0, lines[view.line - 1].offsetTop - 170);
    return;
  }
  const area = h("textarea", { className: "edit", spellcheck: false, value: box[view.mode], wrap: "off",
    ariaLabel: view.mode === "pem" ? "Certificates in PEM form" : "Configuration" });
  const file = h("input", { type: "file", ariaLabel: "Load a text file", onchange: async () => {
    if (file.files[0]) area.value = await file.files[0].text();
  } });
  parts.push(area, h("p", { className: "lead" }, view.mode === "pem"
    ? "Put a line above each certificate: # local LABEL for the gateway's own, # ca LABEL for a CA. The label is the trustpoint, local-certificate or ca-profile name."
    : "Cisco IOS XE running configuration, or Junos output of: show configuration | display set. Lab configurations only."),
  h("div", { className: "row" }, h("button", { className: "main", onclick: () => {
    const next = copy();
    next.boxes[view.box][view.mode] = area.value;
    check(next);
  } }, "Check again"), file));
  $("evidence").replaceChildren(...parts);
}

async function tryTyped(commands, said, keep) {
  view.typed = commands;
  if (!commands.trim()) {
    said.replaceChildren(h("div", { className: "note warn" }, "Type at least one configuration command first."));
    return;
  }
  await guard(async () => {
    const box = view.box;
    const r = await json("commands", { solution: lab, box, commands });
    const lost = Object.values(r.dropped).flat();
    if (keep) {
      const next = copy();
      next.boxes[box].config = r.config;
      view.typed = "";
      await check(next);
      return;
    }
    said.replaceChildren(h("div", { className: `note ${lost.length || Object.keys(r.dropped).length ? "bad" : "good"}` },
      "At the next rekey: outer tunnel ", state(r.tunnels.outer), ", inner tunnel ", state(r.tunnels.inner), ". ",
      lost.length ? h("ul", {}, lost.map((f) => h("li", {}, f))) : "Nothing is changed yet."));
  });
}

async function play(ids, name) {
  await guard(async () => {
    const mine = turn;
    const press = ++plays;
    const w = await json("walk", { solution: lab, order: ids });
    if (mine !== turn || press !== plays) return;
    [walk, order, shown] = [w, ids, name];
    drawPlan();
  });
}

function drawPlan() {
  const steps = walk.steps;
  const last = steps.at(-1);
  const drop = last && last.outcome !== "ok" ? last : null;
  const parts = [];
  if (plan.orders.near.length + plan.orders.safe.length) {
    parts.push(h("div", { className: "row" }, Object.entries(ORDERS).map(([k, text]) =>
      h("button", { ariaPressed: String(shown === k), onclick: () => play(plan.orders[k], k) }, text)),
    shown === "own" ? h("span", {}, "Your own order") : ""));
  }
  const reasons = [...new Set(plan.left_out.map((e) => e.why))];
  const extra = [...plan.manual, ...reasons.map((why) => h("span", {}, `${why}:`, h("ul", {},
    plan.left_out.filter((e) => e.why === why).map((e) => h("li", {}, `${e.host}: ${e.title}`)))))];
  if (extra.length) parts.push(h("div", { className: "note warn" }, "Not in the plan:", h("ul", {}, extra.map((m) => h("li", {}, m)))));
  if (drop) {
    const lost = ["outer", "inner"].filter((t) => !drop.tunnels[t]).join(" and ");
    const where = drop.changes.find((c) => c.far) ?? drop.changes[0];
    parts.push(drop.outcome === "no way in" ? h("div", { className: "note bad" }, h("b", {}, `Step ${steps.length} cannot be done from ${site(lab.seat)}. `),
      `${where.host} is managed through a tunnel that is down. Someone has to be at ${site(lab.seat === "A" ? "B" : "A")}.`)
      : h("div", { className: "note bad" }, h("b", {}, `Step ${steps.length} takes the ${lost} tunnel down. `),
      drop.travel ? `${where.host} is managed through it, so nobody at ${site(lab.seat)} can undo this. Someone has to travel to ${site(lab.seat === "A" ? "B" : "A")}. `
        : `You are next to ${where.host}, so you can roll back, but the site is cut off until you do. `,
      "The tunnel may look fine until the next rekey. ", h("ul", {}, drop.faults.map((f) => h("li", {}, f)))));
  } else if (steps.length) {
    parts.push(h("div", { className: "note good" }, h("b", {}, "No step takes a tunnel down. "),
      last.open ? `At the end ${count(last.open, "test")} still ${last.open === 1 ? "fails" : "fail"}.` : "At the end no test fails, and both sites survive a power cut."));
  } else {
    parts.push(h("p", {}, result.rules.some((r) => r.status === "fail")
      ? "No finding here can be fixed with configuration commands." : "Nothing left to change."));
  }
  if (order.length) {
    const move = (i, d) => {
      const ids = [...order];
      [ids[i], ids[i + d]] = [ids[i + d], ids[i]];
      play(ids, "own");
    };
    const moves = (i) => h("td", { className: "moves" },
      h("button", { ariaLabel: `Move step ${i + 1} up`, title: "Move up", disabled: i === 0, onclick: () => move(i, -1) }, "↑"), " ",
      h("button", { ariaLabel: `Move step ${i + 1} down`, title: "Move down", disabled: i === order.length - 1, onclick: () => move(i, 1) }, "↓"));
    const rows = steps.map((x, i) => h("tr", { className: x.outcome === "ok" ? "" : "drop" },
      h("td", { className: "num" }, String(i + 1)),
      h("td", {}, x.changes.map((c) => h("div", {}, h("code", {}, c.host)))),
      h("td", { className: "step" }, h("details", {}, h("summary", {}, x.title), h("p", {}, x.why), x.changes.map((c) => h("div", { className: "cmds" },
        h("div", {}, h("small", {}, `Commands on ${c.host}${c.loads_certificate ? ", after loading the new certificate" : ""}`), h("pre", {}, c.commands)),
        h("div", {}, h("small", {}, "Rollback"), h("pre", {}, c.rollback), h("small", {}, "Then check"), h("pre", {}, c.check),
          c.far ? h("small", {}, c.commands.startsWith("set") || c.commands.startsWith("delete")
            ? "Far end: use commit confirmed 10" : "Far end: use configure terminal revert timer 10") : ""))))),
      h("td", {}, state(x.tunnels.outer)), h("td", {}, state(x.tunnels.inner)),
      h("td", {}, x.cold ? (x.cold.A && x.cold.B ? "yes" : "no") : ""),
      h("td", {}, x.open === undefined ? "" : String(x.open)), moves(i)));
    const names = Object.fromEntries(Object.values(plan.orders).flat().map((id) => [id, id]));
    rows.push(...walk.not_reached.map((id, i) => h("tr", { className: "skip" }, h("td", { className: "num" }, String(steps.length + i + 1)),
      h("td", { colSpan: 6 }, `Not reached: ${label(names[id])}`), moves(steps.length + i))));
    parts.push(h("div", { className: "scroll" }, h("table", {}, h("thead", {}, h("tr", {},
      ["", "Gateway", "Change (open for commands)", "Outer", "Inner", "Survives power cut", "Failed tests", "Order"].map((t) => h("th", {}, t)))),
    h("tbody", {}, rows))));
    const good = steps.filter((x) => x.outcome === "ok").length;
    parts.push(h("p", {}), h("button", { className: "main", disabled: !good || Boolean(drop),
      onclick: async () => { await check({ ...copy(), boxes: walk.boxes }); scrollTo({ top: 0, behavior: "smooth" }); } },
    "Apply these steps to the lab"), drop ? h("span", {}, "  An order that drops a tunnel cannot be applied.") : "");
  }
  $("plan").replaceChildren(...parts);
}

const KINDS = { crl: "fetch the CRL from the near copy", offer: "offer the approved suite", strip: "stop offering the old suite",
  pfs: "rekey group", trust: "accept the right CA", enroll: "new certificate", untrust: "stop accepting the wrong CA",
  mtu: "tunnel MTU", "life-ike": "IKE key lifetime", "life-esp": "ESP key lifetime", black: "close the Black side",
  mgmt: "clear-text management", revoke: "enforce the revocation check" };
function label(id) {
  const [kind, layer, end] = id.split(":");
  return `${end ? host(`${end}-${layer}`) : `both ${layer} gateways`}, ${KINDS[kind]}`;
}

function drawInputs() {
  const field = (text, el) => h("label", {}, text, el);
  const num = (key, text) => field(text, h("input", { type: "number", value: lab.limits[key], id: `lim-${key}` }));
  const nat = h("input", { type: "checkbox", checked: lab.limits.nat });
  const names = lab.sites.map((x) => h("input", { value: x, maxLength: 40 }));
  const servers = h("textarea", { rows: 4, value: lab.crl_servers, spellcheck: false });
  const crls = h("textarea", { rows: 8, value: lab.crls, spellcheck: false });
  $("inputs").replaceChildren(
    h("div", { className: "fields" }, field("Name of the first site", names[0]), field("Name of the second site", names[1]),
      num("ike_hours", "IKE key lifetime, hours at most"), num("esp_hours", "ESP key lifetime, hours at most"),
      num("crl_days", "CRL validity, days at most"), num("black_mtu", "MTU of the Black network"),
      h("label", {}, nat, " Address translation on the Black path (8 bytes more)")),
    h("p", { className: "lead" }, "The limits are the ones of the published packages this tool was written against. Set them to the version you register under."),
    field("CRL servers, one address per line. Only these can answer.", servers), h("p", {}),
    field("Newest CRL of each CA, in PEM form", crls), h("p", {}),
    h("button", { className: "main", onclick: () => {
      const next = copy();
      for (const k of ["ike_hours", "esp_hours", "crl_days", "black_mtu"]) next.limits[k] = Number($(`lim-${k}`).value);
      next.limits.nat = nat.checked;
      next.sites = names.map((n, i) => n.value.trim() || `Site ${"AB"[i]}`);
      next.crl_servers = servers.value;
      next.crls = crls.value;
      check(next);
    } }, "Check with these values"));
}

async function reset(_, say = true) {
  const fresh = await guard(() => json("sample"));
  if (!fresh) return;
  shown = "far";
  view = { box: "B-outer", mode: "view", line: 0 };
  await check(fresh, say);
}

$("reset").addEventListener("click", reset);
$("as-of").addEventListener("change", (e) => {
  // While a year is typed the field reports years such as 0002.
  if (lab && e.target.value >= "2000" && e.target.value < "2101") check({ ...copy(), as_of: e.target.value });
});
$("seat").addEventListener("change", (e) => lab && check({ ...copy(), seat: e.target.value }));
$("report").addEventListener("click", () => lab && guard(async () => {
  const blob = await (await call("report", { solution: lab,
    // A report never carries an order that takes a tunnel down.
    order: walk.steps.at(-1)?.outcome === "ok" ? order : plan.orders.safe })).blob();
  const a = h("a", { href: URL.createObjectURL(blob), download: "test-report.pdf" });
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 10_000);
}));

let kept = null;
try { kept = JSON.parse(sessionStorage.getItem("lab")); } catch { /* Without a store the page starts from the sample. */ }
if (kept) await check(kept, false);
if (!lab) await reset(null, false);
