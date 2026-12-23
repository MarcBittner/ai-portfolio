const $ = (id) => document.getElementById(id);
let published;

const el = (tag, text, cls) => {
  const node = document.createElement(tag);
  node.textContent = text;
  if (cls) node.className = cls;
  return node;
};
const rows = (id, data) => $(id).replaceChildren(...data.map((cells) => {
  const tr = document.createElement("tr");
  tr.append(...cells.map((c) => el("td", c)));
  return tr;
}));

async function loadConfig() {
  const { revision, config } = await (await fetch("admin/config")).json();
  published = config;
  $("revision").textContent = revision;
  $("config").value = JSON.stringify(config, null, 2);
  const chosen = $("customer").value;
  $("customer").replaceChildren(
    ...config.subscriptions.map((s) => new Option(`${s.customer} (${s.product}${s.active ? "" : ", suspended"})`, s.key)),
    new Option("No subscription key", ""));
  $("customer").value = chosen || "demo-farm-key";
  if ($("customer").selectedIndex < 0) $("customer").selectedIndex = 0;
}

async function refresh() {
  const m = await (await fetch("admin/metrics")).json();
  $("alerts").replaceChildren(...(m.alerts.length
    ? m.alerts.map((a) => el("li", a))
    : [el("li", "No alerts in the last 15 minutes.", "quiet")]));
  rows("usage", m.customers.map((c) => [c.customer, c.requests, c.succeeded, c.refused, c.throttled, c.p95Ms]));
  rows("calls", m.calls.map((c) => [c.id, c.customer, `${c.version} ${c.operation}`, c.status]));
}

async function call() {
  const op = $("operation").value;
  const path = op === "sites" ? "sites" : `${op === "forecast" ? "forecasts" : "observations"}/${$("site").value}`;
  const url = `api/${$("version").value}/${path}`;
  const key = $("customer").value;
  const res = await fetch(url, { headers: key ? { "Ocp-Apim-Subscription-Key": key } : {} });
  const text = await res.text();
  const notes = [`${res.status} GET /${url}`];
  const left = res.headers.get("X-RateLimit-Remaining");
  if (left !== null) notes.push(`${left} of ${res.headers.get("X-RateLimit-Limit")} calls left this minute`);
  if (res.headers.get("Retry-After")) notes.push(`retry after ${res.headers.get("Retry-After")} s`);
  if (res.headers.get("Sunset")) notes.push(`deprecated, ends ${res.headers.get("Sunset")}`);
  $("status").textContent = notes.join(" · ");
  $("status").className = `status ${res.ok ? "ok" : "bad"}`;
  try { $("response").textContent = JSON.stringify(JSON.parse(text), null, 2); } catch { $("response").textContent = text; }
}

function edit(kind) {
  const next = structuredClone(published);
  const starter = next.products.find((p) => p.name === "Starter");
  if (kind === "drop-v1") next.apis = next.apis.filter((a) => a.version !== "v1");
  if (kind === "lower" && starter) starter.requestsPerMinute = Math.max(1, starter.requestsPerMinute - 3);
  if (kind === "grant" && starter && !starter.operations.includes("observations")) starter.operations.push("observations");
  $("config").value = JSON.stringify(next, null, 2);
  $("report").replaceChildren(el("p", "Development copy changed. Press Check change.", "hint"));
}

async function submit(action) {
  const res = await fetch(`admin/${action}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: $("config").value });
  const report = await res.json();
  const list = document.createElement("ul");
  list.append(
    ...report.errors.map((e) => el("li", e, "bad")),
    ...report.changes.map((c) => el("li",
      `${c.level === "breaking" ? "Breaking" : "Safe"}: ${c.what}${c.affected.length ? `. Affects ${c.affected.join(", ")}` : ""}`,
      c.level === "breaking" ? "bad" : "ok")));
  let headline = "No difference from production.";
  if (!report.canPublish) headline = action === "publish" ? "Publish refused. Production is unchanged." : "Blocked: this would break production.";
  else if (report.changes.length) headline = action === "publish" ? "Published." : "Safe to publish.";
  if (action === "publish" && report.canPublish) await loadConfig();
  $("report").replaceChildren(el("p", headline, `status ${report.canPublish ? "ok" : "bad"}`), list);
}

$("send").onclick = async () => { await call(); await refresh(); };
$("burst").onclick = async () => {
  for (let i = 0; i < 10; i++) await call();
  await refresh();
};
$("check").onclick = () => submit("check");
$("publish").onclick = () => submit("publish");
document.querySelectorAll("[data-edit]").forEach((b) => (b.onclick = () => edit(b.dataset.edit)));
$("reset").onclick = async () => {
  await fetch("admin/reset", { method: "POST" });
  $("report").replaceChildren();
  $("response").textContent = "";
  $("status").textContent = "No request sent yet.";
  $("status").className = "status";
  $("customer").value = "demo-farm-key";
  await loadConfig();
  await refresh();
};

(async () => {
  await loadConfig();
  rows("accuracy", (await (await fetch("admin/accuracy")).json()).map((a) => [a.site, a.meanErrorMm, a.quality]));
  await refresh();
})();
