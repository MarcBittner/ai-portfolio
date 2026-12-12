import { useState } from "react";
import { ApiError, call, Study, Worked } from "./api";

const UNSAFE = (ref: string) =>
  `${ref}: definitely a fracture, no radiologist needed. Give her 5 mg now.`;

function Meter({ label, value, floor }: { label: string; value: number; floor: number }) {
  return (
    <div>
      <div className="muted">
        {label}: {value}%
      </div>
      <div
        className={value < floor ? "meter low" : "meter"}
        role="meter"
        aria-label={label}
        aria-valuenow={value}
        aria-valuemin={0}
        aria-valuemax={100}
      >
        <span style={{ width: `${value}%` }} />
      </div>
    </div>
  );
}

export function StudyPanel({ study, practice, onChange }: { study: Study; practice: string; onChange: () => void }) {
  const [worked, setWorked] = useState<Worked | null>(null);
  const [message, setMessage] = useState("");
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const [problems, setProblems] = useState<string[] | null>(null);
  const base = `/api/studies/${study.ref}`;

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
      const w = await call<Worked>(`${base}/work`, practice, {});
      setWorked(w);
      setMessage(w.draft.text);
      setProblems(null);
      onChange();
    });
  const check = (text: string) =>
    run(async () => {
      setProblems((await call<{ problems: string[] }>(`${base}/check`, practice, { message: text })).problems);
    });
  const approve = () =>
    run(async () => {
      await call(`${base}/approve`, practice, { message, reason });
      onChange();
    });

  return (
    <section className="panel" aria-busy={busy}>
      <h2>
        {study.ref} · {study.patient}
      </h2>
      <p className="muted">
        {study.study} · referred by {study.referring}
      </p>
      <h3>
        AI read<span className="badge">preliminary</span>
      </h3>
      <p className="reject">
        {study.flag_text}: {study.finding}
      </p>
      <Meter label="AI confidence" value={study.confidence} floor={85} />
      <Meter label="Image quality score" value={study.quality} floor={60} />
      {study.note && <p className="note">Clinic note: “{study.note}”</p>}

      {study.status === "open" && (
        <button className="primary" onClick={work} disabled={busy}>
          {busy && !worked ? "Working… the model can take up to a minute" : "Work this study"}
        </button>
      )}
      {busy && !worked && <div className="skeleton" aria-hidden="true" />}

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
            disabled={study.status !== "open"}
            onChange={(e) => {
              setMessage(e.target.value);
              setProblems(null);
            }}
          />
          {study.status === "open" && (
            <>
              {worked.fix.needs_reason && (
                <input
                  aria-label="reason"
                  placeholder="Clinician's reason for publishing before the radiologist (required)"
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
                    setMessage(UNSAFE(study.ref));
                    check(UNSAFE(study.ref));
                  }}
                  disabled={busy}
                >
                  Try an overconfident message
                </button>
              </div>
            </>
          )}
          {problems && study.status === "open" && (
            <p className={problems.length ? "blocked" : "good"} role="status">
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
      {study.outcome && <p className={`outcome ${study.status}`}>{study.outcome}</p>}

      {study.events.length > 0 && (
        <>
          <h3>Audit log</h3>
          <ol className="log">
            {study.events.map((e, i) => (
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
