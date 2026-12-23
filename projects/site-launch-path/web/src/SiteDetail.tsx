import { useState } from "react";
import { call } from "./api";
import type { Site, Task, Update } from "./types";
import { addDays, slip, state, update } from "./view";

interface Props {
  site: Site;
  today: string;
  stages: string[];
  onChange: (site: Site) => void;
}

export function SiteDetail({ site, today, stages, onChange }: Props) {
  const outside = site.tasks.filter((t) => t.source);
  const [key, setKey] = useState("zoning");
  const [status, setStatus] = useState<Update["status"]>("delayed");
  const [days, setDays] = useState(41);
  const [sent, setSent] = useState<Update>();
  const [result, setResult] = useState("");
  const [error, setError] = useState("");
  const [overriding, setOverriding] = useState<number>();
  const [reason, setReason] = useState("");

  async function run(action: () => Promise<void>) {
    setError("");
    try {
      await action();
    } catch (e) {
      setError((e as Error).message);
    }
  }

  const send = (u: Update) => run(async () => {
    const r = await call<{ outcome: string; message: string; site: Site }>("/api/updates", u);
    setSent(u);
    setResult(`${r.outcome}: ${r.message} Forecast is now ${r.site.forecast}, ${slip(r.site.days_late)}.`);
    onChange(r.site);
  });

  const complete = (t: Task) => run(async () => onChange(await call<Site>(`/api/tasks/${t.id}/complete`, undefined, "POST")));
  const override = (t: Task) => run(async () => {
    onChange(await call<Site>(`/api/tasks/${t.id}/override`, { reason }));
    setOverriding(undefined);
    setReason("");
  });

  return (
    <section className="detail">
      <h2>{site.code} {site.name}</h2>
      <p className="why">
        Live <b>{site.forecast}</b>, <span className={`badge ${site.risk}`}>{slip(site.days_late)}</span> against {site.target}.
        {site.chain.length > 0 && <> The date is set by: {site.chain.join(" → ")}.</>}
      </p>

      <div className="panel">
        <h3>Update from an outside system</h3>
        <div className="form">
          <label>About
            <select value={key} onChange={(e) => setKey(e.target.value)}>
              {outside.map((t) => <option key={t.key} value={t.key}>{t.title} ({t.source})</option>)}
            </select>
          </label>
          <label>Says
            <select value={status} onChange={(e) => setStatus(e.target.value as Update["status"])}>
              <option value="delayed">delayed</option>
              <option value="approved">approved</option>
              <option value="rejected">rejected</option>
            </select>
          </label>
          {status === "delayed" && (
            <label>Days from today
              <input type="number" min={0} max={1000} value={days} onChange={(e) => setDays(Number(e.target.value))} />
            </label>
          )}
          <button onClick={() => send(update(site.code, outside.find((t) => t.key === key)!, status, addDays(today, days), Date.now()))}>Send update</button>
          <button className="quiet" disabled={!sent} onClick={() => sent && send(sent)}>Send the same update again</button>
        </div>
        {result && <p role="status">{result}</p>}
      </div>

      {error && <p role="alert">{error}</p>}
      <div className="stages">
        {stages.map((stage) => (
          <div key={stage} className="stage">
            <h3>{stage}</h3>
            {site.tasks.filter((t) => t.stage === stage).map((t) => (
              <article key={t.key} className={`task ${t.done ? "done" : ""} ${t.blocked ? "blocked" : ""} ${t.critical ? "critical" : ""}`}>
                <b>{t.title}</b>
                <span>{t.team} · {state(t)}</span>
                {t.critical && <em>sets the date</em>}
                {!t.done && t.waiting_on.length > 0 && <small>After: {t.waiting_on.join(", ")}</small>}
                {!t.done && (
                  <div className="actions">
                    {!t.source && <button onClick={() => complete(t)}>Complete</button>}
                    <button className="link" onClick={() => setOverriding(overriding === t.id ? undefined : t.id)}>Override</button>
                  </div>
                )}
                {overriding === t.id && (
                  <div className="actions">
                    <input aria-label="Reason for override" placeholder="Reason (10+ characters)" value={reason} onChange={(e) => setReason(e.target.value)} />
                    <button disabled={reason.trim().length < 10} onClick={() => override(t)}>Mark done</button>
                  </div>
                )}
              </article>
            ))}
          </div>
        ))}
      </div>

      <div className="panel">
        <h3>History <small>{site.audit_intact ? "hash chain checked, unbroken" : "hash chain broken"}</small></h3>
        <div className="scroll">
          <table>
            <thead><tr><th>Who</th><th>What happened</th><th>Entry hash</th></tr></thead>
            <tbody>
              {site.audit.map((a) => <tr key={a.id}><td>{a.actor}</td><td>{a.action}</td><td><code>{a.hash}</code></td></tr>)}
            </tbody>
          </table>
        </div>
      </div>
    </section>
  );
}
