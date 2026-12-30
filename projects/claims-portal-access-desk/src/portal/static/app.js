"use strict";
const $ = (s) => document.querySelector(s);
let current = { page: "claims", id: null };

async function api(path, body) {
  const res = await fetch(path, body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const data = await res.json().catch(() => ({ error: "The server did not answer. Try again." }));
  if (!res.ok) throw Object.assign(new Error(data.error), { field: data.field });
  return data;
}

function say(text, bad) {
  const m = $("#message");
  m.textContent = text || "";
  m.className = bad ? "bad" : text ? "good" : "";
}

function fail(err) {
  say(err.message, true);
  document.querySelectorAll("[aria-invalid]").forEach((e) => { e.removeAttribute("aria-invalid"); e.removeAttribute("aria-describedby"); });
  const field = err.field && document.getElementById(err.field);
  if (field) { field.setAttribute("aria-invalid", "true"); field.setAttribute("aria-describedby", "message"); field.focus(); }
  else $("#message").scrollIntoView({ block: "nearest" });
}

async function show(page, id, extra, focus) {
  current = { page, id: id || null };
  const q = new URLSearchParams({ page, ...(id ? { id } : {}), ...(extra || {}) });
  try {
    const view = await api("/api/view?" + q);
    $("#main").innerHTML = view.html;
    $("#liquid").textContent = view.liquid;
    $("#who").value = view.user;
    document.querySelectorAll("nav button").forEach((b) => b.setAttribute("aria-current", b.dataset.page === page ? "page" : "false"));
    if (focus) $("#page-title").focus();
  } catch (err) {
    if (page !== "claims") { await show("claims"); }
    fail(err);
  }
}

async function act(fn) {
  try { say(""); await fn(); } catch (err) { fail(err); }
}

async function signin(user) {
  await api("/api/signin", { user });
  await show(current.page === "claim" || current.page === "new" ? "claims" : current.page);
}

const toBase64 = (file) => new Promise((done, no) => {
  const r = new FileReader();
  r.onload = () => done(r.result.split(",")[1] || "");
  r.onerror = no;
  r.readAsDataURL(file);
});

async function upload(claim, name, data) {
  await api(`/api/claims/${claim}/documents`, { name, data });
  await show("claim", claim);
  say(`${name} passed the type and size checks and is listed on ${claim}.`);
}

document.addEventListener("click", (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  if (b.dataset.open) act(() => show("claim", b.dataset.open, null, true));
  else if (b.dataset.page) act(() => show(b.dataset.page, null, null, true));
  else if (b.id === "sample") act(() => upload(b.dataset.claim, "sample-statement.pdf", btoa("%PDF-1.4\n% made-up sample\n%%EOF\n")));
  else if (b.id === "break") act(async () => { await api("/api/permissions", { role: "Claimant", table: "claim", priv: "read", scope: "Global" }); await show("permissions"); say("Claimants now have Global read on claims. Run the check, or sign in as Dana and open Claims."); });
  else if (b.id === "restore") act(async () => { await api("/api/permissions", { restore: true }); await show("permissions"); say("Intended permissions restored."); });
  else if (b.id === "run-check") act(async () => { await show("permissions", null, { check: "1" }); $("#check-result").scrollIntoView({ block: "nearest" }); });
  else if (b.id === "reset") act(async () => { await api("/api/reset", {}); endTour(); await show("claims"); say("Started over with fresh made-up data."); });
});

document.addEventListener("change", (e) => {
  const t = e.target;
  if (t.id === "who") act(() => signin(t.value));
  else if (t.dataset.priv) act(async () => { await api("/api/permissions", { role: t.dataset.role, table: t.dataset.table, priv: t.dataset.priv, scope: t.value }); say(`${t.dataset.role}: ${t.dataset.priv} scope is now ${t.value}.`); });
});

document.addEventListener("submit", (e) => {
  e.preventDefault();
  const f = e.target;
  const values = () => Object.fromEntries(new FormData(f));
  if (f.id === "claim-form") act(async () => { const { id } = await api("/api/claims", values()); await show("claim", id, null, true); say(`${id} submitted. Add a document below.`); });
  else if (f.id === "decide") act(async () => { await api(`/api/claims/${f.dataset.claim}/status`, values()); await show("claim", f.dataset.claim); say("Status saved."); });
  else if (f.id === "upload") act(async () => {
    const file = $("#file").files[0];
    if (!file) throw Object.assign(new Error("Choose a file first."), { field: "file" });
    if (file.size > 1000000) throw Object.assign(new Error("The file must be at most 1 MB."), { field: "file" });
    await upload(f.dataset.claim, file.name, await toBase64(file));
  });
});

const as = async (user, page, id) => { await api("/api/signin", { user }); await show(page, id); };
const TOUR = [
  ["An anonymous visitor", "Anyone can open the portal, but no claim record is returned. Pick a person in “Signed in as” at any time.", () => as("anon", "claims")],
  ["A claimant sees her own claims", "Dana holds Contact scope on claims, so the server returns only the records she owns.", () => as("dana", "claims")],
  ["File a claim", "Press “Submit claim”. The server checks the date, amount and description and names the field that is wrong. The tour waits for you.", () => as("dana", "new")],
  ["Add a document", "Attach the sample PDF or your own harmless file. Type, content and size are checked on the server.", () => as("dana", "claim", "CLM-1042")],
  ["An employer sees their company only", "Lee holds Account scope: claims for Harbor Freight Lines, no documents and no examiner notes.", () => as("lee", "claims")],
  ["Business rules", "CLM-1042 is over $10,000. As examiner Rita, try to approve it: the rule refuses. Then switch to supervisor Omar.", () => as("rita", "claim", "CLM-1042")],
  ["Break a permission", "Press the “common mistake” button, then “Run the permission check”. It tries every person against every record and lists each leak.", () => as("omar", "permissions")],
  ["What the server did", "Each read is listed with the scope applied and how many rows came back. That is the end of the tour.", () => show("activity")],
];
let step = 0;

async function tour(n) {
  step = n;
  const [title, text, go] = TOUR[n];
  await act(go);
  $("#tour").hidden = false;
  document.body.classList.add("touring");
  $("#tour-count").textContent = `Step ${n + 1} of ${TOUR.length}`;
  $("#tour-title").textContent = title;
  $("#tour-text").textContent = text;
  $("#tour-back").disabled = n === 0;
  $("#tour-next").textContent = n === TOUR.length - 1 ? "Finish" : "Next";
  $("#main").scrollIntoView({ block: "start" });
}

function endTour() {
  $("#tour").hidden = true;
  document.body.classList.remove("touring");
}

$("#tour-start").addEventListener("click", () => tour(0));
$("#tour-next").addEventListener("click", () => (step === TOUR.length - 1 ? endTour() : tour(step + 1)));
$("#tour-back").addEventListener("click", () => tour(step - 1));
$("#tour-end").addEventListener("click", endTour);
document.addEventListener("keydown", (e) => { if (e.key === "Escape") endTour(); });
show("claims");
