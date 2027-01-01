"use strict";
const $ = (id) => document.getElementById(id);
const fmt = (n) => n.toLocaleString("en-US");
let depth = 4000;
let current = null;

function el(tag, props = {}, ...kids) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (k === "text") node.textContent = v;
    else if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
    else node.setAttribute(k, v);
  }
  node.append(...kids);
  return node;
}

async function api(url, body) {
  const res = await fetch(url, body === undefined ? {} : {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : "That did not work. Try again.");
  return data;
}

async function guard(work) {
  $("error").hidden = true;
  try {
    await work();
  } catch (e) {
    $("error").textContent = e.message;
    $("error").hidden = false;
    $("error").scrollIntoView({ block: "center" });
  }
}

function fileLine(f) {
  return [f.date, f.from || "no author", f.custodian].filter(Boolean).join(" · ");
}

function docBox(file, body, extra) {
  const box = el("div", { class: "doc" + (extra || "") });
  box.append(el("b", { text: `${file.title} · ${fileLine(file)}` }), ...body);
  return box;
}

const pieces = (parts) => parts.map(([text, on]) => (on ? el("mark", { text }) : document.createTextNode(text)));

async function openHold(hold, into, button) {
  if (!into.hidden) {
    into.hidden = true;
    button.textContent = button.dataset.label;
    return;
  }
  const data = await api(`/api/hold/${hold.family}?depth=${depth}`);
  into.replaceChildren();
  if (data.compare) {
    const k = data.compare.kept_file;
    into.append(el("p", { text: `Marked: words that stand in both. ${data.compare.share}% of the lawyer's own words are in the document about to leave.` }),
      el("div", { class: "pair" },
        el("div", {}, el("h4", { text: "Kept back" }), docBox(k, pieces(data.compare.kept))),
        el("div", {}, el("h4", { text: "About to leave" }), docBox(hold, pieces(data.compare.leaving), " stopped"))));
  }
  into.append(el("h4", { text: "Everything that would leave together" }));
  for (const f of data.files) {
    const text = f.text || "(no readable text: a picture of a page)";
    into.append(docBox(f, [document.createTextNode(text)], f.stopped ? " stopped" : ""));
  }
  into.hidden = false;
  button.textContent = "Close";
}

function holdCard(hold) {
  const detail = el("div", {});
  detail.hidden = true;
  const label = hold.source ? "Compare the two texts" : "Open the documents";
  const open = el("button", { type: "button", "data-label": label, text: label });
  open.addEventListener("click", () => guard(() => openHold(hold, detail, open)));
  const reason = el("input", { type: "text", maxlength: "200", value: "Read in full before deciding.", "aria-label": "Reason for the record" });
  const decide = (action) => guard(async () => {
    render(await api("/api/decide", { depth, family: hold.family, action, reason: reason.value }));
    tourDone(3);
  });
  return el("div", { class: "hold" },
    el("div", { class: "name", text: hold.title }),
    el("div", { class: "hint", text: fileLine(hold) }),
    el("p", { text: hold.reason }),
    open, detail,
    el("p", { class: "hint", text: `You act as ${current.lawyer}, who decides. The reason goes into the record.` }),
    reason,
    el("div", { class: "actions" },
      el("button", { type: "button", text: "Keep it back", onclick: () => decide("keep") }),
      el("button", { type: "button", text: "Send it", onclick: () => decide("send") })));
}

function fileTable(files, extra) {
  const table = el("table", {}, el("tr", {}, ...["Document", "Date, author, mailbox", extra ? "Note" : ""].map((t) => el("th", { text: t }))));
  for (const f of files) {
    const row = el("tr", {}, el("td", { text: f.title }), el("td", { text: fileLine(f) }));
    const cell = el("td", {});
    const button = el("button", { type: "button", text: "Read" });
    const after = el("tr", {}, el("td", { colspan: "3" }));
    after.hidden = true;
    button.addEventListener("click", () => guard(async () => {
      if (after.hidden) {
        const d = await api(`/api/file/${f.fid}`);
        after.firstChild.replaceChildren(...[d.note && el("p", { text: d.note }),
          d.text && el("div", { class: "doc", text: d.text })].filter(Boolean));
      }
      after.hidden = !after.hidden;
      button.textContent = after.hidden ? "Read" : "Close";
    }));
    if (extra) cell.append(el("div", { text: extra(f) }));
    cell.append(button);
    row.append(cell);
    table.append(row, after);
  }
  return el("div", { class: "scroll" }, table);
}

async function openPlace(id, page = 0) {
  const data = await api(`/api/place/${id}?depth=${depth}&page=${page}`);
  const box = $("place-files");
  const last = Math.max(0, Math.ceil(data.total / 50) - 1);
  const from = data.total ? page * 50 + 1 : 0;
  const nav = el("div", { class: "actions" },
    el("span", { text: `${data.name}: ${fmt(data.total)} files, showing ${fmt(from)} to ${fmt(page * 50 + data.files.length)}` }));
  if (page > 0) nav.append(el("button", { type: "button", text: "Previous 50", onclick: () => guard(() => openPlace(id, page - 1)) }));
  if (page < last) nav.append(el("button", { type: "button", text: "Next 50", onclick: () => guard(() => openPlace(id, page + 1)) }));
  nav.append(el("button", { type: "button", class: "link", text: "Close list", onclick: () => { box.hidden = true; press(null); } }));
  box.replaceChildren(nav, fileTable(data.files));
  box.hidden = false;
  press(id);
  if (id === "failed") tourDone(4);
}

function press(id) {
  for (const b of $("places").children) b.setAttribute("aria-pressed", String(b.dataset.id === id));
}

function render(r) {
  current = r;
  $("out").hidden = false;
  $("notes").hidden = false;
  $("answer").textContent = r.answer;
  $("before-after").hidden = !r.before_after;
  $("before-after").textContent = r.before_after || "";
  $("lines").replaceChildren(...r.lines.map((l) => el("li", { class: l.ok ? "ok" : "" },
    el("span", { text: l.title }), el("span", { class: "number", text: l.number }), el("span", { text: l.reason }))));
  $("cost").textContent = r.cost_line;

  $("holds").replaceChildren(...(r.holds.length ? r.holds.map(holdCard)
    : [el("p", { text: "Nothing waits for the lawyer." })]));

  $("total").textContent = fmt(r.total);
  $("places").replaceChildren(...r.places.map((p) => el("button",
    { type: "button", "data-id": p.id, "aria-pressed": "false", onclick: () => guard(() => openPlace(p.id)) },
    el("strong", { text: fmt(p.count) }), el("span", { text: p.name }))));
  $("place-files").hidden = true;
  const pr = r.processing;
  $("processing").textContent = `The totals agreed by chance: ${fmt(pr.collected)} files went into processing and ${fmt(pr.processed)} came out. Comparing file identifiers found ${pr.lost} missing, and ${pr.unpacked} new files unpacked from zip attachments. Unpacked files are not collected files, so they are not counted again.`;

  $("sample-intro").textContent = `An expert (imitated here by the made-up labels) read ${fmt(r.sampled)} files drawn at random from three parts, mixed so that the part and the first reader's call could not be seen.`;
  $("parts").replaceChildren(el("tr", {}, ...["Part", "Files", "Sampled", "Relevant in sample"].map((t) => el("th", { text: t }))),
    ...r.parts.map((p) => el("tr", {}, ...[p.name, fmt(p.size), fmt(p.sampled), fmt(p.relevant)].map((t) => el("td", { text: t })))));
  const m = r.missed;
  $("missed-title").textContent = `Missed documents in the sample: ${fmt(m.total)}, of which ${fmt(m.new)} say something the found ones do not`;
  $("search-limit").textContent = `New ones come first. The first ${m.files.length} are listed. The sample does not look at files that had none of these search words: ${r.search_words}.`;
  $("missed").replaceChildren(fileTable(m.files, (f) => `${f.why}; ${f.known ? "near copy of a found one" : "new"}`));

  $("production").textContent = `${fmt(r.production.files)} files would go out. ${fmt(r.production.kept)} are kept back and listed.`;
  const dl = $("download");
  if (r.production.blocked) {
    dl.removeAttribute("href");
    dl.setAttribute("aria-disabled", "true");
  } else {
    dl.href = `/api/production.zip?depth=${r.depth}`;
    dl.removeAttribute("aria-disabled");
  }
  $("blocked").textContent = r.production.blocked;

  $("record-empty").hidden = r.record.length > 0;
  $("record").replaceChildren(...(r.record.length ? [el("tr", {}, ...["Who", "When", "Decision", "Document", "Reason"].map((t) => el("th", { text: t }))),
    ...r.record.map((x) => el("tr", {}, ...[x.name, x.time, x.action, x.document, x.reason].map((t) => el("td", { text: t }))))] : []));

  const t = r.test;
  $("test-summary").textContent = `${t.total} made-up traps, each labelled by hand. Legal advice let through: ${t.let_through}. Harmless documents stopped: ${t.harmless_stopped}. Advice of a shape not in these traps can still get through.`;
  $("traps").replaceChildren(el("tr", {}, ...["Trap", "Labelled", "The check"].map((x) => el("th", { text: x }))),
    ...t.rows.map((x) => el("tr", { class: x.bad ? "bad" : "" }, ...[x.what, x.expect, x.did].map((v) => el("td", { text: v })))));
}

const TOUR = [
  ["1 of 4. Press Check before sending with people reading the top 4,000.", () => $("check")],
  ["2 of 4. Choose the top 6,500 and check again. Watch the share, the cost and the answer.", () => document.querySelector("fieldset")],
  ["3 of 4. Under Held back, compare the two texts, then keep it back or send it.", () => $("held-title")],
  ["4 of 4. Under Where every file went, press could not be opened to see the lost files.", () => document.querySelector('[data-id="failed"]')],
];
let step = 0;

function showTour(n) {
  for (const s of document.querySelectorAll(".spot")) s.classList.remove("spot");
  step = n;
  $("tour").hidden = n === 0;
  if (n === 0) return;
  $("tour-text").textContent = TOUR[n - 1][0];
  $("tour-next").textContent = n === TOUR.length ? "Finish tour" : "Skip to next step";
  const target = TOUR[n - 1][1]();
  if (target) {
    target.classList.add("spot");
    target.scrollIntoView({ block: "center" });
  }
}

function tourDone(n) {
  if (step === n) showTour(n < TOUR.length ? n + 1 : 0);
}

$("tour-start").addEventListener("click", () => showTour(1));
$("tour-close").addEventListener("click", () => showTour(0));
$("tour-next").addEventListener("click", () => {
  if (step === 1 || step === 2) {
    if ($("check").disabled) return;
    $("form").elements.depth.value = step === 1 ? "4000" : "6500";
    $("form").requestSubmit();
    return;
  }
  showTour(step < TOUR.length ? step + 1 : 0);
});

$("form").addEventListener("submit", (event) => {
  event.preventDefault();
  depth = Number(new FormData($("form")).get("depth"));
  $("check").disabled = true;
  guard(async () => {
    render(await api("/api/check", { depth }));
    if (step === 1) showTour(2);
    else if (step === 2 && depth !== 4000) showTour(3);
    else $("out").scrollIntoView({ behavior: "smooth" });
  }).finally(() => { $("check").disabled = false; });
});

$("start-over").addEventListener("click", () => guard(async () => {
  await api("/api/reset", {});
  $("form").reset();
  depth = 4000;
  current = null;
  $("out").hidden = true;
  $("notes").hidden = true;
  showTour(0);
  window.scrollTo(0, 0);
}));
