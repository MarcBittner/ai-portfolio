import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";

const SID = Math.random().toString(36).slice(2, 12);

type Row = Record<string, string>;
interface Verdict { ok: boolean; failures: string[] }
interface Proposal { spec: { row: string; fields: Record<string, { sel: string; attr?: string; scale?: number }> }; by: string; tier: string; label: string; verdict: Verdict; preview: Row[]; note: string }
interface Source {
  id: string; name: string; what: string; format: string; pageVersion: number; extractor: number; status: string
  signals: number; batches: number; sample: Row[]; failures: string[]; heldPages: number; proposal: Proposal | null
  spec: { row: string; fields: Record<string, { sel: string; attr?: string; scale?: number }> }; change: string
}
interface AuditRow { n: number; who: string; action: string; detail: string; hash: string }
interface State { sources: Source[]; audit: AuditRow[] }

async function call(path: string, source?: string): Promise<State> {
  const r = await fetch(path, {
    method: source ? "POST" : "GET",
    headers: { "content-type": "application/json", "x-session": SID },
    body: source ? JSON.stringify({ source }) : undefined,
  });
  const j = await r.json().catch(() => ({ error: `server error ${r.status}` }));
  if (!r.ok) throw new Error(j.error ?? `server error ${r.status}`);
  return j as State;
}

const specText = (s: Source["spec"]): string =>
  `${s.row}\n` + Object.entries(s.fields).map(([k, f]) => `  ${k}: ${f.sel}${f.attr ? `@${f.attr}` : ""}${f.scale ? ` x${f.scale}` : ""}`).join("\n");

const colour: Record<string, string> = { healthy: "ok", held: "bad", proposed: "warn" };

function App() {
  const [st, setSt] = useState<State | null>(null);
  const [busy, setBusy] = useState("");
  const [err, setErr] = useState("");
  useEffect(() => {
    call("/api/state").then(setSt).catch((e) => setErr(String(e.message)));
  }, []);
  const act = async (path: string, id: string) => {
    setBusy(path + id);
    setErr("");
    try {
      setSt(await call(path, id));
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setBusy("");
    }
  };
  if (!st) return <main>{err || "Loading"}</main>;
  const total = st.sources.reduce((n, s) => n + s.signals, 0);
  return (
    <>
      <header>
        <b>Fraud signal collectors</b>
        <span>Four sources feed a fraud-detection pipeline. When a source changes, a repair agent proposes a fix, the contract judges it, a person approves it, held pages are replayed.</span>
      </header>
      <main>
        <div className="card">
          <h2>Try it in about three minutes</h2>
          <p className="hint">1. Press "Change source" on any card (the source redesigns overnight). 2. Press "Collect": the batch is held, nothing bad reaches the signals table. 3. Press "Investigate": the agent proposes a repair. 4. Press "Approve": held pages are replayed. Start with the price API for a failure that looks fine at first glance.</p>
          <div className="big"><div><b>{total}</b>signals stored</div><div><b>{st.sources.filter((s) => s.status === "healthy").length}/{st.sources.length}</b>sources healthy</div><div><b>{st.audit.length}</b>audit entries</div></div>
          {err && <div className="note bad">{err}</div>}
        </div>
        {st.sources.map((s) => (
          <div className="card" key={s.id} id={s.id}>
            <h2>{s.name} <span className={`b ${colour[s.status]}`}>{s.status}</span></h2>
            <p className="hint">{s.what}. Page layout v{s.pageVersion}, extractor v{s.extractor}, {s.format.toUpperCase()}. {s.signals} signals in {s.batches} batches.</p>
            <button disabled={!!busy || s.pageVersion === 2} onClick={() => act("/api/change", s.id)}>Change source</button>
            <button disabled={!!busy} onClick={() => act("/api/collect", s.id)}>Collect</button>
            <button disabled={!!busy || s.heldPages === 0} onClick={() => act("/api/investigate", s.id)}>{busy === "/api/investigate" + s.id ? "Investigating" : "Investigate"}</button>
            <button disabled={!!busy || !s.proposal?.verdict.ok} onClick={() => act("/api/approve", s.id)}>Approve repair</button>
            <button disabled={!!busy || !s.proposal} onClick={() => act("/api/reject", s.id)}>Reject</button>
            {s.pageVersion === 2 && s.status === "healthy" && s.extractor === 1 && <p className="hint">Source changed: collect to see what happens.</p>}
            {s.pageVersion === 1 && <p className="hint">Overnight change: {s.change}</p>}
            {s.failures.length > 0 && <div className="note"><b className="bad">Held by the contract</b><ul>{s.failures.map((f) => <li key={f}>{f}</li>)}</ul><span className="dim">{s.heldPages} raw page(s) saved for replay.</span></div>}
            {s.proposal && (
              <div className="note">
                <b>Proposed repair</b> by {s.proposal.by} <span className="label">({s.proposal.label || s.proposal.tier})</span>
                <p className="hint">{s.proposal.note}</p>
                <pre>{specText(s.proposal.spec)}</pre>
                <div className={s.proposal.verdict.ok ? "ok" : "bad"}>{s.proposal.verdict.ok ? "Contract passed on the new page." : `Contract failed: ${s.proposal.verdict.failures.join("; ")}`}</div>
                <div className="scroll"><table><tbody>{s.proposal.preview.map((r, i) => <tr key={i}>{Object.values(r).map((v, j) => <td key={j}>{v}</td>)}</tr>)}</tbody></table></div>
              </div>
            )}
            <details><summary className="dim">Active extractor and latest stored rows</summary><pre>{specText(s.spec)}</pre><div className="scroll"><table><tbody>{s.sample.map((r, i) => <tr key={i}>{Object.values(r).map((v, j) => <td key={j}>{v}</td>)}</tr>)}</tbody></table></div></details>
          </div>
        ))}
        <div className="card">
          <h2>Audit log (hash chained)</h2>
          <div className="scroll"><table><thead><tr><th>#</th><th>Who</th><th>Action</th><th>Detail</th><th>Hash</th></tr></thead><tbody>
            {st.audit.map((a) => <tr key={a.n}><td>{a.n}</td><td>{a.who}</td><td>{a.action}</td><td>{a.detail}</td><td className="dim">{a.hash}</td></tr>)}
          </tbody></table></div>
        </div>
        <p className="stack">TypeScript on Node 22, Postgres (PGlite), React. The page layouts are simulated in this process: no real site is scraped.</p>
      </main>
    </>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
