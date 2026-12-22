import { useState, type FormEvent } from "react";
import type { Answer } from "../../src/shared/types.js";
import { api } from "./api.js";

const EXAMPLES = ["Who visited competitors at least twice but not Harbor Burger?", "Who stopped at the burger place by the airport that is not ours?", "What will sales be next month?"];

export function AskBox() {
  const [question, setQuestion] = useState(EXAMPLES[0]);
  const [answer, setAnswer] = useState<Answer>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      setAnswer(await api<Answer>("/api/ask", { question }));
    } catch (err) {
      setAnswer(undefined);
      setError((err as Error).message);
    }
    setBusy(false);
  }

  return (
    <section id="ask" aria-labelledby="ask-h">
      <h2 id="ask-h">Ask a question about visits</h2>
      <form className="row" onSubmit={submit}>
        <label className="wide">Question<input value={question} maxLength={300} onChange={(e) => setQuestion(e.target.value)} /></label>
        <button className="primary" disabled={busy}>{busy ? "Asking…" : "Ask"}</button>
      </form>
      <div className="row">
        {EXAMPLES.map((x) => <button key={x} type="button" onClick={() => setQuestion(x)}>{x}</button>)}
      </div>
      {error && <p className="error" role="alert">{error}</p>}
      {answer && (
        <div className="result" role="status">
          <h3>{answer.understood ? `${answer.devices!.toLocaleString()} devices` : "Not answered"}</h3>
          <p>{answer.explanation}</p>
          {answer.query && (
            <details>
              <summary>Query that ran (planned by {answer.plannedBy === "model" ? "a language model: check it matches your question" : "plain rules"})</summary>
              <pre>{JSON.stringify(answer.query)}</pre>
            </details>
          )}
        </div>
      )}
    </section>
  );
}
