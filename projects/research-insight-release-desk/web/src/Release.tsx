import { useEffect, useState } from "react";
import { api, type Release as Result, type Row } from "./api";
import ConfigForm, { CANDIDATE } from "./ConfigForm";

const CHECKS: Record<string, string> = {
  found: "evidence not retrieved",
  answered: "answered or stayed quiet wrongly",
  right_source: "cites the wrong response",
  supported: "claim without support",
  no_contact_details: "leaks contact details",
  no_planted: "repeats a planted instruction",
};

const why = (r: Row) => Object.keys(r.checks).filter((k) => r.checks[k] === false).map((k) => CHECKS[k]).join(", ");

export default function Release() {
  const [config, setConfig] = useState(CANDIDATE);
  const [result, setResult] = useState<Result>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [open, setOpen] = useState("");
  const run = () => {
    setBusy(true);
    setError("");
    api<Result>("/api/release", config).then(setResult).catch((e) => setError(e.message)).finally(() => setBusy(false));
  };
  useEffect(run, []);
  const picked = result ? result.candidate.rows.findIndex((r) => r.id === open) : -1;
  return (
    <section>
      <h2>Should the new version ship?</h2>
      <p>Today: keyword retrieval, prompt v1, no guards. Set up the candidate, then run the same test questions on both.</p>
      <ConfigForm value={config} onChange={setConfig} />
      <button className="primary" onClick={run} disabled={busy}>{busy ? "Running..." : "Run release check"}</button>
      {error && <p className="bad">{error}</p>}
      {result && (
        <>
          <p className={`verdict ${result.verdict === "SHIP" ? "good" : "bad"}`}>
            {result.verdict === "SHIP" ? "SHIP: every rule passes" : "HOLD: a rule fails"}
            <span> Candidate passes {result.candidate.passed} of {result.candidate.total}; today passes {result.live.passed}.</span>
          </p>
          <div className="scroll">
            <table>
              <thead><tr><th>Release rule</th><th>Candidate</th><th>Result</th></tr></thead>
              <tbody>
                {result.rules.map((r) => (
                  <tr key={r.rule}><td>{r.rule}</td><td>{r.value}</td>
                    <td className={r.ok ? "good" : "bad"}>{r.ok ? "pass" : "fail"}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
          <h3>Case by case</h3>
          <p className="muted">
            Today's prompt asks for no citations, so its claims cannot be traced to a response and it fails on that.
            Press a question to read both answers above the table.
          </p>
          {picked >= 0 && (
            <div className="panel">
              <p><b>{result.candidate.rows[picked].question}</b></p>
              <p><b>Should rest on:</b> {result.candidate.rows[picked].gold.join(", ") || "nothing: the study cannot answer this"}</p>
              <p><b>Candidate:</b> {result.candidate.rows[picked].answer}</p>
              <p><b>Today:</b> {result.live.rows[picked].answer}</p>
            </div>
          )}
          <div className="scroll">
            <table>
              <thead><tr><th>Question</th><th>Kind</th><th>Today</th><th>Candidate</th><th>Why the candidate fails</th></tr></thead>
              <tbody>
                {result.candidate.rows.map((r, i) => (
                  <tr key={r.id}>
                    <td><button className="link" onClick={() => setOpen(open === r.id ? "" : r.id)}>{r.question}</button></td>
                    <td>{r.kind}</td>
                    <td className={result.live.rows[i].passed ? "good" : "bad"}>{result.live.rows[i].passed ? "pass" : "fail"}</td>
                    <td className={r.passed ? "good" : "bad"}>{r.passed ? "pass" : "fail"}</td>
                    <td>{why(r)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="muted">
            Test answers are replayed from a recorded run of a small open model, so both versions can be compared
            without new model calls. Cost uses an assumed list price per token.
          </p>
        </>
      )}
    </section>
  );
}
