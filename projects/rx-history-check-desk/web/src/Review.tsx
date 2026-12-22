import { useState } from "react";
import { call } from "./api";
import type { Detail, Draft } from "./types";
import { flaggedFills, LEVEL, supported } from "./view";

export function Review({ detail, onChange }: { detail: Detail; onChange: (d: Detail) => void }) {
  const { rx, check, fills, audit } = detail;
  const [draft, setDraft] = useState<Draft | null>(null);
  const [reason, setReason] = useState("");
  const [error, setError] = useState("");
  const flagged = flaggedFills(check.findings);
  const bad = draft?.sentences.filter((s) => !s.ok).length ?? 0;
  const waiting = rx.status === "waiting";

  const run = async (work: () => Promise<void>) => {
    setError("");
    try { await work(); } catch (e) { setError((e as Error).message); }
  };
  const make = (plant_error: boolean) =>
    run(async () => setDraft(await call<Draft>(`/api/prescriptions/${rx.id}/draft`, { plant_error })));
  const decide = (action: "released" | "held") => run(async () => {
    onChange(await call<Detail>(`/api/prescriptions/${rx.id}/decision`,
      { action, reason, note: supported(draft?.sentences ?? []) }));
  });

  return (
    <section aria-label="Prescription review" className="review">
      <div className="card">
        <h2>{rx.patient}</h2>
        <p>Born {rx.born}. New prescription: <b>{rx.drug} {rx.strength_mg} mg</b>, quantity {rx.quantity},{" "}
          {rx.days_supply} days, from {rx.prescriber}.</p>
        <p><span className={`badge ${check.status}`}>{LEVEL[check.status]}</span>{" "}
          Daily opioid dose if filled: <b>{check.mme} MME</b></p>
        <ul className="findings">
          {check.findings.map((f) => (
            <li key={f.code} className={f.level}>{f.text} {f.fills.length > 0 && <small>Records {f.fills.map((n) => `F${n}`).join(", ")}</small>}</li>
          ))}
        </ul>
      </div>

      <div className="card">
        <h3>Fill history, VA and state monitoring program</h3>
        <div className="scroll" tabIndex={0} role="region" aria-label="Fill history table">
          <table>
            <thead><tr><th>Record</th><th>Filled</th><th>Drug</th><th>Qty / days</th><th>Prescriber</th>
              <th>Pharmacy</th><th>Source</th></tr></thead>
            <tbody>
              {fills.map((f) => (
                <tr key={f.id} className={flagged.has(f.id) ? "flagged" : ""}>
                  <td>F{f.id}{flagged.has(f.id) && <span className="sr"> (used by a finding)</span>}</td>
                  <td>{f.filled}</td><td>{f.drug} {f.strength_mg} mg</td><td>{f.quantity} / {f.days_supply}</td>
                  <td>{f.prescriber}</td><td>{f.pharmacy}</td><td>{f.source}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="card">
        <h3>Chart note</h3>
        <p>Each sentence is checked against the records before it can be saved.</p>
        <div className="row">
          <button onClick={() => make(false)}>Draft chart note</button>
          <button className="ghost" onClick={() => make(true)}>Draft with a planted error</button>
        </div>
        {draft && (
          <div aria-live="polite">
            <p><small>{draft.source}. {bad ? `${bad} sentence refused. It will not be saved.` : "All sentences are supported."}</small></p>
            <ul className="sentences">
              {draft.sentences.map((s, i) => (
                <li key={i} className={s.ok ? "ok" : "refused"}>
                  <b>{s.ok ? "Supported" : "Refused"}:</b> {s.text} <small>[{s.cites.join(", ")}]</small>
                  {s.problem && <div>{s.problem}</div>}
                </li>
              ))}
            </ul>
            <details><summary>What the drafter was given (no name or birth date)</summary>
              <pre>{JSON.stringify(draft.sent, null, 1)}</pre></details>
          </div>
        )}
      </div>

      <div className="card">
        <h3>Pharmacist decision</h3>
        {waiting ? (
          <>
            <label htmlFor="reason">Reason (required to hold, or to release a high risk prescription)</label>
            <textarea id="reason" rows={2} value={reason} maxLength={300} onChange={(e) => setReason(e.target.value)} />
            <div className="row">
              <button onClick={() => decide("held")}>Hold and call prescriber</button>
              <button className="ghost" onClick={() => decide("released")}>Release to dispense</button>
            </div>
          </>
        ) : <p>This prescription was <b>{rx.status}</b>.</p>}
        {error && <p role="alert">{error}</p>}
        <h4>Audit log</h4>
        {audit.length === 0 ? <p>No entries yet.</p> : (
          <ul>{audit.map((a, i) => <li key={i}><b>{a.action}</b> {new Date(a.at).toLocaleString()}: {a.detail}</li>)}</ul>
        )}
      </div>
    </section>
  );
}
