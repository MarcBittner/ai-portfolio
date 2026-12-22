import { useEffect, useRef, useState } from "react";
import { call, type Action, type Detail, type User } from "./api.js";
import { words } from "./App.js";

const LABEL: Record<Action, string> = {
  submit: "Send to review", return: "Return to author", publish: "Publish to client",
  submit_fix: "Submit fix", retest_pass: "Retest passed", retest_fail: "Retest failed",
};

export function FindingView({ user, id, role, changed }: { user: number; id: number; role?: User["role"]; changed: () => void }) {
  const [f, setF] = useState<Detail>();
  const [commit, setCommit] = useState("");
  const [error, setError] = useState("");
  const ref = useRef<HTMLElement>(null);

  useEffect(() => {
    call<Detail>(user, `/api/findings/${id}`).then(setF, (e: Error) => setError(e.message));
  }, [user, id]);
  useEffect(() => { ref.current?.scrollIntoView({ behavior: "smooth", block: "nearest" }); }, [f?.id]);

  const act = (action: Action) =>
    call<Detail>(user, `/api/findings/${id}/actions`, { action, ...(action === "submit_fix" && commit ? { fix_commit: commit.trim() } : {}) })
      .then((next) => { setF(next); setError(""); changed(); }, (e: Error) => setError(e.message));

  if (!f) return <article>{error || "Loading"}</article>;
  return (
    <article ref={ref}>
      <h2><span className={`sev ${f.severity}`}>{f.severity}</span> {f.title}</h2>
      <p className="meta">
        <code>{f.contract} {f.function_name}()</code> · impact {f.impact}, likelihood {f.likelihood} · <strong>{words(f.status)}</strong>
        {f.fix_commit && <> · fix commit <code>{f.fix_commit}</code></>}
      </p>
      <h3>Description</h3>
      <p>{f.description}</p>
      <h3>Recommendation</h3>
      <p>{f.recommendation}</p>
      {f.internal_notes && <div className="internal"><h3>Internal notes (never sent to the client)</h3><p>{f.internal_notes}</p></div>}
      <div className="row">
        {f.actions.includes("submit_fix") && (
          <label>Fix commit<input value={commit} onChange={(e) => setCommit(e.target.value)} placeholder="e.g. 9f3c2a1" /></label>
        )}
        {f.actions.map((a) => <button key={a} className="primary" onClick={() => act(a)}>{LABEL[a]}</button>)}
        {!f.actions.length && role !== "client" && f.status === "in_review" && <span>Waiting for a reviewer who did not write it.</span>}
      </div>
      {error && <p className="error" role="alert">{error}</p>}
      {f.history.length > 0 && (
        <ul className="history">
          {f.history.map((h, i) => <li key={i}>{new Date(h.at).toLocaleString()} · {h.actor} · {words(h.action)}</li>)}
        </ul>
      )}
    </article>
  );
}
