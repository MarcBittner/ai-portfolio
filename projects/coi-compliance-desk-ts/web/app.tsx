import { useCallback, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";

async function gql<T>(query: string, variables?: Record<string, unknown>): Promise<T> {
  const r = await fetch("/graphql", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ query, variables }) });
  const j = await r.json().catch(() => ({ errors: [{ message: `server error ${r.status}` }] }));
  if (j.errors?.length) throw new Error(j.errors[0].message);
  return j.data as T;
}

type Status = "compliant" | "expiring" | "expired" | "non_compliant";
const STATUSES: Status[] = ["expired", "expiring", "non_compliant", "compliant"];
const LABEL: Record<Status, string> = { expired: "Expired", expiring: "Expiring soon", non_compliant: "Non-compliant", compliant: "Compliant" };

interface Tenant { id: string; name: string; kind: string; expiringWithinDays: number; requirements: { coverage: string; minLimit: number; additionalInsured: boolean }[] }
interface Cert { id: string; vendor: string; coverage: string; limit: number; additionalInsured: boolean; expiresOn: string; status: Status; reasons: string[]; renewalRequestedOn: string | null; vendorCertificates?: { id: string; coverage: string; status: Status; expiresOn: string }[] }
interface Summary { total: number; counts: Record<Status, number>; renewalsRequested: number }
interface Audit { id: string; at: string; actor: string; action: string; certificateId: string; detail: string; prev: string; hash: string }
interface Bench {
  queries: { label: string; index: string | null; docsExamined: number; docsReturned: number; ms: number }[]
  nPlusOne: { calls: number; ms: number }; batched: { calls: number; ms: number }; vendors: number; documents: number; store: string
}

const money = (n: number) => `$${n.toLocaleString("en-US")}`;
const cov = (c: string) => c.replaceAll("_", " ");

function App() {
  const [tenants, setTenants] = useState<Tenant[]>([]);
  const [tenant, setTenant] = useState("riverton-city");
  const [status, setStatus] = useState<Status>("expired");
  const [after, setAfter] = useState(0);
  const [summary, setSummary] = useState<Summary | null>(null);
  const [page, setPage] = useState<{ total: number; rows: Cert[] } | null>(null);
  const [sel, setSel] = useState<Cert | null>(null);
  const [audit, setAudit] = useState<Audit[]>([]);
  const [chain, setChain] = useState<{ events: number; intact: boolean } | null>(null);
  const [bench, setBench] = useState<Bench | null>(null);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  const run = useCallback(async <T,>(f: () => Promise<T>) => {
    setBusy(true);
    setErr("");
    try {
      return await f();
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setBusy(false);
    }
  }, []);

  const loadSide = useCallback(
    () =>
      run(async () => {
        const d = await gql<{ summary: Summary; audit: Audit[]; verifyAudit: { events: number; intact: boolean } }>(
          `query($t: ID!) { summary(tenant: $t) { total renewalsRequested counts { compliant expiring expired non_compliant } }
            audit(tenant: $t, first: 8) { id at actor action certificateId detail prev hash } verifyAudit(tenant: $t) { events intact } }`,
          { t: tenant },
        );
        setSummary(d.summary);
        setAudit(d.audit);
        setChain(d.verifyAudit);
      }),
    [run, tenant],
  );

  const loadPage = useCallback(
    () =>
      run(async () => {
        const d = await gql<{ certificates: { total: number; rows: Cert[] } }>(
          `query($t: ID!, $s: Status, $a: Int) { certificates(tenant: $t, status: $s, first: 10, after: $a) { total rows { id vendor coverage limit additionalInsured expiresOn status reasons renewalRequestedOn } } }`,
          { t: tenant, s: status, a: after },
        );
        setPage(d.certificates);
      }),
    [run, tenant, status, after],
  );

  useEffect(() => { void gql<{ tenants: Tenant[] }>(`query { tenants { id name kind expiringWithinDays requirements { coverage minLimit additionalInsured } } }`).then((d) => setTenants(d.tenants)).catch((e) => setErr(e.message)); }, []);
  useEffect(() => { void loadSide(); }, [loadSide]);
  useEffect(() => { void loadPage(); }, [loadPage]);

  const pick = (c: Cert) =>
    run(async () => {
      const d = await gql<{ certificate: Cert }>(
        `query($t: ID!, $c: ID!) { certificate(tenant: $t, id: $c) { id vendor coverage limit expiresOn status reasons renewalRequestedOn vendorCertificates { id coverage status expiresOn } } }`,
        { t: tenant, c: c.id },
      );
      setSel(d.certificate);
    });

  const renew = (id: string) =>
    run(async () => {
      await gql(`mutation($t: ID!, $c: ID!) { requestRenewal(tenant: $t, certificateId: $c, actor: "demo visitor") { id } }`, { t: tenant, c: id });
      setMsg(`Renewal requested for ${id}`);
      setSel(null);
      await Promise.all([loadSide(), loadPage()]);
    });

  const renewAll = () =>
    run(async () => {
      const d = await gql<{ requestRenewals: { requested: number; skipped: number } }>(`mutation($t: ID!, $s: Status!) { requestRenewals(tenant: $t, status: $s, actor: "demo visitor") { requested skipped } }`, { t: tenant, s: status });
      setMsg(`Requested ${d.requestRenewals.requested} renewals (${d.requestRenewals.skipped} already requested)`);
      await Promise.all([loadSide(), loadPage()]);
    });

  const runBench = () => run(async () => setBench((await gql<{ benchmark: Bench }>(`query($t: ID!) { benchmark(tenant: $t) { vendors documents store queries { label index docsExamined docsReturned ms } nPlusOne { calls ms } batched { calls ms } } }`, { t: tenant })).benchmark));

  const t = tenants.find((x) => x.id === tenant);
  const maxExam = bench ? Math.max(...bench.queries.map((q) => q.docsExamined)) : 1;

  return (
    <>
      <header>
        <b>Certificate of insurance compliance desk</b>
        <span>Is every vendor's insurance current and does it meet what we require? Tracks expiry, flags problems, requests renewals, keeps an audit trail. Fictional data.</span>
      </header>
      <main>
        <div className="card">
          <h2>1. Pick an organisation</h2>
          <p className="hint">Each organisation has its own requirements. The same certificate can pass for one and fail for another, and data never crosses between them.</p>
          {tenants.map((x) => (
            <button key={x.id} className={x.id === tenant ? "on" : ""} onClick={() => { setTenant(x.id); setAfter(0); setSel(null); setMsg(""); setBench(null); }}>{x.name}</button>
          ))}
          {t && (
            <table style={{ marginTop: 8 }}>
              <thead><tr><th>Coverage required</th><th>Minimum limit</th><th>Must name us as additional insured</th></tr></thead>
              <tbody>{t.requirements.map((r) => <tr key={r.coverage}><td>{cov(r.coverage)}</td><td>{money(r.minLimit)}</td><td>{r.additionalInsured ? "yes" : "no"}</td></tr>)}</tbody>
            </table>
          )}
          {t && <p className="hint">Flag "expiring soon" within {t.expiringWithinDays} days.</p>}
        </div>

        <div className="card">
          <h2>2. What needs attention</h2>
          {summary && (
            <div className="big">
              <div><b>{summary.total.toLocaleString("en-US")}</b>certificates</div>
              {STATUSES.map((s) => <div key={s}><b className={s}>{summary.counts[s].toLocaleString("en-US")}</b>{LABEL[s]}</div>)}
              <div><b>{summary.renewalsRequested.toLocaleString("en-US")}</b>renewals requested</div>
            </div>
          )}
          {STATUSES.map((s) => <button key={s} className={s === status ? "on" : ""} onClick={() => { setStatus(s); setAfter(0); setSel(null); }}>{LABEL[s]}</button>)}
          {msg && <div className="note">{msg}</div>}
          {err && <div className="note err">{err}</div>}
          {page && (
            <div className="scroll">
              <p className="hint">{page.total.toLocaleString("en-US")} {LABEL[status].toLowerCase()}. Click a row for the reason and vendor history.</p>
              <table>
                <thead><tr><th>Certificate</th><th>Vendor</th><th>Coverage</th><th>Limit</th><th>Expires</th><th>Why</th><th>Renewal</th></tr></thead>
                <tbody>
                  {page.rows.map((c) => (
                    <tr key={c.id} className={"pick" + (sel?.id === c.id ? " sel" : "")} onClick={() => void pick(c)}>
                      <td>{c.id}</td><td>{c.vendor}</td><td>{cov(c.coverage)}</td><td>{money(c.limit)}</td><td>{c.expiresOn}</td>
                      <td className={c.status}>{c.reasons.join("; ") || "meets every requirement"}</td><td>{c.renewalRequestedOn ?? ""}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <button disabled={after === 0 || busy} onClick={() => setAfter(Math.max(0, after - 10))}>Previous</button>
              <button disabled={after + 10 >= page.total || busy} onClick={() => setAfter(after + 10)}>Next</button>
              {status !== "compliant" && <button disabled={busy} onClick={() => void renewAll()}>Request renewal for up to 200 in this list</button>}
            </div>
          )}
          {sel && (
            <div className="note">
              <b>{sel.vendor}</b>: {sel.id}, {cov(sel.coverage)}, {money(sel.limit)}, expires {sel.expiresOn}. <span className={sel.status}>{sel.reasons.join("; ") || "compliant"}</span>
              <div className="dim">All of this vendor's certificates: {(sel.vendorCertificates ?? []).map((v) => `${cov(v.coverage)} ${v.status} (${v.expiresOn})`).join(", ") || "loading"}</div>
              {sel.status !== "compliant" && !sel.renewalRequestedOn && <button disabled={busy} onClick={() => void renew(sel.id)}>Request renewal</button>}
              {sel.renewalRequestedOn && <span className="dim">Renewal requested {sel.renewalRequestedOn}</span>}
            </div>
          )}
        </div>

        <div className="card">
          <h2>3. Audit trail</h2>
          <p className="hint">Every renewal request is recorded with who, when and why. Each event carries a hash of the one before it, so an edited event is detected.{chain && <> <b className={chain.intact ? "compliant" : "bad"}>{chain.events} events, chain {chain.intact ? "intact" : "BROKEN"}.</b></>}</p>
          {audit.length === 0 ? <p className="dim">No events yet. Request a renewal above.</p> : (
            <table>
              <thead><tr><th>When</th><th>Who</th><th>Action</th><th>Certificate</th><th>Detail</th><th>Hash (previous)</th></tr></thead>
              <tbody>{audit.map((a) => <tr key={a.id}><td>{a.at.slice(11, 19)}</td><td>{a.actor}</td><td>{a.action}</td><td>{a.certificateId}</td><td>{a.detail}</td><td className="dim">{a.hash} ({a.prev})</td></tr>)}</tbody>
            </table>
          )}
        </div>

        <div className="card">
          <h2>4. Speed at scale</h2>
          <p className="hint">The same query on this organisation's data, with and without the index, and loading each vendor's certificates one query at a time versus one query for the page. Counts of documents read are exact; milliseconds vary by machine.</p>
          <button disabled={busy} onClick={() => void runBench()}>Run the benchmark</button>
          {bench && (
            <>
              <p className="hint">{bench.documents.toLocaleString("en-US")} certificates in the {bench.store === "mongodb" ? "MongoDB" : "in-process, MongoDB-style"} store.</p>
              <table>
                <thead><tr><th>Query</th><th>Index</th><th>Documents read</th><th></th><th>Returned</th><th>ms</th></tr></thead>
                <tbody>
                  {bench.queries.map((q) => (
                    <tr key={q.label}><td>{q.label}</td><td>{q.index ?? "none"}</td><td>{q.docsExamined.toLocaleString("en-US")}</td>
                      <td style={{ width: "30%" }}><div className="bar" style={{ width: `${(100 * q.docsExamined) / maxExam}%` }} /></td><td>{q.docsReturned}</td><td>{q.ms}</td></tr>
                  ))}
                </tbody>
              </table>
              <table style={{ marginTop: 8 }}>
                <thead><tr><th>Loading {bench.vendors} vendors' certificates</th><th>Store calls</th><th>ms</th></tr></thead>
                <tbody>
                  <tr><td>One query per vendor</td><td>{bench.nPlusOne.calls}</td><td>{bench.nPlusOne.ms}</td></tr>
                  <tr><td>Batched</td><td>{bench.batched.calls}</td><td>{bench.batched.ms}</td></tr>
                </tbody>
              </table>
            </>
          )}
        </div>
        <p className="dim">TypeScript on Node, GraphQL, React, MongoDB-style store with an index; tests cover rules, tenant isolation, audit chain, index and batching.</p>
      </main>
    </>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
