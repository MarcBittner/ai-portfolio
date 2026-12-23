import { FormEvent, useEffect, useState } from "react";
import { Answer, Check, Desk, call } from "./api";
import { status, usd } from "./format";

const EXAMPLES = [
  "How much do we owe The Paper Harbors for Q3?",
  "And for Q2?",
  "Has Nia Solstice recouped the advance?",
  "How much do we owe Kestrel Nine for Q3?",
  "Which contracts expire soon?",
  "What does the scanned side letter for Dusty Okafor say?",
];
const CHANGES: Record<string, string> = {
  current: "Current release",
  exact_words: "Proposed: search contracts by exact words only",
  no_reserve: "Proposed: skip the reserve holdback in payouts",
};
const TABS = ["Ask", "Approvals", "Release check"] as const;

export function App() {
  const [tab, setTab] = useState<(typeof TABS)[number]>("Ask");
  const [desk, setDesk] = useState<Desk>();
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState<Answer>();
  const [check, setCheck] = useState<Check>();
  const [change, setChange] = useState("current");
  const [reviewer, setReviewer] = useState("");
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);

  const refresh = () => call<Desk>("/api/desk").then(setDesk);

  async function run(work: () => Promise<void>) {
    setBusy(true);
    setNote("");
    try {
      await work();
      await refresh();
    } catch (e) {
      setNote((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  useEffect(() => { void run(async () => {}); }, []);

  const ask = (q: string) => run(async () => {
    setQuestion(q);
    const context = answer ? { artist: answer.artist, intent: answer.intent, period: answer.period } : {};
    setAnswer(await call<Answer>("/api/ask", { question: q, context }));
  });

  const submit = (e: FormEvent) => { e.preventDefault(); void ask(question); };
  const waiting = desk?.approvals.filter((a) => a.status === "waiting").length ?? 0;

  return (
    <main>
      <header>
        <h1>Royalty answer desk</h1>
        <p>Ask what an artist is owed and why. Figures come from streaming statements and contract terms, every answer
          cites its clause, and a person approves every payment. All data is invented.</p>
      </header>
      <nav>
        {TABS.map((t) => (
          <button key={t} className={t === tab ? "on" : ""} onClick={() => { setTab(t); setNote(""); }}>
            {t}{t === "Approvals" && waiting > 0 ? ` (${waiting})` : ""}
          </button>
        ))}
        <button className="quiet" disabled={busy} onClick={() => run(async () => {
          await call("/api/reset", {});
          setAnswer(undefined);
          setCheck(undefined);
          setQuestion("");
        })}>Reset sample data</button>
      </nav>
      {note && <p className="note" role="alert">{note}</p>}

      {tab === "Ask" && (
        <>
          <section>
            <form onSubmit={submit}>
              <input aria-label="Question" value={question} maxLength={300} placeholder="Ask about an artist's statement or contract"
                onChange={(e) => setQuestion(e.target.value)} />
              <button type="submit" disabled={busy || question.trim().length < 3}>Ask</button>
            </form>
            <div className="chips">
              {EXAMPLES.map((q) => <button key={q} disabled={busy} onClick={() => ask(q)}>{q}</button>)}
            </div>
          </section>
          {answer && (
            <section className="answer" aria-live="polite">
              <p className="asked">{answer.question}</p>
              <p className="text">{answer.text}</p>
              <p className="meta">{answer.source}. {answer.checked}</p>
              {answer.can_request && (
                <button disabled={busy} onClick={() => run(async () => {
                  await call("/api/approvals", { artist_id: answer.artist_id, period: answer.period });
                  setNote("Sent for approval. Open the Approvals tab to decide.");
                })}>Send {answer.period} payment for approval</button>
              )}
              <div className="cols">
                {answer.figures.length > 0 && (
                  <div className="scroll">
                    <h3>Figures</h3>
                    <table><tbody>
                      {answer.figures.map((f) => <tr key={f.label}><th>{f.label}</th><td>{f.value}</td></tr>)}
                    </tbody></table>
                  </div>
                )}
                {answer.citations.length > 0 && (
                  <div>
                    <h3>Contract clauses used</h3>
                    {answer.citations.map((c) => (
                      <blockquote key={c.ref + c.title} className={c.flagged ? "flag" : ""}>
                        <b>{c.ref} {c.title}</b>
                        {c.flagged && <em> Contains instructions aimed at software</em>}
                        <br />{c.text}
                      </blockquote>
                    ))}
                  </div>
                )}
              </div>
              <details>
                <summary>What the agent did ({answer.steps.length} steps, {answer.ms} ms)</summary>
                <ol>{answer.steps.map((s, i) => <li key={i}><b>{s.step}</b> {s.detail} <small>{s.ms} ms</small></li>)}</ol>
              </details>
            </section>
          )}
          <section>
            <h2>Roster, {desk?.period}</h2>
            <div className="scroll">
              <table>
                <thead><tr><th>Artist</th><th>Gross receipts</th><th>Payable</th><th>Unrecouped</th><th>Term ends</th><th>Status</th></tr></thead>
                <tbody>
                  {desk?.roster.map((a) => (
                    <tr key={a.id}>
                      <th>{a.name}</th><td>{usd(a.gross)}</td><td>{usd(a.payable)}</td><td>{usd(a.unrecouped)}</td>
                      <td>{a.term_ends}</td><td><span className={`tag ${a.hold ? "bad" : ""}`}>{status(a)}</span></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {desk && (
              <p className="meta">Live checks since reset: {desk.stats.asked} questions, {desk.stats.refused} declined,{" "}
                {desk.stats.rejected} model drafts rejected, median {desk.stats.median_ms} ms.</p>
            )}
          </section>
        </>
      )}

      {tab === "Approvals" && (
        <section>
          <h2>Payments waiting for a person</h2>
          <label>Your name <input value={reviewer} maxLength={60} onChange={(e) => setReviewer(e.target.value)} /></label>
          {desk?.approvals.length === 0 && <p>Nothing yet. Ask what an artist is owed, then send it for approval.</p>}
          {desk && desk.approvals.length > 0 && (
            <div className="scroll">
              <table>
                <thead><tr><th>Artist</th><th>Period</th><th>Amount</th><th>Status</th><th>Decision</th></tr></thead>
                <tbody>
                  {desk.approvals.map((a) => (
                    <tr key={a.id}>
                      <th>{a.name}</th><td>{a.period}</td><td>{usd(a.amount)}</td><td>{a.status}</td>
                      <td>{a.status === "waiting" && [true, false].map((approve) => (
                        <button key={String(approve)} disabled={busy || reviewer.trim().length < 2}
                          onClick={() => run(async () => { await call(`/api/approvals/${a.id}/decide`, { approve, reviewer }); })}>
                          {approve ? "Approve" : "Reject"}
                        </button>
                      ))}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          <h3>Audit trail</h3>
          <ul>{desk?.audit.map((e, i) => <li key={i}>{new Date(e.at).toLocaleTimeString()} <b>{e.actor}</b>: {e.event}</li>)}</ul>
        </section>
      )}

      {tab === "Release check" && (
        <section>
          <h2>Release check</h2>
          <p>Twelve questions with known answers run against a change before it ships. One failure blocks the release.</p>
          <select aria-label="Change to test" value={change} onChange={(e) => { setChange(e.target.value); setCheck(undefined); }}>
            {Object.entries(CHANGES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </select>
          <button disabled={busy} onClick={() => run(async () => setCheck(await call<Check>("/api/release-check", { change })))}>
            Run check
          </button>
          {check && (
            <>
              <p className={check.passed === check.total ? "verdict ok" : "verdict bad"}>
                {check.passed} of {check.total} passed. {check.passed === check.total ? "Safe to release." : "Release blocked."}
              </p>
              <div className="scroll">
                <table>
                  <thead><tr><th>Question</th><th>Result</th></tr></thead>
                  <tbody>
                    {check.cases.map((c) => (
                      <tr key={c.question}><th>{c.question}</th><td>{c.passed ? "Pass" : `Fail: ${c.why}`}</td></tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          )}
        </section>
      )}
    </main>
  );
}
