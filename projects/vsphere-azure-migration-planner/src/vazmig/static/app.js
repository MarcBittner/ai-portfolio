const $ = (id) => document.getElementById(id);
const holds = new Set();
let plan = null;
let sample = "";

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

function button(text, onClick, cls = "plain") {
  const b = el("button", text, cls);
  b.type = "button";
  b.addEventListener("click", async () => {
    b.disabled = true;
    try { await onClick(); } catch (e) { $("error").textContent = e.message; }
    b.disabled = false;
  });
  return b;
}

function table(headers, rows) {
  const wrap = el("div", undefined, "scroll");
  const t = el("table");
  const head = t.createTHead().insertRow();
  headers.forEach((h) => head.append(el("th", h)));
  const body = t.createTBody();
  rows.forEach((cells) => {
    const tr = body.insertRow();
    cells.forEach((c) => {
      const td = tr.insertCell();
      if (c instanceof Node) td.append(c);
      else td.textContent = c;
    });
  });
  wrap.append(t);
  return wrap;
}

function settings() {
  return { csv: $("csv").value, vnet: $("vnet").value, mbps: Number($("mbps").value), wave_size: Number($("wave_size").value), holds: [...holds] };
}

async function post(path, body) {
  const res = await fetch(path, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const detail = typeof data.detail === "string" ? data.detail : "check the values in the form";
    throw new Error(`Not planned: ${detail}`);
  }
  return data;
}

function download(name, text) {
  const a = el("a");
  a.href = URL.createObjectURL(new Blob([text], { type: "text/plain" }));
  a.download = name;
  a.click();
  URL.revokeObjectURL(a.href);
}

function facts() {
  const c = plan.cluster;
  const items = [
    [plan.counts["azure-vm"] + plan.counts["azure-files"] + plan.counts.rebuild, "go to Azure"],
    [plan.counts.stay, "stay on vSphere"],
    [plan.counts.retire, "to retire"],
    [`${c.hosts_needed} of ${c.hosts_now}`, "ESXi hosts still needed"],
    [`${plan.link.seed_days} days`, `to copy ${plan.link.move_gb.toLocaleString()} GB`],
    [`$${plan.monthly_usd.toLocaleString()}`, "a month, assumed rates"],
  ];
  $("facts").replaceChildren(...items.map(([n, label]) => {
    const d = el("div", undefined, "fact");
    d.append(el("b", String(n)), el("span", label));
    return d;
  }));
}

function noteCell(m) {
  const box = el("div");
  m.reasons.forEach((r) => box.append(el("div", r)));
  m.warnings.forEach((w) => box.append(el("div", w, "warn")));
  if (m.unread_note) {
    box.append(el("div", `Owner's note the rules cannot read: \u201c${m.unread_note}\u201d`, "warn"));
    const answer = el("div");
    box.append(button("Read this note", async () => {
      const r = await post("/api/note", { csv: $("csv").value, name: m.name });
      const words = { stay: "Suggests keeping it on vSphere", move: "Sees nothing that holds it", unsure: "Cannot tell" };
      const out = el("div", undefined, "answer");
      out.append(el("strong", `${words[r.verdict]}. `), el("span", r.why), el("div", r.quote ? `Quoted: \u201c${r.quote}\u201d (${r.by})` : ""));
      out.append(button("Keep on vSphere", async () => { holds.add(m.name); await run(); }));
      answer.replaceChildren(out);
    }), answer);
  }
  if (holds.has(m.name)) box.append(button("Undo the hold", async () => { holds.delete(m.name); await run(); }));
  return box;
}

function machines() {
  $("machines").replaceChildren(table(["Machine", "Where it goes", "Size", "Why, and what to check"], plan.machines.map((m) => {
    const who = el("div");
    who.append(el("strong", m.name), el("div", `${m.os}, ${m.vcpu} vCPU, ${m.ram_gb} GB`));
    return [who, el("span", plan.labels[m.target], `tag ${m.target}`), m.sku ? m.sku.replace("Standard_", "") : "-", noteCell(m)];
  })));
}

function waves() {
  $("waves").replaceChildren(...plan.waves.map((w) => {
    const card = el("article", undefined, "card");
    card.append(el("h2", `${w.title}: ${w.machines.join(", ") || "network only"}`));
    if (w.oversize) card.append(el("div", "Larger than your wave size: these talk too much to split.", "warn"));
    if (w.gates.length) {
      card.append(el("div", "Held until each of these is cleared:", "warn"));
      const ul = el("ul");
      w.gates.forEach((g) => ul.append(el("li", g)));
      card.append(ul);
    }
    const chatty = w.crossing.filter((f) => f.chatty);
    card.append(el("div", `After this wave: ${w.crossing.length} crossing the link, ${chatty.length} of them chatty.`));
    if (chatty.length) card.append(el("div", chatty.map((f) => `${f.from} \u2192 ${f.to} (${f.protocol})`).join("; "), "warn"));
    if (w.number) {
      const row = el("div", undefined, "row");
      const out = el("div");
      row.append(
        button("PowerShell", async () => {
          out.replaceChildren(el("pre", w.script), button("Download", async () => download(`wave-${w.number}.ps1`, w.script)));
        }),
        button("Write the change summary", async () => {
          const r = await post("/api/summary", { ...settings(), wave: w.number });
          const a = el("div", undefined, "answer");
          a.append(el("div", r.text), el("small", `Written by: ${r.by}. ${r.why}`));
          out.replaceChildren(a);
        }),
      );
      card.append(row, out);
    }
    return card;
  }));
}

function networkTab() {
  const l = plan.link;
  const nodes = [];
  plan.clashes.forEach((c) => nodes.push(el("p", c, "warn")));
  const link = el("article", undefined, "card");
  link.append(el("h2", `${l.kind}, ${l.mbps} Mbps`),
    el("div", `First copy of ${l.move_gb.toLocaleString()} GB takes about ${l.seed_days} days. Daily changes take ${l.nightly_hours} hours${l.fits_night ? ", which fits a night." : ", longer than a night: add bandwidth or move less at once."}`),
    el("small", `Assumes ${l.assumes}.`));
  const c = plan.cluster;
  const hosts = el("article", undefined, "card");
  hosts.append(el("h2", "What stays on ESXi"), el("div", `${c.vms} machines, ${c.vcpu} vCPU, ${c.ram_gb} GB: ${c.hosts_needed} of ${c.hosts_now} hosts.`), el("small", `Sized at ${c.rule}.`));
  nodes.push(link, hosts,
    table(["Azure subnet", "Range"], plan.subnets.map((s) => [s.name, s.cidr])),
    el("p", "On-premises VLANs"),
    table(["VLAN", "Range"], Object.entries(plan.vlans)));
  $("network").replaceChildren(...nodes);
}

function terraformTab() {
  if (!plan.terraform) {
    $("terraform").replaceChildren(el("p", "No Terraform is written while the address space overlaps the data center. See Network.", "warn"));
    return;
  }
  $("terraform").replaceChildren(button("Download", async () => download("landing.tf", plan.terraform)), el("pre", plan.terraform));
}

async function run() {
  $("error").textContent = "";
  plan = await post("/api/plan", settings());
  facts(); machines(); waves(); networkTab(); terraformTab();
  if (plan.clashes.length) $("error").textContent = plan.clashes[0];
}

function clearResults(message) {
  ["facts", "machines", "waves", "network", "terraform"].forEach((id) => $(id).replaceChildren());
  $("error").textContent = message;
}

$("controls").addEventListener("submit", (e) => { e.preventDefault(); run().catch((err) => clearResults(err.message)); });
$("reset").addEventListener("click", () => { $("csv").value = sample; holds.clear(); run().catch((err) => clearResults(err.message)); });
document.querySelectorAll("#tabs button").forEach((b) => b.addEventListener("click", () => {
  document.querySelectorAll("#tabs button").forEach((o) => o.classList.toggle("on", o === b));
  document.querySelectorAll(".tab").forEach((s) => { s.hidden = s.id !== b.dataset.tab; });
}));

fetch("/api/sample").then((r) => r.json()).then((d) => { sample = d.csv; $("csv").value = d.csv; return run(); })
  .catch((e) => clearResults(e.message));
