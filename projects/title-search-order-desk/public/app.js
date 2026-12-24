const $ = (id) => document.getElementById(id);
let selected = "";
let drawn = "";

function el(tag, text, cls) {
  const n = document.createElement(tag);
  if (text !== undefined) n.textContent = text;
  if (cls) n.className = cls;
  return n;
}

function row(cells) {
  const tr = el("tr");
  for (const c of cells) {
    const td = el("td");
    td.append(c);
    tr.append(td);
  }
  return tr;
}

async function call(path, body) {
  const res = await fetch(path, body ? { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) } : {});
  const data = await res.json().catch(() => ({ error: "no reply from the server, try again" }));
  if (!res.ok) throw new Error(data.error);
  return data;
}

const say = (text) => ($("message").textContent = text);
const run = (fn) => async () => {
  say("");
  try { await fn(); } catch (err) { say(err.message); }
};

const tone = (s) =>
  s === "delivered" ? "delivered" : ["examiner review", "payload held", "recorder late"].includes(s) ? "held" : ["cancelled", "rolled back"].includes(s) ? "stopped" : "";

const due = (iso) =>
  new Intl.DateTimeFormat("en-US", { timeZone: "America/New_York", weekday: "short", month: "short", day: "numeric", hour: "numeric", minute: "2-digit" }).format(new Date(iso));

async function drawDesk() {
  const { orders, scenarios } = await call("/api/desk");
  if (!$("scenario").options.length) {
    for (const [value, label] of Object.entries(scenarios)) $("scenario").append(new Option(label, value));
  }
  const body = orders.map((o) => {
    const d = o.data;
    const tr = row([d.fileNo, d.address, `${d.county}, ${d.state}`, d.closingDate, due(o.due_at), el("span", o.status, `status ${tone(o.status)}`)]);
    if (o.id === selected) tr.className = "on";
    tr.onclick = () => { selected = o.id; drawn = ""; refresh(); };
    return tr;
  });
  if (!body.length) {
    const tr = row(["No orders yet. Press Open title order."]);
    tr.firstChild.colSpan = 6;
    body.push(tr);
    selected = "";
  }
  $("orders").replaceChildren(...body);
}

const ACTIONS = {
  "examiner review": [["clear", "Clear exceptions and deliver"], ["cancel", "Cancel order"]],
  "payload held": [["resend", "Ask recorder to resend"], ["cancel", "Cancel order"]],
  "recorder late": [["resend", "Ask recorder to resend"], ["cancel", "Cancel order"]],
};

const VENDORS = { recorder: "County recorder (SOAP/XML)", tax: "County tax (REST/JSON)", courts: "Courts and liens (GraphQL)" };

async function drawDetail() {
  if (!selected) return void ($("detail").hidden = true);
  const id = selected;
  const d = await call(`/api/orders/${id}`);
  const key = JSON.stringify(d);
  if (id !== selected || key === drawn) return;
  drawn = key;
  const o = d.order;
  $("detail").hidden = false;
  $("title").textContent = `${o.data.fileNo} · ${o.data.address} · ${o.status}`;
  $("parties").textContent = `Seller ${o.data.seller}, buyer ${o.data.buyer}, lender ${o.data.lender}, parcel ${o.data.parcel}`;
  $("action").replaceChildren(...(ACTIONS[o.status] ?? []).map(([action, label]) => {
    const b = el("button", label, action === "cancel" ? "quiet" : "");
    b.onclick = run(async () => { b.disabled = true; await call(`/api/orders/${id}/decision`, { action }); });
    return b;
  }));
  $("exceptions").replaceChildren(...o.exceptions.map((x) => el("li", x.text)));
  $("events").replaceChildren(...d.events.map((e) => el("li", `${e.at}  ${e.text}`)));
  $("history").replaceChildren(...d.history.map((h) => el("li", h)));
  const open = [...$("vendors").querySelectorAll("details")].map((x) => x.open);
  $("vendors").replaceChildren(...Object.entries(VENDORS).map(([vendor, label], i) => {
    const box = el("div");
    box.append(el("h3", label));
    const p = d.payloads.find((x) => x.vendor === vendor);
    if (!p) return box.append(el("p", "waiting", "dim")), box;
    box.append(el("p", `sha256 ${p.sha256.slice(0, 16)}`, "dim mono"));
    box.append(el("p", p.doc ? "Normalised, passed the JSON Schema" : "Refused by the JSON Schema, not stored as a record", p.doc ? "" : "status held"));
    if (p.doc) box.append(el("pre", JSON.stringify(p.doc, null, 1)));
    const raw = el("details");
    raw.open = open[i] ?? false;
    raw.append(el("summary", "Payload as received"), el("pre", p.body));
    box.append(raw);
    return box;
  }));
  $("correlations").replaceChildren(...d.correlations.map((c) => row([c.ticket ?? "sending", c.status, String(c.duplicates)])));
  $("notices").replaceChildren(...d.notices.map((n) => row([n.kind, n.channel, n.status])));
}

let busy = false, again = false;
async function refresh() {
  if (busy) return void (again = true);
  busy = true;
  try {
    do { again = false; await drawDesk(); await drawDetail(); } while (again);
  } catch (err) {
    say(err.message);
  } finally {
    busy = false;
  }
}

$("open").onclick = run(async () => {
  const { id } = await call("/api/orders", { scenario: $("scenario").value });
  selected = id;
  drawn = "";
  await refresh();
});
$("reset").onclick = run(async () => {
  await call("/api/reset", {});
  selected = "";
  await refresh();
});
$("search").onclick = run(async () => {
  const r = await call(`/api/search?q=${$("q").value}`);
  $("found").textContent = `${r.matches} of ${r.of} records match`;
  $("sql").hidden = false;
  $("sql").textContent = `${r.sql}\n\n${r.plan.join("\n")}`;
  $("results").replaceChildren(...r.first.map((x) => row([x.file_no, x.county, x.vendor])));
});

new EventSource("/api/stream").onmessage = refresh;
setInterval(refresh, 4000);
