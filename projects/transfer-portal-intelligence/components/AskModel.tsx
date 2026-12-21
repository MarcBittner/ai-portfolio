"use client";
import { useState } from "react";

interface S { verdict: string; candidate_id: string | null; fields: string[]; reason: string; tierNote: string; error?: string }

export function AskModel({ recordId, names }: { recordId: string; names: Record<string, string> }) {
  const [s, setS] = useState<S | null>(null);
  const [busy, setBusy] = useState(false);
  return (
    <div className="ask">
      <button type="button" disabled={busy} onClick={async () => {
        setBusy(true);
        const r = await fetch("/api/review", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ action: "ask", record_id: recordId }) });
        setS(await r.json());
        setBusy(false);
      }}>{busy ? "Asking" : s ? "Ask again" : "Suggest a match"}</button>
      {s && !s.error ? (
        <div className="suggest">
          <b>{s.verdict === "merge" ? `Suggests ${s.candidate_id ? names[s.candidate_id] ?? s.candidate_id : "a match"}` : s.verdict === "no_merge" ? "Suggests no match" : "Unsure"}</b>
          <div>{s.reason}</div>
          {s.fields.length ? <div className="muted">Cites: {s.fields.join(", ")}</div> : null}
          <div className="muted">Answered by: {s.tierNote}</div>
        </div>
      ) : null}
      {s?.error ? <span className="err">{s.error}</span> : null}
    </div>
  );
}
