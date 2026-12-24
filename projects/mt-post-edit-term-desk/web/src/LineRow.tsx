import { useEffect, useRef, useState, type ReactNode } from "react";
import { askReading, batchOf, choose, confirm, findingsOf, keep, reopen, write, type Desk } from "./desk";
import { acceptModelEdit, approvedFor, checkLine, readSource, ruleEdit } from "./engine/check";
import { fold } from "./engine/text";
import type { Finding, Line } from "./engine/types";

interface Props {
  desk: Desk; line: Line; active: boolean; waiting: boolean; model: boolean;
  open: () => void; change: (f: (d: Desk) => Desk) => void; confirmed: (d: Desk) => void;
}
interface Suggestion { for: string; text: string; by: string; notes: string[]; left: string[] }

/** The part that differs between two texts, widened to whole words where the language has spaces. */
function Diff({ from, to }: { from: string; to: string }) {
  let a = 0;
  while (a < Math.min(from.length, to.length) && from[a] === to[a]) a++;
  let z = 0;
  while (z < Math.min(from.length, to.length) - a && from[from.length - 1 - z] === to[to.length - 1 - z]) z++;
  if (/ /.test(from)) {
    while (a > 0 && to[a - 1] !== " ") a--;
    while (z > 0 && to[to.length - z] !== " ") z--;
  }
  const cut = (t: string) => t.slice(a, t.length - z);
  return <p className="diff">{to.slice(0, a)}{cut(from) && <del>{cut(from)}</del>}{cut(from) && cut(to) && " "}<ins>{cut(to)}</ins>{to.slice(to.length - z)}</p>;
}

export function LineRow({ desk, line, active, waiting, model, open, change, confirmed }: Props) {
  const b = batchOf(desk);
  const i = desk.lines.indexOf(line);
  const terms = readSource(b, i);
  const blocking = findingsOf(desk, line.id);
  const hints = active ? checkLine(b, i).filter((f) => !f.blocking) : [];
  const [suggestion, setSuggestion] = useState<Suggestion | null>(null);
  const [busy, setBusy] = useState(false);
  const live = useRef(line.target);
  live.current = line.target;
  const shown = suggestion?.for === line.target ? suggestion : null;
  useEffect(() => { if (!active) setSuggestion(null); }, [active]);

  const source: ReactNode[] = [];
  let at = 0;
  for (const t of terms) {
    source.push(line.source.slice(at, t.start), <mark key={t.start} className={t.entry ? "" : "unclear"}>{line.source.slice(t.start, t.end)}</mark>);
    at = t.end;
  }
  source.push(line.source.slice(at));

  const state = line.confirmed ? (waiting ? ["Confirmed, provisional", "wait"] : ["Confirmed", "ok"])
    : line.reopened ? ["Came back", "bad"] : blocking.length ? [`${blocking.length} ${blocking.length === 1 ? "finding" : "findings"}`, "bad"] : ["Not confirmed", "none"];

  async function suggest() {
    const asked = line.target;
    const rule = ruleEdit(b, i);
    const byRule = (why: string): Suggestion => ({ for: asked, text: rule.text, notes: rule.changes, left: rule.left.map((f) => f.message), by: `Edit made by rules${why}` });
    if (!model) return setSuggestion(byRule(", no language model is connected"));
    setBusy(true);
    let result: Suggestion;
    try {
      const reply = await fetch("/api/edit", {
        method: "POST", headers: { "content-type": "application/json" }, signal: AbortSignal.timeout(25_000),
        body: JSON.stringify({
          locale: desk.locale, source: line.source, target: asked, faults: blocking.map((f) => f.message.slice(0, 400)),
          terms: terms.flatMap((t) => { const w = t.entry && approvedFor(b, t.entry); return w ? [`${t.term} = ${w.base}`.slice(0, 400)] : []; }),
        }),
      });
      const data = await reply.json();
      if (!reply.ok) result = byRule(`: ${data.reason ?? "the model could not take this line"}`);
      else {
        const no = acceptModelEdit(b, i, data.text);
        result = no ? byRule(`. The model’s edit was refused: ${no}`)
          : { for: asked, text: data.text.trim(), notes: [], left: blocking.filter((f) => f.kind === "reading").map((f) => f.message), by: `Edit by ${data.label}. It passed the same checks as your own edits` };
      }
    } catch {
      result = byRule(": the model did not answer");
    }
    setBusy(false);
    if (live.current === asked) setSuggestion(result);
  }
  const take = (andConfirm: boolean) => {
    const text = shown!.text;
    setSuggestion(null);
    const next = (d: Desk) => { const w = write(d, line.id, text); return andConfirm ? confirm(w, line.id) : w; };
    change(next);
    if (andConfirm) confirmed(next(desk));
  };

  return (
    <li data-line={line.id} className={`line ${active ? "active" : ""} ${state[1]}`}>
      <button className="top" onClick={open} aria-expanded={active} aria-label={`Line ${line.id}, ${state[0]}`}>
        <span className="num">{line.id}</span>
        <span className={`state ${state[1]}`}>{state[0]}</span>
      </button>
      <p className="source" lang="en">{source}</p>
      {!active && <div className="target" onClick={open}><p lang={desk.locale}>{line.target || "(empty)"}</p>
        {!line.confirmed && blocking[0] && <p className="why">{blocking[0].message}</p>}</div>}
      {active && (
        <div className="edit">
          {line.reopened && !line.confirmed && <p className="back">Came back: {line.reopened}.</p>}
          <textarea lang={desk.locale} aria-label={`Target of line ${line.id}`} rows={3} maxLength={3000} value={line.target}
            onChange={(e) => change((d) => write(d, line.id, e.target.value))} />
          {blocking.map((f) => <FindingRow key={`${f.key}:${line.target}`} f={f} desk={desk} line={line} change={change} />)}
          {hints.map((f) => <p key={f.key} className="hint">{f.message}</p>)}
          {shown && (
            <div className="suggestion">
              <p className="by">{shown.by.replace(/\.$/, "")}.</p>
              {shown.text === line.target ? <p>Rules cannot correct this line. Edit it by hand.</p> : (
                <>
                  <div lang={desk.locale}><Diff from={line.target} to={shown.text} /></div>
                  {shown.notes.length > 0 && <p className="dim">Changed {shown.notes.join("; ")}. Rules do not change adjectives or verbs, so read the line once.</p>}
                  {shown.left.map((x) => <p key={x} className="why">Still open: {x}</p>)}
                </>
              )}
              <div className="row">
                {shown.text !== line.target && !shown.left.length && <button onClick={() => take(true)}>Use edit and confirm</button>}
                {shown.text !== line.target && <button className="quiet" onClick={() => take(false)}>Use edit</button>}
                <button className="quiet" onClick={() => setSuggestion(null)}>Close</button>
              </div>
            </div>
          )}
          {!shown && (
            <div className="row">
              {line.confirmed ? <button className="quiet" onClick={() => change((d) => reopen(d, line.id))}>Open again</button> : (
                <>
                  {blocking.some((f) => f.kind !== "reading") && <button disabled={busy} onClick={suggest}>{busy ? "Asking the model…" : "Suggest an edit"}</button>}
                  <button className={blocking.length ? "quiet" : ""} disabled={blocking.length > 0} onClick={() => { change((d) => confirm(d, line.id)); confirmed(confirm(desk, line.id)); }}>Confirm line</button>
                  {blocking.length > 0 && <span className="dim">Settle the {blocking.length === 1 ? "finding" : "findings"} first.</span>}
                </>
              )}
              {line.target !== line.machine && <button className="quiet" onClick={() => change((d) => write(d, line.id, line.machine))}>Back to machine text</button>}
            </div>
          )}
          {terms.length > 0 && (
            <ul className="terms" aria-label="Glossary terms in this line">
              {terms.map((t) => (
                <li key={t.start}>
                  <b>{t.term}</b> {t.entry ? <>→ <span lang={desk.locale}>{approvedFor(b, t.entry)?.base ?? "no approved word yet"}</span></> : "→ meaning not clear"}
                  {t.candidates.length > 1 && t.entry && (
                    <label> means <select value={t.entry.id} onChange={(e) => change((d) => choose(d, line.id, fold(t.term), e.target.value))}>
                      {t.candidates.map((c) => <option key={c.id} value={c.id}>{c.reading || c.approved?.base}</option>)}
                    </select> {t.why && <span className="dim">({t.why})</span>}</label>
                  )}
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </li>
  );
}

function FindingRow({ f, desk, line, change }: { f: Finding; desk: Desk; line: Line; change: Props["change"] }) {
  const [asking, setAsking] = useState(false);
  const [reason, setReason] = useState("");
  const candidates = f.kind === "reading" ? batchOf(desk).entries.filter((e) => fold(e.term) === f.term) : [];
  return (
    <div className="finding">
      <p>{f.message}</p>
      {f.kind === "reading" ? (
        <div className="row">
          {candidates.map((c) => <button key={c.id} className="quiet" onClick={() => change((d) => choose(d, line.id, f.term!, c.id))}>It means {c.reading || c.approved?.base}</button>)}
          <button onClick={() => change((d) => askReading(d, line.id, f.term!, candidates.map((c) => c.id)))}>Ask the project team</button>
        </div>
      ) : asking ? (
        <form className="row" onSubmit={(e) => { e.preventDefault(); change((d) => keep(d, line.id, f, reason)); }}>
          <input aria-label="Reason" autoFocus placeholder="Reason, goes into the file" maxLength={200} value={reason} onChange={(e) => setReason(e.target.value)} />
          <button className="quiet" disabled={!reason.trim()}>Keep with this reason</button>
          <button type="button" className="quiet" onClick={() => setAsking(false)}>Cancel</button>
        </form>
      ) : f.kind !== "empty" && <button className="link" onClick={() => setAsking(true)}>Keep as it is</button>}
    </div>
  );
}
