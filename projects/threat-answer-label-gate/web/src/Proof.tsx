import { useEffect, useState } from "react";
import type { Check, Ruling } from "./types";
import { itemsOf, sayDay, tone, type Item } from "./view";

const SAYS = { agree: "The source agrees", disagree: "The source disagrees", not_found: "Not in the sources" } as const;

function RuleOn({ item, basis, onRule }: { item: Item; basis: string; onRule: (r: Ruling | string) => void }) {
  const [ruling, setRuling] = useState<Ruling["ruling"]>(item.severity || (item.read && item.verdict === "not_found") ? "ok" : "critical");
  const [reason, setReason] = useState("");
  useEffect(() => { setReason(""); }, [item.id]);
  if (item.ruling) {
    return (
      <p className="ruled">You ruled: <b>{item.ruling.ruling === "ok" ? "not an error" : item.ruling.ruling}</b>. {item.ruling.reason}{" "}
        <button type="button" className="quiet" onClick={() => onRule(item.id)}>Take back</button></p>
    );
  }
  const enough = reason.trim().length >= 10;
  return (
    <details className="rule">
      <summary>{item.read ? "Overrule this" : "Rule on this sentence"}</summary>
      <label>Your ruling
        <select value={ruling} onChange={(e) => setRuling(e.target.value as Ruling["ruling"])}>
          <option value="ok">Not an error</option>
          <option value="critical">Critical: leaves the reader exposed</option>
          <option value="major">Major: sends work the wrong way</option>
          <option value="minor">Minor: a slip</option>
        </select>
      </label>
      <label>Reason, kept with the label
        <textarea rows={2} maxLength={500} value={reason} onChange={(e) => setReason(e.target.value)} />
      </label>
      <button type="button" disabled={!enough} onClick={() => onRule({ id: item.id, basis, ruling, reason: reason.trim() })}>Save ruling</button>
      {!enough && <small> Write at least 10 characters.</small>}
    </details>
  );
}

export function Proof({ check, open, onRule }: { check: Check; open: string | null; onRule: (r: Ruling | string) => void }) {
  const all = [...itemsOf(check.answers.A), ...itemsOf(check.answers.B)];
  const item = all.find((i) => i.id === open);
  if (!item) return <aside className="proof" aria-label="Proof"><h2>Proof</h2><p>Click a marked passage to see what the source says.</p></aside>;
  const side = check.answers.A.findings.some((f) => f.id === item.id) || check.answers.A.unread.some((u) => u.id === item.id) ? "A" : "B";
  const near = item.start < 0 ? [] : itemsOf(check.answers[side]).filter((i) => i.id !== item.id && i.read && i.start < item.end && item.start < i.end);
  return (
    <aside className="proof" aria-label="Proof">
      <h2>Proof</h2>
      <p className="where">Answer {side}{item.start < 0 ? " leaves out" : " says"}</p>
      <blockquote>{item.read ? item.quote || item.title : item.text}</blockquote>
      {item.read ? (
        <>
          <p><span className={`tag ${tone(item)}`}>{item.ruling ? "Overruled by you" : SAYS[item.verdict]}</span>{" "}
            {item.severity && <span className={`tag ${item.severity}`}>{item.severity}</span>}</p>
          <p className="because">{item.because}</p>
          {item.severity && <p className="harm">{item.harm}</p>}
          {item.evidence.length > 0 && (
            <ul className="sources">
              {item.evidence.map((e, n) => (
                <li key={n}><b>{e.ref}</b>{e.date && <span>, {sayDay(e.date)}</span>}<q>{e.text}</q></li>
              ))}
            </ul>
          )}
          {item.newest && (
            <p className="later"><b>Newer sources change this.</b> {item.newest.because}{" "}
              {item.newest.evidence[0] && `(${item.newest.evidence[0].ref}, ${sayDay(item.newest.evidence[0].date)})`}</p>
          )}
          {near.map((i) => i.read && <p key={i.id} className="near"><span className={`tag ${tone(i)}`}>{i.title}</span> {i.because}</p>)}
          {item.found_by === "model" && <p className="near">A model pointed at this passage. The verdict comes from code.</p>}
        </>
      ) : (
        <p className="because">The rules found no claim here that they can check. Read it yourself. If it misleads, rule on it.</p>
      )}
      <RuleOn key={item.id} item={item} basis={check.basis} onRule={onRule} />
    </aside>
  );
}
