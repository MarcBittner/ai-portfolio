import { useCallback, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";

interface Summary { id: string; witness: string; case_name: string; days_left: number; certified: boolean }
interface Line { page: number; line: number; speaker: string; body: string }
interface Erratum { id: number; page: number; line: number; original: string; replacement: string; kind: "typo" | "substantive"; reason: string | null; status: "pending" | "accepted" | "rejected" }
interface View {
  transcript: { id: string; case_name: string; witness: string; read_deadline: string; certified_at: string | null; days_left: number };
  lines: Line[]; errata: Erratum[]; audit: { at: string; event: string; detail: string }[];
}

async function call<T>(url: string, body?: unknown): Promise<T> {
  const r = await fetch(url, body === undefined ? undefined : { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  const j = await r.json();
  if (!r.ok) throw new Error(j.error ?? "Request failed");
  return j as T;
}

function App() {
  const [list, setList] = useState<Summary[]>([]);
  const [id, setId] = useState("okafor");
  const [view, setView] = useState<View | null>(null);
  const [pick, setPick] = useState<Line | null>(null);
  const [text, setText] = useState("");
  const [reason, setReason] = useState("");
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async (which: string) => {
    setList(await call<Summary[]>("/api/transcripts"));
    setView(await call<View>(`/api/transcripts/${which}`));
  }, []);
  useEffect(() => { load(id).catch((e) => setMsg({ ok: false, text: String(e.message) })); }, [id, load]);

  const run = async (fn: () => Promise<string>) => {
    setBusy(true);
    try {
      const ok = await fn();
      setMsg({ ok: true, text: ok });
      await load(id);
    } catch (e) {
      setMsg({ ok: false, text: (e as Error).message });
    } finally {
      setBusy(false);
    }
  };

  const choose = (l: Line) => { setPick(l); setText(l.body); setReason(""); setMsg(null); };
  const submit = () => run(async () => {
    const r = await call<{ kind: string; why: string }>(`/api/transcripts/${id}/errata`, { page: pick!.page, line: pick!.line, replacement: text, reason });
    setPick(null);
    return `Filed as ${r.kind}: ${r.why}.`;
  });
  const decide = (e: Erratum, d: "accept" | "reject") => run(async () => { await call(`/api/errata/${e.id}/decision`, { decision: d }); return `Change at ${e.page}:${e.line} ${d}ed.`; });
  const certify = () => run(async () => { await call(`/api/transcripts/${id}/certify`, {}); return "Certified. The transcript is now locked."; });
  const reset = () => run(async () => { await call("/api/reset", {}); setPick(null); return "Reset to the starting data."; });

  if (!view) return <header><h1>Loading…</h1></header>;
  const t = view.transcript;
  const accepted = (l: Line) => view.errata.find((e) => e.page === l.page && e.line === l.line && e.status === "accepted");
  const pending = (l: Line) => view.errata.find((e) => e.page === l.page && e.line === l.line && e.status === "pending");

  return (
    <>
      <header>
        <h1>Deposition errata desk</h1>
        <p>After a deposition the witness reads the transcript and may ask for corrections. Each one is filed against a page and line, classed as a typo or a substantive change, decided by the attorney, and the original wording is never overwritten. Certifying locks the record.</p>
      </header>
      <main>
        <section>
          <div className="tabs">
            {list.map((s) => (
              <button key={s.id} className={s.id === id ? "on" : ""} onClick={() => { setId(s.id); setPick(null); setMsg(null); }}>
                {s.witness}
                <small>{s.certified ? "certified" : s.days_left >= 0 ? `${s.days_left} days left to review` : `window closed ${-s.days_left} days ago`}</small>
              </button>
            ))}
            <button onClick={reset} disabled={busy}>Reset demo data</button>
          </div>
          <div className="card">
            <h2>{t.case_name}: deposition of {t.witness} {t.certified_at ? <span className="pill ok">certified</span> : t.days_left < 0 ? <span className="pill bad">window closed</span> : <span className="pill warn">open for review until {t.read_deadline}</span>}</h2>
            <table className="tx"><tbody>
              {view.lines.map((l) => {
                const a = accepted(l); const p = pending(l);
                return (
                  <tr key={`${l.page}-${l.line}`} className={pick && pick.page === l.page && pick.line === l.line ? "pick" : ""} onClick={() => choose(l)}>
                    <td className="n">{l.page}:{l.line}</td><td className="s">{l.speaker}</td>
                    <td>{a ? <><del>{l.body}</del><ins>{a.replacement}</ins></> : l.body}{p && <> <span className="pill warn">change waiting</span></>}</td>
                  </tr>
                );
              })}
            </tbody></table>
            <p className="note">Click a line to ask for a change.</p>
          </div>
          <div className="card">
            <h2>Audit trail</h2>
            <ul className="audit">{view.audit.length ? view.audit.map((a, i) => <li key={i}>{a.event}: {a.detail}</li>) : <li>nothing yet</li>}</ul>
          </div>
        </section>
        <aside>
          <div className="card">
            <h2>Witness: ask for a change</h2>
            {pick ? (
              <>
                <div className="note">Page {pick.page}, line {pick.line}</div>
                <label htmlFor="new">New wording</label>
                <input id="new" type="text" value={text} onChange={(e) => setText(e.target.value)} />
                <label htmlFor="why">Reason (required for anything that changes meaning)</label>
                <textarea id="why" value={reason} onChange={(e) => setReason(e.target.value)} />
                <div className="row"><button className="main" onClick={submit} disabled={busy}>File this change</button></div>
              </>
            ) : <p className="note">Pick a line in the transcript.</p>}
            {msg && <div className={msg.ok ? "good" : "error"} role="status">{msg.text}</div>}
          </div>
          <div className="card">
            <h2>Attorney: decide</h2>
            {view.errata.length === 0 && <p className="note">No changes filed.</p>}
            {view.errata.map((e) => (
              <div className="er" key={e.id}>
                <div><b>{e.page}:{e.line}</b> <span className={`pill ${e.kind === "typo" ? "ok" : "warn"}`}>{e.kind}</span> <span className={`pill ${e.status === "accepted" ? "ok" : e.status === "rejected" ? "bad" : "warn"}`}>{e.status}</span></div>
                <div className="note"><del>{e.original}</del><br /><ins style={{ marginLeft: 0 }}>{e.replacement}</ins></div>
                {e.reason && <div className="note">Reason: {e.reason}</div>}
                {e.status === "pending" && <div className="row"><button className="main" onClick={() => decide(e, "accept")} disabled={busy}>Accept</button><button onClick={() => decide(e, "reject")} disabled={busy}>Reject</button></div>}
              </div>
            ))}
            <div className="row"><button className="main" onClick={certify} disabled={busy || !!t.certified_at}>Certify transcript</button></div>
          </div>
        </aside>
      </main>
    </>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
