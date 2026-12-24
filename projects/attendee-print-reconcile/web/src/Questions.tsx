import { useEffect, useState } from "react";
import type { Question } from "./engine/types";
import { clientMessage, effectOf, type Result, type Work } from "./state";

const SHOWN = 10;
const DATES = ["Registered", "Last modified"];

export function Questions({ result, work, answer }: { result: Result; work: Work; answer: (id: string, value: string | null) => void }) {
  const { questions, answered } = result.plan!;
  return (
    <>
      {questions.length === 0 && <p className="empty">{answered.length ? "Every question is answered." : "Nothing to ask. Every row could be placed by rule."}</p>}
      {questions.length > 0 && <ClientMessage text={clientMessage(result.plan!)} />}
      {questions.slice(0, SHOWN).map((q) => (
        <article className="question" key={q.id}>
          <h3>{q.title}</h3>
          <p>{q.why}</p>
          <Facts q={q} />
          <div className="options">
            {q.options.map((o) => (
              <button key={o.value} onClick={() => answer(q.id, o.value)}>
                {o.label}
                <Effect {...{ result, work }} id={q.id} value={o.value} />
              </button>
            ))}
          </div>
        </article>
      ))}
      {questions.length > SHOWN && <p className="empty">{questions.length - SHOWN} more appear as you answer these.</p>}
      {answered.length > 0 && (
        <section className="answered">
          <h3>Answered</h3>
          <ul>
            {answered.map((q) => (
              <li key={q.id}>
                <span>{q.title} <b>{q.options.find((o) => o.value === q.answer)?.label}</b></span>
                <button className="link" onClick={() => answer(q.id, null)}>Take back</button>
              </li>
            ))}
          </ul>
        </section>
      )}
    </>
  );
}

/** With large files each effect is worked out on its own, so that the page stays quick to the touch. */
function Effect({ result, work, id, value }: { result: Result; work: Work; id: string; value: string }) {
  const small = result.reads.registration.rows.length <= 500;
  const [later, setLater] = useState("");
  useEffect(() => {
    if (small) return;
    setLater("");
    const t = setTimeout(() => setLater(effectOf(result, work, id, value)), 50);
    return () => clearTimeout(t);
  }, [result, work, id, value, small]);
  return <small>{small ? effectOf(result, work, id, value) : later || "\u2026"}</small>;
}

function Facts({ q }: { q: Question }) {
  const labels = [...new Set(q.evidence.flatMap((e) => e.facts.map(([k]) => k)))].filter((k) => q.evidence.some((e) => e.facts.some(([n, v]) => n === k && v)));
  const value = (i: number, k: string) => q.evidence[i].facts.find(([n]) => n === k)?.[1] ?? "";
  return (
    <div className="scroll">
      <table className={q.evidence.length > 2 ? "facts wide" : "facts"}>
        <thead><tr><th />{q.evidence.map((e) => <th key={e.source}>{e.source}</th>)}</tr></thead>
        <tbody>
          {labels.map((k) => {
            const all = q.evidence.map((_, i) => value(i, k));
            const differs = !DATES.includes(k) && new Set(all.filter(Boolean).map((x) => x.toLowerCase())).size > 1;
            return <tr key={k} className={differs ? "differs" : ""}><th>{k}</th>{all.map((v, i) => <td key={i}>{v}</td>)}</tr>;
          })}
        </tbody>
      </table>
    </div>
  );
}

function ClientMessage({ text }: { text: string }) {
  const [said, setSaid] = useState("");
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text);
      setSaid("Copied. Paste it into your email.");
    } catch {
      setSaid("This browser blocks copying. Select the text below.");
    }
  };
  return (
    <details className="message">
      <summary>Questions for the client, ready to send</summary>
      <textarea readOnly value={text} rows={9} aria-label="Message to the client" />
      <button onClick={copy}>Copy the message</button> <span role="status">{said}</span>
    </details>
  );
}
