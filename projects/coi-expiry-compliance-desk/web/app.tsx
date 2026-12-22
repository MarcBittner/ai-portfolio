import { createRoot } from "react-dom/client";
import { useCallback, useEffect, useState } from "react";

type Strategy = "naive" | "batched" | "indexed";
interface Finding { coverage: string; status: string; detail: string }
interface Cert { id: string; coverage: string; limit: number; expiresOn: string; insurer: string; daysToExpiry: number }
interface VendorRow { id: string; name: string; trade: string; status: string; findings: Finding[]; certificates: Cert[] }
interface Summary { total: number; counts: { status: string; count: number }[]; expiringByWeek: { weekStarting: string; expiring: number }[] }
interface Tenant { id: string; name: string; requirements: { coverage: string; minLimit: number }[] }
interface BenchRow { label: string; strategy: string; ms: number; queries: number; docsScanned: number }

async function gql<T>(query: string, variables: object = {}, strategy: Strategy = "indexed"): Promise<T> {
  const r = await fetch("/graphql", { method: "POST", headers: { "content-type": "application/json", "x-strategy": strategy }, body: JSON.stringify({ query, variables }) });
  const j = await r.json();
  if (j.errors) throw new Error(j.errors[0].message);
  return j.data;
}

const Pill = ({ s }: { s: string }) => <span className={`pill ${s}`}>{s}</span>;
const money = (n: number) => "$" + n.toLocaleString("en-US");

function Desk() {
  const [tenants, setTenants] = useState<Tenant[]>([]);
  const [tenant, setTenant] = useState("t-county");
  const [status, setStatus] = useState("");
  const [summary, setSummary] = useState<Summary | null>(null);
  const [page, setPage] = useState<{ total: number; items: VendorRow[] } | null>(null);
  const [after, setAfter] = useState(0);
  const [open, setOpen] = useState<VendorRow | null>(null);
  const [note, setNote] = useState("");
  const [err, setErr] = useState("");

  useEffect(() => { gql<{ tenants: Tenant[] }>("{ tenants { id name requirements { coverage minLimit } } }").then((d) => setTenants(d.tenants)).catch((e) => setErr(String(e))); }, []);
  useEffect(() => {
    setOpen(null);
    gql<{ summary: Summary }>("query($t:ID!){ summary(tenantId:$t){ total counts{status count} expiringByWeek{weekStarting expiring} } }", { t: tenant }).then((d) => setSummary(d.summary)).catch((e) => setErr(String(e)));
  }, [tenant]);
  useEffect(() => {
    gql<{ vendors: { total: number; items: VendorRow[] } }>(
      "query($t:ID!,$s:String,$a:Int){ vendors(tenantId:$t,status:$s,first:10,after:$a){ total items{ id name trade status findings{coverage status detail} certificates{ id coverage limit expiresOn insurer daysToExpiry } } } }",
      { t: tenant, s: status || null, a: after },
    ).then((d) => setPage(d.vendors)).catch((e) => setErr(String(e)));
  }, [tenant, status, after]);

  const req = async (v: VendorRow, coverage: string) => {
    const d = await gql<{ requestRenewal: { message: string } }>("mutation($v:ID!,$c:String!){ requestRenewal(vendorId:$v,coverage:$c){ message } }", { v: v.id, c: coverage });
    setNote(d.requestRenewal.message);
  };
  const t = tenants.find((x) => x.id === tenant);

  return (<>
    <section>
      <div className="row">
        <b>Customer</b>
        <select aria-label="customer" value={tenant} onChange={(e) => { setTenant(e.target.value); setStatus(""); setAfter(0); }}>
          {tenants.map((x) => <option key={x.id} value={x.id}>{x.name}</option>)}
        </select>
        <span className="muted">Requires: {t?.requirements.map((r) => `${r.coverage} ${money(r.minLimit)}`).join(" · ")}</span>
      </div>
      {summary && <div className="row">
        <span>{summary.total} vendors:</span>
        {summary.counts.map((c) => <button key={c.status} className="act" style={{ background: status === c.status ? "#14316b" : undefined }} onClick={() => { setStatus(status === c.status ? "" : c.status); setAfter(0); }}>{c.status} {c.count}</button>)}
      </div>}
      {summary && <p className="muted">Certificates expiring in the next 8 weeks (from a MongoDB aggregation pipeline): {summary.expiringByWeek.map((w) => `${w.weekStarting}: ${w.expiring}`).join(" · ") || "none"}</p>}
    </section>
    <section>
      <h3 style={{ marginTop: 0 }}>Vendors{status ? ` that are ${status}` : ""} ({page?.total ?? "…"})</h3>
      <div style={{ overflowX: "auto", maxWidth: "100%" }}><table><thead><tr><th>Vendor</th><th>Trade</th><th>Status</th><th></th></tr></thead><tbody>
        {page?.items.map((v) => <tr key={v.id}><td>{v.name}</td><td>{v.trade}</td><td><Pill s={v.status} /></td><td><button className="act" onClick={() => { setOpen(v); setNote(""); }}>Open {v.name.split(" ")[0]}</button></td></tr>)}
      </tbody></table></div>
      <div className="row">
        <button className="act" disabled={after === 0} onClick={() => setAfter(Math.max(0, after - 10))}>Previous</button>
        <button className="act" disabled={!page || after + 10 >= page.total} onClick={() => setAfter(after + 10)}>Next</button>
        <span className="muted">{after + 1}–{Math.min(after + 10, page?.total ?? 0)}</span>
      </div>
    </section>
    {open && <section>
      <h3 style={{ marginTop: 0 }}>{open.name}: why it is {open.status}</h3>
      <div style={{ overflowX: "auto", maxWidth: "100%" }}><table><tbody>{open.findings.map((f) => <tr key={f.coverage}><td>{f.coverage}</td><td><Pill s={f.status} /></td><td>{f.detail}</td>
        <td>{f.status !== "compliant" && <button className="act" onClick={() => req(open, f.coverage)}>Request {f.coverage} renewal</button>}</td></tr>)}</tbody></table></div>
      <p className="muted">Certificate history on file ({open.certificates.length}, newest first, first 6 shown)</p>
      <div style={{ overflowX: "auto", maxWidth: "100%" }}><table><tbody>{open.certificates.slice(0, 6).map((c) => <tr key={c.id}><td>{c.coverage}</td><td>{money(c.limit)}</td><td>{c.insurer}</td><td>expires {c.expiresOn} ({c.daysToExpiry} d)</td></tr>)}</tbody></table></div>
      {note && <p role="status"><b>{note}</b></p>}
    </section>}
    {err && <p style={{ color: "#8a1c1c" }}>{err}</p>}
  </>);
}

function Speed() {
  const [rows, setRows] = useState<BenchRow[] | null>(null);
  const [n, setN] = useState(0);
  const [busy, setBusy] = useState(false);
  const run = useCallback(async () => {
    setBusy(true);
    try { const j = await (await fetch("/api/bench")).json(); setRows(j.rows); setN(j.certificates); } finally { setBusy(false); }
  }, []);
  const base = rows?.find((r) => r.strategy === "naive")?.ms;
  return (<section>
    <h3 style={{ marginTop: 0 }}>Performance: the same GraphQL query, three ways to load certificates</h3>
    <p>The query asks for 20 vendors, each with its status and its certificate history. Resolving each vendor on its own scans the whole collection once per vendor (the N+1 problem). A per-request batch loader asks MongoDB-style <code>$in</code> once. An index on <code>vendorId</code> reads only the vendor's own documents. The numbers below are measured on this server when you press the button (best of three).</p>
    <div className="row"><button className="act" disabled={busy} onClick={run}>{busy ? "Measuring…" : "Run the benchmark"}</button>{n > 0 && <span className="muted">{n.toLocaleString("en-US")} certificates in the collection</span>}</div>
    {rows && <div style={{ overflowX: "auto", maxWidth: "100%" }}><table><thead><tr><th>Case</th><th>Strategy</th><th>Time</th><th>Queries</th><th>Documents scanned</th><th>vs naive</th></tr></thead><tbody>
      {rows.map((r) => <tr key={r.strategy}><td>{r.label}</td><td>{r.strategy}</td><td>{r.ms} ms</td><td>{r.queries}</td><td>{r.docsScanned.toLocaleString("en-US")}</td><td>{base && r.strategy !== "aggregation" ? `${(base / Math.max(r.ms, 0.01)).toFixed(1)}×` : ""}</td></tr>)}
    </tbody></table></div>}
  </section>);
}

function Tests() {
  const [run, setRun] = useState<{ ok: boolean; tests: number; pass: number; fail: number; output: string; at: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const go = async () => { setBusy(true); try { setRun(await (await fetch("/api/tests")).json()); } finally { setBusy(false); } };
  return (<section>
    <h3 style={{ marginTop: 0 }}>Automated tests: the real suite, run on this server</h3>
    <p>Rules for expired, expiring, under-limit and missing certificates; GraphQL queries and pagination; the loader strategies returning identical answers with different query counts; the aggregation pipeline; and the HTTP API. The same suite gates the image build and the repository CI.</p>
    <div className="row"><button className="act" disabled={busy} onClick={go}>{busy ? "Running…" : "Run the test suite"}</button>
      {run && <span><Pill s={run.ok ? "compliant" : "expired"} /> {run.pass} of {run.tests} passed, {run.fail} failed</span>}</div>
    {run && <pre>{run.output}</pre>}
  </section>);
}

function App() {
  const [tab, setTab] = useState<"desk" | "speed" | "tests">("desk");
  return (<>
    <header><h1>Certificate of insurance compliance desk</h1><p>Which vendors may step on site? Certificates tracked per customer, checked against that customer's requirements, with a reason for every flag.</p></header>
    <main>
      <nav>{(["desk", "speed", "tests"] as const).map((k) => <button key={k} className={tab === k ? "on" : ""} onClick={() => setTab(k)}>{{ desk: "Compliance desk", speed: "Performance", tests: "Tests" }[k]}</button>)}</nav>
      {tab === "desk" && <Desk />}{tab === "speed" && <Speed />}{tab === "tests" && <Tests />}
    </main></>);
}

createRoot(document.getElementById("root")!).render(<App />);
