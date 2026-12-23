import { useState } from "react";

import { call } from "./api";
import type { Answer, Rules } from "./types";

const EXAMPLES = [
  "What should we cut before the next renewals, and what does it save?",
  "Why are leads missing their SLA?",
  "Which tools have no owner?",
];

export default function Ask({ rules, overrides }: { rules: Rules; overrides: Record<string, string> }) {
  const [question, setQuestion] = useState(EXAMPLES[0]);
  const [answer, setAnswer] = useState<Answer>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function ask() {
    setBusy(true); setError(""); setAnswer(undefined);
    try { setAnswer(await call<Answer>("/api/ask", { question, rules, overrides })); }
    catch (e) { setError((e as Error).message); }
    setBusy(false);
  }

  return (
    <section>
      <p>The answer comes from your current tool calls and routing rules. A language model writes it, and code rejects it if it uses a number that is not in the data.</p>
      <div className="chips">{EXAMPLES.map((q) => <button key={q} onClick={() => setQuestion(q)}>{q}</button>)}</div>
      <textarea aria-label="Question" rows={3} maxLength={300} value={question} onChange={(e) => setQuestion(e.target.value)} />
      <button className="primary" disabled={busy || question.trim().length < 3} onClick={ask}>{busy ? "Asking…" : "Ask"}</button>
      {error && <p className="bad">{error}</p>}
      {answer && (
        <blockquote data-testid="answer">
          <p>{answer.text}</p>
          <small>{answer.source}. {answer.checked}.</small>
        </blockquote>
      )}
    </section>
  );
}
