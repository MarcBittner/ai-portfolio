import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import "./style.css";

async function api(path: string, body?: unknown) {
  const res = await fetch(path, body ? { method: "POST", body: JSON.stringify(body) } : undefined);
  return { ok: res.ok, data: await res.json() };
}

const cls = (v: string) => v.split(" ")[0];

function App() {
  const [overview, setOverview] = useState<any>(null);
  const [id, setId] = useState("PR-412");
  const [result, setResult] = useState<any>(null);
  const [waivers, setWaivers] = useState<any[]>([]);
  const [note, setNote] = useState("");
  const [status, setStatus] = useState<{ ok: boolean; lines: string[] } | null>(null);
  const [pasted, setPasted] = useState<{ path: string; code: string } | null>(null);
  const [draft, setDraft] = useState({ path: "infra/iam.tf", code: 'actions = ["*"]' });

  const target = pasted ?? { changeId: id };

  useEffect(() => { api("/api/overview").then((r) => setOverview(r.data)); }, []);
  useEffect(() => {
    api("/api/review", { ...target, waivers }).then((r) => {
      setResult(r.data); setNote(r.data.note); setStatus(null);
    });
  }, [id, waivers, pasted]);

  if (!overview || !result) return <main>Loading…</main>;

  return (
    <main>
      <h1>Platform review and coaching desk</h1>
      <p>For the lead of a platform team behind a donation platform. Hold one written standard over Terraform, Kubernetes, CI and Laravel changes, turn each review into feedback an engineer can act on, and aim the roadmap at what keeps breaking. All data is made up; the checks are rules in code, no model.</p>

      <section>
        <h2>1. Review queue</h2>
        <div className="row">
          {overview.changes.map((c: any) => (
            <button key={c.id} className={!pasted && c.id === id ? "on" : ""} onClick={() => { setPasted(null); setId(c.id); }}>
              {c.id} · {c.author}
            </button>
          ))}
        </div>
        <h2 style={{ marginTop: 12 }}>{result.change.title} <span className={cls(result.verdict)} data-testid="verdict">{result.verdict}</span></h2>
        <code>{result.change.path}</code>
        <pre>{result.change.code.split("\n").map((l: string, i: number) => {
          const hit = result.findings.some((f: any) => f.line === i + 1 && !f.waived);
          return <span key={i} className={hit ? "hit" : ""}>{String(i + 1).padStart(3)}  {l}{hit ? "" : "\n"}</span>;
        })}</pre>
        {result.findings.length === 0 && <p className="ok">Meets the standard.</p>}
        {result.findings.map((f: any) => (
          <Finding key={result.change.id + f.ruleId} f={f} changeId={result.change.id} owner={result.change.author}
            onWaive={(w) => setWaivers((all) => [...all, w])} />
        ))}
        <details>
          <summary>Review your own snippet</summary>
          <label>File path (decides which rules apply)<input value={draft.path} onChange={(e) => setDraft({ ...draft, path: e.target.value })} /></label>
          <label>Added lines<textarea rows={5} value={draft.code} onChange={(e) => setDraft({ ...draft, code: e.target.value })} /></label>
          <button onClick={() => draft.code.trim() && setPasted({ ...draft })}>Review snippet</button>
        </details>
      </section>

      <section>
        <h2>2. Coaching note to {result.change.author}</h2>
        <textarea rows={14} value={note} onChange={(e) => { setNote(e.target.value); setStatus(null); }} data-testid="note" />
        <div className="row">
          <button onClick={async () => {
            const r = await api("/api/send", { ...target, waivers, note });
            setStatus(r.ok ? { ok: true, lines: [`Accepted for ${r.data.to}. (Demo: nothing is sent.)`] } : { ok: false, lines: r.data.problems });
          }}>Send note</button>
          <button onClick={() => { setNote("This is sloppy. Please be more careful with infrastructure."); setStatus(null); }}>Try a vague note</button>
        </div>
        {status && <ul className={status.ok ? "ok" : "bad"} data-testid="status">{status.lines.map((l) => <li key={l}>{l}</li>)}</ul>}
      </section>

      <section>
        <h2>3. Platform health and next quarter</h2>
        <div style={{ overflowX: "auto", maxWidth: "100%" }}><table><thead><tr><th>Signal</th><th>Now</th><th>Target</th></tr></thead><tbody>
          {overview.signals.map((s: any) => {
            const met = s.higherIsBetter ? s.now >= s.target : s.now <= s.target;
            return <tr key={s.name}><td>{s.name}</td><td className={met ? "ok" : "bad"}>{s.now}</td><td>{s.target}</td></tr>;
          })}
        </tbody></table></div>
        <h2 style={{ marginTop: 16 }}>Roadmap, ranked by (3 × incidents + review findings) ÷ weeks</h2>
        <div style={{ overflowX: "auto", maxWidth: "100%" }}><table><thead><tr><th>Initiative</th><th>Incidents</th><th>Findings</th><th>Weeks</th><th>Score</th></tr></thead><tbody>
          {overview.roadmap.map((r: any) => <tr key={r.name}><td>{r.name}</td><td>{r.incidents}</td><td>{r.findings}</td><td>{r.weeks}</td><td>{r.score}</td></tr>)}
        </tbody></table></div>
      </section>

      <section>
        <h2>4. Team growth</h2>
        <div style={{ overflowX: "auto", maxWidth: "100%" }}><table><thead><tr><th>Engineer</th><th>Goal</th><th>Recurring themes in their changes</th></tr></thead><tbody>
          {overview.team.map((p: any) => <tr key={p.name}><td>{p.name}<br /><small>{p.level}</small></td><td>{p.goal}</td><td>{p.themes.map(([t, n]: [string, number]) => `${t} (${n})`).join(", ") || "none"}</td></tr>)}
        </tbody></table></div>
      </section>

      <section>
        <h2>5. The written standard</h2>
        <div style={{ overflowX: "auto", maxWidth: "100%" }}><table><thead><tr><th>Rule</th><th>Requirement</th><th>Level</th><th>Waiver</th></tr></thead><tbody>
          {overview.standard.map((r: any) => <tr key={r.id}><td>{r.id}</td><td>{r.title}. {r.fix}</td><td className={r.severity}>{r.severity}</td><td>{r.waivable ? "dated, owned" : "never"}</td></tr>)}
        </tbody></table></div>
      </section>
    </main>
  );
}

function Finding({ f, changeId, owner, onWaive }: { f: any; changeId: string; owner: string; onWaive: (w: any) => void }) {
  const [reason, setReason] = useState("");
  const [days, setDays] = useState(14);
  const [error, setError] = useState("");
  return (
    <div className="finding">
      <div><span className={f.severity}>{f.severity}</span> {f.ruleId} · line {f.line} · <b>{f.title}</b></div>
      <div>{f.impact} <i>{f.fix}</i></div>
      {f.waived ? <div className="Changes">Waived {f.waived.days} days, owner {f.waived.owner}: {f.waived.reason}</div> : (
        <details>
          <summary>{owner} asks for an exception</summary>
          <input placeholder="Why it cannot be fixed in this change" value={reason} onChange={(e) => setReason(e.target.value)} />
          <div className="row">
            <label>Expires in <input type="number" style={{ width: 70 }} value={days} onChange={(e) => setDays(Number(e.target.value))} /> days</label>
            <button onClick={async () => {
              const waiver = { ruleId: f.ruleId, changeId, reason, owner, days };
              const r = await api("/api/waiver", { waiver });
              if (r.ok) onWaive(waiver); else setError(r.data.error);
            }}>Grant waiver</button>
          </div>
          {error && <div className="bad">{error}</div>}
        </details>
      )}
    </div>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
