"use strict";
const $ = id => document.getElementById(id);
let data, last;

function el(tag, attrs, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs || {})) node.setAttribute(key, value);
  node.append(...children.filter(c => c !== null && c !== ""));
  return node;
}

async function call(path, body) {
  $("error").hidden = true;
  try {
    const res = await fetch(path, body === undefined ? {} :
      { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    const reply = await res.json();
    if (!res.ok) throw new Error(reply.error);
    return reply;
  } catch (err) {
    $("error").textContent = err.message;
    $("error").hidden = false;
    $("error").scrollIntoView({ block: "center" });
    return null;
  }
}

const chosen = () => document.querySelector("input[name=cabinet]:checked").value;

function cabinetChoices() {
  const box = $("cabinets");
  box.querySelectorAll("label").forEach(n => n.remove());
  for (const [key, c] of Object.entries(data.cabinets)) {
    const input = el("input", { type: "radio", name: "cabinet", value: key });
    input.checked = key === data.choice;
    input.addEventListener("change", () => {
      $("versus").hidden = !(["B", "C"].includes(key) && ["B", "C"].includes(last));
      last = key;
      const shown = data.result && data.result.choice === key;
      $("result").hidden = !shown;
      $("stale").hidden = !data.result || shown;
    });
    box.append(el("label", { class: "cab" }, input, el("b", {}, `Cabinet ${key}`),
      el("span", {}, `${c.kw} kW · ${Math.round(c.water_share * 100)}% of heat into water, the rest into air · ` +
        `takes cooling water up to ${c.max_water_c} C · ${c.kg.toLocaleString("en-US")} kg`)));
  }
  last = data.choice;
}

function plan(result) {
  const t = Object.fromEntries(result.types.map(r => [r.key, r]));
  const bad = key => t[key].status !== "fits";
  const chip = (key, label) => el("span", { class: "chip " + (bad(key) ? "bad" : "") },
    `${label}: ${bad(key) ? t[key].word.replace(" only after the other changes", "") : "fits"}`);
  const group = (key, count, label) => el("div", { class: "group" },
    el("div", { class: "units" }, ...Array.from({ length: count }, () => el("i", { class: bad(key) ? "bad" : "" }))),
    chip(key, `${count} ${label}`));
  const pairs = ["A+B", "C+D", "A+C", "B+D", "A+D", "B+C"];
  const rows = pairs.map((pair, i) => el("div", { class: "hallrow" },
    el("small", {}, `Row ${i + 1} · power units ${pair}`),
    el("div", { class: "line " + (bad("busway") ? "bad" : "") }),
    el("div", { class: "places" }, ...Array.from({ length: 8 }, (_, n) =>
      el("i", { class: (n < result.rows[i] && bad("floor") ? "bad " : "") + (bad("tap") ? "tapbad" : "") }))),
    el("div", { class: "line " + (bad("busway") ? "bad" : "") }),
    el("div", { class: "line water " + (bad("pipe") ? "bad" : "") })));
  $("plan").replaceChildren(
    el("div", { class: "chips" }, chip("busway", "Busway"), chip("tap", "Tap box"), chip("pipe", "Row pipe"),
      chip("floor", "Floor")),
    el("div", { class: "rows" }, ...rows),
    el("div", { class: "plant" }, group("ups", 4, "power units"), group("cdu", 5, "water cooling units"),
      group("air", 6, "air coolers"), group("generator", 5, "generators"), group("transformer", 3, "transformers")));
}

function render() {
  const r = data.result;
  $("result").hidden = !r || r.choice !== chosen();
  $("stale").hidden = true;
  $("todayrows").replaceChildren(...data.today.rows.map(x =>
    el("tr", {}, ...[x.name, x.need, x.has, x.word].map((v, i) =>
      el("td", { "data-label": ["", "Hall needs: ", "Revision 7 has: ", ""][i] }, v)))));
  if (!r) return;
  $("headline").textContent = r.headline;
  $("types").replaceChildren(...r.types.map(x => el("tr", { class: x.status, id: "type-" + x.key },
    el("td", {}, el("b", {}, x.name), el("small", {}, x.meaning)),
    el("td", {}, el("details", {}, el("summary", {}, x.need), ...x.sum.map(s => el("p", {}, s)))),
    el("td", { "data-label": "Revision 7 has: " }, x.has), el("td", {}, el("span", { class: "word" }, x.word)),
    el("td", { "data-label": "New size: " }, x.new))));
  $("counted").textContent = data.count.text;
  $("countdetail").replaceChildren(...[...data.count.stops, data.count.chain, ...data.count.disagree]
    .map(s => el("p", {}, s)));
  plan(r);
  $("sites").replaceChildren(...r.sites.map(s => el("article", {},
    el("h3", {}, `${s.site}: ${s.verdict.toLowerCase()}, holds ${s.holds}`),
    el("p", { class: "small" }, s.state),
    ...s.facts.map(([k, v]) => el("p", {}, el("b", {}, k + ": "), v)),
    ...s.text.map(v => el("p", {}, v)),
    el("p", { class: "small" }, s.water))));
  const q = r.request;
  $("crname").textContent = `Change request ${q.number}: revision 7 to revision 8`;
  $("crtext").textContent = `Drawn up by ${q.drawn_by}, ${q.date_text}. It freezes the cabinet, the hall's ` +
    "figures and this calculation under one fingerprint.";
  $("finger").textContent = `Fingerprint ${q.fingerprint}`;
  $("print").href = `/request/${q.number}`;
  $("csv").href = `/request/${q.number}.csv`;
  $("signer").replaceChildren(...Object.entries(data.signers).map(([k, v]) => el("option", { value: k }, v)));
  $("reason").value = "";
  $("decide").hidden = q.status !== "open";
  $("decided").hidden = q.status === "open";
  const exceptions = r.sites.filter(s => s.verdict === "Keeps an exception")
    .map(s => `${s.site} (holds ${s.holds})`).join(", ");
  $("decided").textContent = q.status === "approved"
    ? `Approved by ${q.signed_by}. Revision 8 stands, revision 7 stays readable. Exceptions listed under revision 8: ${exceptions}.`
    : `Sent back by ${q.signed_by}: ${q.reason}. Revision 7 stays the standard.`;
}

async function decide(decision) {
  const q = data.result.request;
  const reply = await call("/api/decide", { number: q.number, fingerprint: q.fingerprint, figures: q.figures,
    signer: $("signer").value, decision, reason: $("reason").value });
  if (reply) { data = reply; render(); }
}

const TOUR = [
  ["pick", "1 of 4. Choose a cabinet. B is chosen already."],
  ["check", "2 of 4. Press Check the hall. The answer appears below."],
  ["result", "3 of 4. In the table, press a figure under Hall needs to see its sum. The plan marks what is too small."],
  ["crname", "4 of 4. At the end, approve the change request or send it back with a reason."],
];
let step = -1;
function tour(n) {
  step = n;
  document.querySelectorAll(".lit").forEach(x => x.classList.remove("lit"));
  $("tour").hidden = n < 0;
  if (n < 0) return;
  const [target, text] = TOUR[n];
  $("tourtext").textContent = text;
  $("tournext").textContent = n === TOUR.length - 1 ? "Close tour" : "Next";
  const node = $(target);
  if (node.offsetParent) { node.classList.add("lit"); node.scrollIntoView({ block: "start" }); }
}

async function start() {
  data = await call("/api/state");
  if (!data) return;
  cabinetChoices();
  render();
  $("pick").addEventListener("submit", async ev => {
    ev.preventDefault();
    const reply = await call("/api/check", { cabinet: chosen() });
    if (!reply) return;
    data = reply;
    render();
    $("headline").scrollIntoView({ block: "start" });
  });
  $("approve").addEventListener("click", () => decide("approve"));
  $("sendback").addEventListener("click", () => decide("send_back"));
  $("reset").addEventListener("click", async ev => {
    ev.preventDefault();
    const reply = await call("/api/reset", {});
    if (!reply) return;
    data = reply;
    cabinetChoices();
    $("versus").hidden = true;
    tour(-1);
    render();
    window.scrollTo(0, 0);
  });
  $("tourstart").addEventListener("click", ev => { ev.preventDefault(); tour(0); });
  $("tournext").addEventListener("click", () => tour(step === TOUR.length - 1 ? -1 : step + 1));
}

if ($("pick")) start();
else $("print").addEventListener("click", () => window.print());
