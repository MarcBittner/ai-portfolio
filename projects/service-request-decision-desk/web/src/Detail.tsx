import { useState } from "react";
import { call, type Request } from "./api";

export default function Detail({ r, onChange, onError }: { r: Request; onChange: () => Promise<void>; onError: (m: string) => void }) {
  const [reason, setReason] = useState("");
  const [source, setSource] = useState("");
  const [busy, setBusy] = useState(false);
  const open = r.status === "open";

  async function act(path: string, body: unknown = {}) {
    setBusy(true);
    onError("");
    try {
      const out = await call<{ source?: string }>(`/api/requests/${r.id}/${path}`, body);
      if (out.source) setSource(out.source);
      await onChange();
    } catch (e) {
      onError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="card detail">
      <h2>{r.participant}: {r.service}</h2>
      <p>{r.ask}</p>
      <p className="muted">Received {r.received}. Decision due {r.due}.{r.extensionReason && ` Extended: ${r.extensionReason}`}</p>
      <h3>Team reviews</h3>
      <ul className="reviews">
        {r.required.map((d) => (
          <li key={d}>
            <span>{d}</span>
            {r.signed.includes(d)
              ? <span className="tag ok">Signed</span>
              : <button disabled={busy || !open} onClick={() => act("sign", { discipline: d })}>Sign {d} review</button>}
          </li>
        ))}
      </ul>
      {open ? (
        <>
          <label>Reason (needed to deny or extend)
            <input value={reason} onChange={(e) => setReason(e.target.value)} placeholder="Plain words the participant will understand" />
          </label>
          <div className="row">
            <button disabled={busy || r.missing.length > 0} onClick={() => act("decide", { approve: true })}>Approve</button>
            <button disabled={busy || r.missing.length > 0} onClick={() => act("decide", { approve: false, reason })}>Deny</button>
            <button className="quiet" disabled={busy || !!r.extensionReason || r.daysLeft < 0} onClick={() => act("extend", { reason })}>Extend deadline</button>
          </div>
          {r.missing.length > 0 && <p className="muted">Approve and Deny open when {r.missing.join(" and ")} {r.missing.length === 1 ? "has" : "have"} signed.</p>}
        </>
      ) : (
        <>
          <h3>Decision: {r.status}</h3>
          {r.denialReason && <p>{r.denialReason}</p>}
          <button disabled={busy} onClick={() => act("letter")}>{busy ? "Working…" : "Draft participant letter with AI"}</button>
          {r.letter && (
            <>
              {source && <p className="muted">{source}. The name was added after drafting.</p>}
              <pre>{r.letter}</pre>
              {r.letterApproved
                ? <span className="tag ok">Letter approved. Nothing is sent from this demo.</span>
                : <button disabled={busy} onClick={() => act("letter/approve")}>Approve letter</button>}
            </>
          )}
        </>
      )}
      <h3>History</h3>
      <ol>{r.audit.map((a, i) => <li key={i}>{a}</li>)}</ol>
    </section>
  );
}
