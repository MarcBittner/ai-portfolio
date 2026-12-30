const $ = (id) => document.getElementById(id);
const el = (tag, text, cls) => {
  const n = document.createElement(tag);
  if (text !== undefined) n.textContent = text;
  if (cls) n.className = cls;
  return n;
};
let setup;

function show(tab) {
  document.querySelectorAll("main section").forEach((s) => (s.hidden = s.id !== tab));
  document.querySelectorAll("nav button").forEach((b) => b.setAttribute("aria-pressed", b.dataset.tab === tab));
}

function summary(id, text, cls) {
  $(id).textContent = text;
  $(id).className = "summary " + (cls || "");
}

async function post(path, body) {
  const r = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const data = await r.json().catch(() => ({}));
  if (!r.ok) {
    const d = data.detail;
    throw new Error(Array.isArray(d) ? d.map((x) => `${x.loc.slice(1).join(".")}: ${x.msg}`).join("; ") : d || `Request failed (${r.status}).`);
  }
  return data;
}

async function retrieve(broken) {
  const body = { query: $("q").value, caller_id: $("who").value, mode: $("mode").value };
  if ($("old").checked) body.include_superseded = true;
  if (broken === "groups") body.groups = ["supervisors"];
  const path = broken === "version" ? "/v2/retrieve" : "/v1/retrieve";
  const headers = { "Content-Type": "application/json" };
  if (broken !== "key") headers["X-Api-Key"] = setup.key;
  const raw = broken === "json" ? '{"query": ' : JSON.stringify(body);
  let status, data;
  try {
    const r = await fetch(path, { method: "POST", headers, body: raw });
    status = r.status;
    data = await r.json();
  } catch {
    summary("ask-summary", "The service did not answer. Try again.", "bad");
    return;
  }
  $("req").textContent = `POST ${path}\n${headers["X-Api-Key"] ? "X-Api-Key: " + setup.key + "\n" : ""}\n${raw}`;
  $("res").textContent = `HTTP ${status}\n${JSON.stringify(data, null, 2)}`;
  $("results").replaceChildren();
  if (data.error) {
    summary("ask-summary", `Refused (${status} ${data.error.code}): ${data.error.message}`, "bad");
    return;
  }
  const who = setup.users[body.caller_id];
  summary("ask-summary", data.grounded
    ? `${data.results.length} passages for ${who.label}, groups: ${who.groups.join(", ")}.`
    : `Nothing ${who.label} may read answers this, so the response says grounded: false.`, data.grounded ? "good" : "bad");
  data.results.forEach((x) => {
    const c = x.citation;
    const li = el("li", undefined, "card");
    li.append(el("strong", `${c.document_id} · ${c.title}`), el("div", x.text),
      el("div", `${c.uri} · characters ${c.char_start}-${c.char_end} · changed ${c.last_modified}`, "note"));
    $("results").append(li);
  });
}

async function price() {
  const body = {};
  for (const i of $("cost-form").querySelectorAll("input")) {
    if (i.value.trim() === "") return summary("cost-summary", `${i.name}: enter a number.`, "bad");
    body[i.name] = Number(i.value);
  }
  $("cost-table").replaceChildren();
  try {
    const r = await post("/api/cost", body);
    const money = (n) => "$" + n.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    summary("cost-summary", `${money(r.monthly_total_usd)} a month; the capacity floor is ${r.floor_share_percent}% of it. First ingest ${money(r.first_ingest_usd)} for ${r.chunks.toLocaleString("en-US")} chunks.`);
    Object.entries(r.monthly_usd).forEach(([k, v]) => {
      const tr = $("cost-table").insertRow();
      tr.append(el("td", k), el("td", money(v)));
    });
  } catch (e) {
    summary("cost-summary", e.message, "bad");
  }
}

async function rebase() {
  const rows = [...$("inventory").children].map((card) => {
    const row = { source: card.dataset.source };
    card.querySelectorAll("input").forEach((i) => (row[i.name] = i.value.trim() === "" ? null : Number(i.value)));
    return row;
  });
  $("base-out").replaceChildren();
  try {
    const r = await post("/api/rebaseline", { rows });
    const n = r.rows.filter((x) => x.verdict === "change control").length;
    summary("base-summary", n ? `${n} of ${r.rows.length} sources go to change control.` : "Every source is within the design.", n ? "bad" : "good");
    r.rows.forEach((x) => $("base-out").append(el("li", `${x.source}: ${x.verdict}. ${x.reasons.join(" ")}`)));
  } catch (e) {
    summary("base-summary", e.message, "bad");
  }
}

async function review() {
  $("iam-out").replaceChildren();
  try {
    const r = await post("/api/policy", { text: $("policy").value });
    summary("iam-summary", `${r.verdict === "send back" ? "Send back" : "No finding by these rules"}: ${r.findings.length} findings in ${r.statements} statements.`, r.findings.length ? "bad" : "good");
    r.findings.forEach((f) => $("iam-out").append(el("li", `${f.statement}: ${f.message}`)));
  } catch (e) {
    summary("iam-summary", e.message, "bad");
  }
}

const load = (p) => {
  $("policy").value = JSON.stringify(p, null, 2);
  $("iam-out").replaceChildren();
  summary("iam-summary", "");
};

const TOUR = [
  ["ask", "send", "A phone agent asks about a refund. The answer comes from the revised policy, with a citation for each passage.", () => { $("who").value = "phone-agent"; $("q").value = "Can the customer get a refund on a service plan?"; $("old").checked = false; return retrieve(); }],
  ["ask", "who", "Same question as a supervisor: a retention offer from a supervisor-only channel can now appear. Groups come from the server, not the request.", () => { $("who").value = "supervisor"; return retrieve(); }],
  ["ask", "wire", "A caller that tries to name its own groups is refused, and the error names the field. This is the contract the integrator builds against.", () => retrieve("groups")],
  ["cost", "cost-summary", "The cost model: a capacity floor is paid even with no traffic. Change the volumes or rates and price again.", price],
  ["base", "base-summary", "The re-baselining checkpoint: Teams files came in far above the design, and some have no access group.", rebase],
  ["iam", "iam-summary", "A loose policy goes back with reasons. Load least privilege to see a starting policy for each component.", () => { load(setup.sample_policy); return review(); }],
];
let step = -1;

async function tour(n) {
  document.querySelectorAll(".spot").forEach((x) => x.classList.remove("spot"));
  step = n;
  if (n < 0 || n >= TOUR.length) {
    $("tour").hidden = true;
    return;
  }
  const [tab, target, text, act] = TOUR[n];
  show(tab);
  $("tour").hidden = false;
  $("tour-text").textContent = `${n + 1} of ${TOUR.length}. ${text}`;
  $("tour-next").textContent = n === TOUR.length - 1 ? "Finish" : "Next";
  await act();
  $(target).classList.add("spot");
  $(target).scrollIntoView({ block: "start" });
}

async function start() {
  setup = await (await fetch("/api/setup")).json();
  Object.entries(setup.users).forEach(([id, u]) => $("who").add(new Option(u.label, id)));
  Object.entries(setup.cost).forEach(([k, v]) => {
    const label = el("label", k.replaceAll("_", " ").replace("usd", "(USD)"));
    const i = el("input");
    i.name = k;
    i.type = "number";
    i.step = "any";
    i.min = "0";
    i.value = v;
    label.append(i);
    $("cost-form").append(label);
  });
  setup.inventory.forEach((r) => {
    const planned = setup.design.find((d) => d.source === r.source);
    const card = el("div", undefined, "card");
    card.dataset.source = r.source;
    card.append(el("strong", r.source), el("div", `Design: ${planned.documents} documents, ${planned.gigabytes} GB`, "note"));
    const row = el("div", undefined, "grid");
    ["documents", "gigabytes", "without_access_groups"].forEach((k) => {
      const label = el("label", k.replaceAll("_", " "));
      const i = el("input");
      i.name = k;
      i.type = "number";
      i.min = "0";
      i.value = r[k];
      label.append(i);
      row.append(label);
    });
    card.append(row);
    $("inventory").append(card);
  });
  Object.keys(setup.components).forEach((k) => $("component").add(new Option(k, k)));
  load(setup.sample_policy);
  document.querySelectorAll("nav button").forEach((b) => (b.onclick = () => show(b.dataset.tab)));
  document.querySelectorAll("[data-break]").forEach((b) => (b.onclick = () => retrieve(b.dataset.break)));
  $("send").onclick = () => retrieve();
  $("price").onclick = price;
  $("rebase").onclick = rebase;
  $("review").onclick = review;
  $("load-loose").onclick = () => load(setup.sample_policy);
  $("load-tight").onclick = () => load(setup.components[$("component").value]);
  $("tour-start").onclick = () => tour(0);
  $("tour-next").onclick = () => tour(step + 1);
  $("tour-end").onclick = () => tour(-1);
}
start();
