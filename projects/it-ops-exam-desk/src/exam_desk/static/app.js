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

const post = (path, box, body) => call(path, body, box);

function card(text, action, note) {
  return el("li", {}, el("p", {}, text), note, action);
}

function button(label, onclick, primary) {
  return el("button", primary ? { class: "primary", onclick } : { onclick }, label);
}

function render() {
  $("stats").replaceChildren(...data.indicators.map((i) =>
    el("div", { class: `stat ${i.good ? "good" : "bad"}` }, el("b", {}, i.value), i.label)));

  $("requests").replaceChildren(...data.requests.map((r) => el("li", {},
    el("p", {}, r.title),
    el("p", { class: `status ${r.status}` }, r.status === "closed" ? "Closed with evidence" : "Open"),
    r.evidence && el("p", { class: "evidence" }, r.evidence),
    r.status === "open" && button(`Close the ${r.id} request`, () => post(`/api/requests/${r.id}/close`, "exam-error"), true))));

  $("people").replaceChildren(...data.people.map((p) => {
    const change = p.move === "Mover" ? `${p.from} to ${p.to}` : p.from || p.to;
    return el("li", { class: p.done ? "removed" : "" },
      el("p", {}, el("b", {}, p.name), ` · ${p.move}, ${change}, ${p.when}`),
      el("p", { class: "evidence" }, `Access now: ${p.access.join(", ") || "none"}`),
      !p.done && p.move !== "Joiner" && el("p", { class: "todo" }, `To remove: ${p.extra.join(", ")}`),
      !p.done && button(`Complete ${p.name}`, () => post(`/api/moves/${p.id}`, "people-error")));
  }));

  $("servers").replaceChildren(...data.servers.map((s) => card(
    `${s.name}: ${s.open_days === null ? "patched" : `critical patch open ${s.open_days} days`}`,
    s.open_days !== null && button(`Patch ${s.name}`, () => post(`/api/servers/${s.id}/patch`, "systems-error")))));

  $("systems").replaceChildren(...data.systems.map((s) => card(
    `${s.name}: ${s.failed ? "last restore test FAILED" : s.tested_days ? `restore passed ${s.tested_days} days ago` : "restore passed today"}`,
    button(`${s.failed ? "Fix the job and test" : "Test restore of"} ${s.name}`, () => post(`/api/systems/${s.id}/restore`, "systems-error")),
    s.failed && el("p", { class: "todo" }, "The backup job had skipped two folders."))));

  $("vendors").replaceChildren(...data.vendors.map((v) => {
    const note = el("input", { type: "text", maxlength: "200", placeholder: "What was agreed", "aria-label": `Note for ${v.name}` });
    return el("li", {},
      el("p", {}, `${v.name}: uptime ${v.uptime}% (agreed ${v.target}%), reviewed ${v.reviewed_days ? `${v.reviewed_days} days ago` : "today"}`),
      v.uptime < v.target && el("p", { class: "tag" }, "Missed service level"),
      v.note && el("p", { class: "evidence" }, v.note),
      note, button(`Record review of ${v.name}`, () => post(`/api/vendors/${v.id}/review`, "vendors-error", { note: note.value })));
  }));

  $("tickets").replaceChildren(...data.tickets.map((t) => card(
    `${t.id} ${t.text}: ${t.open ? "open" : "resolved"}, ${t.hours} h of ${t.limit} h`,
    t.open && button(`Resolve ${t.id}`, () => post(`/api/tickets/${t.id}/resolve`, "vendors-error")))));

  $("report").textContent = data.report;
}

$("reset").onclick = () => {
  document.querySelectorAll(".error").forEach((e) => { e.textContent = ""; });
  call("/api/reset", null, "exam-error");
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
  ["s-exam", "1 of 5. Press Close the access request. It is refused and names who still has access."],
  ["s-people", "2 of 5. Complete Rosa Imani and Theo Brandt. The leaver loses everything, the mover loses the wire right."],
  ["s-exam", "3 of 5. Close the access request again. It closes, with evidence written from the records."],
  ["s-systems", "4 of 5. Test restore of Branch file share. It fails. Fix the job and test it again."],
  ["s-report", "5 of 5. The report shows what is fixed, what is still at risk and what was done."],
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

call("/api/state", null, "exam-error", "GET");
