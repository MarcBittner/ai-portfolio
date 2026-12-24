"use client";
import { useState } from "react";

interface S { against?: string; verdict: string; candidate_id: string | null; fields: string[]; reason: string; tierNote: string; error?: string }

export function AskModel({ recordId, names }: { recordId: string; names: Record<string, string> }) {
  const [s, setS] = useState<S | null>(null);
  const [busy, setBusy] = useState(false);
  return (
    <div className="ask">
      <button type="button" disabled={busy} onClick={async () => {
        setBusy(true);
        try {
        const r = await fetch("/api/review", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ action: "ask", record_id: recordId }) });
        setS(await r.json());
        } catch { setS({ verdict: "", candidate_id: null, fields: [], reason: "", tierNote: "", error: "No answer right now. Try again." }); }
        setBusy(false);
      }}>{busy ? "Asking…" : s ? "Ask again" : "Ask AI"}</button>
      {s && !s.error ? (
        <div className="suggest">
          <b>{s.verdict === "merge" ? `Suggests ${s.candidate_id ? names[s.candidate_id] ?? s.candidate_id : "a match"}` : s.verdict === "no_merge" ? "Suggests no match" : "Unsure"}</b>
          <div>{s.reason}</div>
          {s.against ? <div className="muted">Check first: {s.against}</div> : null}
          {s.fields.length ? <div className="muted">Cites: {s.fields.join(", ").replaceAll("_", " ")}</div> : null}
          <div className="muted">Answered by: {s.tierNote}</div>
        </div>
      ) : null}
      {s?.error ? <span className="err">{s.error}</span> : null}
    </div>
  );
}
