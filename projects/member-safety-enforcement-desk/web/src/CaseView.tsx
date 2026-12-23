import { useCallback, useEffect, useState } from "react";
import { api } from "./api";
import { ACTIONS, AGE, percent, type CaseDetail, type Member } from "./model";

export function CaseView({ id, role, onChange }: { id: number; role: string; onChange: () => void }) {
  const [c, setCase] = useState<CaseDetail | null>(null);
  const [action, setAction] = useState("warn");
  const [note, setNote] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState<{ text: string; source: string } | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(() => api<CaseDetail>(`/api/cases/${id}`).then(setCase), [id]);
  useEffect(() => { load().catch((e: Error) => setError(e.message)); }, [load]);

  const send = async (path: string, body: unknown) => {
    setError("");
    setNotice(null);
    try {
      await api(path, body);
      setNote("");
      await load();
      onChange();
    } catch (e) {
      setError((e as Error).message);
    }
  };

  const draft = async () => {
    setBusy(true);
    setError("");
    try {
      setNotice(await api(`/api/cases/${id}/notice`, {}));
    } catch (e) {
      setError((e as Error).message);
    }
    setBusy(false);
  };

  if (!c) return <section className="case">{error || "Loading the case…"}</section>;

  return (
    <section className="case">
      <h2>{c.categoryLabel} #{c.id}: {c.handle}</h2>

      {c.messages.length > 0 && <ul className="chat">{c.messages.map((m) => <li key={m}>{m}</li>)}</ul>}

      <h3>Why it was flagged: {percent(c.score)}</h3>
      <ul className="reasons">{c.reasons.map((r) => <li key={r.text}><span>{r.text}</span><b>{percent(r.weight)}</b></li>)}</ul>
      {c.reasons.length === 0 && <p className="muted">No signal fired. A member reported it, so a person still reads it.</p>}

      <h3>Decision</h3>
      {c.status === "open" ? (
        <div className="decide">
          <label>Action
            <select value={action} onChange={(e) => setAction(e.target.value)}>
              {Object.entries(ACTIONS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
            </select>
          </label>
          <label>Reason for the next reviewer
            <input value={note} maxLength={300} onChange={(e) => setNote(e.target.value)} />
          </label>
          <button onClick={() => send(`/api/cases/${id}/decision`, { action, role, note })}>Record decision</button>
        </div>
      ) : (
        <div>
          <p>Closed: <b>{c.outcome}</b>.</p>
          <button className="quiet" onClick={draft} disabled={busy}>{busy ? "Drafting…" : "Draft notice to member"}</button>
          {notice && <blockquote>{notice.text}<footer>{notice.source}. Nothing is sent.</footer></blockquote>}
        </div>
      )}
      {c.enforcements.map((e) => (
        <div className="enforcement" key={e.id}>
          <span>{ACTIONS[e.action]} · {e.source === "automatic" ? "set automatically" : `by ${e.source}`} · {!e.active ? "reversed" : e.confirmed ? "in force" : "waiting for a person"}</span>
          {e.active === 1 && <button className="quiet" onClick={() => send(`/api/enforcements/${e.id}/reverse`, { role, note })}>Reverse</button>}
        </div>
      ))}
      {c.status === "closed" && c.enforcements.some((e) => e.active) && (
        <label>Reason for reversing
          <input value={note} maxLength={300} onChange={(e) => setNote(e.target.value)} />
        </label>
      )}
      {error && <p className="error" role="alert">{error}</p>}

      <MemberPanel member={c.member} onAge={(result) => send(`/api/members/${c.member.id}/age-check`, { result })} onDelete={() => send(`/api/members/${c.member.id}/deletion`, {})} />

      <h3>Case history</h3>
      <ol className="history">{c.history.map((h, i) => <li key={i}><b>{h.actor}</b> {h.event}: {h.detail}</li>)}</ol>
    </section>
  );
}

function MemberPanel({ member, onAge, onDelete }: { member: Member; onAge: (result: string) => void; onDelete: () => void }) {
  return (
    <>
      <h3>What {member.handle} can do now</h3>
      <p className="muted">
        {AGE[member.age]} ({member.ageChecked ? "age checked" : "self-declared"}) · trust level {member.tier} · {member.accountDays} days, {member.games} games.
        Web, iOS and Android ask the server for this list.
      </p>
      <div className="scroll">
        <table>
          <tbody>
            {member.permissions.map((p) => (
              <tr key={p.feature}><td>{p.label}</td><td className={p.allowed ? "yes" : "no"}>{p.allowed ? "Allowed" : p.why}</td></tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="row">
        <span>Simulate an age check result:</span>
        {(["child", "teen", "adult"] as const).map((a) => <button key={a} className="quiet" onClick={() => onAge(a)}>{AGE[a]}</button>)}
      </p>

      <h3>Account deletion request</h3>
      <div className="scroll">
        <table>
          <tbody>
            {member.deletion.plan.map((s) => (
              <tr key={s.store}><td>{s.store}</td><td><span className={`tag ${s.step}`}>{s.step}</span></td><td>{s.why}</td></tr>
            ))}
          </tbody>
        </table>
      </div>
      {member.deletion.requested
        ? <p className="muted">Deletion requested. Held items follow the case.</p>
        : <button className="quiet" onClick={onDelete}>Request deletion</button>}
    </>
  );
}
