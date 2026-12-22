"use strict";
const $ = (id) => document.getElementById(id);
const on = new Set();
const picked = new Set();
let open = null;
let result = null;

function el(tag, props = {}, ...kids) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...kids);
  return node;
}

async function api(path, body) {
  const res = await fetch(path, body && { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  if (!res.ok) throw new Error(`${path}: ${res.status}`);
  return res.json();
}

async function refresh() {
  result = await api("api/replay", { fixes: [...on] });
  const t = result.totals;
  $("totals").replaceChildren(
    ...[["pages a person gets", t.pages], ["fixed by itself", t.fixed], ["repeats folded in", t.folded]].map(([label, n]) =>
      el("div", {}, el("b", { textContent: n }), label)));
  $("page-rows").replaceChildren(...result.items.map((item) => {
    const name = el("button", { className: "link", textContent: item.title, onclick: () => show(item.id) });
    const toggle = el("button", { textContent: on.has(item.id) ? "Fix is on" : "Turn fix on", onclick: () => flip(item.id) });
    if (on.has(item.id)) toggle.className = "primary";
    return el("tr", { className: item.id === open ? "picked" : "" },
      el("td", {}, name, el("small", { textContent: item.where })),
      el("td", { textContent: item.events }),
      el("td", { textContent: item.pages }),
      el("td", { textContent: item.fixed }),
      el("td", {}, toggle));
  }));
  if (open) await show(open, false);
}

async function flip(id) {
  if (!on.delete(id)) on.add(id);
  open = id;
  await refresh();
}

async function show(id, redraw = true) {
  open = id;
  if (redraw) return refresh();
  const d = await api(`api/pages/${id}`);
  const rows = result.items.find((i) => i.id === id).rows.map((r) =>
    el("tr", {},
      el("td", { textContent: `Day ${r.day}, ${r.time}` }),
      el("td", { textContent: r.host }),
      el("td", { textContent: r.fact_text }),
      el("td", {}, el("span", { className: `tag ${r.outcome}`, textContent: { paged: "Paged", fixed: "Fixed, no page", folded: "Folded in" }[r.outcome] }),
        el("small", { textContent: r.note }))));
  $("detail").replaceChildren(el("div", { className: "card" },
    el("h2", { textContent: d.title }),
    el("h3", { textContent: "Check first" }),
    el("ol", {}, ...d.checks.map((c) => el("li", { textContent: c }))),
    el("h3", { textContent: `The fix to review: ${d.fix_name} (${d.fix_file})` }),
    el("pre", { textContent: d.fix_text }),
    el("h3", { textContent: "Every time it fired" }),
    el("div", { className: "scroll" }, el("table", {},
      el("thead", {}, el("tr", {}, ...["When", "Host", "What was true", "Result"].map((h) => el("th", { textContent: h })))),
      el("tbody", {}, ...rows)))));
}

async function loadSettings() {
  const rows = await api("api/settings");
  $("setting-rows").replaceChildren(...rows.map((s) => {
    const box = el("input", { type: "checkbox", ariaLabel: `Put back ${s.system} ${s.setting}` });
    box.onchange = () => (box.checked ? picked.add(s.id) : picked.delete(s.id));
    return el("tr", {}, el("td", {}, box),
      ...[s.system, s.setting, s.wanted, s.live, s.who].map((v) => el("td", { textContent: v })));
  }));
}

async function build() {
  const p = await api("api/plan", { ids: [...picked], keep_break_glass: $("break-glass").checked });
  const out = [];
  if (!p.changes.length && !p.blocked.length) out.push(el("p", { textContent: "Tick at least one setting first." }));
  for (const b of p.blocked) out.push(el("p", { className: "stop", textContent: `Stopped, ${b.system}: ${b.reason}` }));
  for (const c of p.changes) out.push(el("h3", { textContent: `${c.system}: ${c.setting}` }), el("pre", { textContent: c.change }));
  $("plan").replaceChildren(...out);
}

function tab(name) {
  for (const t of ["pages", "settings"]) {
    $(t).hidden = t !== name;
    $(`tab-${t}`).className = t === name ? "on" : "";
  }
}

$("tab-pages").onclick = () => tab("pages");
$("tab-settings").onclick = () => tab("settings");
$("all-on").onclick = () => { result.items.forEach((i) => on.add(i.id)); refresh(); };
$("all-off").onclick = () => { on.clear(); refresh(); };
$("build").onclick = build;
open = "disk";
refresh();
loadSettings();
