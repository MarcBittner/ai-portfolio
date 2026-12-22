type Attrs = Record<string, string | (() => void)>;
function h(tag: string, attrs: Attrs = {}, ...kids: (Node | string)[]): HTMLElement {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (typeof v === "function") el.addEventListener("click", v);
    else el.setAttribute(k, v);
  }
  el.append(...kids);
  return el;
}
const $ = (id: string) => document.getElementById(id)!;
const money = (n: number) => n.toLocaleString("en-US", { style: "currency", currency: "USD" });
const table = (heads: string[], rows: (Node | string)[][]) =>
  h("table", {}, h("thead", {}, h("tr", {}, ...heads.map((x) => h("th", {}, x)))), h("tbody", {}, ...rows.map((r) => h("tr", {}, ...r.map((c) => h("td", {}, c))))));
const select = (label: string, options: [string, string][]) =>
  h("select", { "aria-label": label }, ...options.map(([v, t]) => h("option", { value: v }, t))) as HTMLSelectElement;

let state: any;

async function post(path: string, payload: object = {}) {
  const res = await fetch(path, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(payload) });
  const data = await res.json();
  $("error").textContent = res.ok ? "" : data.error;
  if (res.ok) { state = data; render(); }
}

function fixControl(f: any): Node {
  if (f.code === "NO_CROSSWALK") {
    const fund = select("Fund", state.funds.map((x: string) => [x, x]));
    return h("span", {}, fund, " ", h("button", { click: () => post("/api/crosswalk", { component: f.record.ComponentCode, fund: fund.value }) }, "Add mapping"));
  }
  if (f.code === "UNKNOWN_SUPPLIER") {
    const match = Object.entries(state.suppliers as Record<string, string>).sort(([, a], [, b]) => Number(b === f.record.SupplierName) - Number(a === f.record.SupplierName));
    const pick = select("Supplier", match.map(([id, n]) => [id, `${n} (${id})`]));
    return h("span", {}, pick, " ", h("button", { click: () => post("/api/fix", { id: f.id, supplierId: pick.value }) }, "Correct payee"));
  }
  const date = h("input", { type: "date", value: state.openFrom, "aria-label": "Accounting date" }) as HTMLInputElement;
  return h("span", {}, date, " ", h("button", { click: () => post("/api/fix", { id: f.id, accountingDate: date.value }) }, "Move date"));
}

async function showText(path: string, title: string) {
  const text = await (await fetch(path)).text();
  $("spec").querySelector(".code")!.replaceChildren(h("h3", {}, title), h("pre", {}, text));
}

function render() {
  $("interfaces").replaceChildren(...state.interfaces.map((i: any) => {
    const run = state.runs.find((r: any) => r.iface === i.id);
    return h("div", { class: "row" },
      h("div", {}, h("strong", {}, i.name), h("br"), `${i.source} → ${i.target}`, h("br"),
        run ? h("span", {}, h("span", { class: `tag ${run.status}` }, run.status), ` ${run.note}`) : "Not run yet"),
      h("button", { class: "go", click: () => post("/api/run", { iface: i.id }) }, run?.status === "FAULTED" ? "Retry" : "Run"));
  }));

  $("recon").replaceChildren(state.reconciliation.length ? table(["Interface", "In source file", "Posted", "Held", "Status"],
    state.reconciliation.map((r: any) => [r.iface === "grants" ? "Grants to GL" : "Vouchers to Payables",
      `${r.received} · ${money(r.receivedAmount)}`, `${r.posted} · ${money(r.postedAmount)}`, `${r.held} · ${money(r.heldAmount)}`,
      h("span", { class: `tag ${r.balanced ? "ok" : "bad"}` }, r.balanced ? "BALANCED" : "OUT OF BALANCE")])) : "Run an interface to see counts and amounts.");

  $("faults").replaceChildren(state.faults.length ? table(["Record", "Why it is held", "Fix and resubmit"],
    state.faults.map((f: any) => [f.record.ref, f.message, fixControl(f)])) : "No held records.");

  $("posted").replaceChildren(state.posted.length ? table(["Reference", "Account segments", "Accounting date", "Amount"],
    state.posted.map((p: any) => [p.ref, p.segments, p.record.AccountingDate, money(p.amount / 100)])) : "Nothing posted yet.");

  $("log").replaceChildren(...state.log.map((l: string) => h("li", {}, l)));
}

function renderSpec() {
  $("spec").replaceChildren(...state.interfaces.map((i: any) => h("details", {},
    h("summary", {}, i.name),
    table(["Source field", "Fusion field", "Rule"], i.mappings.map((m: any) => [m.source, m.target, m.rule])),
    h("p", {}, "Checks before posting: " + i.checks.join("; ") + "."),
    h("button", { click: () => showText(`/api/mapping/${i.id}`, `${i.name}: XSLT mapping`) }, "View XSLT"), " ",
    h("button", { click: () => showText(`/api/source/${i.id}`, `${i.name}: source file`) }, "View source file"))),
    h("div", { class: "code" }));
}

$("reset").addEventListener("click", async () => { await post("/api/reset"); renderSpec(); });
fetch("/api/state").then((r) => r.json()).then((d) => { state = d; render(); renderSpec(); });
