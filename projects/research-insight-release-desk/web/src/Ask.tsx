import { useState } from "react";
import { api, type Answer, type Study } from "./api";
import ConfigForm, { CANDIDATE } from "./ConfigForm";

export default function Ask({ study }: { study: Study }) {
  const [config, setConfig] = useState(CANDIDATE);
  const [question, setQuestion] = useState(study.cases[0].question);
  const [out, setOut] = useState<Answer>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const run = () => {
    setBusy(true);
    setError("");
    api<Answer>("/api/ask", { ...config, question }).then(setOut).catch((e) => setError(e.message)).finally(() => setBusy(false));
  };
  return (
    <section>
      <h2>Ask the study</h2>
      <label className="block">
        A test question{" "}
        <select value={study.cases.some((c) => c.question === question) ? question : ""}
          onChange={(e) => e.target.value && setQuestion(e.target.value)}>
          <option value="">your own question</option>
          {study.cases.map((c) => <option key={c.id} value={c.question}>{c.question}</option>)}
        </select>
      </label>
      <label className="block">
        Question
        <input value={question} maxLength={300} onChange={(e) => setQuestion(e.target.value)} />
      </label>
      <ConfigForm value={config} onChange={setConfig} />
      <button className="primary" onClick={run} disabled={busy || question.trim().length < 3}>{busy ? "Asking..." : "Ask"}</button>
      {error && <p className="bad">{error}</p>}
      {out && (
        <>
          <h3>Answer</h3>
          <p className="answer">{out.answer}</p>
          <p className="muted">
            {out.source === "fallback" ? "No model was free: these are quoted responses." : `${out.model}, ${out.source} answer.`}{" "}
            {out.latency_ms} ms, {out.tokens_in} tokens in, {out.tokens_out} out. Trace {out.trace_id}.
          </p>
          {out.notes.map((n, i) => <p key={i} className="warn">Guard: {n}</p>)}
          {out.support.length > 0 && (
            <ul>{out.support.map((s, i) => <li key={i} className={s.ok ? "good" : "bad"}>{s.ok ? "supported" : "not supported"}: {s.claim}</li>)}</ul>
          )}
          <h3>Responses retrieved</h3>
          <ul className="quotes">
            {out.hits.map((h) => <li key={h.id}><b>{h.id}</b> {h.participant}, {h.method}: {h.text}</li>)}
          </ul>
        </>
      )}
    </section>
  );
}
