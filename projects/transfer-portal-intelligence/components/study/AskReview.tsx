"use client";
import { useState } from "react";

interface S { tierNote?: string; against?: string; verdict: string; candidate_id: string | null; reason: string; tier: string; error?: string }

/** The model suggests; the buttons beside it decide. */
export function AskReview({ recordId, names, lookup, speaks, tour }: { recordId: string; names: Record<string, string>; lookup: string; speaks: string[]; tour?: string }) {
  const [s, setS] = useState<S | null>(null);
  const [busy, setBusy] = useState(false);
  const ask = async () => {
    setBusy(true);
    try {
      const r = await fetch("/api/review", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ action: "ask", record_id: recordId }) });
      const d = await r.json();
      setS(r.ok ? d : { ...d, error: "No answer right now. Try again." });
    } catch { setS({ verdict: "", candidate_id: null, reason: "", tier: "", error: "No answer right now. Try again." }); }
    setBusy(false);
  };
  const who = s?.candidate_id ? names[s.candidate_id] ?? "one of them" : "";
  return (
    <div className="flex flex-col items-start gap-3">
      <button type="button" className="btn" disabled={busy} onClick={ask} data-tour={tour}>{busy ? "Asking AI" : s ? "Ask AI again" : "Ask AI"}</button>
      {s && !s.error ? (
        <div className="guess w-full" aria-live="polite">
          <h3 className="mb-1.5 text-calc">{s.verdict === "merge" ? `Likely ${who}` : s.verdict === "no_merge" ? "Likely neither of them" : who ? `Not sure. If anyone, likely ${who}` : "Not sure"}</h3>
          <p className="!max-w-none"><b>Why:</b> {s.reason}</p>
          <ul className="mt-1.5 list-disc pl-4">{speaks.map((x) => <li key={x}>{x}</li>)}</ul>
          <p className="mt-1.5 !max-w-none"><b>Look up first:</b> {s.against || lookup}</p>
          <p className="muted mt-2 !max-w-none">{s.tier === "model" ? (s.tierNote?.includes("rule comparison") ? "Suggested by AI, worded by our rule comparison." : "Suggested by AI.") : "The AI did not answer, so this is a comparison by fixed rules."} Nothing changes until you press a button.</p>
        </div>
      ) : null}
      {s?.error ? <span className="text-[13px] text-bad">{s.error}</span> : null}
    </div>
  );
}
