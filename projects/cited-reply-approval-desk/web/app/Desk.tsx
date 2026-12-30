"use client";

import { useEffect, useRef, useState } from "react";

type Passage = { id: string; title: string; text: string };
type Case = { id: string; title: string; from: string; question: string };
type Sentence = { text: string; source: string | null; ok: boolean; reason: string };
type Verdict = { ok: boolean; sentences: Sentence[] };
type Delivery = { delivered: boolean; deadLettered: boolean; log: string[] };

const TOUR = [
  { text: "Start with a draft that is right. Watch it arrive word by word, then read the check under each sentence.", pick: "export" },
  { text: "This draft has a wrong price. The check stops it: 'Approve and send' stays off. Change 2 to 4 and press 'Check again'.", pick: "reminders" },
  { text: "This draft promises money back, which no help page does. Delete that sentence and check again.", pick: "cancel" },
  { text: "No help page covers this question, so the draft writes nothing and leaves it to a person.", pick: "sso" },
  { text: "Back to the first one. Set 'Mail service fails' to 3 times, approve, and see it land on the dead-letter list.", pick: "export" },
];

export default function Desk() {
  const [passages, setPassages] = useState<Passage[]>([]);
  const [cases, setCases] = useState<Case[]>([]);
  const [current, setCurrent] = useState<Case | null>(null);
  const [text, setText] = useState("");
  const [verdict, setVerdict] = useState<Verdict | null>(null);
  const [streaming, setStreaming] = useState(false);
  const [delivery, setDelivery] = useState<Delivery | null>(null);
  const [failures, setFailures] = useState(0);
  const [error, setError] = useState("");
  const [step, setStep] = useState<number | null>(null);
  const source = useRef<EventSource | null>(null);

  useEffect(() => {
    fetch("/api/desk")
      .then((r) => r.json())
      .then((d) => {
        setPassages(d.passages);
        setCases(d.cases);
      })
      .catch(() => setError("The desk did not load. Reload the page."));
    return () => source.current?.close();
  }, []);

  function open(c: Case) {
    source.current?.close();
    setCurrent(c);
    setText("");
    setVerdict(null);
    setDelivery(null);
    setError("");
    setStreaming(true);
    const es = new EventSource(`/api/draft/${c.id}`);
    source.current = es;
    es.addEventListener("token", (e) => setText((t) => t + JSON.parse((e as MessageEvent).data).text));
    es.addEventListener("result", (e) => {
      es.close();
      setStreaming(false);
      setVerdict(JSON.parse((e as MessageEvent).data).verdict);
    });
    es.onerror = () => {
      es.close();
      setStreaming(false);
      setError("The draft was interrupted. Pick the question again.");
    };
  }

  async function post(path: string) {
    setError("");
    const r = await fetch(path, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ caseId: current!.id, text, failures }),
    });
    const body = await r.json();
    if (r.ok) return body;
    if (body.verdict) setVerdict(body.verdict);
    setError(body.error ?? "That did not work.");
    return null;
  }

  function tour(i: number | null) {
    setStep(i);
    if (i === null) return;
    const c = cases.find((x) => x.id === TOUR[i].pick);
    if (c) open(c);
  }

  return (
    <>
      {step === null ? (
        <button className="primary" onClick={() => tour(0)} disabled={!cases.length}>
          Start the guided tour
        </button>
      ) : (
        <section className="tour" aria-live="polite">
          <strong>
            Step {step + 1} of {TOUR.length}
          </strong>
          <p>{TOUR[step].text}</p>
          <button className="primary" onClick={() => tour(step + 1 < TOUR.length ? step + 1 : null)}>
            {step + 1 < TOUR.length ? "Next" : "Finish"}
          </button>{" "}
          <button onClick={() => tour(null)}>Close tour</button>
        </section>
      )}

      <h2>Questions waiting</h2>
      <div className="cases">
        {cases.map((c) => (
          <button key={c.id} aria-pressed={current?.id === c.id} onClick={() => open(c)}>
            {c.title}
          </button>
        ))}
      </div>

      {current && (
        <section>
          <p>
            <strong>{current.from}:</strong> {current.question}
          </p>
          <label htmlFor="reply">Draft reply (you can edit it)</label>
          <textarea
            id="reply"
            rows={6}
            maxLength={1000}
            value={text}
            readOnly={streaming}
            onChange={(e) => {
              setText(e.target.value);
              setVerdict(null);
              setDelivery(null);
            }}
          />
          {streaming && <p>Drafting…</p>}
          {!streaming && verdict && !verdict.sentences.length && <p className="bad">No help page covers this. A person has to answer.</p>}
          {!streaming && verdict && verdict.sentences.length > 0 && (
            <>
              <p className={verdict.ok ? "good" : "bad"}>{verdict.ok ? "All checks passed." : "Stopped: fix the sentences marked ✗."}</p>
              <ul className="checks">
                {verdict.sentences.map((s, i) => (
                  <li key={i} className={s.ok ? "good" : "bad"}>
                    {s.ok ? "✓" : "✗"} {s.text}
                    <small>{s.reason}</small>
                  </li>
                ))}
              </ul>
            </>
          )}
          <div className="actions">
            <button
              disabled={streaming || !text.trim()}
              onClick={async () => {
                const v = await post("/api/check");
                if (v) setVerdict(v);
              }}
            >
              Check again
            </button>
            <label>
              Mail service fails{" "}
              <select value={failures} onChange={(e) => setFailures(Number(e.target.value))}>
                <option value={0}>never</option>
                <option value={1}>1 time</option>
                <option value={3}>3 times</option>
              </select>
            </label>
            <button
              className="primary"
              disabled={streaming || !verdict?.ok}
              onClick={async () => {
                const d = await post("/api/send");
                if (d) setDelivery(d);
              }}
            >
              Approve and send
            </button>
          </div>
          {error && <p className="bad" role="alert">{error}</p>}
          {delivery && (
            <>
              <h3>{delivery.deadLettered ? "Not sent: waiting for a person" : "Sent once"}</h3>
              <ol>
                {delivery.log.map((l, i) => (
                  <li key={i}>{l}</li>
                ))}
              </ol>
            </>
          )}
        </section>
      )}

      <h2>Help pages (the only facts a reply may use)</h2>
      {passages.map((p) => (
        <details key={p.id}>
          <summary>{p.title}</summary>
          <p>{p.text}</p>
        </details>
      ))}
    </>
  );
}
