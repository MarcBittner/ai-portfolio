const $ = (id) => document.getElementById(id);
const esc = (v) => String(v).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const money = (n) => "$" + n.toLocaleString("en-US");
const tag = (text, kind = "") => `<span class="tag ${kind}">${esc(text)}</span>`;
const row = (cells, t = "td") => `<tr>${cells.map((c) => `<${t}>${c}</${t}>`).join("")}</tr>`;

async function call(path, body) {
  const res = await fetch(path, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : "That did not work. Try again.");
  return data;
}

const load = () => fetch("/api/state").then((r) => r.json()).then(render);

async function act(path, body) {
  $("msg").textContent = "";
  try {
    render(await call(path, body));
    $("draft").hidden = true;
  } catch (err) {
    await load();
    $("msg").textContent = err.message;
  }
}

function render(s) {
  const f = s.facts;
  $("tiles").innerHTML = [
    [`${f.patched} of ${f.servers}`, "servers fully patched"],
    [f.overdue, "findings overdue"],
    [`${f.desktops} of ${f.analysts}`, "desktops on new image"],
    [money(f.ai_spend), `AI spend, budget ${money(f.ai_budget)}`],
  ].map(([v, l]) => `<div><b>${esc(v)}</b>${esc(l)}</div>`).join("");

  $("releases").textContent = `Today is ${s.today}. Website releases: ` +
    s.releases.map((r) => `${r.name} ${r.date}`).join("; ") + ".";
  $("servers").innerHTML = row(["Server", "Pending patches", "Patch window", ""], "th") + s.servers.map((v) => row([
    `<b>${esc(v.id)}</b> ${tag(v.os)}<br>${esc(v.role)}`,
    v.pending.length ? esc(v.pending.join(", ")) : tag("Up to date", "good"),
    v.pending.length ? `<input type="date" aria-label="Patch window for ${esc(v.id)}" data-window="${esc(v.id)}" value="${esc(s.windows[v.id] || "")}">` : "",
    v.pending.length && s.windows[v.id] ? `<button class="ghost" data-post="/api/servers/${esc(v.id)}/patched">Mark patched</button>` : "",
  ])).join("");

  $("items").innerHTML = row(["Item", "Finding", "Due", "Plan of action", ""], "th") + s.items.map((i) => row([
    `<b>${esc(i.id)}</b><br>${esc(i.server)}`,
    `${esc(i.title)}<br>${tag(i.severity, i.severity === "critical" || i.severity === "high" ? "warn" : "")} ${tag("NIST " + i.control)}`,
    `${esc(i.due)}<br>${i.status === "closed" ? tag("Closed", "good") : i.overdue ? tag("Overdue", "bad") : tag("Open")}`,
    i.status === "closed" ? esc(i.evidence)
      : `${i.in_latest_scan ? "" : tag(`Cleared in scan ${s.scan}`, "good") + "<br>"}${i.milestone ? esc(i.milestone) + "<br>" : ""}` +
        (i.fixed_by === "config" ? `<input aria-label="Milestone for ${esc(i.id)}" data-milestone="${esc(i.id)}" placeholder="Fix and target date">` : esc("Patch " + i.server)),
    i.status === "closed" ? "" : `<button class="ghost" data-post="/api/items/${esc(i.id)}/close">Close</button>`,
  ])).join("");

  $("image").textContent = `${s.image.name}: ${s.image.changes}. Each group must pass every check before the next gets it.`;
  $("rings").innerHTML = s.rings.map((r, n) => `<span>${esc(r.name)} (${r.users}) ${
    n < s.ring ? tag("Released", "good") : n === s.ring ? tag("Testing now", "warn") : tag("Waiting")}</span>`).join("");
  $("checkrows").innerHTML = s.checks.length ? row(["Check", "Desktops passed", "Result"], "th") + s.checks.map((c) => row([
    esc(c.name), `${c.passed} of ${c.of}`,
    c.passed === c.of ? tag("Pass", "good") : `${tag("Fail", "bad")} ${esc(c.detail)}`,
  ])).join("") : "";

  $("costs").innerHTML = row(["Service", "Month to date", "Budget", ""], "th") + s.costs.map((c) => row([
    esc(c.service), money(c.spend), money(c.budget),
    c.spend > c.budget ? tag("Over budget", "bad") : tag("Within", "good"),
  ])).join("");
  $("log").innerHTML = s.log.map((l) => `<li>${esc(l)}</li>`).join("") || "<li>Nothing yet.</li>";
}

document.addEventListener("click", (e) => {
  const path = e.target.dataset && e.target.dataset.post;
  if (path) act(path);
});
document.addEventListener("change", (e) => {
  const d = e.target.dataset || {};
  if (d.window && e.target.value) act(`/api/servers/${d.window}/window`, { date: e.target.value });
  if (d.milestone) act(`/api/items/${d.milestone}/milestone`, { text: e.target.value });
});
for (const [id, path] of Object.entries({ reset: "/api/reset", plan: "/api/plan", rescan: "/api/rescan",
  checks: "/api/image/checks", fix: "/api/image/fix", promote: "/api/image/promote" })) {
  $(id).addEventListener("click", () => act(path));
}
$("update").addEventListener("click", async () => {
  $("update").disabled = true;
  try {
    const d = await call("/api/update");
    $("drafttext").textContent = d.text;
    $("draftsource").textContent = `Written by: ${d.source}. ${d.checked}.`;
    $("draft").hidden = false;
  } catch (err) {
    $("msg").textContent = err.message;
  }
  $("update").disabled = false;
});
load();
