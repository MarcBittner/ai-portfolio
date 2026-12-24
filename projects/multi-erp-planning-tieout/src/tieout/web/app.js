const KEY = "planning-tieout-1";
const $ = (id) => document.getElementById(id);
const TABS = [["tieout", "Tie-out"], ["table", "Planning table"], ["rules", "Rules"], ["files", "Files"]];
const GRAIN = {
  ibmi: "Cases by SKU, ship-to and day",
  sap: "Cases and pieces by SKU, sold-to and day",
  jde: "Eaches by product family, sold-to and fiscal period",
};
const fresh = () => ({ state: { calendar: "fiscal", decisions: [], files: {} }, tolerance: 1, published: null });

let saved = load();
let ref = null;
let data = null;
let busy = false;
const ui = { period: null, customer: "", open: null, file: "ibmi", drafts: {}, landing: null };

function load() {
  try {
    const s = JSON.parse(localStorage.getItem(KEY));
    if (s && s.state && Array.isArray(s.state.decisions) && typeof s.tolerance === "number") return s;
  } catch { /* unreadable storage is the same as none */ }
  return fresh();
}
function save() {
  try { localStorage.setItem(KEY, JSON.stringify(saved)); } catch { /* private mode: the page still works until reload */ }
}

function h(tag, attrs, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (v === true) el.setAttribute(k, "");
    else if (v !== false && v != null) el.setAttribute(k, v);
  }
  el.append(...kids.flat().filter((k) => k != null && k !== false));
  return el;
}
const int = (n) => n.toLocaleString("en-US");
const usd = (c) => (c < 0 ? "-$" : "$") + (Math.abs(c) / 100).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const minor = (c, cur) => (cur === "USD" ? usd(c) : `${usd(c)} ${cur}`);
const pct = (x) => (100 * x).toFixed(1) + "%";
const UNIT = { KAR: "case (KAR)", CS: "case (CS)", ST: "piece (ST)" };
const unit = (u) => UNIT[u] || u;
const short = (s) => String(s).replace(/^0+(?=\d)/, "");
const product = (sku) => ref.products.find((p) => p.sku === sku);
const customer = (key) => ref.customers.find((c) => c.key === key)?.name || key;
const lines = (n) => `${int(n)} line${n === 1 ? "" : "s"}`;
const day = (iso) => new Date(iso + "T12:00:00Z").toLocaleDateString("en-GB", { day: "numeric", month: "short", timeZone: "UTC" });

async function call(path, body) {
  let res;
  try {
    res = await fetch(path, body === undefined ? {} : {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
    });
  } catch {
    throw Object.assign(new Error("The server did not answer. Your rules are safe in this browser."), { retry: true });
  }
  const type = res.headers.get("content-type") || "";
  if (!type.includes("json") && !type.includes("csv")) {
    throw Object.assign(new Error("The server is starting. Your rules are safe in this browser."), { retry: true });
  }
  if (type.includes("csv")) return res;
  const out = await res.json();
  if (!res.ok) throw Object.assign(new Error([out.error, ...(out.blocks || [])].join(" ")), { body: out });
  return out;
}

function problem(e, again, label = "Try again") {
  const box = $("problem");
  box.hidden = !e;
  if (!e) return box.replaceChildren();
  box.replaceChildren(h("p", {}, e.message || "Something went wrong."));
  if (again) box.append(h("button", { onclick: again }, label));
  box.scrollIntoView({ block: "nearest" });
}

/** Asks the server for a full run. The new state is only kept when the server accepts it. */
async function run(next, then) {
  if (busy) return false;
  busy = true;
  document.body.setAttribute("aria-busy", "true");
  document.querySelectorAll("button").forEach((b) => { b.disabled = true; });
  try {
    ref ||= await call("/api/reference");
    data = await call("/api/run", { state: next.state, tolerance: next.tolerance });
    saved = next;
    save();
    if (then) then();
    problem(null);
    return true;
  } catch (e) {
    if (e.retry) problem(e, () => run(next, then));
    else problem(e, data ? null : reset, "Start again with the sample data");
    return false;
  } finally {
    busy = false;
    document.body.removeAttribute("aria-busy");
    document.querySelectorAll("button").forEach((b) => { b.disabled = false; });
    if (data) draw();
  }
}
const edit = (change) => { const next = structuredClone(saved); change(next); return next; };
const samePack = (a, b) => a.kind === "set_pack" && b.kind === "set_pack" && a.source === b.source && a.item === b.item && a.unit === b.unit;
/** A second pack size for the same item and unit replaces the first. */
const decide = (d) => run(edit((s) => { s.state.decisions = [...s.state.decisions.filter((x) => !samePack(x, d)), d]; }), () => { ui.open = null; });
const undo = (i) => run(edit((s) => { s.state.decisions.splice(i, 1); }));
function reset() {
  Object.assign(ui, { period: null, customer: "", open: null, file: "ibmi", drafts: {}, landing: null });
  return run(fresh());
}

/* ---------- verdict ---------- */
function drawVerdict() {
  const v = data.verdict, box = $("verdict");
  box.className = v.ready ? "ready" : "";
  const parts = [];
  const names = v.publishes.join(" and ");
  if (v.ready) {
    parts.push(h("h2", {}, v.held_usd ? "Ready to publish, with named gaps" : "Ready to publish"));
    parts.push(h("p", {}, `${usd(v.gold_usd)} of shipments tie back to the three source totals. `
      + (v.held_usd ? `${usd(v.held_usd)} (${v.held_pct.toFixed(2)}%) stays held, inside the limit of ${saved.tolerance}%.` : "Nothing is held.")));
  } else {
    parts.push(h("h2", {}, `Not ready: ${usd(v.held_usd)} of shipments is held`));
    parts.push(h("ul", {}, v.blocks.map((b) => h("li", {}, b))));
  }
  const p = saved.published;
  if (p && p.run_id === data.run_id) {
    parts.push(h("div", { class: "done" }, `Published ${p.periods.join(" and ")}: ${int(p.units)} eaches, ${usd(p.usd_cents)}. Run ${p.run_id}. `,
      p.gaps.length ? `Named gaps: ${p.gaps.join("; ")}.` : "No gaps."));
  } else if (p && p.periods.join() !== v.publishes.join()) {
    parts.push(h("div", { class: "changed" }, `Planners still have run ${p.run_id} for ${p.periods.join(" and ")}. This table uses other periods, so the two can't be compared.`));
  } else if (p) {
    const whole = new Set(data.periods.filter((x) => x.complete).map((x) => x.key));
    const now = data.gold.filter((g) => whole.has(g.period));
    const du = sum(now, "units") - p.units, dc = sum(now, "usd_cents") - p.usd_cents;
    parts.push(h("div", { class: "changed" }, `Changed since you published run ${p.run_id}: ${du >= 0 ? "+" : ""}${int(du)} eaches, ${dc >= 0 ? "+" : ""}${usd(dc)}. `
      + "Planners still have the earlier table."));
  }
  const act = h("div", { class: "act" },
    !v.ready && data.exceptions.length > 0 && h("button", { class: "main", onclick: firstCase }, "Go to the largest held item"),
    h("button", { class: v.ready ? "main" : "", onclick: publish }, `Publish ${names}`),
    p && p.run_id === data.run_id && h("button", { onclick: download }, "Download the planning table"));
  box.replaceChildren(h("div", { class: "say" }, parts), act);
}
const sum = (list, k) => list.reduce((a, x) => a + x[k], 0);

function firstCase() {
  ui.open = null;
  if (tab() !== "tieout") location.hash = "tieout";
  setTimeout(() => document.querySelector(".case")?.scrollIntoView({ behavior: "smooth", block: "start" }), 60);
}
async function publish() {
  if (busy) return;
  busy = true;
  try {
    const out = await call("/api/publish", { state: saved.state, tolerance: saved.tolerance });
    saved.published = out;
    save();
    problem(null);
  } catch (e) { problem(e, e.retry && publish); } finally { busy = false; }
  drawVerdict();
}
async function download() {
  try {
    const res = await call("/api/planning-table", { state: saved.state, tolerance: saved.tolerance });
    const url = URL.createObjectURL(await res.blob());
    h("a", { href: url, download: `planning-table-${data.run_id}.csv` }).click();
    setTimeout(() => URL.revokeObjectURL(url), 5000);
  } catch (e) { problem(e, e.retry && download); }
}

/* ---------- tie-out ---------- */
const QTY = { ibmi: "cases", sap: "cases and pieces", jde: "eaches" };
function tieRow(t) {
  const cell = (l, q, a, cls) => h("td", { class: "n", "data-l": l }, h("span", { class: cls }, minor(a, t.currency), h("span", { class: "soft small" }, `${int(q)} ${QTY[t.source]}`)));
  const off = t.diff_amount || t.diff_qty;
  return h("tr", {},
    h("th", { scope: "row" }, t.name, h("span", { class: "soft small", style: "display:block;font-weight:400" }, GRAIN[t.source])),
    cell("Sender's total", t.control_qty, t.control_amount),
    cell("In the planning table", t.gold_qty, t.gold_amount),
    cell("Held for a decision", t.held_qty, t.held_amount, t.held_amount && "heldnum"),
    cell("Left out by rule", t.left_qty, t.left_amount),
    cell("Not accounted for", t.diff_qty, t.diff_amount, off ? "off" : "zero"));
}
function viewTieout() {
  const v = data.verdict, fx = data.tieout.filter((t) => t.fx_rounding);
  const off = data.tieout.some((t) => t.diff_amount || t.diff_qty);
  const out = [
    h("h2", {}, "Does it tie to each source?"),
    h("p", { class: "soft" }, "Each system is checked in its own currency and unit, against the total its sender wrote in the manifest."),
    h("div", { class: "scroll" }, h("table", { class: "stack" },
      h("thead", {}, h("tr", {}, ["System and what it records", "Sender's total", "In the planning table", "Held for a decision", "Left out by rule", "Not accounted for"].map((x, i) => h("th", { class: i ? "n" : null, scope: "col" }, x)))),
      h("tbody", {}, data.tieout.map(tieRow),
        h("tr", { class: "sum" }, h("th", { scope: "row" }, "All, in US dollars", fx.length > 0 && h("span", { class: "soft small", style: "display:block;font-weight:400" }, "Currency rounding is named below")),
          h("td", { class: "n", "data-l": "Sender's total" }, h("span", {}, usd(sum(data.tieout, "control_usd")))),
          h("td", { class: "n", "data-l": "In the planning table" }, h("span", {}, usd(sum(data.tieout, "gold_usd")))),
          h("td", { class: "n", "data-l": "Held for a decision" }, h("span", {}, usd(sum(data.tieout, "held_usd")))),
          h("td", { class: "n", "data-l": "Left out by rule" }, h("span", {}, usd(sum(data.tieout, "left_usd")))),
          h("td", { class: "n", "data-l": "Not accounted for" }, h("span", { class: off ? "off" : "zero" }, off ? "See above" : "$0.00")))))),
    fx.map((t) => h("p", { class: "small soft", style: "margin-top:8px" }, `${t.name}: converting ${t.currency} to US dollars line by line at ${(t.rate_e4 / 10000).toFixed(4)} gives ${usd(Math.abs(t.fx_rounding))} ${t.fx_rounding < 0 ? "less" : "more"} than converting its total. The last row differs by that rounding.`)),
    h("h2", {}, data.exceptions.length ? `Held for a decision: ${data.exceptions.length}` : "Held for a decision: none"),
    h("p", { class: "soft" }, data.exceptions.length ? "Largest first. A held line stays out of the planning table until you decide." : "Each line is in the planning table or left out by a rule you signed."),
    data.exceptions.map(drawCase),
  ];
  if (v.left_usd) out.push(h("p", { class: "small soft", style: "margin-top:10px" }, "Lines left out by a rule still count in the tie-out above. Undo them under Rules."));
  return out;
}

function caseTitle(e) {
  const at = e.source_name;
  if (e.kind === "mix_item") return `${at}: ${e.lines} family rows can't be split, history item ${short(e.item)} has no SKU`;
  if (e.kind === "item") return `${at}: item ${short(e.item)} has no SKU`;
  if (e.kind === "pack") return `${at}: pack size of item ${short(e.item)} is in doubt`;
  if (e.kind === "customer") return `${at}: customer ${short(e.source_customer)} has no parent account`;
  return `${at}: no history to split ${e.customer_name}, ${e.family}`;
}
function drawCase(e, i) {
  const open = ui.open === null ? i === 0 : ui.open === e.id;
  const body = { mix_item: bodyItem, item: bodyItem, pack: bodyPack, customer: bodyCustomer, mix: bodyMix }[e.kind](e);
  const el = h("details", { class: "case", open }, h("summary", {}, h("h3", {}, caseTitle(e)), h("span", { class: "amount" }, `${usd(e.usd_cents)}`), h("span", { class: "soft small" }, `${lines(e.lines)} held`)), h("div", { class: "body" }, body));
  el.addEventListener("toggle", () => { if (el.open) ui.open = e.id; });
  return el;
}

function pickSku(e) {
  const id = `sku-${e.id}`;
  const sel = h("select", { id }, ref.products.filter((p) => !e.history_family || p.family === e.history_family).map((p) => h("option", { value: p.sku }, `${p.sku}, ${p.descr}`)));
  return h("div", { class: "or row" }, h("div", { class: "field" }, h("label", { for: id }, "Another SKU"), sel),
    h("button", { onclick: () => decide({ kind: "map_item", source: e.source, item: e.item, sku: sel.value }) }, "Map to this SKU"));
}
function leaveOut(e) {
  const id = `why-${e.id}`;
  const why = h("input", { id, maxlength: 160, value: /freight/i.test(e.descr || "") ? "Freight charge, not a product." : "" , placeholder: "Reason, for the sign-off" });
  return h("div", { class: "or row" }, h("div", { class: "field", style: "flex:1 1 260px" }, h("label", { for: id }, "Not a product you plan?"), why),
    h("button", { onclick: () => (why.value.trim().length < 3 ? (problem(new Error("Write a short reason first. It goes into the rules.")), why.focus()) : decide({ kind: "leave_out", source: e.source, item: e.item, reason: why.value.trim() })) }, "Leave out, with this reason"));
}
function bodyItem(e) {
  const price = e.price_cents == null ? "no price" : `${usd(e.price_cents)} each`;
  const why = e.kind === "mix_item"
    ? `West only records ${e.history_family} as one total per customer and period. Its item history from Periods 4 to 6 says how to divide that total, and ${short(e.item)} is part of the history. Skipping it would push its share onto the other SKUs, and the totals would still tie.`
    : "These lines tie to the file but can't be planned until the item has an enterprise SKU.";
  const best = e.candidates[0];
  const table = e.candidates.length > 0 && h("div", { class: "scroll" }, h("table", { class: "stack" },
    h("thead", {}, h("tr", {}, ["Candidate SKU", "Barcode", "Words in common", "List price", ""].map((x) => h("th", { scope: "col" }, x)))),
    h("tbody", {}, e.candidates.map((c) => h("tr", {},
      h("th", { scope: "row" }, c.sku, h("span", { class: "soft small", style: "display:block;font-weight:400" }, c.descr)),
      h("td", { "data-l": "Barcode" }, h("span", { class: `tag ${c.gtin_match ? "ok" : "bad"}` }, c.gtin_match ? "Same" : e.gtin ? "Different" : "Not known")),
      h("td", { "data-l": "Words in common" }, h("span", {}, `${Math.round(100 * c.likeness)}%`)),
      h("td", { "data-l": "List price" }, h("span", {}, `${usd(c.price_cents)} each`)),
      h("td", {}, h("button", { class: c === best && c.gtin_match ? "main" : "", onclick: () => decide({ kind: "map_item", source: e.source, item: e.item, sku: c.sku }) }, `Map to ${c.sku}`)))))));
  return [h("p", {}, why),
    h("p", {}, "The ERP calls it ", h("strong", {}, e.descr || "nothing (it is not in the item master)"), `. It sells at ${price}. Barcode ${e.gtin || "not recorded"}.`),
    table || h("p", { class: "soft" }, "No SKU has a matching barcode or description."), pickSku(e), e.kind === "item" && leaveOut(e)];
}
function bodyPack(e) {
  const id = `pack-${e.id}`;
  const input = h("input", { id, type: "number", min: 1, max: 10000, step: 1, style: "width:120px" });
  const set = (eaches, confirmed = false) => decide({ kind: "set_pack", source: e.source, item: e.item, unit: e.unit, eaches, confirmed });
  const own = h("div", { class: "or row" }, h("div", { class: "field" }, h("label", { for: id }, `Eaches in 1 ${unit(e.unit)}`), input),
    h("button", { onclick: () => { const n = Number(input.value); if (Number.isInteger(n) && n >= 1 && n <= 10000) set(n); else problem(new Error("Type a whole number from 1 to 10,000.")); } }, "Use this size"));
  if (e.eaches == null) return [h("p", {}, `The item master has no size for the unit ${unit(e.unit)} of ${e.sku}, ${e.descr}. How many eaches is one?`), own];
  const redo = saved.state.decisions.findLastIndex((d) => (d.kind === "set_pack" || d.kind === "map_item") && d.source === e.source && d.item === e.item);
  const at = (n) => [int(e.src_qty * n), usd(Math.round(e.price_cents * e.eaches / n))];
  const rows = [...new Set([e.eaches, e.suggest])].map((n) => h("tr", {}, h("th", { scope: "row" }, `1 ${unit(e.unit)} = ${n} eaches`),
    h("td", { class: "n", "data-l": "Eaches shipped" }, h("span", {}, at(n)[0])), h("td", { class: "n", "data-l": "Price per each" }, h("span", {}, at(n)[1])),
    h("td", { class: "n", "data-l": "List price" }, h("span", {}, usd(e.list_cents)))));
  return [
    h("p", {}, `The item master says 1 ${unit(e.unit)} of ${e.sku}, ${e.descr}, is ${e.eaches} eaches. At that size the file sells one for ${usd(e.price_cents)}, and the list price is ${usd(e.list_cents)}.`),
    h("p", {}, "The control total is in cases, so it ties with either size. Only the price shows that something is wrong."),
    e.sku_by_rule && h("p", {}, h("strong", {}, `You mapped this item to ${e.sku}. The SKU is the first thing to doubt.`)),
    h("div", { class: "scroll" }, h("table", { class: "stack" }, h("thead", {}, h("tr", {}, ["If", "Eaches shipped", "Price per each", "List price"].map((x, i) => h("th", { class: i ? "n" : null, scope: "col" }, x)))), h("tbody", {}, rows))),
    h("div", { class: "row" },
      redo >= 0 && h("button", { class: "main", onclick: () => undo(redo) }, "Undo my last rule for this item"),
      e.suggest !== e.eaches && h("button", { class: redo >= 0 ? "" : "main", onclick: () => set(e.suggest) }, `Use ${e.suggest} eaches`),
      h("button", { onclick: () => set(e.eaches, true) }, `Keep ${e.eaches}, the price is right`)),
    own];
}
function bodyCustomer(e) {
  const id = `cust-${e.id}`;
  const sel = h("select", { id }, ref.customers.map((c) => h("option", { value: c.key }, `${c.name}, ${c.channel}`)));
  const map = (key) => decide({ kind: "map_customer", source: e.source, customer: e.source_customer, key });
  const best = e.candidates.filter((c) => c.likeness >= 0.6);
  return [
    h("p", {}, "The ERP calls this customer ", h("strong", {}, e.descr || "nothing (no name was sent)"), ". Demand by customer needs a parent account."),
    h("div", { class: "row" }, best.map((c, i) => h("button", { class: i ? "" : "main", onclick: () => map(c.key) }, `Belongs to ${c.name}`))),
    h("div", { class: "or row" }, h("div", { class: "field" }, h("label", { for: id }, "Another account"), sel), h("button", { onclick: () => map(sel.value) }, "Map to this account"))];
}
const BASIS = { recorded: "What this customer bought from the other two ERPs", channel: "Customers in the same channel", all: "All West customers" };
function bodyMix(e) {
  return [
    h("p", {}, `West shipped ${int(e.src_qty)} eaches of ${e.family} to ${e.customer_name} as one total per period, and sent no item history for it. Choose what to split it by, or leave it held.`),
    e.options.length ? h("div", { class: "scroll" }, h("table", { class: "stack" },
      h("thead", {}, h("tr", {}, ["Split by", "Would divide into", ""].map((x) => h("th", { scope: "col" }, x)))),
      h("tbody", {}, e.options.map((o, i) => h("tr", {}, h("th", { scope: "row" }, BASIS[o.basis], h("span", { class: "soft small", style: "display:block;font-weight:400" }, `${int(o.units)} eaches${o.basis === "recorded" ? ", held lines not counted" : ""}`)),
        h("td", { "data-l": "Would divide into" }, h("span", {}, o.mix.map((m) => `${m.sku} ${pct(m.share)}`).join(", "))),
        h("td", {}, h("button", { class: i ? "" : "main", onclick: () => decide({ kind: "mix_basis", customer: e.customer, family: e.family, basis: o.basis }) }, "Split by this")))))))
      : h("p", { class: "soft" }, "No complete history exists for this family yet. Settle the items above first."),
    !e.options.some((o) => o.basis === "channel") && h("p", { class: "small soft" }, `${e.channel} customers are not offered: none of them has a complete ${e.family} history.`)];
}

/* ---------- planning table ---------- */
function viewTable() {
  if (!data.periods.some((p) => p.key === ui.period)) ui.period = (data.periods.find((p) => p.complete) || data.periods[0]).key;
  const period = data.periods.find((p) => p.key === ui.period);
  const g = data.gold.filter((x) => x.period === ui.period && (!ui.customer || x.customer === ui.customer));
  const by = (sku, source) => g.filter((x) => (!sku || sku.includes(x.sku)) && (!source || x.source === source));
  const line = (label, skus, cls, one) => {
    const all = by(skus);
    const units = sum(all, "units"), cents = sum(all, "usd_cents"), split = sum(all.filter((x) => x.is_split), "units");
    const cell = (n, source) => h("td", { class: "n" }, one && by(skus, source).length ? h("button", { onclick: () => showTrace(skus[0], source), "aria-label": `${int(n)} eaches, show where it comes from` }, int(n)) : by(skus, source).length ? int(n) : "–");
    return h("tr", { class: cls }, h("th", { scope: "row" }, label), ["ibmi", "sap", "jde"].map((s) => cell(sum(by(skus, s), "units"), s)), cell(units),
      h("td", { class: "n" }, usd(cents)), h("td", { class: "n" }, units ? usd(Math.round(cents / units)) : "–"), h("td", { class: "n" }, units ? pct(split / units) : "–"));
  };
  const families = [...new Set(ref.products.map((p) => p.family))];
  const body = families.flatMap((f) => {
    const skus = ref.products.filter((p) => p.family === f).map((p) => p.sku).filter((s) => by([s]).length);
    return skus.length ? [line(f, skus, "fam"), ...skus.map((s) => line([s, h("span", { class: "soft small", style: "display:block;font-weight:400" }, product(s).descr)], [s], "", true))] : [];
  });
  const pick = (id, label, options, value, set) => h("div", { class: "field" }, h("label", { for: id }, label), h("select", { id, onchange: (ev) => { set(ev.target.value); draw(); $(id)?.focus(); } }, options.map(([v, t]) => h("option", { value: v, selected: v === value }, t))));
  return [
    h("h2", {}, "Shipments by SKU, in eaches"),
    h("div", { class: "row", style: "margin-bottom:12px" },
      pick("period", "Period", data.periods.map((p) => [p.key, `${p.name}, ${day(p.from)} to ${day(p.to)}${p.complete ? "" : " (part)"}`]), ui.period, (v) => { ui.period = v; }),
      pick("customer", "Customer", [["", "All customers"], ...ref.customers.map((c) => [c.key, c.name])], ui.customer, (v) => { ui.customer = v; })),
    !period.complete && h("p", { class: "changed" }, `The files only cover ${day(period.from)} to ${day(period.to)}, so ${period.name} is not published.`),
    h("p", { class: "soft narrow" }, "Swipe the table sideways for West, all eaches and net sales."),
    h("p", { class: "soft" }, "Press a number to see the file lines behind it. “Split by rule” is the share that came from a family total and not from a SKU line."),
    body.length ? h("div", { class: "scroll" }, h("table", { class: "grid" },
      h("thead", {}, h("tr", {}, ["SKU", "North, IBM i", "Canada, SAP", "West, JD Edwards", "All eaches", "Net sales", "Per each", "Split by rule"].map((x, i) => h("th", { class: i ? "n" : null, scope: "col" }, x)))),
      h("tbody", {}, body, line("Total", null, "sum")))) : h("p", {}, "Nothing shipped for this choice."),
  ];
}
async function showTrace(sku, source) {
  const box = $("trace");
  let t;
  try {
    t = await call("/api/trace", { state: saved.state, tolerance: saved.tolerance, sku, period: ui.period, source: source || null, customer: ui.customer || null });
  } catch (e) { return problem(e, e.retry && (() => showTrace(sku, source))); }
  const name = data.periods.find((p) => p.key === t.period).name;
  const parts = [];
  if (t.split.length) {
    parts.push(h("div", { class: "block" }, h("h3", {}, "Split from family totals"),
      h("p", { class: "small soft" }, "Shares come from the item history. Eaches follow history eaches and dollars follow history dollars, so a 5 litre refill keeps its price. Shares are rounded down, and what is left goes one by one to the largest remainders.")));
    t.split.forEach((s, i) => parts.push(splitBlock(s, t, i === 0)));
  }
  if (t.recorded.length) {
    parts.push(h("div", { class: "block" }, h("h3", {}, "Recorded line by line"),
      t.lines > t.recorded.length + t.split.length && t.recorded.length === 60 && h("p", { class: "small soft" }, "The 60 largest lines are shown."),
      h("div", { class: "scroll", style: "margin-top:8px" }, h("table", {}, h("thead", {}, h("tr", {}, ["File line", "Eaches", "Net sales"].map((x, i) => h("th", { class: i ? "n" : null, scope: "col" }, x)))),
        h("tbody", {}, t.recorded.map((r) => h("tr", {}, h("td", {}, h("span", { class: "small" }, `${r.file}, line ${r.line_no}, ${customer(r.customer)}`), h("code", { class: "raw" }, r.raw.trim())),
          h("td", { class: "n" }, int(r.units), h("span", { class: "soft small" }, `${int(r.src_qty)} ${r.unit} × ${r.eaches}`)),
          h("td", { class: "n" }, usd(r.usd_cents), r.currency !== "USD" && h("span", { class: "soft small" }, `${minor(r.src_amount, r.currency)} × ${(r.rate_e4 / 10000).toFixed(4)}`)))))))));
  }
  box.replaceChildren(
    h("div", { class: "top" }, h("div", {}, h("h2", {}, `${int(t.units)} eaches of ${t.sku}`), h("div", { class: "soft small" }, `${name}, ${t.source ? ref.names[t.source] : "all three systems"}, ${t.customer ? customer(t.customer) : "all customers"}. ${usd(t.usd_cents)}. Run ${t.run_id}.`)), h("button", { onclick: () => box.close() }, "Close")),
    h("div", { class: "in" }, parts));
  if (!box.open) box.showModal();
  box.scrollTop = 0;
}
function splitBlock(s, t, open) {
  const many = new Set(s.shares.map((x) => x.period)).size > 1;
  const basis = { own: "this customer's own Period 4 to 6 history", ...Object.fromEntries(Object.entries(BASIS).map(([k, v]) => [k, v[0].toLowerCase() + v.slice(1)])) }[s.basis];
  const mark = (x) => x.sku === t.sku && x.period === t.period;
  const mine = s.shares.find(mark);
  const cell = (l, v, note) => h("td", { class: "n", "data-l": l }, h("span", {}, v, note && h("span", { class: "soft small" }, note)));
  return h("details", { class: "case", open },
    h("summary", {}, h("h3", {}, customer(s.customer)), h("span", { class: "small" }, `${int(mine.units)} of ${int(s.line_units)} eaches`)),
    h("div", { class: "body" }, h("span", { class: "small" }, `${s.file}, line ${s.line_no}`), h("code", { class: "raw" }, s.raw), h("p", { class: "small", style: "margin-top:8px" }, `Split by ${basis}${many ? ", then by working days in each month" : ""}.`),
      h("div", { class: "scroll" }, h("table", { class: "stack" }, h("thead", {}, h("tr", {}, ["SKU", many && "Month", many && "Working days", "History eaches", "Share", "Eaches", "History dollars", "Share", "Net sales"].filter(Boolean).map((x, i) => h("th", { class: i ? "n" : null, scope: "col" }, x)))),
        h("tbody", {}, s.shares.map((x) => h("tr", { class: mark(x) ? "mine" : "" }, h("th", { scope: "row" }, x.sku), many && cell("Month", x.period), many && cell("Working days", x.workdays),
          cell("History eaches", int(x.mix_units)), cell("Share", pct(x.share_units)), cell("Eaches", int(x.units), x.extra_unit && "with 1 left over"),
          cell("History dollars", usd(x.mix_cents)), cell("Share", pct(x.share_cents)), cell("Net sales", usd(x.usd_cents), x.extra_cent && "with 1¢ left over"))),
          h("tr", { class: "sum" }, h("th", { scope: "row", colspan: many ? 5 : 3 }, "Adds up to the file line"), cell("Eaches", int(sum(s.shares, "units"))), h("td", { class: "gapcell", colspan: 2 }), cell("Net sales", usd(sum(s.shares, "usd_cents")))))))));
}

/* ---------- rules ---------- */
function viewRules() {
  const split = sum(data.gold.filter((x) => x.is_split), "units"), all = sum(data.gold, "units");
  const cal = h("select", { id: "calendar", onchange: (e) => run(edit((s) => { s.state.calendar = e.target.value; })) },
    [["fiscal", "Fiscal periods, 4-4-5 weeks"], ["month", "Calendar months"]].map(([v, t]) => h("option", { value: v, selected: v === saved.state.calendar }, t)));
  const tol = h("input", { id: "tolerance", type: "number", min: 0, max: 100, step: 0.1, value: saved.tolerance, style: "width:120px" });
  const setTol = () => { const n = Number(tol.value); if (tol.value === "" || !(n >= 0 && n <= 100)) problem(new Error("Type a limit from 0 to 100.")); else run(edit((s) => { s.tolerance = n; })); };
  return [
    h("h2", {}, "Standing rules"),
    h("div", { class: "row" }, h("div", { class: "field" }, h("label", { for: "calendar" }, "Planning calendar"), cal),
      h("div", { class: "field" }, h("label", { for: "tolerance" }, "Most that may stay held, % of value"), tol), h("button", { onclick: setTol }, "Set limit")),
    h("p", { style: "margin-top:12px" }, saved.state.calendar === "fiscal"
      ? "West only knows fiscal periods. North and Canada record the day, so they can follow the fiscal calendar and no shipment date has to be estimated."
      : "West only knows fiscal periods, so its totals are divided over months by working days, Monday to Friday, without a holiday calendar. Period 7 has 20 of them, 2 in June. Those dates are an estimate."),
    h("p", { class: "soft" }, `${pct(all ? split / all : 0)} of the eaches in the planning table came from a family total and were split by rule.`),
    h("h2", {}, data.rules.length ? `Rules you signed: ${data.rules.length}` : "Rules you signed: none yet"),
    data.rules.length ? h("ol", { class: "rules" }, data.rules.map((r, i) => h("li", {}, h("span", {}, r), h("button", { onclick: () => undo(i) }, "Undo"))))
      : h("p", { class: "soft" }, "Each decision you take on the Tie-out screen appears here as a sentence a planner can read and sign."),
    h("h2", {}, "Rules built in"),
    h("ul", {}, [
      "A family total is split by West's item history, or by a basis you choose when there is none. One history item without a SKU holds the row. It can't be left out or mapped to another family.",
      "Eaches are split by history eaches, dollars by history dollars. Returns in the history count as zero.",
      "Shares are rounded down. What is left goes one by one to the largest remainders, so the parts add up to the line.",
      "A pack size is in doubt when the price per each is under 60% or over 167% of the list price.",
      "Canada converts at the planning rate of 0.7300 US dollars, line by line, to the cent.",
      "A source item may point at one SKU on any day. A reused item number changes SKU on its date.",
    ].map((t) => h("li", {}, t))),
    h("h2", {}, "Log of this run"),
    h("p", { class: "soft" }, `The same files and rules give the same run number: ${data.run_id}.`),
    h("div", { class: "scroll" }, h("code", { class: "raw" }, data.steps.map((s) => JSON.stringify(s)).join("\n"))),
  ];
}

/* ---------- files ---------- */
const current = (k) => saved.state.files[k] || ref.files[k];
function draft(k) {
  ui.drafts[k] ||= structuredClone(current(k));
  return ui.drafts[k];
}
function viewFiles() {
  const k = ui.file, d = draft(k), m = d.manifest;
  const area = h("textarea", { id: "filetext", spellcheck: "false", wrap: "off", oninput: (e) => { d.text = e.target.value; } });
  area.value = d.text;
  const field = (id, label, key, isMoney) => {
    const input = h("input", { id, inputmode: "decimal", style: "width:170px", value: isMoney ? (m[key] / 100).toFixed(2) : m[key],
      onchange: (e) => { const n = Number(e.target.value.replace(/,/g, "")); if (e.target.value.trim() && Number.isFinite(n)) m[key] = Math.round(isMoney ? n * 100 : n); else e.target.value = isMoney ? (m[key] / 100).toFixed(2) : m[key]; } });
    return h("div", { class: "field" }, h("label", { for: id }, label), input);
  };
  const res = ui.landing && ui.landing.source === k ? ui.landing : null;
  const own = Boolean(saved.state.files[k]);
  const breakIt = (change) => { change(); ui.landing = null; draw(); land(); };
  return [
    h("h2", {}, "Land a file"),
    h("p", { class: "soft" }, "A file is used only when it matches its manifest. Edit the text, paste your own, or break it with one press. A refused file changes nothing: the last good copy stays in use."),
    h("div", { class: "row" }, h("div", { class: "field" }, h("label", { for: "which" }, "Which file"),
      h("select", { id: "which", onchange: (e) => { ui.file = e.target.value; ui.landing = null; draw(); } }, Object.entries(ref.names).map(([v, t]) => h("option", { value: v, selected: v === k }, `${t}: ${ref.files[v].manifest.file}`)))),
      h("span", { class: `tag ${own ? "hold" : "ok"}` }, own ? "In use: your version" : "In use: sample")),
    h("div", { class: "row", style: "margin:14px 0 8px" },
      h("button", { onclick: () => breakIt(() => { d.text = d.text.trimEnd().split("\n").slice(0, -12).join("\n") + "\n"; }) }, "Cut off the last 12 lines"),
      h("button", { onclick: () => breakIt(() => { d.text = d.text.replace(/NETWR|EXT-AMT|AEXP/g, (x) => ({ NETWR: "NET_VALUE", "EXT-AMT": "NET-AMT", AEXP: "NET_AMT" })[x]); }) }, "Rename a column"),
      h("button", { onclick: () => { ui.drafts[k] = structuredClone(ref.files[k]); ui.landing = null; if (own) run(edit((s) => { delete s.state.files[k]; })); else draw(); } }, "Go back to the sample file")),
    h("div", { class: "field" }, h("label", { for: "filetext" }, "File text"), area),
    h("h3", { style: "margin-top:16px" }, "Manifest from the sender"),
    h("div", { class: "row", style: "margin-top:6px" }, field("mrows", "Rows", "rows"), field("mqty", "Quantity", "qty"), field("mamt", "Amount", "amount", true),
      h("div", { class: "field" }, h("label", { for: "msha" }, "SHA-256, optional"), h("input", { id: "msha", value: m.sha256, maxlength: 64, style: "width:260px", onchange: (e) => { m.sha256 = e.target.value.trim().toLowerCase(); } }))),
    h("div", { class: "row", style: "margin-top:14px" }, h("button", { class: "main", onclick: land }, "Land this file"),
      h("button", { onclick: reissue }, "Write a new manifest for this text")),
    h("p", { class: "small soft", style: "margin-top:6px" }, "“Write a new manifest” plays the sender. In real work the receiver must not do that."),
    res && h("div", { id: "landing" }, h("h3", {}, res.ok ? "Landed. The planning table was rebuilt from it." : "Refused. The last good copy is still in use."),
      h("ul", { class: "checks" }, res.checks.map((c) => h("li", {}, h("span", { class: `tag ${{ ok: "ok", fail: "bad", skip: "" }[c.state]}` }, { ok: "Pass", fail: "Fail", skip: "Skipped" }[c.state]), ` ${c.name}: ${c.detail}`)))),
  ];
}
async function land() {
  if (busy) return;
  const k = ui.file, d = draft(k);
  let got;
  busy = true;
  try { got = await call("/api/land", { source: k, text: d.text, manifest: d.manifest }); } catch (e) { return problem(e, e.retry && land); } finally { busy = false; }
  ui.landing = { source: k, ...got };
  problem(null);
  const sent = structuredClone(d);
  if (got.ok) await run(edit((s) => { if (sent.text === ref.files[k].text) delete s.state.files[k]; else s.state.files[k] = sent; }));
  else draw();
  $("landing")?.scrollIntoView({ block: "nearest" });
}
async function reissue() {
  const k = ui.file, d = draft(k);
  try { d.manifest = { ...await call("/api/manifest", { source: k, text: d.text }), file: d.manifest.file }; ui.landing = null; draw(); } catch (e) { problem(e, e.retry && reissue); }
}

/* ---------- shell ---------- */
const VIEWS = { tieout: viewTieout, table: viewTable, rules: viewRules, files: viewFiles };
const tab = () => (VIEWS[location.hash.slice(1)] ? location.hash.slice(1) : "tieout");
function draw() {
  if (!data) return;
  drawVerdict();
  $("tabs").replaceChildren(...TABS.map(([id, name]) => h("a", { href: `#${id}`, "aria-current": id === tab() && "page" }, name)));
  $("view").replaceChildren(...VIEWS[tab()]().flat().filter(Boolean));
}
window.addEventListener("hashchange", () => { $("trace").close(); problem(null); draw(); });
$("reset").addEventListener("click", reset);
$("trace").addEventListener("click", (e) => { if (e.target === $("trace")) $("trace").close(); });
run(saved);
