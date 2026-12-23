import { useEffect, useState } from "react";
import { api } from "./api";
import { percent, type Audit, type Replay } from "./model";

export function ThresholdView() {
  const [category, setCategory] = useState("harassment");
  const [value, setValue] = useState(0.45);
  const [r, setR] = useState<Replay | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let current = true;
    api<Replay>(`/api/threshold?category=${category}&value=${value}`)
      .then((d) => { if (current) { setR(d); setError(""); } })
      .catch((e: Error) => current && setError(e.message));
    return () => { current = false; };
  }, [category, value]);

  return (
    <section className="panel">
      <h2>Before changing an automatic rule, see who it would hurt</h2>
      <p className="muted">Replays eight invented past cases per category, each already labelled harmful or genuine, through the same scorer the queue uses.</p>
      <div className="row">
        <label>Category{" "}
          <select value={category} onChange={(e) => setCategory(e.target.value)}>
            <option value="harassment">Harassment</option>
            <option value="spam">Spam and scams</option>
            <option value="child_safety">Child safety</option>
          </select>
        </label>
        <label className="slider">Act at a score of {percent(value)} or more
          <input type="range" aria-label="Threshold" min="0.05" max="1" step="0.05" value={value} onChange={(e) => setValue(Number(e.target.value))} />
        </label>
      </div>
      {error && <p className="error">{error}</p>}
      {r && (
        <>
          <dl className="stats">
            <div><dt>Players restricted</dt><dd>{r.restricted}</dd></div>
            <div className={r.wronglyRestricted ? "urgent" : ""}><dt>Genuine players restricted by mistake</dt><dd>{r.wronglyRestricted}</dd></div>
            <div><dt>Harm caught</dt><dd>{r.harmCaught}</dd></div>
            <div className={r.harmMissed ? "urgent" : ""}><dt>Harm missed</dt><dd>{r.harmMissed}</dd></div>
          </dl>
          <h3>Cases this threshold gets wrong</h3>
          <div className="scroll">
            <table>
              <thead><tr><th>Message</th><th>Score</th><th>Mistake</th></tr></thead>
              <tbody>
                {r.examples.map((e) => <tr key={e.text}><td>{e.text}</td><td>{percent(e.score)}</td><td>{e.harmful ? "Harm missed" : "Genuine player restricted"}</td></tr>)}
              </tbody>
            </table>
          </div>
          {r.examples.length === 0 && <p>None at this threshold.</p>}
        </>
      )}
    </section>
  );
}

export function AuditView() {
  const [a, setA] = useState<Audit | null>(null);
  useEffect(() => { api<Audit>("/api/audit").then(setA).catch(() => setA(null)); }, []);
  if (!a) return <section className="panel">Loading…</section>;

  return (
    <section className="panel">
      <h2>Audit log</h2>
      <p className={a.intact ? "yes" : "error"}>{a.intact ? "Log verified: every entry matches the hash of the one before it." : "Log check failed: an entry was changed."}</p>
      <div className="scroll">
        <table>
          <thead><tr><th>Time (UTC)</th><th>Who</th><th>What</th><th>Subject</th><th>Detail</th><th>Hash</th></tr></thead>
          <tbody>
            {a.events.map((e) => <tr key={e.hash}><td>{e.at.slice(11, 19)}</td><td>{e.actor}</td><td>{e.event}</td><td>{e.subject}</td><td>{e.detail}</td><td><code>{e.hash}</code></td></tr>)}
          </tbody>
        </table>
      </div>
    </section>
  );
}
