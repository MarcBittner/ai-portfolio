const $ = (id) => document.getElementById(id);
const visitor = sessionStorage.visitor || (sessionStorage.visitor = Math.random().toString(36).slice(2) + Date.now().toString(36));
let data;

function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs)) {
    if (key.startsWith("on")) node[key] = value;
    else node.setAttribute(key, value);
  }
  node.append(...children.filter((c) => c !== null && c !== false));
  return node;
}

async function call(path, body, errorBox, method = "POST") {
  if (errorBox) $(errorBox).textContent = "";
  let res, json;
  try {
    res = await fetch(path, {
      method,
      headers: { "Content-Type": "application/json", "X-Visitor": visitor },
      body: method === "POST" ? JSON.stringify(body || {}) : undefined,
    });
    json = await res.json();
  } catch {
    if (errorBox) $(errorBox).textContent = "The server did not answer. Try again.";
    return null;
  }
  if (!res.ok) {
    if (errorBox) $(errorBox).textContent = typeof json.detail === "string" ? json.detail : "The text is empty or too long.";
    return null;
  }
  data = json;
  render();
  return json;
}

function stat(value, shown, label) {
  return el("div", { class: `stat ${value ? "bad" : "good"}` }, el("b", {}, shown), label);
}

function accountCard(a) {
  const note = el("input", { type: "text", maxlength: "200", placeholder: "Reason, or what you did", "aria-label": `Reason for ${a.name}, ${a.app}` });
  const decide = (decision) => call(`/api/access/${a.id}`, { decision, note: note.value }, "access-error").then((ok) => {
    if (!ok) $("access-error").scrollIntoView({ block: "center" });
  });
  const settled = !a.active || a.decision === "keep";
  return el("li", { class: a.active ? "" : "removed" },
    el("div", {}, el("b", {}, `${a.name}: ${a.app}`), ` (${a.role})`),
    el("div", {}, ...a.flags.map((f) => el("span", { class: "tag" }, f))),
    settled
      ? el("div", {}, `${a.active ? "Kept" : "Removed"}${a.note ? ": " + a.note : ""}`)
      : el("div", {}, note, el("button", { onclick: () => decide("keep") }, "Keep"), " ", el("button", { onclick: () => decide("remove") }, "Remove")));
}

function ticketCard(t) {
  return el("li", { class: t.closed ? "removed" : "" },
    el("b", {}, `${t.priority} · ${t.category}`), ` · #${t.n}`,
    el("div", {}, t.text),
    el("small", {}, t.closed ? "Closed" : `Open ${t.age_hours} h of a ${t.due_hours} h SLA `),
    t.late ? el("span", { class: "tag" }, "Past SLA") : null);
}

function render() {
  const s = data.summary;
  $("stats").replaceChildren(
    stat(s.leaver_accounts, String(s.leaver_accounts), "leaver accounts still on"),
    stat(s.flagged, String(s.flagged), "accounts flagged"),
    stat(s.late_tickets, String(s.late_tickets), "tickets past SLA"),
    stat(s.unused_dollars, `$${s.unused_dollars}`, "a month on unused seats"));
  $("leavers").replaceChildren(...data.leavers.flatMap((p) => {
    const left = data.accounts.filter((a) => a.person === p.id && a.active).length;
    return [el("button", { class: left ? "primary" : "", onclick: () => offboard(p.id) }, `Offboard ${p.name} (${left} on)`), " "];
  }));
  // open accounts of people who stay come first, so the tour's Keep lands where a reason is enough
  const rank = (a) => (!a.active || a.decision ? 2 : a.flags.includes("Leaver") ? 1 : 0);
  $("access").replaceChildren(...data.accounts.filter((a) => a.flags.length || a.decision).sort((x, y) => rank(x) - rank(y)).map(accountCard));
  $("tickets").replaceChildren(...data.tickets.map(ticketCard));
  $("report").textContent = data.report;
  $("copy").textContent = "Copy report";
  $("licenses").replaceChildren(...data.licenses.map((l) =>
    el("tr", {}, el("td", {}, l.app), el("td", {}, `${l.used} of ${l.paid}`), el("td", {}, `$${l.monthly}`), el("td", {}, `$${l.unused}`))));
}

async function offboard(id) {
  $("steps").replaceChildren();
  const json = await call(`/api/offboard/${id}`);
  const steps = json ? json.steps : [{ text: "Nothing more closes by itself. See the access review for what is left.", done: true }];
  $("steps").replaceChildren(...steps.map((s) => el("li", { class: s.done ? "" : "todo" }, `${s.done ? "Done" : "Your turn"} · ${s.text}`)));
}

$("send").onclick = async () => {
  const json = await call("/api/tickets", { text: $("text").value.trim() }, "ticket-error");
  if (!json) return;
  const t = json.added;
  $("result").replaceChildren(
    el("p", {}, el("b", {}, `${t.priority} · ${t.category}. Answer within ${t.due_hours} h.`)),
    el("ol", {}, ...t.steps.map((step) => el("li", {}, step))),
    el("p", {}, t.removed.length ? `Removed before saving: ${t.removed.join(", ")}.` : "No card number, email address or password found."),
    el("pre", {}, t.text));
  $("text").value = "";
};
$("sample").onclick = () => { $("text").value = data.sample; };
$("reset").onclick = async () => {
  $("steps").replaceChildren();
  $("result").replaceChildren();
  $("text").value = "";
  $("ticket-error").textContent = $("access-error").textContent = "";
  await call("/api/reset");
};
$("copy").onclick = async () => {
  try {
    await navigator.clipboard.writeText(data.report);
    $("copy").textContent = "Copied";
  } catch {
    $("copy").textContent = "Select the text above to copy";
  }
};

const TOUR = [
  ["s-off", "1 of 4. Press Offboard Dev Shah. Accounts close at once; the shared marketplace login is left for you."],
  ["s-help", "2 of 4. Press Use sample, then Triage ticket. It becomes a P1 and the card number and password are removed."],
  ["s-access", "3 of 4. Press Keep on a flagged account with no reason: it is refused. Write a reason, or press Remove."],
  ["s-report", "4 of 4. The report counts what you did, with the spend on unused seats."],
];
let step = 0;

function show(i) {
  document.querySelectorAll("section").forEach((s) => s.classList.remove("lit"));
  const on = i < TOUR.length;
  $("coach").hidden = !on;
  document.body.classList.toggle("touring", on);
  if (!on) return;
  step = i;
  const [id, text] = TOUR[i];
  $("coach-text").textContent = text;
  $("coach-next").textContent = i === TOUR.length - 1 ? "Finish" : "Next";
  $(id).classList.add("lit");
  $(id).scrollIntoView({ block: "start" });
}

$("tour").onclick = () => show(0);
$("coach-next").onclick = () => show(step + 1);
$("coach-end").onclick = () => show(TOUR.length);

call("/api/state", null, "ticket-error", "GET");
