import { useState } from "react";
import { api, ApiError, type Call, type Reread, type Review, type Rule } from "./api";
import { VERDICT, withAnswer } from "./logic";

const MARK: Record<string, string> = { stated: "Yes", only_agreed: "Weak", missing: "Missing", against: "No", not_needed: "Skipped", not_heard: "Not heard" };
const longDate = (iso: string) => new Date(`${iso}T12:00:00`).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric" });

export function Detail({ call, review, rule, undo, onChange, onUndo, onEdit, onRemove, onList }: {
  call: Call; review: Review; rule: Rule; undo: Call | null;
  onChange: (c: Call) => Promise<boolean>; onUndo: () => void; onEdit: () => void; onRemove?: () => void; onList: () => void;
}) {
  const [answer, setAnswer] = useState("");
  const [busy, setBusy] = useState("");
  const [second, setSecond] = useState<Reread | null>(null);
  const [copied, setCopied] = useState("");
  const ask = review.ask[0];
  const rep = review.turns.find((t) => t.who === "rep")?.name ?? "Rep";
  const buyer = [...review.turns].reverse().find((t) => t.who === "buyer")?.name ?? "Buyer";
  // One line can count for two checks. The one that speaks against the meeting gives the colour.
  const evidence = new Map([...review.facts].sort((a, b) => Number(a.status === "against") - Number(b.status === "against"))
    .filter((f) => f.turn).map((f) => [f.turn, f]));

  const saveAnswer = async () => {
    if (!answer.trim() || busy) return;
    setBusy("answer");
    if (await onChange(withAnswer(call, ask.question, answer, rep, buyer))) setAnswer("");
    setBusy("");
  };
  const reread = async () => {
    setBusy("ai");
    try {
      const r = await api.reread(call, rule);
      if (r.findings.length) await onChange({ ...call, ai: [...call.ai, ...r.findings] });
      setSecond(r);
    } catch (e) {
      setSecond({ source: "rules", label: e instanceof ApiError ? e.message : "The second reading failed.", findings: [], added: 0, dropped: [] });
    }
    setBusy("");
  };
  const copy = async () => {
    try { await navigator.clipboard.writeText(review.note); setCopied("Copied"); }
    catch { setCopied("Copying is blocked here. Select the text and copy it."); }
    setTimeout(() => setCopied(""), 3000);
  };

  return (
    <>
      <section className={`verdict ${review.verdict}`} aria-live="polite">
        <button className="link to-list" onClick={onList}>Back to booked meetings</button>
        <p className="kicker">{call.company} · {call.contact}{call.title && `, ${call.title}`} · {call.meeting || "no time set"}</p>
        <h2>{VERDICT[review.verdict]}{review.call_again && `: call again from ${longDate(review.call_again)}`}</h2>
        <p>{review.reason}.</p>
        <p className="next"><b>Next:</b> {review.next_step}</p>
        {review.crm_fixes.map((x) => <p key={x} className="fix"><b>Correct in the CRM:</b> {x}.</p>)}
        <p className="small">
          <button className="link" onClick={onEdit}>Edit this call</button>
          {undo && <button className="link" onClick={onUndo}>Undo last change</button>}
          {onRemove && <button className="link" onClick={onRemove}>Remove this call</button>}
        </p>
      </section>

      {ask && (
        <section className="ask">
          <h3>Ask on the call-back{review.ask.length > 1 && ` (1 of ${review.ask.length})`}</h3>
          <blockquote>{ask.question}</blockquote>
          <p>{ask.why}</p>
          {call.tries[ask.key] && (
            <p className="tries">Try an answer:
              {call.tries[ask.key].map((t) => <button key={t} onClick={() => setAnswer(t)}>"{t}"</button>)}
            </p>
          )}
          <label>What the buyer answered
            <textarea rows={2} maxLength={1500} value={answer} onChange={(e) => setAnswer(e.target.value)} placeholder="Type the buyer's words" />
          </label>
          <button className="primary" disabled={!answer.trim() || !!busy} onClick={saveAnswer}>Save answer and check again</button>
        </section>
      )}

      <section>
        <h3>What the buyer told you</h3>
        <ul className="facts">
          {review.facts.map((f) => (
            <li key={f.key}>
              <span className={`mark ${f.status}`}>{MARK[f.status]}</span>
              <div><b>{f.label}</b><span>{f.text}</span>
                {f.asked && f.quote && <q className="rep">Rep: {f.asked}</q>}
                {f.quote && <q>{f.quote}</q>}
                {f.quote && <small>Line {f.turn}, found by {f.by}</small>}
              </div>
            </li>
          ))}
        </ul>
      </section>

      <section>
        <div className="bar"><h3>The call</h3>
          <button disabled={!!busy} onClick={reread}>{busy === "ai" ? "Reading..." : "Read again with AI"}</button></div>
        <p className="reader" role="status">
          {second ? (second.source === "AI"
            ? `Read by rules and by AI (${second.label}). ${second.added ? `AI found ${second.added} more the rules had missed.` : "AI found nothing new."}`
            : `Read by rules. ${second.label}`)
            : call.ai.length ? "Read by rules and by AI. What AI found was checked against the call." : "Read by rules."}
        </p>
        {second && second.dropped.length > 0 && (
          <details><summary>{second.dropped.length} AI {second.dropped.length === 1 ? "claim" : "claims"} did not pass the check</summary>
            <ul>{second.dropped.map((d) => <li key={d}>{d}</li>)}</ul></details>
        )}
        <ol className="call">
          {review.turns.map((t) => (
            <li key={t.n} className={`${t.who}${evidence.has(t.n) ? ` hit ${evidence.get(t.n)!.status}` : ""}`}>
              <span>{t.n}</span><b>{t.name}</b><p>{t.text}</p>
            </li>
          ))}
        </ol>
      </section>

      <section>
        <div className="bar"><h3>{review.verdict === "ready" ? "Note for the account executive" : "Note for the CRM"}</h3>
          <button onClick={copy}>Copy note</button></div>
        {copied && <p className="reader" role="status">{copied}</p>}
        <pre>{review.note}</pre>
      </section>
    </>
  );
}
