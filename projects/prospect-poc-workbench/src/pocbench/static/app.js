const $ = (id) => document.getElementById(id);
const state = { queried: false, previewed: false, sent: false, matched: false, actions: {} };

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

async function post(path, body) {
  try {
    const res = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body });
    return { ok: res.ok, status: res.status, data: await res.json() };
  } catch {
    return { ok: false, status: 0, data: { error: "The server did not answer. Try again." } };
  }
}

function show(tab) {
  for (const b of document.querySelectorAll("nav button")) b.setAttribute("aria-current", b.dataset.tab === tab);
  for (const s of document.querySelectorAll("main section")) s.hidden = s.id !== tab;
  if (tab === "call" && !$("body").value) buildRequest();
  if (tab === "scope") sheet();
}

function busy(out) { out.replaceChildren(el("p", "Working…", "hint")); }

async function runQuery() {
  const out = $("ask-out");
  busy(out);
  const { ok, data } = await post("/api/query", JSON.stringify({ filter: $("filter").value }));
  if (!ok) return out.replaceChildren(el("p", data.error, "error"));
  state.queried = true;
  out.replaceChildren(el("p", `${data.rows.length} of ${data.total} people match`, "count"));
  if (!data.rows.length) out.append(el("p", "Nobody matches. Loosen a condition."));
  for (const r of data.rows) {
    const card = el("div", `${r.name} (${r.employee_id})`, "card");
    card.append(el("small", `${r.department} · ${r.country} · ${r.status} · computer: ${r.device} · salary: ${r.salary ?? "not on payroll"}`));
    out.append(card);
  }
  const details = el("details");
  details.append(el("summary", "SQL behind this filter"), el("pre", `${data.sql};\n-- values: ${JSON.stringify(data.values)}`));
  out.append(details);
}

function rule() {
  return {
    trigger: $("trigger").value,
    filter: $("rule-filter").value,
    actions: [...document.querySelectorAll("#actions input:checked")].map((i) => i.value),
  };
}

async function preview() {
  const out = $("flow-out");
  busy(out);
  const { ok, data } = await post("/api/preview", JSON.stringify(rule()));
  state.previewed = ok;
  state.matches = ok ? data.matches : [];
  if (!ok) {
    const none = !rule().actions.length;
    return out.replaceChildren(el("p", none ? "actions: tick at least one action" : data.error, "error"));
  }
  out.replaceChildren(el("p", `The workflow covers ${data.matches.length} people`, "count"),
    el("p", data.matches.map((m) => m.name).join(", ") || "Nobody. Loosen the filter."));
  $("body").value = "";
}

function buildRequest() {
  const first = state.matches?.[0]?.employee_id ?? "E1001";
  $("body").value = JSON.stringify({ event: $("trigger").value, employee_id: first, rule: rule() }, null, 2);
  curl();
}

function curl() {
  const body = $("body").value.replaceAll("'", "'\\''");
  $("curl").textContent = `curl -X POST ${location.origin}/api/events \\\n  -H 'Content-Type: application/json' \\\n  -d '${body}'`;
}

async function send() {
  const out = $("call-out");
  busy(out);
  const { ok, status, data } = await post("/api/events", $("body").value);
  state.sent = ok;
  state.matched = ok && data.matched;
  out.replaceChildren(el("p", `Response ${status}`, ok ? "count" : "error"));
  if (ok) out.append(el("p", data.matched ? `Workflow ran: ${data.actions.map((a) => a.label).join(", ")}` : `Workflow did not run: ${data.why}`));
  out.append(el("pre", JSON.stringify(data, null, 2)));
}

function sheetLines() {
  return [
    [state.queried, "One question answered across HR, payroll, device and app records"],
    [state.previewed, "A workflow built without code, with the people it covers listed before it runs"],
    [state.sent, "An outside system can send an event through the API and read the result"],
    [state.matched, "The workflow ran for at least one person"],
  ];
}

function sheet() {
  $("checks").replaceChildren(...sheetLines().map(([done, text]) => el("li", `${done ? "✅ Shown" : "⬜ Not yet shown"}: ${text}`)));
  const chosen = rule().actions;
  $("delivery").replaceChildren(...(chosen.length
    ? chosen.map((a) => el("div", `${state.actions[a].label}: ${state.actions[a].how}`, "card"))
    : [el("p", "No actions ticked in step 2.")]));
  $("copied").textContent = "";
}

async function copy() {
  const text = ["Proof-of-concept sheet (sample data)",
    ...[...$("checks").children, ...$("delivery").children].map((n) => `- ${n.textContent}`)].join("\n");
  try {
    await navigator.clipboard.writeText(text);
    $("copied").textContent = "Copied";
  } catch {
    $("copied").textContent = "Copy is blocked here; select the text above instead.";
  }
}

const TOUR = [
  ["ask", "A buyer says: people leave and keep their email. Press Run query to find them across the separate systems."],
  ["flow", "Turn it into a rule. Pick when it runs, who it covers and what it does, then press Show who it covers."],
  ["call", "Their other systems can trigger it. Press Send request and read the answer."],
  ["scope", "The sheet shows what you proved and how each action is delivered. Copy it for the follow-up."],
];
let step = 0;

function tour(n) {
  step = n;
  $("tour").hidden = n >= TOUR.length;
  if ($("tour").hidden) return;
  show(TOUR[n][0]);
  $("tour-text").textContent = TOUR[n][1];
  $("tour-step").textContent = `Step ${n + 1} of ${TOUR.length}`;
  $("tour-next").textContent = n === TOUR.length - 1 ? "Finish" : "Next";
  $(TOUR[n][0]).scrollIntoView({ block: "start" });
}

async function init() {
  for (const b of document.querySelectorAll("nav button")) b.onclick = () => show(b.dataset.tab);
  for (const b of document.querySelectorAll("[data-q]")) b.onclick = () => { $("filter").value = b.dataset.q; runQuery(); };
  $("run").onclick = runQuery;
  $("preview").onclick = preview;
  $("send").onclick = send;
  $("rebuild").onclick = buildRequest;
  $("body").oninput = curl;
  $("copy").onclick = copy;
  $("start-tour").onclick = () => tour(0);
  $("tour-next").onclick = () => tour(step + 1);
  $("tour-close").onclick = () => { $("tour").hidden = true; };
  const meta = await (await fetch("/api/meta")).json();
  state.actions = meta.actions;
  $("fields").textContent = meta.fields.join(", ");
  for (const [value, label] of Object.entries(meta.triggers)) $("trigger").append(new Option(label, value));
  $("trigger").value = "left";
  for (const [value, a] of Object.entries(meta.actions)) {
    const label = el("label");
    const box = el("input");
    Object.assign(box, { type: "checkbox", value, checked: ["revoke_access", "notify_manager"].includes(value) });
    label.append(box, a.label);
    $("actions").append(label);
  }
  for (const id of ["trigger", "rule-filter", "actions"]) {
    $(id).addEventListener("change", () => {
      Object.assign(state, { previewed: false, sent: false, matched: false, matches: [] });
      $("flow-out").replaceChildren();
      $("call-out").replaceChildren();
      $("body").value = "";
    });
  }
}
init();
