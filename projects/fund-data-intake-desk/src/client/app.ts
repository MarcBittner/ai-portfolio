type Row = Record<string, any>;
const $ = <T extends HTMLElement = HTMLElement>(id: string) => document.getElementById(id) as T;
const client = () => $<HTMLSelectElement>("client").value;

function el(tag: string, text = "", cls = ""): HTMLElement {
  const e = document.createElement(tag);
  e.textContent = text;
  if (cls) e.className = cls;
  return e;
}

function table(id: string, head: string[], rows: (string | HTMLElement)[][], empty: string) {
  const t = el("table");
  const tr = el("tr");
  head.forEach((h) => tr.append(el("th", h)));
  t.append(tr);
  for (const r of rows) {
    const line = el("tr");
    for (const v of r) {
      const td = el("td");
      td.append(v);
      line.append(td);
    }
    t.append(line);
  }
  $(id).replaceChildren(rows.length ? t : el("p", empty, "muted"));
}

async function api(path: string, body?: object): Promise<any> {
  const res = await fetch(`${path}?client=${client()}`, body ? { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) } : undefined);
  const data = await res.json();
  if (!res.ok) throw new Error(data.error);
  return data;
}

const money = (n: number) => `$${(n / 1e6).toFixed(2)}M`;
const times = (n: number, d: number) => (d ? `${(n / d).toFixed(3)}x` : "-");

function button(label: string, run: () => Promise<unknown>): HTMLButtonElement {
  const b = el("button", label) as HTMLButtonElement;
  b.onclick = () => act(run);
  return b;
}

async function act(run: () => Promise<unknown>) {
  const msg = $("message");
  try {
    const note = await run();
    msg.textContent = typeof note === "string" ? note : "";
    msg.className = "";
  } catch (e) {
    msg.textContent = (e as Error).message;
    msg.className = "bad";
  }
  await refresh();
}

async function refresh() {
  const s = await api("/api/state");
  table("funds", ["Fund", "Paid in", "Distributed", "NAV", "DPI", "TVPI"],
    s.funds.map((f: Row) => [f.name, money(f.paid), money(f.dist), money(f.nav), times(f.dist, f.paid), times(f.dist + f.nav, f.paid)]), "No funds.");
  table("deliveries", ["File", "Result", "New", "Already had", "Corrected", "Quarantined", "Detail"],
    s.deliveries.map((d: Row) => {
      const detail = el("div", d.note);
      if (d.status === "held") detail.append(button("Accept new column and replay", async () => {
        const r = await api("/api/accept", { id: d.id });
        return `Saved as contract version ${r.contract}. ${r.added} rows loaded.`;
      }));
      return [d.file_name, el("strong", d.status === "held" ? "Held" : `Loaded (v${d.contract_version})`, d.status === "held" ? "bad" : "ok"), String(d.added), String(d.unchanged), String(d.revised), String(d.held), detail];
    }), "No files received yet.");
  table("quarantine", ["Transaction", "Why it was not loaded"], s.quarantine.map((q: Row) => [q.txn_id, q.reason]), "Nothing quarantined.");
  table("investors", ["Reference", "Name", ""], s.investors.map((i: Row) => [i.ref, i.erased ? "(erased)" : i.name,
    i.erased ? "" : button(`Erase ${i.ref}`, () => api("/api/erase", { ref: i.ref }))]), "No investors.");
  table("usage", ["Field", "Calls", "Status"], s.usage.map((u: Row) => [u.field, String(u.calls), u.deprecated ? el("strong", "Deprecated, still in use", "bad") : "Current"]), "No API calls yet.");
  table("audit", ["Time", "Who", "What", "Rows"], s.audit.map((a: Row) => [a.at, a.actor, a.action, String(a.rows)]), "Nothing logged yet.");
}

for (const b of document.querySelectorAll<HTMLButtonElement>("[data-sample]")) {
  b.onclick = () => act(async () => {
    $<HTMLSelectElement>("client").value = "alder";
    const r = await api("/api/deliveries", { sample: b.dataset.sample });
    return r.status === "held" ? `${r.file} was held. ${r.note}` : `${r.file}: ${r.added} new, ${r.unchanged} already had, ${r.revised} corrected, ${r.quarantined} quarantined.`;
  });
}
$("replay").onclick = () => act(async () => {
  const r = await api("/api/replay", {});
  return `${r.loaded} quarantined rows loaded, ${r.stillHeld} still held.`;
});
$("reset").onclick = () => act(async () => {
  await api("/api/reset", {});
  $("graphql-out").textContent = "";
  $("mcp-out").textContent = "";
  return "Sample data restored.";
});
$("client").onchange = () => {
  $("graphql-out").textContent = "";
  $("mcp-out").textContent = "";
  void act(async () => undefined);
};
$("run-query").onclick = () => act(async () => {
  const out = await api("/graphql", { query: $<HTMLTextAreaElement>("graphql").value });
  $("graphql-out").textContent = JSON.stringify(out, null, 2);
});
$("call-tool").onclick = () => act(async () => {
  const name = $<HTMLSelectElement>("tool").value;
  const args = name === "fund_cashflows" ? { fund_id: client() === "alder" ? "GF2" : "RE3" } : {};
  const request = { jsonrpc: "2.0", id: 1, method: "tools/call", params: { name, arguments: args } };
  const out = await api("/mcp", request);
  const text = out.result.content[0].text;
  $("mcp-out").textContent = `request: ${JSON.stringify(request)}\n\n${out.result.isError ? text : JSON.stringify(JSON.parse(text), null, 2)}`;
});

void refresh();
