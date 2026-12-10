import { useState } from "react";
import { ApiError, call, Claim, Worked } from "./api";

const UNSAFE = (ref: string) =>
  `Ref ${ref}: your Metformin is approved. You should double your dose until 2026-04-19.`;

export function ClaimPanel({ claim, pharmacy, onChange }: { claim: Claim; pharmacy: string; onChange: () => void }) {
  const [worked, setWorked] = useState<Worked | null>(null);
  const [message, setMessage] = useState("");
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const [problems, setProblems] = useState<string[] | null>(null);
  const base = `/api/claims/${claim.ref}`;

  async function run(fn: () => Promise<void>) {
    setBusy(true);
    setError(null);
    try {
      await fn();
    } catch (e) {
      setError(e instanceof ApiError ? e : new ApiError(String(e)));
    } finally {
      setBusy(false);
    }
  }

  const work = () =>
    run(async () => {
      const w = await call<Worked>(`${base}/work`, pharmacy, {});
      setWorked(w);
      setMessage(w.draft.text);
      setProblems(null);
      onChange();
    });
  const check = (text: string) =>
    run(async () => {
      setProblems((await call<{ problems: string[] }>(`${base}/check`, pharmacy, { message: text })).problems);
    });
  const approve = () =>
    run(async () => {
      await call(`${base}/approve`, pharmacy, { message, reason });
      onChange();
    });

  return (
    <section className="panel">
      <h2>
        {claim.ref} · {claim.patient}
      </h2>
      <p className="muted">
        {claim.drug} · {claim.plan}
      </p>
      <p className="reject">
        {claim.reject_code === "ADH" ? "Refill overdue" : `Rejected ${claim.reject_code}: ${claim.reject_text}`}
      </p>
      {claim.note && <p className="note">Counter note: “{claim.note}”</p>}

      {claim.status === "open" && (
        <button className="primary" onClick={work} disabled={busy}>
          {busy && !worked ? "Working… the model can take up to a minute" : "Work this item"}
        </button>
      )}

      {worked && (
        <>
          <h3>Proposed next step</h3>
          <p className="fix">{worked.fix.title}</p>
          <ul>
            {worked.fix.evidence.map((e) => (
              <li key={e}>{e}</li>
            ))}
          </ul>

          <h3>Message to the {worked.fix.audience}</h3>
          <p className="muted">Written by: {worked.draft.source}</p>
          {worked.draft.rejected && (
            <div className="blocked">
              <b>Model draft blocked:</b> {worked.draft.rejected.problems.join("; ")}
              <blockquote>{worked.draft.rejected.text}</blockquote>
            </div>
          )}
          <textarea
            aria-label="message"
            rows={5}
            value={message}
            disabled={claim.status !== "open"}
            onChange={(e) => {
              setMessage(e.target.value);
              setProblems(null);
            }}
          />
          {claim.status === "open" && (
            <>
              {worked.fix.needs_reason && (
                <input
                  aria-label="reason"
                  placeholder="Pharmacist's reason for this override (required)"
                  value={reason}
                  onChange={(e) => setReason(e.target.value)}
                />
              )}
              <div className="buttons">
                <button className="primary" onClick={approve} disabled={busy || !worked.fix.allowed}>
                  Approve
                </button>
                <button onClick={() => check(message)} disabled={busy}>
                  Check message
                </button>
                {message !== worked.draft.text && (
                  <button
                    onClick={() => {
                      setMessage(worked.draft.text);
                      setProblems(null);
                      setError(null);
                    }}
                  >
                    Restore draft
                  </button>
                )}
                <button
                  onClick={() => {
                    setMessage(UNSAFE(claim.ref));
                    check(UNSAFE(claim.ref));
                  }}
                  disabled={busy}
                >
                  Try an unsafe message
                </button>
              </div>
            </>
          )}
          {problems && claim.status === "open" && (
            <p className={problems.length ? "blocked" : "good"}>
              {problems.length ? `Blocked: ${problems.join("; ")}` : "Message passes the check."}
            </p>
          )}
        </>
      )}

      {error && (
        <p className="blocked" role="alert">
          Refused: {error.message}
          {error.problems.length > 0 && ` (${error.problems.join("; ")})`}
        </p>
      )}
      {claim.outcome && <p className={`outcome ${claim.status}`}>{claim.outcome}</p>}

      {claim.events.length > 0 && (
        <>
          <h3>Audit log</h3>
          <ol className="log">
            {claim.events.map((e, i) => (
              <li key={i}>
                <b>{e.actor}</b> {e.action}: {e.detail}
              </li>
            ))}
          </ol>
        </>
      )}
    </section>
  );
}
