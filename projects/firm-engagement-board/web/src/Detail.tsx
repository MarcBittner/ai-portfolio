import { useState } from "react";
import { call } from "./api";
import type { Draft, Engagement, Staff } from "./types";
import { blocked, missing, money, nextTask } from "./view";

export function Detail({ engagement: e, staff, onChange }: { engagement: Engagement; staff: Staff[]; onChange: () => Promise<void> }) {
  const [draft, setDraft] = useState<Draft>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [hours, setHours] = useState("1");
  const [who, setWho] = useState(e.owner_id);
  const next = nextTask(e);

  async function run(action: () => Promise<unknown>) {
    setBusy(true);
    setError("");
    try {
      await action();
      await onChange();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="panel" aria-label="Engagement">
      <h2>{e.client}: {e.service}</h2>
      <p><span className={`badge ${e.risk}`}>{e.risk === "ok" ? "on track" : e.risk}</span> {e.reason}</p>
      {error && <p role="alert">{error}</p>}
      <div className="grid">
        <div>
          <h3>Tasks</h3>
          <ul>
            {e.tasks.map((t) => (
              <li key={t.id}>
                <span className={t.done ? "done" : ""}>{t.title} ({t.estimate_hours} h)</span>
                {t.id === next?.id && (
                  <button disabled={busy || blocked(e)} onClick={() => run(() => call(`/api/tasks/${t.id}/complete`, undefined, "POST"))}>
                    {blocked(e) ? "Needs documents" : "Complete"}
                  </button>
                )}
              </li>
            ))}
          </ul>
        </div>
        <div>
          <h3>Client documents</h3>
          <ul>
            {e.documents.map((d) => (
              <li key={d.id}>
                <span>{d.name}</span>
                {d.received ? <em>received</em> : (
                  <button disabled={busy} onClick={() => run(async () => { await call(`/api/documents/${d.id}/received`, undefined, "POST"); setDraft(undefined); })}>
                    Mark received
                  </button>
                )}
              </li>
            ))}
          </ul>
          {missing(e).length > 0 && (
            <button disabled={busy} onClick={() => run(async () => setDraft(await call<Draft>(`/api/engagements/${e.id}/follow-up`, undefined, "POST")))}>
              {busy ? "Working…" : "Draft follow-up with AI"}
            </button>
          )}
          {draft && (
            <div className="draft">
              <textarea rows={11} value={draft.text} onChange={(ev) => setDraft({ ...draft, text: ev.target.value })} />
              <small>Written by: {draft.source}. Check: {draft.checked}. Nothing is sent; a person reviews it first.</small>
            </div>
          )}
        </div>
        <div>
          <h3>Time and billing</h3>
          <p>{e.hours_logged} h logged · <b>{money(e.unbilled)}</b> unbilled</p>
          <form onSubmit={(ev) => { ev.preventDefault(); run(() => call(`/api/engagements/${e.id}/time`, { staff_id: who, hours: Number(hours) })); }}>
            <select aria-label="Staff" value={who} onChange={(ev) => setWho(Number(ev.target.value))}>
              {staff.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
            </select>
            <input aria-label="Hours" type="number" min="0.25" max="24" step="0.25" value={hours} onChange={(ev) => setHours(ev.target.value)} />
            <button disabled={busy}>Log time</button>
          </form>
        </div>
      </div>
    </section>
  );
}
