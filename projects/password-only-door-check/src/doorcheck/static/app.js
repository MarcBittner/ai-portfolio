"use strict";
const $ = (id) => document.getElementById(id);
let shown = null;
let previous = null;

const el = (tag, text, cls) => {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
};
const chosen = () => document.querySelector("input[name=choice]:checked").value;
const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;
const WORDS = {
  stranger: { yes: "a stranger with the password gets in", no: "a stranger stays out", unknown: "stranger: not known" },
  user: { yes: "the owner gets in", no: "the owner stands outside", unknown: "owner: not known" },
};
const GRAPH_NAMES = "Entra names: userRegistrationDetails (isMfaRegistered, isMfaCapable, methodsRegistered, isAdmin, userType), conditionalAccessPolicy, signIn (clientAppUsed, isInteractive).";
const TEST_MODE = "Microsoft's test mode (report-only) does not evaluate rules on setting up a second step, so a test run stays silent on this hole, although the page for that very rule says to begin in report-only.";
const TEST_PAGES = [
  "https://learn.microsoft.com/en-us/entra/identity/conditional-access/concept-conditional-access-report-only",
  "https://learn.microsoft.com/en-us/entra/identity/conditional-access/policy-all-users-security-info-registration",
];

function link(url) {
  const a = el("a", url.split("/").pop().replaceAll("-", " "));
  a.href = url;
  a.rel = "noopener";
  return a;
}

function links(title, urls) {
  const p = el("p", title + " ", "small");
  urls.forEach((url, i) => {
    if (i) p.append(" · ");
    p.append(link(url));
  });
  return p;
}

function row(r) {
  const card = el("details", undefined, "row");
  card.dataset.cause = r.cause;
  const head = el("summary");
  const title = el("div");
  title.append(el("span", String(r.count), "count"), el("b", `${r.count === 1 ? "account" : "accounts"}: ${r.title}`));
  const tags = el("div");
  if (r.open) tags.append(el("span", `▲ ${r.open} open to a stolen password`, "tag open"));
  if (r.outside) tags.append(el("span", `■ ${r.outside} outside on Monday`, "tag outside"));
  if (r.unknown) tags.append(el("span", `? ${r.unknown} not known`, "tag unknown"));
  if (r.cause === "shared") tags.append(el("span", `${r.people} people behind it`, "tag"));
  head.append(title, tags, el("div", r.why), el("div", `Fix: ${r.fix}`),
    el("small", `Owner: ${r.owner}. ${plural(r.hours, "hour", "hours")}, ${r.cost} dollars, ${r.when}.`));
  const inside = el("div", undefined, "inside");
  for (const a of r.accounts) {
    const box = el("div", undefined, "account");
    box.append(el("b", a.name), el("div", a.upn, "small"),
      el("div", `Stranger: ${WORDS.stranger[a.stranger]}. ${a.stranger_why}`),
      el("div", `Owner: ${WORDS.user[a.user]}. ${a.user_why}`),
      el("code", a.line));
    inside.append(box);
  }
  inside.append(el("p", GRAPH_NAMES, "small"), links("Microsoft's pages (not opened from the build machine):", r.sources));
  if (["claimable", "away", "cannot_tell", "unused"].includes(r.cause)) {
    inside.append(el("p", TEST_MODE, "small"), links("Pages (not opened from the build machine):", TEST_PAGES));
  }
  card.append(head, inside);
  return card;
}

function changeLine(before, now) {
  if (!before || before.choice === now.choice) return "";
  const part = (label, a, b) => (a === b ? `${label} unchanged at ${b}` : `${label} ${a} → ${b}`);
  const a = before.counts, b = now.counts;
  return `Changed from “${before.choice_name}”: ${part("open on Monday", a.open_monday, b.open_monday)}, ` +
    `${part("people outside", a.outside_people, b.outside_people)}, ${part("machines outside", a.outside_machines, b.outside_machines)}.`;
}

function render(data) {
  shown = data;
  const c = data.counts;
  $("chosen").textContent = data.choice_name;
  $("open-today").textContent = c.open_today;
  $("open-monday").textContent = c.open_monday;
  $("people").textContent = c.outside_people;
  $("machines").textContent = c.outside_machines;
  $("unknown").textContent = `? Not known from these exports: ${plural(c.unknown, "account", "accounts")}, counting one name seen only in sign-ins. Never counted as fine.`;
  $("fair").textContent = `The export of who has set up a second step calls ${data.ready.called_ready} accounts ready; ${data.ready.still_open} of those still open with only the password today. It answers a different question.`;
  $("change").textContent = changeLine(previous, data);
  $("rows").replaceChildren(...data.rows.map(row));
  $("assumed").textContent = data.assumed;
  clearApproval();
  $("result").classList.remove("stale");
  $("approve").disabled = false;
  $("result").hidden = false;
}

function clearApproval() {
  $("approval").hidden = true;
  $("plan").textContent = "";
  $("approve-note").textContent = "";
  for (const id of ["get-plan", "get-rules"]) $(id).removeAttribute("href");
}

async function post(url, body) {
  const response = await fetch(url, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  const data = await response.json();
  if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : "The request was not accepted.");
  return data;
}

$("form").addEventListener("submit", async (event) => {
  event.preventDefault();
  $("check").disabled = true;
  try {
    previous = shown;
    render(await post("/api/check", { choice: chosen() }));
    $("result").focus({ preventScroll: true });
    $("result").scrollIntoView();
  } catch {
    $("change").textContent = "";
    alert("The check did not run. Press Check Monday again.");
  } finally {
    $("check").disabled = false;
  }
});

$("form").addEventListener("change", () => {
  if (!shown) return;
  clearApproval();
  const same = chosen() === shown.choice;
  $("result").classList.toggle("stale", !same);
  $("approve").disabled = !same;
  $("approve-note").textContent = same ? "" : "The choice changed. Press Check Monday again before approving.";
});

$("approve").addEventListener("click", async () => {
  try {
    const data = await post("/api/approve", { choice: shown.choice, fingerprint: shown.fingerprint });
    $("fingerprint").textContent = `Approved. Fingerprint of the choice and the four exports: ${data.fingerprint}`;
    $("plan").textContent = data.text;
    $("get-plan").href = "data:text/plain;charset=utf-8," + encodeURIComponent(data.text);
    $("get-rules").href = "data:application/json;charset=utf-8," + encodeURIComponent(JSON.stringify(data.rules, null, 2));
    $("notes").textContent = Object.entries(data.notes).map(([name, note]) => `${name}: ${note}`).join(" ");
    $("approval").hidden = false;
    $("approval").scrollIntoView();
  } catch (error) {
    $("approve-note").textContent = error.message;
  }
});

const TOUR = [
  ["form", "Pick how the second step begins, then press Check Monday."],
  ["rows", "Open a row to see each account, its line in the export and the rule that decided."],
  ["form", "Pick another way to begin and press Check Monday again. Both counts move."],
  ["approve", "Approve Monday's list to get the dated plan and the rules file."],
];
let step = -1;

function tour(next) {
  document.querySelectorAll(".spot").forEach((n) => n.classList.remove("spot"));
  step = next;
  $("tour").hidden = step < 0 || step >= TOUR.length;
  if ($("tour").hidden) return;
  const [id, text] = TOUR[step];
  const needsResult = id !== "form" && $("result").hidden;
  $("tour-text").textContent = `${step + 1} of ${TOUR.length}. ${text}${needsResult ? " Run a check first." : ""}`;
  $("tour-next").textContent = step === TOUR.length - 1 ? "Finish" : "Next";
  const target = needsResult ? $("form") : $(id);
  target.classList.add("spot");
  target.scrollIntoView({ block: "start" });
}

$("tour-start").addEventListener("click", () => tour(0));
$("tour-next").addEventListener("click", () => tour(step + 1));
$("tour-close").addEventListener("click", () => tour(-1));

$("reset").addEventListener("click", () => {
  shown = previous = null;
  $("form").reset();
  clearApproval();
  tour(-1);
  $("result").hidden = true;
  $("rows").replaceChildren();
  window.scrollTo(0, 0);
});
