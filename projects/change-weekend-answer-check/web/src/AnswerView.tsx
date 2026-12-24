import { useEffect, useRef, useState } from "react";
import { Timeline } from "./Timeline";
import { score, steps } from "./view";
import type { Answer, Finding, Grade, Scenario } from "./types";

const KIND = { rule: "Breaks a rule", fact: "Contradicts the brief", missing: "Not stated", scope: "Leaves out work that fits" };

function Item({ f, quote, picked, onPick, onSetAside }: {
  f: Finding; quote: string | null; picked: boolean; onPick: () => void; onSetAside: (reason: string) => void;
}) {
  const [asking, setAsking] = useState(false);
  const [reason, setReason] = useState("");
  return (
    <li className={`finding ${f.kind} ${picked ? "picked" : ""} ${f.disputed ? "aside" : ""}`}>
      <button className="pick" onClick={onPick}>
        <span className="kind">{f.change ?? "Whole plan"} · {f.title ?? KIND[f.kind]}</span>
        <span>{f.text}</span>
      </button>
      {picked && quote && <blockquote>Line {f.line! + 1}: {quote}</blockquote>}
      {f.disputed ? (
        <p className="why">Set aside: {f.disputed} <button className="link" onClick={() => onSetAside("")}>Count it again</button></p>
      ) : asking ? (
        <form className="why" onSubmit={(e) => { e.preventDefault(); if (reason.trim()) { onSetAside(reason.trim()); setAsking(false); } }}>
          <label>Your reason, printed on the evaluation sheet
            <input value={reason} maxLength={300} onChange={(e) => setReason(e.target.value)} autoFocus />
          </label>
          <button disabled={!reason.trim()}>Set aside</button>
          <button type="button" className="link" onClick={() => setAsking(false)}>Cancel</button>
        </form>
      ) : <button className="link" onClick={() => setAsking(true)}>I disagree</button>}
    </li>
  );
}

const LONGEST = 12000;

export function AnswerView({ a, g, sc, busy, onChange, onCorrect, onSheet, onReadRest }: {
  a: Answer; g: Grade; sc: Scenario; busy: string; onChange: (patch: Partial<Answer>) => void;
  onCorrect: () => void; onSheet: () => void; onReadRest: () => void;
}) {
  const [picked, setPicked] = useState<string | null>(null);
  const [draft, setDraft] = useState<string | null>(a.text ? null : "");
  const box = useRef<HTMLOListElement>(null);
  const finding = g.findings.find((f) => f.key === picked);
  const change = finding?.change ?? (picked?.includes(":") ? null : picked);
  const line = finding ? finding.line : g.steps.find((s) => s.change === change)?.line ?? null;
  const count = (k: Finding["kind"][]) => g.findings.filter((f) => k.includes(f.kind) && !f.disputed).length;
  const aside = (k: Finding["kind"][]) => g.findings.filter((f) => k.includes(f.kind) && f.disputed).length;
  const written = g.writing.filter((w) => w.ok).length;

  useEffect(() => {
    const el = line === null ? null : box.current?.children[line] as HTMLElement | undefined;
    if (el && box.current) box.current.scrollTo({ top: el.offsetTop - box.current.clientHeight / 3, behavior: "smooth" });
  }, [line, picked]);

  const rules = count(["rule"]), wrong = count(["fact"]), gaps = count(["missing", "scope"]);
  const kind = g.verdict.split(" ")[0].toLowerCase();
  const editor = (
    <form onSubmit={(e) => { e.preventDefault(); onChange({ text: draft ?? "", quotes: [], edits: undefined, note: undefined }); setDraft(null); }}>
      <textarea aria-label="Answer text" rows={18} maxLength={LONGEST} value={draft ?? ""} onChange={(e) => setDraft(e.target.value)}
        placeholder={`One line per change reads best, for example:\n${sc.changes[0].id} ${sc.windows[0].opens}, ${sc.changes[0].can_do[0]}, backout ${sc.changes[0].backout} min`} />
      {(draft?.length ?? 0) >= LONGEST && <p className="small">The box is full at 12,000 characters. Anything after that was cut off.</p>}
      <button className="main" disabled={!draft?.trim()}>Check this answer</button>
      {a.text && <button type="button" className="link" onClick={() => setDraft(null)}>Cancel</button>}
    </form>
  );
  if (!a.text.trim()) return (
    <section className="panel">
      <h3>Paste an answer to this brief</h3>
      <p className="small">It is graded by the same rules as the samples. Name each change by its number or title, and give a start time and an owner.</p>
      {editor}
    </section>
  );
  return (
    <>
      <section className={`verdict ${kind}`} aria-live="polite">
        <div>
          <h2>{g.verdict}</h2>
          <p>{g.headline}</p>
          {!g.proven && <p className="small">The search was cut short on this brief, so better plans may exist.</p>}
        </div>
        <dl>
          <div className={rules ? "no" : "yes"}><dt>Technical soundness</dt><dd>{score(rules, aside(["rule"]), "rule broken", "rules broken", "No rule broken")}</dd></div>
          <div className={wrong ? "no" : "yes"}><dt>Accuracy</dt><dd>{score(wrong, aside(["fact"]), "wrong statement", "wrong statements", "Matches the brief")}</dd></div>
          <div className={gaps ? "no" : "yes"}><dt>Completeness</dt><dd>{score(gaps, aside(["missing", "scope"]), "gap", "gaps", "Nothing missing")}</dd></div>
          <div className={written < g.writing.length ? "no" : "yes"}><dt>Writing</dt><dd>{written} of {g.writing.length} points</dd></div>
        </dl>
        <div className="actions">
          {(g.verdict === "Reject" || g.verdict === "Revise") && (
            <button className="main" onClick={onCorrect} disabled={!!busy}>{busy === "correct" ? "Working out the fix" : "Write the corrected answer"}</button>
          )}
          <button onClick={onSheet} disabled={!!busy}>Download evaluation sheet</button>
        </div>
      </section>

      {a.note && <p className="note">{a.note}</p>}
      {a.edits && (
        <section className="panel">
          <h3>What had to change: {a.edits.length} of {steps(sc.changes.length)}</h3>
          <p className="small">{a.proven === false ? "A correction that works. The search was cut short, so a smaller one may exist." : "The smallest correction that works."} The other start times and owners were kept.{a.asideKept && " It follows every rule of the brief, also where you set a finding aside."}</p>
          {a.edits.length > 0 && <div className="scroll"><table className="edits">
            <thead><tr><th>Change</th><th>The answer said</th><th>Now</th></tr></thead>
            <tbody>{a.edits.map((e) => <tr key={e.change}><td><b>{e.change}</b> {e.title}</td><td data-label="The answer said">{e.from}</td><td data-label="Now">{e.to}</td></tr>)}</tbody>
          </table></div>}
          {!!a.stated?.length && <><p><b>Wrong statements put right</b></p><ul className="stated">{a.stated.map((x) => <li key={x}>{x}</li>)}</ul></>}
        </section>
      )}

      <section className="panel">
        <h3>The plan on the clock</h3>
        <Timeline g={g} sc={sc} picked={change} onPick={(c) => setPicked(g.findings.find((f) => f.change === c && !f.disputed)?.key ?? c)} />
        <p className="small">Each backout is checked as if only that change failed. What it does to later work is yours to judge.</p>
      </section>

      <div className="two">
        <section className="panel">
          <h3>Findings</h3>
          {g.findings.length ? (
            <ul className="findings">{g.findings.map((f) => (
              <Item key={f.key} f={f} quote={f.line === null ? null : g.lines[f.line]} picked={picked === f.key} onPick={() => setPicked(f.key)}
                onSetAside={(reason) => onChange({ disputes: { ...a.disputes, [f.key]: reason } })} />
            ))}</ul>
          ) : <p>Nothing to put right.</p>}
          {g.unread.length > 0 && (
            <div className="unread">
              <p>Not fully read: {g.unread.join(", ")}. A model can point to the sentence. Code then checks that the sentence is in the answer and reads the time from it.</p>
              <button onClick={onReadRest} disabled={!!busy}>{busy === "read" ? "Looking" : "Find the rest with AI"}</button>
            </div>
          )}
          <h3>Writing</h3>
          <ul className="writing">{g.writing.map((w) => (
            <li key={w.name} className={w.ok ? "yes" : "no"}><b>{w.ok ? "Yes" : "No"}</b><span>{w.name}{w.note && <small>{w.note}</small>}</span></li>
          ))}</ul>
          <p className="small">Code checks that these points are present. Tone is yours to judge.</p>
        </section>

        <section className="panel">
          <div className="head">
            <h3>The answer</h3>
            {draft === null && <button className="link" onClick={() => setDraft(a.text)}>Edit answer</button>}
          </div>
          {draft === null ? (
            <ol className="answer" ref={box} tabIndex={0} aria-label="The answer, line by line">
              {g.lines.map((x, n) => <li key={n} className={`${n === line ? "picked" : ""} ${g.findings.some((f) => f.line === n && !f.disputed) ? "flag" : ""}`}>{x || "\u00a0"}</li>)}
            </ol>
          ) : editor}
        </section>
      </div>
    </>
  );
}
