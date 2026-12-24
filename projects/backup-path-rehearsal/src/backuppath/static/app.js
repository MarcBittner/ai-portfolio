const $ = (id) => document.getElementById(id);
const KEY = "backup-path-rehearsal";
const VERDICT = { go: "GO", nogo: "NO-GO", check: "CHECK BY HAND" };
const CLOCK = "([01][0-9]|2[0-3]):[0-5][0-9]";
const SPECIAL = ["cabling.yaml", "services.yaml", "windows.yaml"];
const BLANK = {
  "cabling.yaml": `# One entry per cable. Ports are written exactly as in the config.
providers:
#  - {name: isp-1, as: 64501, ip: 192.0.2.1/30}
hosts:
#  - {name: server-1, ip: 10.0.10.11/24, gateway: 10.0.10.1}
#  - {name: visitor, ip: 198.18.200.10, on: internet}
cables:
#  - server-1 -- switch-1:10GE1/0/1
#  - {link: "switch-1:10GE1/0/48 -- switch-2:10GE1/0/48", name: wave-1, mtu: 9100}
`,
  "services.yaml": `services:
#  - {name: Web to database, from: server-1, to: 10.0.20.11, port: tcp/5432}
#  - {name: Guests to management, from: guest, to: server-1, port: tcp/22, expect: blocked}
`,
  "windows.yaml": `windows:
#  - {id: w1, title: Switch upgrade, start: "22:00", minutes: 60, down: [switch-1]}
`,
};

const s = { files: {}, focus: null, data: null, side: "during", view: 0, service: null, tab: null, turn: 0 };

function h(tag, props = {}, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (k === "class") e.className = v;
    else if (v === true) e.setAttribute(k, "");
    else if (v !== false && v != null) e.setAttribute(k, v);
  }
  e.append(...kids.flat().filter((x) => x != null && x !== false));
  return e;
}
function g(tag, props = {}, ...kids) {
  const e = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [k, v] of Object.entries(props)) e.setAttribute(k, v);
  e.append(...kids);
  return e;
}

function keep() {
  try {
    localStorage.setItem(KEY, JSON.stringify({ files: s.files, focus: s.focus }));
  } catch {
    // Private browsing or a full store: the page works, it only forgets on reload.
  }
}
function fail(message, plain = false) {
  $("error").className = plain ? "error plain" : "error";
  $("error").hidden = !message;
  $("error").textContent = message || "";
}

async function call(path, body) {
  let r;
  try {
    r = await fetch(path, body && { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  } catch {
    throw new Error("The server did not answer. Your files are still here; try again.");
  }
  const data = await r.json().catch(() => null);
  if (!r.ok || !data) throw new Error(data?.error || `The server answered ${r.status}. Try again.`);
  return data;
}

async function busy(work) {
  const turn = ++s.turn;
  document.body.setAttribute("aria-busy", "true");
  const buttons = [...document.querySelectorAll("#verdict button, #fixes button, #check, #add button, #reset")];
  buttons.forEach((b) => (b.disabled = true));
  try {
    await work(() => turn === s.turn);
  } catch (e) {
    if (turn === s.turn) fail(e.message);
  } finally {
    buttons.forEach((b) => (b.disabled = false));
    if (turn === s.turn) document.body.removeAttribute("aria-busy");
  }
}

function closePanels() {
  for (const id of ["fixes", "runbook"]) {
    $(id).hidden = true;
    $(id).replaceChildren();
  }
}

const rehearse = (focus = s.focus) =>
  busy(async (current) => {
    const data = await call("/api/rehearse", { files: s.files, window: focus }).catch((e) => {
      throw new Error(e.message.replace(/\.?$/, ".") + (s.data ? " The page still shows the last check that worked." : ""));
    });
    if (!current()) return;
    fail("");
    s.data = data;
    s.focus = data.focus?.id ?? null;
    s.view = data.focus?.first ?? 0;
    s.side = "during";
    const list = shown();
    s.service = (list.find((x) => !x.ok) || list.find((x) => x.name === s.service) || list[0])?.name;
    keep();
    closePanels();
    draw();
  });

// ---- windows

function writeWindows(list) {
  const item = (w) =>
    `  - {id: ${w.id}, title: ${JSON.stringify(w.title)}, start: "${w.start}", minutes: ${w.minutes}, down: ${JSON.stringify(w.down)}${w.fixed ? ", fixed: true" : ""}}`;
  s.files["windows.yaml"] = `windows:${list.length ? "" : " []"}\n${list.map(item).join("\n")}\n`;
  if (s.tab === "windows.yaml") showFile("windows.yaml");
}
function changeWindow(id, change) {
  writeWindows(s.data.windows.map((w) => (w.id === id ? { ...w, ...change } : w)));
  return rehearse(id);
}

async function pick(id) {
  if (id !== s.focus) await rehearse(id);
  $("verdict").scrollIntoView({ block: "nearest", behavior: "smooth" });
}

function drawWindows() {
  const night = (w) => (w.start < "12:00" ? "1" : "0") + w.start;
  const rows = [...s.data.windows].sort((a, b) => night(a).localeCompare(night(b))).map((w) => {
    const start = w.fixed
      ? h("span", { title: "The other party set this time" }, w.start)
      : h("input", {
          type: "text", class: "clock", pattern: CLOCK, value: w.start, "aria-label": `Start of ${w.title}`,
          onclick: (e) => e.stopPropagation(),
          onchange: (e) => e.target.reportValidity() && e.target.value && changeWindow(w.id, { start: e.target.value }),
        });
    return h("tr", { class: `pick${w.id === s.focus ? " on" : ""}`, onclick: () => pick(w.id) },
      h("td", {}, start), h("td", { class: "nowrap" }, `${w.minutes} min`),
      h("td", {}, h("button", { class: "name", type: "button" }, w.down.join(", ")), h("div", { class: "muted" }, w.title + (w.fixed ? " (time is fixed)" : ""))),
      h("td", {}, h("span", { class: `tag ${w.status}` }, VERDICT[w.status])),
      h("td", {}, w.headline),
      h("td", {}, h("button", {
        type: "button", "aria-label": `Remove window ${w.title}`,
        onclick: (e) => { e.stopPropagation(); writeWindows(s.data.windows.filter((x) => x.id !== w.id)); rehearse(w.id === s.focus ? null : s.focus); },
      }, "Remove")));
  });
  $("windows").replaceChildren(
    h("thead", {}, h("tr", {}, ["Start", "Length", "Goes down", "Verdict", "Why", ""].map((x) => h("th", {}, x)))),
    h("tbody", {}, rows.length ? rows : h("tr", {}, h("td", { colspan: 6 }, "No window planned. Add one below."))));
  const old = $("add-target").value;
  $("add-target").replaceChildren(...s.data.targets.map((t) => h("option", {}, t)));
  if (s.data.targets.includes(old)) $("add-target").value = old;
}

// ---- verdict

const chosen = () => s.data.windows.find((w) => w.id === s.focus);
const now = () => (s.side === "before" ? s.data.focus?.before : s.data.focus?.views[s.view]);
const shown = () => (s.data.focus ? s.data.focus.views[s.view].services : []);

function ref(file, line, text) {
  if (!file || !line) return null;
  return h("span", {}, h("button", { class: "ref", type: "button", onclick: () => jump(file, line) }, `${file}:${line}`),
    text ? h("span", { class: "quote" }, `  ${text}`) : null);
}

function drawVerdict() {
  const box = $("verdict");
  const w = chosen();
  box.hidden = !w;
  if (!w) return;
  box.className = `v-${w.status}`;
  const f = s.data.focus;
  const broken = f.views[f.first].services.filter((x) => !x.ok);
  const items = broken.map((x) => h("li", {}, h("strong", {}, x.name), ": ", x.text, " ", ref(x.file, x.line)));
  const byHand = f.unread.map((u) => h("li", {}, "Not understood: ", ref(u.file, u.line, u.text)));
  const notes = [...f.warnings, ...s.data.warnings].map((x) => h("p", { class: "muted" }, `Note: ${x}.`));
  const buttons = [];
  if (w.status === "nogo" && w.fails_alone) buttons.push(h("button", { class: "primary", type: "button", onclick: findFix }, "Work out the fix"));
  if (w.move_to) buttons.push(h("button", { class: "primary", type: "button", onclick: () => changeWindow(w.id, { start: w.move_to }) }, `Move to ${w.move_to}`));
  if (w.status !== "nogo") buttons.push(h("button", { class: "primary", type: "button", onclick: writeRunbook }, "Write the runbook"));
  box.replaceChildren(
    h("h2", {}, h("span", { class: `tag ${w.status}` }, VERDICT[w.status]), " ", w.headline),
    h("ul", {}, items, byHand), ...notes, h("div", { class: "row" }, buttons));
}

const findFix = () =>
  busy(async (current) => {
    const r = await call("/api/repair", { files: s.files, window: s.focus });
    if (!current()) return;
    fail("");
    const box = $("fixes");
    const after = r.after.find((w) => w.id === s.focus);
    const list = r.fixes.map((f, i) =>
      h("div", { class: "fix" },
        h("p", {}, h("strong", {}, `${i + 1}. ${f.device}. `), f.why, " ", h("span", { class: "muted" }, `Found by: ${f.service}.`)),
        f.evidence.map((e) => h("p", {}, ref(e.file, e.line, e.text))),
        h("pre", { class: "cmd" }, f.commands.join("\n"))));
    box.replaceChildren(
      h("h2", {}, r.fixes.length ? r.fixes.length > 1 ? `${r.fixes.length} config changes, each one needed` : "1 config change" : "No config change helps"),
      r.fixes.length ? h("p", { class: "muted" }, `Put into a copy of the configs and rehearsed. In normal running each service that worked still works. Without ${r.fixes.length > 1 ? "any one of these" : "this change"}, a failure comes back.`) : "",
      ...list,
      ...r.left.map((x) => h("p", { class: "bad" }, `Still open, ${x.service}: ${x.why}.`)),
      r.fixes.length
        ? h("div", { class: "row" },
            h("button", { class: "primary", type: "button", onclick: () => { s.files = r.files; showFile(s.tab); rehearse(); } }, "Put these changes into the configs"),
            h("span", {}, "Then: ", h("span", { class: `tag ${after.status}` }, VERDICT[after.status]), " ", after.headline))
        : "");
    box.hidden = false;
    box.scrollIntoView({ block: "nearest", behavior: "smooth" });
  });

const writeRunbook = () =>
  busy(async (current) => {
    const b = await call("/api/runbook", { files: s.files, window: s.focus });
    if (!current()) return;
    fail("");
    const steps = (list, expect) => list.map((x, i) =>
      h("div", { class: "step" },
        x.title !== list[i - 1]?.title ? h("p", {}, h("strong", {}, x.title)) : null,
        h("p", { class: "muted" }, `On ${x.device}`),
        h("pre", { class: "cmd" }, x.commands.join("\n")),
        x.result ? h("p", { class: expect ? "" : "good" }, expect + x.result) : null));
    const box = $("runbook");
    box.replaceChildren(
      h("h2", {}, `Runbook: ${b.title}`),
      h("div", { class: "cols" },
        h("div", {}, h("h3", {}, "1. Before you start"), steps(b.before, "Expect: ")),
        h("div", {}, h("h3", {}, "2. Move the traffic"), steps(b.drain, ""), b.skipped.map((x) => h("p", { class: "bad" }, `${x}.`)), h("p", { class: b.skipped.length ? "" : "good" }, b.quiet),
          h("h3", {}, "3. Do the work"), h("p", {}, b.work)),
        h("div", {}, h("h3", {}, "4. Stop and go back if one of these fails"),
          h("ul", {}, b.stop_if.length ? b.stop_if.map((x) => h("li", {}, x)) : h("li", {}, "Nothing loses its last backup in this window.")),
          h("h3", {}, "5. Put it back"), steps(b.back, ""),
          h("p", { class: b.restored ? "good" : "bad" }, b.restored
            ? "Rehearsed: after these commands every service is on its usual path again."
            : "Not proven: after these commands some service is on a different path than before."))),
      h("div", { class: "row" }, h("button", { type: "button", onclick: () => download(`runbook-${s.focus}.md`, b.text) }, "Download runbook")));
    box.hidden = false;
    box.scrollIntoView({ block: "nearest", behavior: "smooth" });
  });

// ---- services, map and trace

function drawServices() {
  const f = s.data.focus;
  $("evidence").hidden = !f;
  if (!f) return;
  $("views").replaceChildren(...(f.views.length > 1 ? f.views : []).map((v, i) =>
    h("button", { type: "button", "aria-pressed": String(i === s.view), onclick: () => { s.view = i; s.side = "during"; draw(); } }, v.label)));
  const word = (x, ok) => h("span", { class: `tag ${ok ? "go" : "nogo"}` }, x.expect === "blocked" ? (ok ? "blocked" : "OPEN") : ok ? "works" : "FAILS");
  $("services").replaceChildren(
    h("thead", {}, h("tr", {}, ["Service", "Before", "During", "What happens"].map((x) => h("th", {}, x)))),
    h("tbody", {}, shown().map((x) =>
      h("tr", { class: `pick${x.name === s.service ? " on" : ""}`, onclick: () => { s.service = x.name; draw(); } },
        h("td", {}, h("button", { class: "name", type: "button" }, x.name),
          h("div", { class: "muted" }, `${x.from} to ${x.to}, ${x.port}${x.packet > 1500 ? `, ${x.packet} byte packets` : ""}${x.expect === "blocked" ? ", must stay blocked" : ""}`)),
        h("td", {}, word(x, x.was_ok)), h("td", {}, word(x, x.ok)),
        h("td", { class: "what" }, x.text, x.ok && x.moved && x.expect === "works" ? ", on another path" : "")))));
}

function drawMap() {
  const state = now();
  if (!state) return;
  const w = chosen();
  $("sides").replaceChildren(
    ...[["before", "Before"], ["during", `During: ${s.data.focus.views[s.view].down.join(", ")} down`]].map(([k, label]) =>
      h("button", { type: "button", "aria-pressed": String(s.side === k), onclick: () => { s.side = k; draw(); } }, label)));
  const { nodes, cables, rows } = s.data.map;
  const widest = Math.max(...Array.from({ length: rows }, (_, r) => nodes.filter((n) => n.row === r).length));
  const W = Math.max(860, widest * 122), RH = 92, H = rows * RH;
  const at = Object.fromEntries(nodes.map((n) => [n.name, [n.x * W, n.row * RH + RH / 2]]));
  const down = new Set(s.side === "before" ? [] : state.down);
  const service = state.services.find((x) => x.name === s.service);
  const used = new Set(service?.cables);
  const hops = [...(service?.there || []), ...(service?.back || [])];
  const touched = new Set(hops.flatMap((x) => [x.node, ...x.via]));
  const last = service && !service.ok && service.expect === "works" ? hops.at(-1)?.node : null;
  const pairs = {};
  const lines = cables.map((c) => {
    const key = [c.a, c.b].sort().join("|");
    const k = (pairs[key] = (pairs[key] ?? -1) + 1);
    const [[x1, y1], [x2, y2]] = [at[c.a], at[c.b]];
    const len = Math.hypot(x2 - x1, y2 - y1) || 1;
    const off = (k % 2 ? 1 : -1) * Math.ceil(k / 2) * 9;
    const dx = (-(y2 - y1) / len) * off, dy = ((x2 - x1) / len) * off;
    const gone = down.has(c.a) || down.has(c.b) || down.has(c.name);
    const cls = used.has(c.id) ? "used" : gone ? "gone" : state.blocked.includes(c.id) ? "blocked" : "";
    // A link along a row bends under the boxes that stand between its ends.
    const between = y1 === y2 && nodes.some((n) => at[n.name][1] === y1 && (at[n.name][0] - x1) * (at[n.name][0] - x2) < 0);
    const bend = between ? `Q ${(x1 + x2) / 2 + dx} ${y1 + dy + RH * 0.78}` : "L";
    const line = g("path", { d: `M ${x1 + dx} ${y1 + dy} ${bend} ${x2 + dx} ${y2 + dy}`, class: cls }, g("title", {}, c.id));
    const label = c.name ? g("text", { class: "cable", x: between ? (x1 + x2) / 2 : x1 + (x2 - x1) * 0.5, y: between ? y1 + RH * 0.39 + 16 : y1 + (y2 - y1) * 0.5 - 6 }, c.name) : null;
    return { used: used.has(c.id), line, label };
  });
  const boxes = nodes.map((n) => {
    const [x, y] = at[n.name];
    const isDown = down.has(n.name);
    const sub = isDown ? "down" : state.standby.includes(n.name) ? `${n.kind}, standby` : n.kind;
    const cls = [n.kind, isDown ? "down" : "", touched.has(n.name) ? "used" : "", n.name === last ? "fail" : ""].join(" ");
    return g("g", { class: cls }, g("rect", { x: x - 58, y: y - 22, width: 116, height: 44, rx: 6 }),
      g("text", { x, y: y - 2, ...(n.name.length > 12 && { textLength: 106, lengthAdjust: "spacingAndGlyphs" }) }, n.name.length > 18 ? `${n.name.slice(0, 17)}…` : n.name), g("text", { x, y: y + 14, class: "sub" }, sub));
  });
  const svg = $("map");
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
  lines.sort((a, b) => a.used - b.used);
  svg.replaceChildren(...lines.map((l) => l.line), ...boxes, ...lines.map((l) => l.label).filter(Boolean));
  const show = at[last] || at[nodes.find((n) => down.has(n.name))?.name];
  const pan = svg.parentElement;
  if (show && pan.scrollWidth > pan.clientWidth) pan.scrollLeft = (show[0] / W) * pan.scrollWidth - pan.clientWidth / 2;
  $("map-title").textContent = `Path of ${s.service || w.title}`;
  $("legend").textContent = "Blue: request and reply of the chosen service. Dotted: blocked by spanning tree. Red dashes: down.";
}

function drawTrace() {
  const x = now()?.services.find((y) => y.name === s.service);
  if (!x) return $("trace").replaceChildren();
  const failed = !x.ok && x.expect === "works";
  const list = (hops, isLast) => h("ol", { class: "hops" }, hops.map((p, i) =>
    h("li", {}, h("strong", {}, p.node), p.out ? ` out ${p.out}` : "", p.via.length ? h("span", { class: "muted" }, ` through ${p.via.join(", ")}`) : "",
      h("div", {}, p.why), ref(p.file, p.line, p.text),
      isLast && i === hops.length - 1 ? h("div", { class: "bad" }, "Stops here.") : null)));
  const both = x.back.length > 0;
  $("trace").replaceChildren(
    h("h2", {}, `${x.name}, hop by hop, ${s.side === "before" ? "before the window" : "during the window"}`),
    h("p", { class: x.ok ? "" : "bad" }, x.text, " ", ref(x.file, x.line)),
    h("div", { class: "cols" },
      h("div", {}, h("h3", {}, "Request"), list(x.there, failed && !both)),
      both ? h("div", {}, h("h3", {}, "Reply"), list(x.back, failed)) : ""));
}

// ---- files

function showFile(name) {
  const names = [...Object.keys(s.files).filter((n) => !SPECIAL.includes(n)).sort(), ...SPECIAL.filter((n) => n in s.files)];
  s.tab = names.includes(name) ? name : names[0];
  $("tabs").replaceChildren(...names.map((n) => h("button", { type: "button", "aria-pressed": String(n === s.tab), onclick: () => showFile(n) }, n)));
  $("text").value = s.files[s.tab] ?? "";
  $("remove").disabled = SPECIAL.includes(s.tab);
  number();
}
function number() {
  const n = $("text").value.split("\n").length;
  $("gutter").textContent = Array.from({ length: n }, (_, i) => i + 1).join("\n") + "\n\n";
  $("gutter").scrollTop = $("text").scrollTop;
}
function jump(file, line) {
  s.from = window.scrollY;
  $("return").hidden = false;
  showFile(file);
  const t = $("text");
  const rows = t.value.split("\n");
  const from = rows.slice(0, line - 1).join("\n").length + (line > 1 ? 1 : 0);
  t.scrollIntoView({ block: "center" });
  t.focus({ preventScroll: true });
  t.setSelectionRange(from, from + (rows[line - 1] || "").length);
  t.scrollTop = Math.max(0, (line - 8) * 19);
  number();
}
function download(name, text) {
  const a = h("a", { href: URL.createObjectURL(new Blob([text], { type: "text/plain" })), download: name });
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
function drawUnread() {
  const all = s.data.devices.flatMap((d) => d.unread.map((u) => ({ ...u, file: d.file })));
  const lines = s.data.devices.reduce((n, d) => n + d.lines, 0);
  $("unread").replaceChildren(
    h("p", { class: "muted" }, `${s.data.devices.length} devices, ${lines} config lines read. ` + (all.length
      ? `${all.length} could affect traffic and are not modelled. A window whose traffic crosses them is never a plain GO:`
      : "No line was flagged as not modelled.")),
    h("ul", {}, all.slice(0, 40).map((u) => h("li", {}, ref(u.file, u.line, u.text)))));
}

function draw() {
  drawWindows();
  drawVerdict();
  drawServices();
  drawMap();
  drawTrace();
  drawUnread();
}

// ---- events

$("add").addEventListener("submit", (e) => {
  e.preventDefault();
  if (!s.data) return;
  const used = new Set(s.data.windows.map((w) => w.id));
  let n = 1;
  while (used.has(`w${n}`)) n += 1;
  const down = $("add-target").value;
  writeWindows([...s.data.windows, { id: `w${n}`, title: `Work on ${down}`, start: $("add-start").value, minutes: Number($("add-minutes").value), down: [down] }]);
  rehearse(`w${n}`);
});
$("text").addEventListener("input", () => {
  s.files[s.tab] = $("text").value;
  closePanels();
  number();
  keep();
});
$("text").addEventListener("scroll", () => ($("gutter").scrollTop = $("text").scrollTop));
$("check").addEventListener("click", async () => {
  await rehearse();
  if ($("error").hidden) $("windows").closest("section").scrollIntoView({ behavior: "smooth" });
});
$("return").addEventListener("click", () => {
  $("return").hidden = true;
  window.scrollTo({ top: s.from, behavior: "smooth" });
});
$("save").addEventListener("click", () => download(s.tab, s.files[s.tab] ?? ""));
$("remove").addEventListener("click", () => {
  delete s.files[s.tab];
  showFile(null);
  rehearse();
});
$("blank").addEventListener("click", () => {
  s.files = { ...BLANK };
  s.data = null;
  closePanels();
  for (const id of ["verdict", "evidence"]) $(id).hidden = true;
  $("windows").replaceChildren();
  $("unread").replaceChildren();
  keep();
  showFile("cabling.yaml");
  fail("Blank network. Open your config files, describe the cables and services in the YAML files, then press Check my edit.", true);
});
$("open").addEventListener("change", async (e) => {
  for (const f of e.target.files) {
    if (f.size > 400_000) { fail(`${f.name} is larger than 400 kB.`); continue; }
    const name = f.name.replace(/[^A-Za-z0-9_. -]/g, "_").slice(0, 60);
    s.files[name] = await f.text();
    s.tab = name;
  }
  e.target.value = "";
  keep();
  showFile(s.tab);
  rehearse();
});

async function start(fresh) {
  await busy(async () => {
    let saved = null;
    try { saved = fresh ? null : JSON.parse(localStorage.getItem(KEY)); } catch { saved = null; }
    s.files = saved?.files && typeof saved.files === "object" ? saved.files : (await call("/api/sample")).files;
    s.focus = saved?.files ? saved.focus : "w2";
    fail("");
    closePanels();
    showFile(fresh ? "ce-a2.cfg" : s.tab || "ce-a2.cfg");
  });
  if (Object.keys(s.files).length) await rehearse();
}
$("reset").addEventListener("click", () => start(true));
start(false);
