import { useEffect, useState } from "react";
import { call, type Answer, type Score } from "./api";
import { percent } from "./format";

const EXAMPLES = ["Who is allowed to receive our emails?", "The Adobe file was loaded twice, is that a problem?",
  "What is the estimate for phase two identity resolution?", "What is the weather in Lisbon?"];

export function Ask() {
  const [question, setQuestion] = useState(EXAMPLES[0]);
  const [chunking, setChunking] = useState("section");
  const [method, setMethod] = useState("hybrid");
  const [audience, setAudience] = useState("client");
  const [result, setResult] = useState<Answer>();
  const [score, setScore] = useState<Score>();
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");

  useEffect(() => { call<Score>("/api/score").then(setScore).catch((e: Error) => setError(e.message)); }, []);
  useEffect(() => { setResult(undefined); }, [chunking, method, audience]);

  const run = (q: string, write: boolean) => {
    setQuestion(q);
    setBusy(write ? "The model is writing. This can take 30 seconds." : "Searching...");
    setError("");
    call<Answer>("/api/ask", { question: q, chunking, method, audience, write })
      .then(setResult).catch((e: Error) => setError(e.message)).finally(() => setBusy(""));
  };

  const select = (label: string, value: string, set: (v: string) => void, options: Record<string, string>) => (
    <label>{label}
      <select value={value} onChange={(e) => set(e.target.value)}>
        {Object.entries(options).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
      </select>
    </label>
  );

  return (
    <>
      <div className="bar">
        {score && select("Chunking", chunking, setChunking, score.chunkings)}
        {score && select("Search", method, setMethod, score.methods)}
        {select("Reader", audience, setAudience, { client: "Client user", agency: "Agency team" })}
      </div>
      <form className="bar" onSubmit={(e) => { e.preventDefault(); run(question, false); }}>
        <label className="wide">Question<input value={question} maxLength={300} onChange={(e) => setQuestion(e.target.value)} /></label>
        <button className="primary" disabled={!question.trim() || !!busy}>Find passages</button>
        <button type="button" disabled={!question.trim() || !!busy} onClick={() => run(question, true)}>Write an answer</button>
      </form>
      <div className="bar">{EXAMPLES.map((q) => <button key={q} className="link" onClick={() => run(q, false)}>{q}</button>)}</div>
      {busy && <p role="status">{busy}</p>}
      {error && <p className="alert">{error}</p>}
      {result && !result.found && <p className="alert">Not in these documents, so no answer is given.</p>}
      {result?.answer && <div className="detail"><h3>Written answer</h3><p>{result.answer}</p><p className="muted">{result.note}</p></div>}
      {result && !result.answer && result.note && <p className="alert">No written answer: {result.note}. The passages below are the answer.</p>}
      {result?.found && result.passages.map((p, i) => (
        <div className="review" key={i}>
          <p><strong>[{i + 1}] {p.title}{p.heading && `: ${p.heading}`}</strong> <span className="muted">score {p.score}</span></p>
          <p>{p.text}</p>
        </div>
      ))}
      {score && (
        <>
          <h2>Retrieval quality on {score.rows[0].questions} labelled questions</h2>
          <div className="scroll"><table>
            <thead><tr><th>Chunking</th><th>Search</th><th>Right passage first</th><th>In the top 3</th><th>MRR</th><th>Words read (top 3)</th></tr></thead>
            <tbody>{score.rows.map((r) => (
              <tr key={r.chunking + r.method} className={r.chunking === chunking && r.method === method ? "picked" : ""}>
                <td>{score.chunkings[r.chunking]}</td><td>{score.methods[r.method]}</td><td>{percent(r.first)}</td>
                <td>{percent(r.top3)}</td><td>{r.mrr.toFixed(2)}</td><td>{r.words}</td>
              </tr>))}</tbody>
          </table></div>
        </>
      )}
    </>
  );
}
