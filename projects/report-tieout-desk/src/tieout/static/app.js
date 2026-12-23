const $ = (id) => document.getElementById(id);
const money = (c) => (c < 0 ? "-" : "") + "$" + Math.abs(c / 100).toLocaleString("en-US");
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const chosen = () => [...document.querySelectorAll("#rules input:checked")].map((i) => i.value).join(",");

async function get(url, opts) {
  const r = await fetch(url, opts);
  if (!r.ok) throw new Error("Request failed: " + r.status);
  return r.json();
}

const table = (head, rows) =>
  "<tr>" + head.map((h) => `<th>${h}</th>`).join("") + "</tr>" +
  rows.map((r) => "<tr>" + r.map((c) => `<td>${esc(c)}</td>`).join("") + "</tr>").join("");

async function tie() {
  const t = await get("/api/tieout?rules=" + chosen());
  $("report").textContent = money(t.report_cents);
  $("source").textContent = money(t.netsuite_cents);
  $("gap").textContent = money(t.gap_cents);
  const v = $("verdict");
  v.className = "verdict " + (t.can_publish ? "good" : "bad");
  v.textContent = t.can_publish
    ? "Ready to publish. What is left is real business timing, listed below with an owner. Unexplained: " + money(t.unexplained_cents) + "."
    : "Do not publish. The report logic itself is wrong for " + t.model_faults.length + " reason(s). Turn on the rules that fix them.";
  $("groups").innerHTML = t.groups.map((g) =>
    `<details><summary><span><b>${esc(g.label)}</b> (${g.rows.length})</span><b>${money(g.effect_cents)}</b></summary>` +
    `<p>${esc(g.action)}</p><div class="scroll"><table>` +
    table(["Record", "Account", "Effect"], g.rows.map((r) => [r.record, r.account, money(r.effect_cents)])) +
    "</table></div></details>").join("");
  $("dax").textContent = t.dax;
  $("sql").textContent = t.sql;
  $("note").textContent = "";
  $("notesrc").textContent = "";
}

async function dictionary() {
  const d = await get("/api/dictionary");
  $("reports").innerHTML = table(["Report", "Tool", "Rules it applies", "Bookings"],
    d.reports.map((r) => [r.report, r.tool, r.rules.join(", ") || "none", money(r.bookings_cents)]));
  $("metrics").innerHTML = table(["Metric", "Meaning", "Source", "Grain", "Owner", "Check"],
    d.metrics.map((m) => [m.name, m.meaning, m.source, m.grain, m.owner, m.check]));
}

document.querySelectorAll("nav button").forEach((b) => b.addEventListener("click", () => {
  document.querySelectorAll("nav button").forEach((x) => x.classList.toggle("on", x === b));
  ["tie", "dict", "access"].forEach((id) => ($(id).hidden = id !== b.dataset.tab));
  if (b.dataset.tab === "dict") dictionary();
}));

$("draft").addEventListener("click", async () => {
  $("notesrc").textContent = "Drafting...";
  const n = await get("/api/note?rules=" + chosen(), { method: "POST" });
  $("notesrc").textContent = (n.source === "model" ? "Written by a language model; " : "Plain template: ") + n.reason + ". Nothing is sent.";
  $("note").textContent = n.text;
});

$("run").addEventListener("click", async () => {
  const a = await get(`/api/access?user=${$("user").value}&filtered=${$("filtered").checked}`);
  $("result").innerHTML = `<p class="verdict ${a.passed ? "good" : "bad"}">${a.passed ? "Pass" : "Fail: this user sees data outside their region"}</p>` +
    '<div class="scroll"><table>' + table(["Role filter (DAX)", "Accounts visible", "Bookings seen", "Bookings expected"],
      [[a.role_filter, a.accounts_visible, money(a.bookings_cents), money(a.expected_cents)]]) + "</table></div>";
});

get("/api/rules").then((rs) => {
  $("rules").innerHTML = rs.map((r) => `<label><input type="checkbox" value="${r.key}" ${r.on ? "checked" : ""}> ${esc(r.label)}</label>`).join("");
  $("rules").addEventListener("change", tie);
  tie();
});
