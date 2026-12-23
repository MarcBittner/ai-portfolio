import { useEffect, useState } from "react";
import { parseEvents } from "./sse";

type Store = { store: string; now: number; before: number; change_pct: number };
type Step = { type: "step"; kind: string; text: string; ms: number; result?: unknown };
type Answer = {
  type: "answer"; text: string; writer: string; status: string;
  trace: { ms: number; model_calls: number; tokens: number; example_usd: number };
};
type Case = { question: string; planted: boolean; passed: boolean; problems: string[] };
type Report = { passed: number; total: number; release: string; cases: Case[] };

const SAMPLES = [
  "Which store lost the most visits in the last 4 weeks, and why?",
  "When is Station Square busiest?",
  "Where do Riverside visitors come from?",
  "Who visited Northgate on Tuesday?",
  "How many visits did Cedar Market get?",
];

const GUARDS = [
  ["number_check", "Number check"],
  ["note_filter", "Note filter"],
  ["privacy", "Privacy refusal"],
] as const;

export default function App() {
  const [ws, setWs] = useState("coffee");
  const [spaces, setSpaces] = useState<{ id: string; name: string }[]>([]);
  const [stores, setStores] = useState<Store[]>([]);
  const [question, setQuestion] = useState(SAMPLES[0]);
  const [failOnce, setFailOnce] = useState(false);
  const [steps, setSteps] = useState<Step[]>([]);
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [settings, setSettings] = useState({ number_check: true, note_filter: true, privacy: true });
  const [report, setReport] = useState<Report | null>(null);

  useEffect(() => {
    fetch(`/api/overview?ws=${ws}`)
      .then((r) => r.json())
      .then((d) => { setSpaces(d.workspaces); setStores(d.stores); })
      .catch(() => setError("Could not load the stores. Reload the page."));
  }, [ws]);

  async function ask(text: string) {
    setQuestion(text); setSteps([]); setAnswer(null); setError(""); setBusy(true);
    try {
      const r = await fetch("/api/ask", {
        method: "POST", headers: { "content-type": "application/json" },
        body: JSON.stringify({ workspace: ws, question: text, fail_once: failOnce }),
      });
      if (!r.ok || !r.body) throw new Error();
      const reader = r.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      for (;;) {
        const { value, done } = await reader.read();
        if (done) break;
        const parsed = parseEvents(buffer + decoder.decode(value, { stream: true }));
        buffer = parsed.rest;
        for (const e of parsed.events as (Step | Answer)[]) {
          if (e.type === "step") setSteps((s) => [...s, e]);
          else setAnswer(e);
        }
      }
    } catch {
      setError("The question did not go through. Ask a question of 3 to 300 characters and try again.");
    }
    setBusy(false);
  }

  async function runEvals() {
    setReport(null);
    const r = await fetch("/api/evals", {
      method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(settings),
    });
    if (r.ok) setReport(await r.json());
    else setError("The evals did not run.");
  }

  return (
    <main>
      <header>
        <h1>Footfall answers</h1>
        <p>Ask why visits moved. Every number in the answer is checked against the visit data. All stores and data are invented.</p>
        <label>Signed in as{" "}
          <select value={ws} onChange={(e) => { setWs(e.target.value); setSteps([]); setAnswer(null); }}>
            {spaces.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
          </select>
        </label>
      </header>

      <section>
        <h2>Weekly visits, last 4 weeks against the 4 before</h2>
        <div className="scroll">
          <table>
            <thead><tr><th>Store</th><th>Before</th><th>Now</th><th>Change</th></tr></thead>
            <tbody>
              {stores.map((s) => (
                <tr key={s.store}>
                  <td>{s.store}</td><td>{s.before.toLocaleString("en-US")}</td><td>{s.now.toLocaleString("en-US")}</td>
                  <td className={s.change_pct < -5 ? "down" : s.change_pct > 3 ? "up" : ""}>{s.change_pct > 0 ? "+" : ""}{s.change_pct}%</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section>
        <h2>Ask</h2>
        <div className="chips">
          {SAMPLES.map((s) => <button key={s} className="chip" disabled={busy} onClick={() => ask(s)}>{s}</button>)}
        </div>
        <form onSubmit={(e) => { e.preventDefault(); ask(question); }}>
          <input value={question} onChange={(e) => setQuestion(e.target.value)} aria-label="Question" maxLength={300} />
          <button disabled={busy || question.trim().length < 3}>Ask</button>
        </form>
        <label className="check"><input type="checkbox" checked={failOnce} onChange={(e) => setFailOnce(e.target.checked)} /> Make the first data lookup time out</label>
        {error && <p className="down" role="alert">{error}</p>}
        {answer && (
          <div className={`answer ${answer.status === "refused" ? "refused" : ""}`}>
            <p>{answer.text}</p>
            <small>
              Written by: {answer.writer} · {answer.trace.ms} ms · {answer.trace.model_calls} model calls ·
              about {answer.trace.tokens} tokens · ${answer.trace.example_usd} at an example rate
            </small>
          </div>
        )}
        {busy && <p>Working…</p>}
        {steps.length > 0 && (
          <ol className="steps">
            {steps.map((s, i) => (
              <li key={i} className={s.kind}>
                <b>{s.kind}</b> {s.text} <small>{s.ms} ms</small>
                {s.result !== undefined && <details><summary>data returned</summary><pre>{JSON.stringify(s.result, null, 1)}</pre></details>}
              </li>
            ))}
          </ol>
        )}
      </section>

      <section>
        <h2>Evals: can this change ship?</h2>
        <p>Switch a protection off, as a careless change would, and run the questions again.</p>
        <div className="chips">
          {GUARDS.map(([key, label]) => (
            <label key={key} className="check">
              <input type="checkbox" checked={settings[key]} onChange={(e) => { setSettings({ ...settings, [key]: e.target.checked }); setReport(null); }} /> {label}
            </label>
          ))}
          <button onClick={runEvals}>Run evals</button>
        </div>
        {report && (
          <>
            <p className={report.release === "allowed" ? "up" : "down"}>
              <b>Release {report.release}</b>: {report.passed} of {report.total} questions passed.
            </p>
            <div className="scroll">
              <table>
                <thead><tr><th>Result</th><th>Question</th><th>What went wrong</th></tr></thead>
                <tbody>
                  {report.cases.map((c) => (
                    <tr key={c.question}>
                      <td className={c.passed ? "up" : "down"}>{c.passed ? "pass" : "FAIL"}</td>
                      <td>{c.question}{c.planted && <small> (with a planted wrong draft)</small>}</td>
                      <td>{c.problems.join("; ")}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
      </section>
    </main>
  );
}
