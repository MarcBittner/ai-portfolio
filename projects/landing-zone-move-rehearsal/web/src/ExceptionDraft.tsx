import { useMemo, useState } from "react";
import type { Update } from "./App";
import { shortName } from "./Detail";
import { applyDraft, draftException, exceptionProof } from "./exception";
import type { Cause } from "./iam";
import { type AccountResult, type Workspace, draftOrg } from "./rehearse";

const inDays = (iso: string, days: number) => new Date(Date.parse(iso) + days * 86_400_000).toISOString().slice(0, 10);

export function ExceptionDraft({ a, w, cause, update, close }: { a: AccountResult; w: Workspace; cause: Cause; update: Update; close: () => void }) {
  const [until, setUntil] = useState(() => inDays(w.date, 90));
  const [reason, setReason] = useState("");
  const draft = useMemo(() => {
    try {
      const ex = draftException(w, a.account.id, a.breaks, cause, until);
      const old = draftOrg(w).org.policies.find((p) => p.id === ex.policyId)!;
      const before = new Set(old.doc.Statement.map((s) => JSON.stringify(s)));
      const next = applyDraft(old, ex);
      return { ex, proof: exceptionProof(w, ex), name: old.name, changed: next.doc.Statement.filter((s) => !before.has(JSON.stringify(s))), size: JSON.stringify(next.doc).length };
    } catch (e) { return { error: (e as Error).message }; }
  }, [w, a, cause, until]);

  if ("error" in draft) return <div className="draft"><p role="alert">{draft.error}</p><button className="quiet" onClick={close}>Close</button></div>;
  const { ex, proof, changed, name, size } = draft;
  const refused = proof.some((p) => !p.ok && p.blocks);
  return (
    <div className="draft">
      <h4>Exception for {shortName(ex.principal)}</h4>
      <div className="inline">
        <label>Ends on <input type="date" value={until} min={w.date.slice(0, 10)} max={inDays(w.date, 365)} onChange={(e) => e.target.value && setUntil(e.target.value)} /></label>
        <label className="grow">Reason <input value={reason} onChange={(e) => setReason(e.target.value)} placeholder="for the exception register" /></label>
      </div>
      <ul className="proof">{proof.map((p) => <li key={p.id} className={p.ok ? "ok" : p.blocks ? "bad" : "warn"}><span>{p.ok ? "Pass" : p.blocks ? "Fail" : "Note"}</span>{p.text}</li>)}</ul>
      <div className="inline">
        <button disabled={refused} onClick={() => { update((x) => ({ ...x, exceptions: [...x.exceptions, { ...ex, reason: reason.trim() }] })); close(); }}>Use this exception</button>
        <button className="quiet" onClick={close}>Discard</button>
        {refused && <span role="alert">Not offered while a check fails.</span>}
      </div>
      <details><summary>Rules changed in {name} ({changed.length}), {size.toLocaleString("en-US")} of 10,240 characters</summary><pre>{JSON.stringify(changed, null, 2)}</pre></details>
    </div>
  );
}
