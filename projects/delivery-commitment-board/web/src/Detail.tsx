import { useState } from "react";
import { call } from "./api";
import { Board, canAnnounce, Commitment } from "./logic";

type Draft = { text: string; source: string; checked: string };

export function Detail({ item, onBoard }: { item: Commitment; onBoard: (b: Board) => void }) {
  const [week, setWeek] = useState(Math.max(item.week, item.due_week + 1));
  const [reason, setReason] = useState("");
  const [draft, setDraft] = useState<Draft | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const fail = (e: Error) => setError(e.message);

  return (
    <section className="panel detail">
      <h2>{item.title}</h2>
      <p>{item.outcome}. Owner: {item.owner}, {item.team}.</p>
      {item.original_due !== null && (
        <p>Moved from week {item.original_due} with {item.notice_weeks} weeks of notice
          {item.late_notice && <b> (late notice)</b>}. Reason: {item.reason}</p>
      )}
      <form className="row" onSubmit={(e) => {
        e.preventDefault();
        call<Board>(`/api/commitments/${item.id}/renegotiate`, { due_week: week, reason }).then(onBoard).catch(fail);
      }}>
        <label>New week <input type="number" min={1} max={26} value={week} onChange={(e) => setWeek(Number(e.target.value))} /></label>
        <label>Reason <input className="wide" value={reason} onChange={(e) => setReason(e.target.value)} /></label>
        <button disabled={reason.trim().length < 5}>Renegotiate date</button>
      </form>
      {canAnnounce(item) && (
        <button className="quiet" disabled={busy} onClick={() => {
          setBusy(true); setError("");
          call<Draft>(`/api/commitments/${item.id}/notice`, undefined, "POST").then(setDraft).catch(fail).finally(() => setBusy(false));
        }}>{busy ? "Drafting…" : "Draft notice with AI"}</button>
      )}
      {error && <p role="alert">{error}</p>}
      {draft && (
        <>
          <textarea readOnly rows={7} value={draft.text} aria-label="Notice draft" />
          <p><small>Written by {draft.source}. Check: {draft.checked}. Nothing is sent.</small></p>
        </>
      )}
    </section>
  );
}
