import { sponsoredClient } from "./sdk.js";

const shopperId = "shopper-" + Math.random().toString(36).slice(2, 8);
const sdk = sponsoredClient({ shopperId });
const $ = (id) => document.getElementById(id);
const money = (c) => "$" + (c / 100).toFixed(2);
const clock = (h) => String(h).padStart(2, "0") + ":00";
let order = 0;

function el(tag, text, cls) {
  const n = document.createElement(tag);
  if (text !== undefined) n.textContent = text;
  if (cls) n.className = cls;
  return n;
}

function button(label, fn) {
  const b = el("button", label);
  b.onclick = () => run(fn);
  return b;
}

async function run(fn) {
  try { await fn(); } catch (e) { $("note").textContent = e.message; }
}

async function getJSON(path, opts) {
  const res = await fetch(path, opts);
  const data = await res.json();
  if (!res.ok) throw new Error(data.error);
  return data;
}

async function report() {
  const { hour, campaigns } = await getJSON("/v1/campaigns");
  $("clock").textContent = "menu time " + clock(hour);
  $("campaigns").replaceChildren(...campaigns.map((c) => {
    const tr = el("tr");
    for (const v of [c.product.brand, money(c.max_cpc_cents), money(c.spend_cents) + " / " + money(c.daily_budget_cents), c.impressions, c.clicks, c.orders, money(c.sales_cents)]) tr.append(el("td", v));
    return tr;
  }));
}

async function load() {
  const d = await sdk.decide($("category").value, 2);
  const cards = d.placements.map((p) => {
    const card = el("article");
    card.append(el("span", "Sponsored", "tag"), el("strong", p.product.name), el("span", p.brand + " · " + money(p.product.price_cents)),
      el("small", `Bid ${money(p.max_cpc_cents)}, pays ${money(p.cpc_cents)} per click`),
      button("Click ad", async () => {
        const r = await sdk.click(p.token);
        $("note").textContent = r.status === "duplicate" ? "Duplicate click: not billed again." : `Click recorded: ${p.brand} billed ${money(r.billed_cents)}.`;
        await report();
      }),
      button("Add to order", async () => {
        const r = await sdk.purchase(shopperId + "-" + ++order, p.product.id);
        $("note").textContent = r.status === "attributed" ? `Order credited to the ${p.brand} ad (last ${r.attributed_via}).` : "Order not credited to any ad.";
        await report();
      }));
    return card;
  });
  const skipped = d.skipped.map((s) => el("p", `${s.brand}: not shown, ${s.reason}.`, "skip"));
  $("slots").replaceChildren(...(cards.length ? cards : [el("p", "No sponsored product is eligible.")]), ...skipped);
  await Promise.all(d.placements.map((p) => sdk.impression(p.token)));
  await report();
}

$("category").onchange = () => run(load);
$("reset").onclick = () => run(async () => {
  await getJSON("/v1/reset", { method: "POST" });
  order = 0;
  $("day").replaceChildren();
  $("speed").textContent = "";
  $("note").textContent = "Sample data reset.";
  await load();
});
$("simulate").onclick = () => run(async () => {
  const { unpaced, paced } = await getJSON("/v1/simulate", { method: "POST" });
  const table = el("table");
  const head = el("tr");
  for (const h of ["Brand", "Budget", "No pacing: spent", "last shown", "Pacing: spent", "last shown"]) head.append(el("th", h));
  table.append(head);
  unpaced.forEach((u, i) => {
    const p = paced[i], tr = el("tr");
    for (const v of [u.brand, money(u.daily_budget_cents), money(u.spend_cents), clock(u.last_hour_shown), money(p.spend_cents), clock(p.last_hour_shown)]) tr.append(el("td", v));
    table.append(tr);
  });
  $("day").replaceChildren(table);
});
$("bench").onclick = () => run(async () => {
  const s = await getJSON("/v1/bench", { method: "POST" });
  $("speed").textContent = `${s.decisions.toLocaleString()} decisions: half within ${s.p50_microseconds.toFixed(1)} µs, 99% within ${s.p99_microseconds.toFixed(1)} µs (inside the server, network time not included).`;
});

getJSON("/v1/catalog").then((items) => $("menu").replaceChildren(...items.map((p) => el("li", `${p.name} · ${p.brand} · ${money(p.price_cents)}`))));
run(load);
