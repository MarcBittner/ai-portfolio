import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import type { EvalReport } from "../src/ml.ts";
import type { Draft, Answer } from "../src/negotiate.ts";
import type { Review } from "../src/review.ts";

interface Sample { id: string; title: string; hint: string; text: string; question: string }
type Proposal = Draft & { findingId: string; status: string };
interface Session { proposals: Proposal[]; audit: { n: number; at: string; action: string }[] }

async function gql<T>(query: string, variables: object = {}): Promise<T> {
  const res = await fetch("graphql", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ query, variables }) });
  const body = await res.json();
  if (body.errors) throw new Error(body.errors[0].message);
  return body.data;
}

const SCORES = "precision recall support";
const PROPOSAL = "findingId text source tier label checks status precedents { id text }";
const SESSION = `proposals { ${PROPOSAL} } audit { n at action }`;
const pct = (x: number) => `${Math.round(x * 100)}%`;

function Tier({ tier, label }: { tier: string; label: string }) {
  return <span className="chip" title={tier}>{tier === "none" ? "no model call" : `model tier: ${tier} · ${label}`}</span>;
}

function App() {
  const [samples, setSamples] = useState<Sample[]>([]);
  const [sample, setSample] = useState("vendor");
  const [text, setText] = useState("");
  const [question, setQuestion] = useState("");
  const [review, setReview] = useState<(Review & { id: string }) | null>(null);
  const [session, setSession] = useState<Session>({ proposals: [], audit: [] });
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [sendNote, setSendNote] = useState("");
  const [report, setReport] = useState<EvalReport | null>(null);
  const [hot, setHot] = useState<number | null>(null);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");

  const pick = (s: Sample) => {
    setSample(s.id); setText(s.text); setQuestion(s.question);
    setReview(null); setAnswer(null); setSession({ proposals: [], audit: [] }); setSendNote(""); setError("");
  };
  const run = async (what: string, work: () => Promise<void>) => {
    setBusy(what); setError("");
    try { await work(); } catch (e) { setError((e as Error).message); }
    setBusy("");
  };

  useEffect(() => {
    run("load", async () => {
      const d = await gql<{ samples: Sample[]; evaluation: EvalReport }>(
        `{ samples { id title hint text question } evaluation { testContracts testClauses rows { category keyword { ${SCORES} } bm25 { ${SCORES} } model { ${SCORES} } } macro { keyword { ${SCORES} } bm25 { ${SCORES} } model { ${SCORES} } } } }`);
      setSamples(d.samples); setReport(d.evaluation); pick(d.samples[0]);
    });
  }, []);

  const refresh = async (id: string) => setSession((await gql<{ session: Session }>(`query($id: ID!) { session(reviewId: $id) { ${SESSION} } }`, { id })).session);

  const doReview = () => run("review", async () => {
    setAnswer(null); setSendNote("");
    const d = await gql<{ review: Review & { id: string } }>(
      `mutation($text: String!) { review(text: $text) { id risk clauses { n text injection labels { category confidence } } findings { id category severity clause why position } } }`, { text });
    setReview(d.review);
    await refresh(d.review.id);
  });
  const draft = (findingId: string) => run(findingId, async () => {
    await gql(`mutation($r: ID!, $f: ID!) { draft(reviewId: $r, findingId: $f) { findingId } }`, { r: review!.id, f: findingId });
    setSendNote("");
    await refresh(review!.id);
  });
  const decide = (findingId: string, approve: boolean) => run(findingId, async () => {
    await gql(`mutation($r: ID!, $f: ID!, $a: Boolean!) { decide(reviewId: $r, findingId: $f, approve: $a) { audit { n } } }`, { r: review!.id, f: findingId, a: approve });
    await refresh(review!.id);
  });
  const send = () => run("send", async () => {
    setSendNote((await gql<{ send: { message: string } }>(`mutation($r: ID!) { send(reviewId: $r) { sent message } }`, { r: review!.id })).send.message);
    await refresh(review!.id);
  });
  const askIt = () => run("ask", async () => {
    setAnswer((await gql<{ ask: Answer }>(`mutation($r: ID!, $q: String!) { ask(reviewId: $r, question: $q) { text abstained tier label citations checks } }`, { r: review!.id, q: question })).ask);
  });

  const show = (n: number | null) => {
    setHot(n);
    document.getElementById(`clause-${n}`)?.scrollIntoView({ block: "nearest", behavior: "smooth" });
  };

  return (
    <main>
      <h1>Contract clause negotiator</h1>
      <p>Finds the risky clauses in a contract, says why, drafts counter-wording, and sends nothing until a person approves it.</p>
      <p className="mute">Sample contracts are fictional. Not legal advice. Do not paste confidential text into a public demo.</p>

      <section>
        <h2>1. Pick a contract and review it</h2>
        <div className="row">
          {samples.map((s) => <button key={s.id} className={sample === s.id ? "on" : ""} onClick={() => pick(s)}>{s.title}</button>)}
        </div>
        <p className="mute">{samples.find((s) => s.id === sample)?.hint}</p>
        <textarea aria-label="Contract text" value={text} onChange={(e) => setText(e.target.value)} />
        <div className="row">
          <button id="review" className="primary" disabled={!!busy || !text.trim()} onClick={doReview}>{busy === "review" ? "Reviewing…" : "Review contract"}</button>
          {error && <span className="error" role="alert">{error}</span>}
        </div>
      </section>

      {review && (
        <>
          <div className="cols">
            <section>
              <h2 id="findings">2. {review.findings.length} finding{review.findings.length === 1 ? "" : "s"} · overall <span className={review.risk}>{review.risk} risk</span></h2>
              {review.findings.map((f) => {
                const p = session.proposals.find((x) => x.findingId === f.id);
                return (
                  <div className="finding" key={f.id} data-finding={f.category}>
                    <p><span className={`tag ${f.severity}`}>{f.severity}</span><b>{f.category}</b>{" "}
                      {f.clause ? <button onClick={() => show(f.clause)}>show clause {f.clause}</button> : <span className="mute">missing from the contract</span>}</p>
                    <p>{f.why}</p>
                    <p className="mute">Our position: {f.position}</p>
                    <div className="row"><button data-act="draft" disabled={!!busy} onClick={() => draft(f.id)}>{busy === f.id ? "Working… (small CPU model, up to a minute)" : "Draft counter-wording"}</button></div>
                    {p && (
                      <div className="draft">
                        <p><Tier tier={p.tier} label={p.label} /><span className="chip">{p.source === "model" ? "model draft" : "playbook wording"}</span></p>
                        <p>{p.text}</p>
                        <p className="mute">{p.checks}</p>
                        {p.precedents.length > 0 && (
                          <details><summary className="mute">Retrieved wording from public contracts ({p.precedents.length})</summary>
                            {p.precedents.map((x) => <p className="mute" key={x.id}><b>{x.id}</b> {x.text}</p>)}
                          </details>
                        )}
                        <div className="row">
                          {p.status === "proposed" ? (
                            <>
                              <button data-act="approve" className="primary" disabled={!!busy} onClick={() => decide(f.id, true)}>Approve</button>
                              <button disabled={!!busy} onClick={() => decide(f.id, false)}>Reject</button>
                            </>
                          ) : <b>{p.status}</b>}
                        </div>
                      </div>
                    )}
                  </div>
                );
              })}
            </section>
            <section className="side">
              <h2>Clauses and what the classifier saw</h2>
              <div className="clauses">
                {review.clauses.map((c) => (
                  <div key={c.n} id={`clause-${c.n}`} className={`clause ${hot === c.n ? "hot" : ""}`}>
                    <p><b>[{c.n}]</b> {c.text}</p>
                    {c.labels.map((l) => <span className="chip" key={l.category}>{l.category} {pct(l.confidence)}</span>)}
                    {c.injection && <span className="tag high">withheld from the model</span>}
                  </div>
                ))}
              </div>
            </section>
          </div>

          <section>
            <h2>3. Ask the contract</h2>
            <div className="row">
              <input aria-label="Question" value={question} onChange={(e) => setQuestion(e.target.value)} />
              <button id="ask" className="primary" disabled={!!busy || !question.trim()} onClick={askIt}>{busy === "ask" ? "Asking…" : "Ask"}</button>
            </div>
            {answer && (
              <div className="draft" id="answer">
                <p><Tier tier={answer.tier} label={answer.label} />{answer.abstained && <span className="tag medium">abstained</span>}</p>
                <p>{answer.text}</p>
                <p className="mute">{answer.checks}</p>
              </div>
            )}
          </section>

          <section>
            <h2>4. Send the redline</h2>
            <div className="row"><button id="send" disabled={!!busy} onClick={send}>Send to counterparty</button><span id="send-note">{sendNote}</span></div>
            <p className="mute">Audit trail</p>
            {session.audit.map((e) => <p className="mute" key={e.n}>{e.n}. {e.at.slice(11, 19)} UTC · {e.action}</p>)}
          </section>
        </>
      )}

      {report && (
        <section id="eval">
          <h2>How good is the clause finder?</h2>
          <p>Scored on {report.testContracts} real public contracts ({report.testClauses.toLocaleString()} clauses) the classifier never saw. Recall is the share of lawyer-labelled clauses it found; precision is the share of its flags that were right.</p>
          <p className="mute">It is tuned to miss less, so precision is low: that is why a playbook rule has to match the wording before anything is raised above. Classes with few examples are noisy.</p>
          <div className="scroll">
            <table>
              <thead><tr><th>Clause type</th><th>Labelled</th><th>Keyword recall</th><th>BM25 recall</th><th>Classifier recall</th><th>Classifier precision</th></tr></thead>
              <tbody>
                {report.rows.map((r) => <tr key={r.category}><td>{r.category}</td><td>{r.model.support}</td><td>{pct(r.keyword.recall)}</td><td>{pct(r.bm25.recall)}</td><td><b>{pct(r.model.recall)}</b></td><td>{pct(r.model.precision)}</td></tr>)}
                <tr><td><b>Average of classes</b></td><td>{report.macro.model.support}</td><td>{pct(report.macro.keyword.recall)}</td><td>{pct(report.macro.bm25.recall)}</td><td><b>{pct(report.macro.model.recall)}</b></td><td>{pct(report.macro.model.precision)}</td></tr>
              </tbody>
            </table>
          </div>
          <p className="mute">Data: CUAD v1 by The Atticus Project, CC BY 4.0; party names masked. Code and technical details: <a href="https://github.com/MarcBittner/ai-portfolio/tree/main/projects/contract-clause-negotiator#technical-details">README</a>.</p>
        </section>
      )}
    </main>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
