import { useState } from "react";
import { call } from "./api";
import type { Brief } from "./types";

export function BriefPanel({ siteId }: { siteId: string }) {
  const [brief, setBrief] = useState<Brief>();
  const [text, setText] = useState("");
  const [problems, setProblems] = useState<string[]>();
  const [error, setError] = useState("");

  const attempt = async (work: () => Promise<void>) => {
    setError("");
    try {
      await work();
    } catch (e) {
      setError((e as Error).message);
    }
  };

  const draft = () =>
    attempt(async () => {
      const got = await call<Brief>(`/api/sites/${siteId}/brief`, undefined, "POST");
      setBrief(got);
      setText(got.text);
      setProblems(undefined);
    });

  const check = () =>
    attempt(async () => setProblems((await call<{ problems: string[] }>(`/api/sites/${siteId}/check`, { text })).problems));

  return (
    <div className="brief">
      <h3>Note to the architecture client</h3>
      <button onClick={draft}>Draft client brief</button>
      {error && <p role="alert">{error}</p>}
      {brief && (
        <>
          <p className="source">
            Written by: <b>{brief.source}</b>{brief.why_not_model && `. ${brief.why_not_model}.`}
          </p>
          <label htmlFor="brief">Client brief (edit before sending)</label>
          <textarea id="brief" rows={13} maxLength={4000} value={text}
            onChange={(e) => { setText(e.target.value); setProblems(undefined); }} />
          <button disabled={!text.trim()} onClick={check}>Check brief</button>
          {problems && (problems.length === 0 ? (
            <p className="ok" role="status">
              Passed: no private life events, no certainty claimed, score matches, every cited record is public and counted.
              Nothing is sent from this demo.
            </p>
          ) : (
            <div role="alert">
              <b>Do not send.</b>
              <ul>{problems.map((p) => <li key={p}>{p}</li>)}</ul>
            </div>
          ))}
        </>
      )}
    </div>
  );
}
