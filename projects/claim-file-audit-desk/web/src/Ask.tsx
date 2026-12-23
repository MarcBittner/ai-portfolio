import { useState } from "react";
import { call } from "./api";
import type { Answer, FileRow } from "./types";

export function Ask({ file }: { file?: FileRow }) {
  const [question, setQuestion] = useState("When must the proof of loss go to the carrier?");
  const [answer, setAnswer] = useState<Answer>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const ask = () => {
    setBusy(true); setError(""); setAnswer(undefined);
    call<Answer>("/api/ask", { question, claim_id: file?.id ?? null })
      .then(setAnswer).catch((e) => setError(e.message)).finally(() => setBusy(false));
  };

  return (
    <section>
      <h2>Claims AI</h2>
      <p>Answers only from the team's written standards{file ? `, with the facts of ${file.ref}` : ""}.</p>
      <form className="row" onSubmit={(e) => { e.preventDefault(); ask(); }}>
        <input aria-label="Your question" value={question} minLength={3} maxLength={300} required onChange={(e) => setQuestion(e.target.value)} />
        <button className="primary" disabled={busy}>{busy ? "Reading standards..." : "Ask"}</button>
      </form>
      {error && <p role="alert">{error}</p>}
      {answer && (
        <blockquote>
          <p>{answer.text}</p>
          <small>{answer.source}. {answer.checked}.{answer.cited.map((c) => ` ${c.id} ${c.title}.`)}</small>
        </blockquote>
      )}
    </section>
  );
}
