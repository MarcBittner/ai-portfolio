import { useState } from "react";
import { call } from "./api";
import type { Brief } from "./types";

export function BriefPanel({ siteId, week, band }: { siteId: string; week: number; band: string }) {
  const [brief, setBrief] = useState<Brief>();
  const [text, setText] = useState("");
  const [problems, setProblems] = useState<string[]>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("");

  const attempt = async (what: string, work: () => Promise<void>) => {
    setBusy(what);
    setError("");
    try {
      await work();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy("");
    }
  };

  const draft = () =>
    attempt("draft", async () => {
      const got = await call<Brief>(`/api/sites/${siteId}/brief`, { week });
      setBrief(got);
      setText(got.text);
      setProblems(undefined);
    });

  const check = () =>
    attempt("check", async () =>
      setProblems((await call<{ problems: string[] }>(`/api/sites/${siteId}/check`, { week, text })).problems));

  if (band === "Leave") return <p className="kind">No client brief: this site is scored Leave.</p>;

  return (
    <div className="brief">
      <button className={brief ? "quiet" : ""} disabled={!!busy} onClick={draft}>
        {busy === "draft" ? "Drafting…" : brief ? "Draft again (replaces the text)" : "Draft client brief"}
      </button>
      {!brief && <span> A short note you could send to a client. Nothing is sent from this demo.</span>}
      {error && <p role="alert">{error}</p>}
      {brief && (
        <>
          <p className="source">
            Written by: <b>{brief.source}</b>{brief.why_not_model && `. ${brief.why_not_model}.`}
          </p>
          <label htmlFor="brief">Client brief (edit before sending)</label>
          <textarea id="brief" rows={13} maxLength={4000} value={text} disabled={!!busy}
            onChange={(e) => { setText(e.target.value); setProblems(undefined); }} />
          <button disabled={!!busy || !text.trim()} onClick={check}>{busy === "check" ? "Checking…" : "Check brief"}</button>
          {problems && (problems.length === 0 ? (
            <p className="ok" role="status">
              <b>No problem found.</b> No private event or claim of certainty was spotted, the score is right, and each
              record number is public and counts. This checks words and numbers only, so read the note yourself before you
              send it.
            </p>
          ) : (
            <div role="alert">
              <b>Do not send.</b>
              <ul>{problems.map((p) => <li key={p}>{p}.</li>)}</ul>
            </div>
          ))}
        </>
      )}
    </div>
  );
}
