const $ = (id) => document.getElementById(id);
const STEP = { charge: "charge", refund: "refund", ticket_email: "email", ticket_push: "push" };
const STATE = { waiting: "waiting", sending: "sending", done: "done", needs_fix: "needs a fix", skipped: "skipped" };
const MODE = { working: "Working", down: "Down", slow: "Slow", reply_lost: "Works, reply gets lost" };

const el = (tag, props = {}, ...kids) => {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...kids);
  return node;
};

async function call(url, body) {
  const res = await fetch(url, body === undefined ? undefined : { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  const data = await res.json();
  if (!res.ok) throw new Error(data.error);
  return data;
}

const say = (text, bad = false) => {
  $("message").textContent = text;
  $("message").className = bad ? "bad" : "ok";
};

const run = (fn) => async () => {
  try {
    await fn();
  } catch (e) {
    say(e.message, true);
  }
  await refresh();
};

const cards = {};
function serviceCard(s) {
  if (!cards[s.service]) {
    const select = el("select", { ariaLabel: `${s.name} service behaviour` });
    for (const [value, label] of Object.entries(MODE)) select.append(el("option", { value }, label));
    select.onchange = run(() => call("/api/demo/service", { service: s.service, mode: select.value }));
    const body = el("div");
    const root = el("div", { className: "card", id: `card-${s.service}` }, el("strong", {}, s.name), el("div", {}, select), body);
    cards[s.service] = { root, select, body };
    $("services").append(root);
  }
  const c = cards[s.service];
  if (document.activeElement !== c.select) c.select.value = s.mode;
  c.root.classList.toggle("late", s.late || s.needsFix > 0);
  c.body.replaceChildren(
    el("div", { className: "big" }, `${s.waiting} waiting`),
    el("div", { className: "muted" }, s.waiting ? `oldest ${s.oldestSeconds} s${s.lastError ? `, last answer: ${s.lastError}` : ""}` : "nothing queued"),
    ...(s.late ? [el("div", { className: "bad" }, "Falling behind. Tell the client before they ask.")] : []),
    ...(s.paused ? [el("div", { className: "bad" }, "Paused after repeated failures; trying one at a time.")] : []),
    ...(s.needsFix ? [el("div", { className: "bad" }, `${s.needsFix} refused, needs a person`)] : []),
  );
}

function orderRow(o) {
  const steps = el("td");
  for (const d of o.deliveries) {
    steps.append(el("span", { className: `chip ${d.state}`, title: d.error ?? "" }, `${STEP[d.action]}: ${STATE[d.state]}${d.attempts > 1 ? ` (${d.attempts} tries)` : ""}`));
  }
  if (!o.deliveries.length) steps.append(o.status === "failed" ? "buyer saw an error" : "sent during checkout");
  const action = el("td");
  if (o.deliveries.some((d) => d.state === "needs_fix")) {
    const fix = el("button", { className: "small" }, "Fix email");
    fix.onclick = run(async () => {
      await call(`/api/orders/${o.id}/email`, { email: o.email.replace(",", ".") });
      say(`Order ${o.id}: address corrected, sending again.`);
    });
    action.append(fix);
  }
  if (o.status === "confirmed") {
    const cancel = el("button", { className: "small" }, "Cancel");
    cancel.onclick = run(async () => {
      const r = await call(`/api/orders/${o.id}/cancel`, {});
      say(r.result === "refunding" ? `Order ${o.id} cancelled, refund queued.` : `Order ${o.id} cancelled before any charge.`);
    });
    action.append(cancel);
  } else {
    action.append(o.status);
  }
  return el("tr", {}, el("td", {}, String(o.id)), el("td", {}, o.buyer, el("div", { className: "muted" }, o.email)), steps,
    el("td", { className: o.charges > 1 ? "bad" : "" }, o.charges > 1 ? `${o.charges} times` : o.charges ? `$${o.cents / 100}` : "no"),
    el("td", {}, o.refunds ? "yes" : ""), action);
}

let drawn = "";
async function refresh() {
  const state = await call("/api/state");
  state.services.forEach(serviceCard);
  const total = (n, label, badWhenAbove0) =>
    el("div", { className: "card" }, el("div", { className: `big ${badWhenAbove0 && n ? "bad" : ""}` }, String(n)), el("div", { className: "muted" }, label));
  const t = state.totals;
  $("totals").replaceChildren(total(t.orders, "orders"), total(t.charged_twice, "buyers charged twice", true),
    total(t.failed_checkouts, "checkouts that showed an error", true), total(t.repeats_ignored, "repeat calls the services ignored"));
  const next = JSON.stringify(state.orders);
  if (next !== drawn) {
    drawn = next;
    $("orders").replaceChildren(...state.orders.map(orderRow));
  }
}

const inline = () => $("inline").checked;
const buy = (badEmail) => run(async () => {
  say("Checking out...");
  const r = await call("/api/demo/buy", { inline: inline(), badEmail });
  if (r.failed) say(`Checkout FAILED after ${r.ms} ms (${r.failed}).`, true);
  else say(`Order ${r.id} confirmed to the buyer in ${r.ms} ms.`);
});
$("buy").onclick = buy(false);
$("bad").onclick = buy(true);
$("rush").onclick = run(async () => {
  say("Selling 100 tickets...");
  const r = await call("/api/demo/rush", { inline: inline() });
  say(`100 checkouts: typical ${r.medianMs} ms, slowest 5% over ${r.p95Ms} ms, ${r.failed} failed.`, r.failed > 0);
});
$("reset").onclick = run(async () => {
  await call("/api/demo/reset", {});
  $("inline").checked = false;
  $("note").hidden = true;
  say("Demo reset.");
});
$("update").onclick = run(async () => {
  $("note").textContent = (await call("/api/client-update")).text;
  $("note").hidden = false;
});

const loop = () => refresh().catch(() => {}).finally(() => setTimeout(loop, 1000));
loop();
