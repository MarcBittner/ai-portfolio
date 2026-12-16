"use strict";

const $ = (id) => document.getElementById(id);

function el(tag, props, ...kids) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(props || {})) {
    if (k === "class") n.className = v;
    else if (k.startsWith("on")) n.addEventListener(k.slice(2), v);
    else if (v === true) n.setAttribute(k, "");
    else if (v !== false && v != null) n.setAttribute(k, v);
  }
  for (const c of kids.flat()) {
    if (c == null) continue;
    n.append(c.nodeType ? c : document.createTextNode(String(c)));
  }
  return n;
}

async function api(method, path, body) {
  const res = await fetch(path, {
    method,
    headers: body ? { "Content-Type": "application/json" } : {},
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await res.json().catch(() => ({}));
  return { ok: res.ok, status: res.status, data };
}

const usd = (v) => "$" + Number(v).toFixed(2);
const pill = (s) => el("span", { class: "pill " + s }, s.replace("_", " "));
const num = (t) => el("td", { class: "num" }, t);

function say(id, text, isErr) {
  const m = $(id);
  m.textContent = text || "";
  m.className = "msg" + (isErr ? " err" : "");
}

function fillSelect(sel, values, anyLabel, keep) {
  const prev = keep ? sel.value : "";
  sel.replaceChildren();
  if (anyLabel != null) sel.append(el("option", { value: "" }, anyLabel));
  for (const v of values) {
    const [val, label] = Array.isArray(v) ? v : [v, v];
    sel.append(el("option", { value: val }, label));
  }
  if (prev) sel.value = prev;
}

let meta = null;
let offersCache = [];
let lastQuote = null;

async function loadMeta() {
  meta = (await api("GET", "/api/meta")).data;
  const pairs = meta.providers.map((p) => [p.id, p.name]);
  fillSelect($("fit-gpu"), meta.gpus, null, true);
  $("fit-gpu").value = "H100 SXM";
  fillSelect($("fit-region"), meta.regions, "any", true);
  fillSelect($("fit-ic"), meta.interconnects, "any", true);
  fillSelect($("f-gpu"), meta.gpus, "any", true);
  fillSelect($("f-region"), meta.regions, "any", true);
  fillSelect($("f-ic"), meta.interconnects, "any", true);
  fillSelect($("f-provider"), pairs, "any", true);
  fillSelect($("q-gpu"), meta.gpus, null, true);
  fillSelect($("q-ic"), meta.interconnects, null, true);
  fillSelect($("q-region"), meta.regions, null, true);
  fillSelect($("p-provider"), pairs, null, true);
  fillSelect($("p-gpu"), meta.gpus, null, true);
  fillSelect($("p-region"), meta.regions, null, true);
  fillSelect($("p-ic"), meta.interconnects, null, true);
}

function offerQuery() {
  const q = new URLSearchParams();
  const map = { gpu: "f-gpu", region: "f-region", interconnect: "f-ic", provider: "f-provider", availability: "f-avail", min_count: "f-min", max_price: "f-max", sort: "f-sort" };
  for (const [k, id] of Object.entries(map)) if ($(id).value) q.set(k, $(id).value);
  return q.toString();
}

function offerLabel(o) {
  return `${o.id} - ${o.provider} - ${o.count}x ${o.GPU || o.gpu} - ${o.region} - ${usd(o.price_per_gpu_hr)}/GPU-hr (${o.availability})`;
}

async function loadOffers() {
  const all = (await api("GET", "/api/offers")).data;
  offersCache = all;
  const keep = $("l-offer").value;
  fillSelect($("l-offer"), all.map((o) => [o.id, offerLabel(o)]), null, false);
  if (keep && all.some((o) => o.id === keep)) $("l-offer").value = keep;
  const rows = (await api("GET", "/api/offers?" + offerQuery())).data;
  $("offer-count").textContent = `${rows.length} of ${all.length} offers shown. All prices are invented.`;
  const tb = $("offers").tBodies[0];
  tb.replaceChildren(
    ...rows.map((o) =>
      el("tr", { "data-offer": o.id },
        el("td", {}, o.id), el("td", {}, o.provider), el("td", {}, o.gpu), num(o.count), el("td", {}, o.region),
        el("td", {}, o.interconnect), num(usd(o.price_per_gpu_hr)), num(usd(o.price_per_instance_hr)),
        el("td", {}, pill(o.availability)),
        el("td", {}, o.stock > 0 ? el("button", { class: "btn sm", onclick: () => openLaunch(o.id) }, "Launch") : ""))));
}

function openLaunch(offerId) {
  tab("launch");
  $("l-offer").value = offerId;
  syncGPUs();
}

function syncGPUs() {
  const o = offersCache.find((x) => x.id === $("l-offer").value);
  if (o) $("l-gpus").value = o.count;
}

async function fitGo() {
  const body = { gpu: $("fit-gpu").value, gpus: Number($("fit-n").value), region: $("fit-region").value, interconnect: $("fit-ic").value };
  const r = await api("POST", "/api/fit", body);
  if (!r.ok) { say("fit-msg", r.data.error, true); return; }
  const fits = r.data;
  if (!fits.length) {
    say("fit-msg", "Nothing in stock fits that request. Loosen the region or interconnect.", true);
    $("fit-out").replaceChildren();
    return;
  }
  say("fit-msg", `Cheapest: ${fits[0].nodes} x ${fits[0].offer.count}-GPU instance(s) from ${fits[0].offer.provider} at ${usd(fits[0].hourly_total)} per hour. ${fits.length - 1} other offer(s) also fit.`);
  $("fit-out").replaceChildren(el("table", {},
    el("thead", {}, el("tr", {}, ...["Rank", "Offer", "Provider", "Region", "Instances", "GPUs rented", "Unused GPUs", "Total $/hr", ""].map((h) => el("th", {}, h)))),
    el("tbody", {}, ...fits.slice(0, 5).map((f, i) =>
      el("tr", { class: i === 0 ? "best" : "", "data-fit": f.offer.id },
        el("td", {}, i === 0 ? "cheapest" : String(i + 1)), el("td", {}, f.offer.id), el("td", {}, f.offer.provider),
        el("td", {}, f.offer.region), num(f.nodes), num(f.total_gpus), num(f.wasted_gpus), num(usd(f.hourly_total)),
        el("td", {}, el("button", { class: "btn sm", onclick: () => openLaunch(f.offer.id) }, "Launch this")))))));
}

async function loadProviders() {
  const ps = (await api("GET", "/api/meta")).data.providers;
  $("providers").tBodies[0].replaceChildren(...ps.map((p) =>
    el("tr", { "data-provider": p.id },
      el("td", {}, el("b", {}, p.name), el("div", { class: "mute" }, p.blurb)),
      el("td", {}, pill(p.outage ? "failed" : "available")),
      num(`${p.used} / ${p.rate_limit}`),
      el("td", {}, el("button", { class: "btn sm " + (p.outage ? "alt" : "bad"), onclick: async () => { await api("POST", `/api/providers/${p.id}/outage`, { down: !p.outage }); await loadProviders(); } }, p.outage ? "Restore " + p.name : "Take down " + p.name)))));
}

function timeline(events) {
  return el("ul", { class: "tl" }, events.map((e) =>
    el("li", {}, el("span", { class: "t" }, (e.at_ms / 1000).toFixed(2) + "s"), pill(e.state), el("span", {}, e.note))));
}

function showInstance(in_, failed) {
  const chosen = in_.job.runtime;
  const render = (name) => el("div", { class: "card" + (name === chosen ? " chosen" : "") },
    el("h3", {}, name === "kubernetes" ? "Kubernetes adapter (batch/v1 Job)" : "Nomad adapter (batch job)", name === chosen ? " - scheduled here" : " - same spec, other scheduler"),
    el("pre", { "data-render": name }, in_.renders[name] || "(not rendered: no provider accepted the job)"));
  const attempts = el("table", {},
    el("thead", {}, el("tr", {}, ...["Offer", "Provider", "Outcome", "Why"].map((h) => el("th", {}, h)))),
    el("tbody", {}, in_.attempts.map((a) => el("tr", {}, el("td", {}, a.offer_id), el("td", {}, a.provider), el("td", {}, pill(a.outcome)), el("td", {}, a.reason || "")))));
  const machine = el("div", { class: "card", id: "state-machine" }, el("h3", {}, `Instance ${in_.id}: `, pill(in_.state), in_.fell_back ? " (after fallback)" : ""), timeline(in_.events));
  const why = el("div", { class: "card" }, el("h3", {}, "Attempts"), attempts, failed ? el("p", { class: "msg err" }, "No provider could place this job.") : null);
  $("l-result").replaceChildren(
    el("div", { class: "grid" }, machine, why),
    el("div", { class: "grid", style: "margin-top:16px" }, render("kubernetes"), render("nomad")));
  $("l-cmds").replaceChildren(el("h3", {}, "As curl"), el("pre", { id: "curl" }, in_.curl), el("h3", {}, "As the CLI"), el("pre", { id: "cli" }, in_.cli));
}

async function launchGo() {
  const body = {
    offer_id: $("l-offer").value,
    fallback: $("l-fallback").checked,
    job: { name: $("l-name").value, image: $("l-image").value, gpus: Number($("l-gpus").value), runtime: $("l-runtime").value },
  };
  const r = await api("POST", "/api/launch", body);
  if (r.ok) { say("l-msg", `Running on ${r.data.provider}.`); showInstance(r.data, false); }
  else if (r.data.instance) { say("l-msg", r.data.error, true); showInstance(r.data.instance, true); }
  else say("l-msg", r.data.error, true);
  await Promise.all([loadProviders(), loadInstances(), loadOffers()]);
}

async function loadInstances() {
  const ins = (await api("GET", "/api/instances")).data;
  $("instances").tBodies[0].replaceChildren(...ins.map((i) =>
    el("tr", { "data-instance": i.id }, el("td", {}, i.id), el("td", {}, i.provider || "-"), el("td", {}, `${i.count || ""} ${i.gpu}`), el("td", {}, pill(i.state)),
      el("td", {}, i.job.runtime), el("td", {}, i.placement || "-"), el("td", {}, i.fell_back ? "yes" : "no"))));
}

function applyScenario(s) {
  $("q-gpu").value = s.input.gpu; $("q-ic").value = s.input.interconnect; $("q-qty").value = s.input.quantity;
  $("q-region").value = s.input.region; $("q-term").value = s.input.term_months; say("q-msg", s.story);
}

async function loadScenarios() {
  const sc = (await api("GET", "/api/quote-scenarios")).data;
  $("scenarios").replaceChildren(...sc.map((s, i) => el("button", {
    class: "btn alt", "data-scenario": i, title: s.story,
    onclick: () => applyScenario(s),
  }, `${i + 1}. ${s.name}`)));
  if (sc.length) applyScenario(sc[0]);
}

function showQuotes(qr) {
  lastQuote = qr;
  const head = (cols) => el("thead", {}, el("tr", {}, ...cols.map((h) => el("th", {}, h))));
  $("q-out").replaceChildren(
    el("h3", {}, `Request ${qr.id}: ${qr.providers_asked} providers asked, ${qr.quotes.length} quoted, ${qr.declines.length} declined`),
    el("table", { id: "quotes" }, head(["Provider", "$/GPU-hr", "vs on-demand", "Saving", "Monthly", "Commitment", "Lead time", ""]),
      el("tbody", {}, qr.quotes.map((q) => el("tr", { class: q.provider_id === qr.best_provider_id ? "best" : "", "data-quote": q.provider_id },
        el("td", {}, q.provider, q.provider_id === qr.best_provider_id ? " (best price)" : ""), num(usd(q.price_per_gpu_hr)), num(usd(q.on_demand_per_gpu_hr)),
        num(q.savings_pct.toFixed(1) + "%"), num(usd(q.monthly_total)), num(usd(q.commitment_total)), num(q.lead_days + " days"),
        el("td", {}, qr.accepted_provider_id === q.provider_id ? pill("accepted") : qr.accepted_provider_id ? "" :
          el("button", { class: "btn sm", onclick: () => acceptQuote(qr.id, q.provider_id) }, "Accept")))))),
    qr.declines.length ? el("table", { id: "declines", style: "margin-top:10px" }, head(["Declined by", "Reason"]),
      el("tbody", {}, qr.declines.map((d) => el("tr", {}, el("td", {}, d.provider), el("td", {}, d.reason))))) : null);
}

async function requestQuotes() {
  const body = { gpu: $("q-gpu").value, interconnect: $("q-ic").value, quantity: Number($("q-qty").value), region: $("q-region").value, term_months: Number($("q-term").value) };
  const r = await api("POST", "/api/quotes", body);
  if (!r.ok) { say("q-msg", r.data.error, true); return; }
  say("q-msg", "");
  showQuotes(r.data);
}

async function acceptQuote(id, provider) {
  const r = await api("POST", `/api/quotes/${id}/accept`, { provider_id: provider });
  if (!r.ok) { say("q-msg", r.data.error, true); return; }
  say("q-msg", `Accepted ${provider}'s quote.`);
  showQuotes(r.data);
}

async function loadListings() {
  const ls = (await api("GET", "/api/listings")).data;
  $("listings").tBodies[0].replaceChildren(...ls.map((l) =>
    el("tr", { "data-listing": l.id }, el("td", {}, l.id), el("td", {}, l.provider_id), el("td", {}, l.gpu), num(l.count), el("td", {}, l.region),
      num(usd(l.price_per_gpu_hr)), el("td", {}, l.source === "fleet" ? "my fleet" : "provider"), el("td", {}, pill(l.active ? "spot" : "taken")),
      el("td", {}, l.active ? el("button", { class: "btn sm bad", onclick: () => recall(l.id) }, "Recall") : "recalled"))));
}

async function listCapacity() {
  const body = { gpu: $("p-gpu").value, count: Number($("p-count").value), region: $("p-region").value, interconnect: $("p-ic").value, price_per_gpu_hr: Number($("p-price").value) };
  const r = await api("POST", `/api/providers/${$("p-provider").value}/listings`, body);
  say("p-msg", r.ok ? `Listed ${r.data.count}x ${r.data.gpu} as ${r.data.id}; it now shows in Offers as spot.` : r.data.error, !r.ok);
  await Promise.all([loadListings(), loadOffers()]);
}

async function recall(id) {
  const r = await api("POST", `/api/listings/${id}/recall`);
  say("p-msg", r.ok ? `Recalled ${id}. ${r.data.preempted_instances.length} running instance(s) preempted.` : r.data.error, !r.ok);
  await refreshAll();
}

async function loadFleet() {
  const cs = (await api("GET", "/api/fleet")).data;
  const gpus = cs.reduce((a, c) => a + c.gpus, 0), idle = cs.reduce((a, c) => a + c.idle_gpus, 0);
  $("fleet-total").textContent = `${cs.length} clusters, ${gpus} GPUs, ${idle} idle right now.`;
  $("fleet").tBodies[0].replaceChildren(...cs.map((c) =>
    el("tr", { "data-cluster": c.id }, el("td", {}, c.name), el("td", {}, c.site), el("td", {}, c.gpu), num(c.gpus), num(c.idle_gpus), num(c.idle_gpu_hours_week),
      el("td", {}, c.restricted_data ? "restricted, stays on site" : "ordinary"),
      el("td", {}, c.listing_id ? pill("spot") : "-", c.earned_usd ? ` earned ${usd(c.earned_usd)}` : ""),
      el("td", {}, c.listing_id ? el("button", { class: "btn sm bad", onclick: () => fleetAct(c.id, "recall") }, "Recall") : el("button", { class: "btn sm", onclick: () => fleetAct(c.id, "sell") }, "Sell idle GPUs")))));
}

async function fleetAct(id, act) {
  const r = await api("POST", `/api/fleet/${id}/${act}`);
  say("fleet-msg", r.ok ? (act === "sell" ? "Listed on the marketplace as spot." : "Recalled to the cluster.") : r.data.error, !r.ok);
  await refreshAll();
}

async function refreshAll() {
  await Promise.all([loadOffers(), loadProviders(), loadInstances(), loadListings(), loadFleet()]);
}

function tab(name) {
  for (const b of document.querySelectorAll("#tabs button")) b.setAttribute("aria-selected", String(b.dataset.tab === name));
  for (const s of document.querySelectorAll("main > section")) s.hidden = s.id !== "tab-" + name;
}

async function init() {
  for (const b of document.querySelectorAll("#tabs button")) b.addEventListener("click", () => tab(b.dataset.tab));
  for (const id of ["f-gpu", "f-region", "f-ic", "f-provider", "f-avail", "f-min", "f-max", "f-sort"]) $(id).addEventListener("change", loadOffers);
  $("fit-go").addEventListener("click", fitGo);
  $("l-go").addEventListener("click", launchGo);
  $("l-offer").addEventListener("change", syncGPUs);
  $("rate-reset").addEventListener("click", async () => { await api("POST", "/api/rate-window/reset"); await loadProviders(); });
  $("q-go").addEventListener("click", requestQuotes);
  $("p-go").addEventListener("click", listCapacity);
  $("reset").addEventListener("click", async () => {
    await api("POST", "/api/reset");
    $("l-result").replaceChildren(); $("l-cmds").replaceChildren(); $("q-out").replaceChildren(); $("fit-out").replaceChildren();
    for (const m of ["l-msg", "q-msg", "p-msg", "fit-msg", "fleet-msg"]) say(m, "");
    await refreshAll();
  });
  await loadMeta();
  await loadScenarios();
  await refreshAll();
  syncGPUs();
}

init();
