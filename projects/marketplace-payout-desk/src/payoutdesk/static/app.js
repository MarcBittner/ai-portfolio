const $ = (id) => document.getElementById(id);
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const money = (c) => (c < 0 ? "-" : "") + "$" + (Math.abs(c) / 100).toLocaleString("en-US", { minimumFractionDigits: 2 });
let jobs = {}, steps = [], max = 80, view = null, seq = 0;

async function refresh() {
  const mine = ++seq;
  const r = await fetch("/api/run", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ safe: $("safe").checked, steps }) });
  if (mine !== seq) return;
  if (!r.ok) { $("check").innerHTML = "<p>The server refused that step. Press Start over.</p>"; return; }
  view = await r.json();
  draw();
}

function act(...more) {
  if (steps.length + more.length > max) { $("check").innerHTML = "<p>This run is full. Press Start over.</p>"; return; }
  steps.push(...more);
  return refresh();
}

function matches() {
  const j = jobs[$("job").value];
  $("jobneed").textContent = `Needs ${j.needs.join(" and ")}, ${j.days} days, up to ${money(j.max_rate)} a day, start within ${j.start_within} days. Ranked by fixed rules (skills 60, budget 25, start date 15), no model.`;
  $("matches").innerHTML = j.matches.slice(0, 3).map((m) => `<div class="pick"><p><b>${esc(m.name)}</b> · fit ${m.score} of 100 · ${money(m.rate)} a day</p><p class="muted">${esc(m.why)}</p><button class="secondary" data-book="${m.id}">Book for ${money(m.rate * j.days)}</button></div>`).join("");
}

const btn = (order, what, label, off) => `<button class="secondary" data-order="${order}" data-do="${what}"${off ? " disabled" : ""}>${label}</button>`;

function draw() {
  $("orders").innerHTML = view.orders.length ? [...view.orders].reverse().map((o) => `<div class="order">
    <p><b>${o.id}</b> · ${esc(o.title)}</p>
    <p>${esc(o.vendor_name)} · ${money(o.amount)} (commission ${money(o.commission)}) · ${o.gateway} gateway</p>
    <p class="muted">Our record: ${o.status}${o.delivered ? ", work accepted" : ""}${o.payouts ? `, paid out ${o.payouts}×` : ""}</p>
    <div class="row">${btn(o.id, "pay-once", "Client pays", o.captured)}${btn(o.id, "pay-twice", "Pays, webhook sent twice", o.captured)}${btn(o.id, "pay-lost", "Pays, webhook lost", o.captured)}${btn(o.id, "forge", "Forged “paid” message")}${btn(o.id, "deliver", "Accept work", o.delivered)}${btn(o.id, "payout", "Pay the vendor")}${btn(o.id, "refund", "Refund client", !o.captured || o.returned)}</div>
  </div>`).join("") : '<p class="muted">No orders yet. Book one above, or run a bad day.</p>';

  const bad = view.check.filter((r) => r.faults.length);
  const wrong = bad.filter((r) => !r.clawback_only);
  $("check").className = "box" + (wrong.length ? " bad" : bad.length ? " warn" : "");
  $("check").innerHTML = !view.check.length ? "<p>Nothing to check yet.</p>"
    : !bad.length ? `<p><b>The books match the money</b> on all ${view.check.length} order(s).</p>`
    : `<p><b>${wrong.length ? `Money is wrong on ${wrong.length} order(s)` : "The books match; money is owed back"}</b></p><ul>${bad.map((r) => `<li>${r.order}: ${esc(r.faults.join("; "))}</li>`).join("")}</ul>`;

  const a = view.accounts;
  $("accounts").innerHTML = `<table><tr><th>Account</th><th class="n">Amount</th></tr><tr><td>Held at the gateways, by our books</td><td class="n">${money(a.gateway)}</td></tr><tr><td>Owed to vendors</td><td class="n">${money(-a.vendor)}</td></tr><tr><td>Commission earned (${view.commission_pct}%)</td><td class="n">${money(-a.commission)}</td></tr></table>`;
  $("log").innerHTML = [...view.log].reverse().map((e) => `<li><span class="tag ${e.verdict}">${e.verdict}</span>${e.raw ? `<details><summary>${esc(e.text)}</summary><pre>${esc(e.raw)}</pre></details>` : esc(e.text)}</li>`).join("");
}

document.addEventListener("click", (ev) => {
  const b = ev.target.closest("button");
  if (!b) return;
  if (b.dataset.book) return act({ do: "book", job: $("job").value, vendor: b.dataset.book, gateway: $("gateway").value });
  if (b.dataset.do) {
    const [what, delivery] = b.dataset.do.split("-");
    return act({ do: what, order: b.dataset.order, ...(delivery ? { delivery } : {}) });
  }
});

function badDay() {
  const o = (n, what, more) => ({ do: what, order: "o" + n, ...more });
  steps = [
    { do: "book", job: "j1", vendor: "v1", gateway: "card" },
    { do: "book", job: "j3", vendor: "v4", gateway: "wallet" },
    { do: "book", job: "j2", vendor: "v3", gateway: "card" },
    o(1, "pay", { delivery: "twice" }), o(1, "deliver"), o(1, "payout"), o(1, "payout"),
    o(2, "forge"), o(2, "deliver"), o(2, "payout"),
    o(3, "pay", { delivery: "lost" }),
  ];
  return refresh();
}

const TOUR = [
  ["bookcard", "A client posts a job. Vendors are ranked by rules you can read, and each score says why. Booking one creates an order waiting for payment."],
  ["gatecard", "Press “Run a bad day”: a gateway repeats a message, someone clicks payout twice, a stranger sends a fake “paid” and one real message never arrives."],
  ["checkcard", "The books are compared with what each gateway really holds. Only the lost message is open: press Reconcile and it is read back from the gateway."],
  ["gatecard", "Now clear “Safe webhook handling” and run the bad day again to see what the first-written handler does with the same messages."],
  ["logcard", "Every message is listed with what was done and why. Card and wallet gateways use different formats; one adapter each turns them into the same event."],
];
let at = -1;

function tour(i) {
  document.querySelectorAll(".lit").forEach((e) => e.classList.remove("lit"));
  at = i;
  const on = i >= 0 && i < TOUR.length;
  $("tour").hidden = !on;
  document.body.classList.toggle("touring", on);
  if (!on) return;
  const card = $(TOUR[i][0]);
  card.classList.add("lit");
  card.scrollIntoView({ behavior: "smooth", block: "start" });
  $("tourtext").textContent = TOUR[i][1];
  $("tourstep").textContent = `${i + 1} of ${TOUR.length}`;
  $("tournext").textContent = i === TOUR.length - 1 ? "Done" : "Next";
}

$("tourbtn").onclick = () => tour(0);
$("tournext").onclick = () => tour(at + 1);
$("tourend").onclick = () => tour(-1);
$("trouble").onclick = badDay;
$("reconcile").onclick = () => act({ do: "reconcile" });
$("reset").onclick = () => { steps = []; refresh(); };
$("safe").onchange = refresh;
$("job").onchange = matches;

(async () => {
  const s = await (await fetch("/api/start")).json();
  jobs = s.jobs;
  max = s.max_steps;
  $("job").innerHTML = Object.entries(jobs).map(([k, j]) => `<option value="${k}">${esc(j.title)}</option>`).join("");
  matches();
  refresh();
})();
