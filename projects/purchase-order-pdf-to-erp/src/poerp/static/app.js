"use strict";
const $ = (id) => document.getElementById(id);
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
let mails = [], state = { orders: [], erp_down: false }, current = null;
let page = 1, focus = null, tour = 0, busy = false;

async function call(path, body) {
  const options = body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) };
  const response = await fetch(path, options);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(typeof data.detail === "string" ? data.detail : "That value is not accepted. Check the numbers and try again.");
  }
  return data;
}

async function act(path, body, button) {
  if (busy) return false;
  busy = true;
  document.body.classList.add("busy");
  $("error").hidden = true;
  const label = button && button.textContent;
  if (button) { button.textContent = "Working..."; button.disabled = true; }
  let ok = false;
  try {
    apply(await call(path, body));
    ok = true;
  } catch (error) {
    $("error").textContent = error.message;
    $("error").hidden = false;
    $("error").scrollIntoView({ block: "nearest" });
  }
  if (button) { button.textContent = label; button.disabled = false; }
  busy = false;
  document.body.classList.remove("busy");
  showTour();
  return ok;
}

function apply(next) {
  state = next;
  const outcome = next.outcome;
  if (outcome) {
    const found = next.orders.find((o) => o.key === outcome.key);
    current = found ? found.key : current;
    page = 1;
    focus = null;
  }
  if (!next.orders.some((o) => o.key === current)) current = next.orders.length ? next.orders[next.orders.length - 1].key : null;
  render();
}

const order = () => state.orders.find((o) => o.key === current);
const mail = () => mails.find((m) => m.id === $("mail").value);

function render() {
  const o = order();
  $("empty").hidden = !!o;
  $("order").hidden = !o;
  $("down-banner").hidden = !state.erp_down;
  $("erp-down").checked = state.erp_down;
  renderPaper();
  if (!o) return;
  renderOutcome();
  $("chips").innerHTML = state.orders.length < 2 ? "" : "Orders in this visit: " + state.orders.map((x) =>
    `<button class="chip" data-key="${esc(x.key)}" aria-pressed="${x.key === current}">${esc(x.po || "no PO number")}</button>`).join("");
  $("sentence").textContent = o.sentence;
  $("sentence").className = "sentence" + (o.held || !o.erp || o.lines.some((l) => l.status === "held") ? " waiting" : "");
  $("rev2").hidden = !o.revision_mail;
  $("held").innerHTML = o.lines.filter((l) => l.status === "held" || l.status === "asked").map(heldCard).join("");
  $("lines").innerHTML = "<thead><tr><th>Line</th><th>Item</th><th>Qty</th><th>Price</th><th>Result</th></tr></thead><tbody>" +
    o.lines.map(row).join("") + "</tbody>";
  const how = o.read_by === "model" ? "Read by a model; each value was then found word for word on the page."
    : o.source === "ocr" ? "This file is a picture. It was read by text recognition (OCR) and layout rules in code."
      : o.source === "none" ? "This file holds no text." : "Read by layout rules in code.";
  $("read-by").textContent = how + " BX means box, EA means each piece. Press any value to see it on the page.";
  $("lines").hidden = $("read-by").hidden = !o.lines.length;
  renderErp(o);
}

function renderOutcome() {
  const outcome = state.outcome;
  const box = $("outcome");
  box.hidden = true;
  if (!outcome || outcome.key !== current) return;
  const list = outcome.changes.length ? " " + outcome.changes.join(". ") + "." : "";
  const o = order();
  const text = {
    duplicate: ["Same email again: the file is the same as before. No second order was made.", ""],
    conflict: ["Refused: this PO number came again with other content and no new revision number. The order is unchanged." + list, "bad"],
    old_revision: ["Refused: this is an older revision than the one already taken in. The order is unchanged." + list, "bad"],
    revised: [`Revision ${o.revision} changed the order.` + (list || " No line changed."), ""],
    held_whole: state.outcome.mail === o.mail ? null : ["The new file could not be used. The order is unchanged.", "bad"],
  }[outcome.outcome];
  if (!text) return;
  box.textContent = text[0];
  box.className = "banner " + text[1];
  box.hidden = false;
}

function value(line, key, shown) {
  const cell = line.cells[key];
  if (!cell) return "<em>not readable</em>";
  return `<button class="value" data-line="${line.n}" data-field="${key}">${esc(shown ?? cell.text)}</button>`;
}

const STATUS = { held: "held", asked: "ask customer", rejected: "rejected", whole: "waits" };

function row(l) {
  let status = STATUS[l.status];
  if (l.status === "clean" && order().erp === null) status = "clean, waiting";
  else if (l.status === "clean" && !state.erp_down) status = "in the ERP";
  else if (l.status === "clean") status = "clean";
  const changed = l.status === "clean" && l.cells.price && l.send_price !== l.cells.price.text.replace(",", "");
  const less = l.status === "clean" && l.cells.qty && String(l.send_qty) !== l.cells.qty.text;
  return `<tr class="${l.status}"><td>${l.n}</td><td>${value(l, "item")}<small>${esc(l.description || "")}</small></td>` +
    `<td>${value(l, "qty")} ${value(l, "unit")}${less ? `<small>sends ${l.send_qty}</small>` : ""}</td>` +
    `<td>${value(l, "price")}${changed ? `<small>sends ${esc(l.send_price)}</small>` : ""}</td>` +
    `<td><span class="tag">${esc(status)}</span></td></tr>`;
}

function heldCard(l) {
  const why = l.holds.map((h) => `<p><b>${esc(h.name)}:</b> ${esc(h.reason)}</p>`).join("");
  const draft = l.draft ? `<p class="draft">Draft to the customer, not sent: ${esc(l.draft)}</p>` : "";
  const buttons = l.actions.filter((a) => !(l.status === "asked" && a.action === "ask")).map((a) =>
    `<li><button data-decide="${a.action}" data-line="${l.n}">${esc(a.label)}</button><span>${esc(a.effect)}</span></li>`).join("");
  return `<div class="card ${l.status}"><h3>Line ${l.n}: ${esc(l.cells.item ? l.cells.item.text : "item not readable")}</h3>${why}${draft}<ul>${buttons}</ul></div>`;
}

function field(name, label) {
  const cell = order().fields[name];
  return cell ? `<button class="value" data-head="${name}">${esc(cell.text)}</button>` : `<em>no ${label}</em>`;
}

function renderErp(o) {
  const head = `Customer ${field("customer", "customer")}, PO ${field("po", "PO number")}, dated ${field("date", "date")}, total on the page ${field("total", "total")}.`;
  if (!o.erp) {
    $("erp").innerHTML = `<div class="erp none"><h3>Nothing of this order is in the ERP</h3>${o.lines.length ? `<p>${head}</p>` : ""}</div>`;
    return;
  }
  const lines = o.erp.lines.map((x) => {
    const l = o.lines[x.line - 1];
    return `<li>${value(l, "item", x.sku)}: ${value(l, "qty", x.qty)} ${value(l, "unit", x.unit)} at ${value(l, "price", x.price)}</li>`;
  }).join("");
  $("erp").innerHTML = `<div class="erp"><h3>In the ERP: order ${esc(o.erp.number)}, revision ${o.erp.revision}</h3><p>${head}</p>` +
    `<details><summary>${o.erp.lines.length} lines as the ERP holds them, total ${esc(o.erp.total)}</summary><ol>${lines}</ol></details></div>`;
}

function renderPaper() {
  const o = order();
  const pages = o ? o.pages : mail().pages;
  page = Math.min(page, pages);
  const src = o ? `/api/order/page/${page}?key=${encodeURIComponent(o.key)}&v=${o.v}` : `/api/mail/${mail().id}/page/${page}`;
  if ($("page-img").getAttribute("src") !== src) $("page-img").setAttribute("src", src);
  $("paper-name").textContent = o ? "The PDF as it arrived" : "The PDF that came in";
  $("pages").innerHTML = pages < 2 ? "" : Array.from({ length: pages }, (_, i) =>
    `<button class="chip" data-page="${i + 1}" aria-pressed="${i + 1 === page}">Page ${i + 1}</button>`).join("");
  $("pdf-link").hidden = !o;
  $("to-lines").hidden = !(o && focus);
  if (o) $("pdf-link").href = `/api/order/file?key=${encodeURIComponent(o.key)}`;
  const marks = [];
  const put = (box, cls, pad) => marks.push(`<div class="${cls}" style="left:${(box[0] * 100) - pad}%;top:${(box[1] * 100) - pad / 2}%;` +
    `width:${((box[2] - box[0]) * 100) + 2 * pad}%;height:${((box[3] - box[1]) * 100) + pad}%"></div>`);
  if (o) {
    for (const l of o.lines) {
      const cells = Object.values(l.cells).filter((c) => c && c.page === page);
      if (!cells.length) continue;
      put([Math.min(...cells.map((c) => c.box[0])), Math.min(...cells.map((c) => c.box[1])),
        Math.max(...cells.map((c) => c.box[2])), Math.max(...cells.map((c) => c.box[3]))], `mark ${l.status}`, 0.6);
    }
    if (focus && focus.page === page) put(focus.box, "focus", 0.5);
  }
  $("boxes").innerHTML = marks.join("");
}

function show(cell) {
  focus = cell;
  page = cell.page;
  renderPaper();
  const target = document.querySelector(".focus");
  if (target) target.scrollIntoView({ block: "center", behavior: "smooth" });
}

function fillForm() {
  const m = mail();
  $("c-line").innerHTML = m.lines.map((l, i) =>
    `<option value="${i + 1}">${i + 1}: ${esc(l.item)}, ${l.qty} ${esc(l.unit)} at ${esc(l.price)}</option>`).join("");
  $("c-item").innerHTML = '<option value="">keep it</option>' + m.items.map((i) => `<option>${esc(i)}</option>`).join("");
  $("form").reset();
}

const STEPS = [
  ["1 of 4. Press \"Read it and send it in\".", "#send"],
  ["2 of 4. One line waits. Press its price, 14.20, to see it on the page.", "tr.held [data-field=price]"],
  ["3 of 4. Press \"Take the agreed price\".", "[data-decide=agreed_price]"],
  ["4 of 4. Press \"Send the same email again\". It makes no second order.", "#again"],
];

function showTour(scroll = true) {
  document.querySelectorAll(".here").forEach((e) => e.classList.remove("here"));
  $("tour").hidden = !tour;
  if (!tour) return;
  const done = tour > STEPS.length;
  const back = tour === 3 && window.innerWidth <= 900 ? " The blue box is that spot; \"Back to the lines\" above it returns." : "";
  $("tour-text").textContent = done ? "4 of 4. No second order was made. You have seen the whole path." : STEPS[tour - 1][0] + back;
  if (done) return;
  const target = document.querySelector(STEPS[tour - 1][1]);
  if (target) { target.classList.add("here"); if (scroll) target.scrollIntoView({ block: "center" }); }
}

const advance = (step, scroll) => { if (tour === step) { tour += 1; showTour(scroll); } };

document.addEventListener("click", async (event) => {
  const button = event.target.closest("button");
  if (!button) return;
  const data = button.dataset;
  if (button.id === "send") { if (await act("/api/send", { mail: $("mail").value }, button)) { if (tour === 1) advance(1); else toResult(); } }
  else if (button.id === "again") { if (await act("/api/again", { key: current }, button)) advance(4); }
  else if (button.id === "rev2") { $("mail").value = order().revision_mail; fillForm(); await act("/api/send", { mail: $("mail").value }, button); }
  else if (button.id === "reset") { tour = 0; current = null; focus = null; page = 1; $("mail").value = "m1"; fillForm(); await act("/api/reset", {}, button); }
  else if (button.id === "erp-on") await act("/api/erp", { down: false }, button);
  else if (button.id === "tour-start") {
    current = null; focus = null; page = 1; $("mail").value = "m1"; fillForm();
    if (await act("/api/reset", {})) { tour = 1; showTour(); }
  } else if (button.id === "tour-close") { tour = 0; showTour(); }
  else if (data.decide) { if (await act("/api/decide", { key: current, line: Number(data.line), action: data.decide }, button) && data.decide === "agreed_price") advance(3); }
  else if (button.id === "to-lines") { if (tour) showTour(); else $("result").scrollIntoView({ behavior: "smooth" }); }
  else if (data.key) { current = data.key; page = 1; focus = null; state.outcome = null; render(); }
  else if (data.page) { page = Number(data.page); renderPaper(); }
  else if (data.field) { const cell = order().lines[data.line - 1].cells[data.field]; if (cell) { show(cell); advance(2, false); } }
  else if (data.head) show(order().fields[data.head]);
});

function toResult() {
  if (window.innerWidth < 900) $("result").scrollIntoView({ behavior: "smooth" });
}

$("mail").addEventListener("change", () => { current = null; focus = null; page = 1; state.outcome = null; fillForm(); render(); });
$("erp-down").addEventListener("change", (event) => act("/api/erp", { down: event.target.checked }));
$("form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const change = { line: Number($("c-line").value), send_as: $("c-as").value };
  if ($("c-qty").value) change.qty = Number($("c-qty").value);
  if ($("c-price").value) change.price = $("c-price").value;
  if ($("c-item").value) change.item = $("c-item").value;
  if ($("c-stock").value !== "") change.stock_boxes = Number($("c-stock").value);
  if (await act("/api/send", { mail: $("mail").value, change }, event.submitter)) $("result").scrollIntoView({ behavior: "smooth" });
});

async function start() {
  const data = await call("/api/mails");
  mails = data.mails;
  $("mail").innerHTML = mails.map((m) => `<option value="${m.id}">${esc(m.label)}</option>`).join("");
  fillForm();
  const t = data.testset;
  $("testset-line").textContent = `${t.pdfs} PDFs, ${t.scanned} of them scanned pictures, ${t.lines} order lines. ` +
    `${t.values_right} of ${t.values} values were read as printed. Of ${t.clean_lines} clean lines, ${t.held_without_need} were held without need.`;
  $("testset-table").innerHTML = "<thead><tr><th>Defect planted</th><th>Planted</th><th>Caught</th></tr></thead><tbody>" +
    t.kinds.map((k) => `<tr><td>${esc(k.label)}</td><td>${k.planted}</td><td>${k.caught}</td></tr>`).join("") + "</tbody>";
  apply(await call("/api/state"));
  for (const id of ["send", "reset", "tour-start"]) $(id).disabled = false;
}
start().catch((error) => { $("error").textContent = error.message; $("error").hidden = false; });
