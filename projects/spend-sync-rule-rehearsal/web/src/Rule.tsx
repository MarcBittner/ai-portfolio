import { useState } from "react";
import { messages, suggest } from "./api";
import type { Book, Cause, Rules, Suggestion, Summary } from "./types";
import { CAUSE, RULE, day, money, plural, ruleOf, seen, why } from "./words";

export function Rule({ book, draft, waiting, sum, cause, onRules }: { book: Book; draft: Rules; waiting: boolean; sum: Summary; cause: Cause; onRules: (r: Partial<Rules>) => void }) {
  const [all, setAll] = useState(false);
  const rule = ruleOf(cause);
  const now = sum.now.breaks.filter((b) => b.cause === cause);
  const then = sum.trial.breaks.filter((b) => b.cause === cause && !now.some((n) => n.ref === b.ref));
  const list = [...then.map((b) => ({ b, fresh: true })), ...now.map((b) => ({ b, fresh: false }))];
  return (
    <section className="panel" id="rule">
      <h2>{CAUSE[cause].name}</h2>
      {rule === "merchants" ? <Merchants book={book} draft={draft} sum={sum} onRules={onRules} /> : rule ? (
        <fieldset>
          <legend>{RULE[rule].question}</legend>
          {Object.entries(RULE[rule].choices).map(([id, text]) => {
            const left = sum.options[rule]?.[id];
            return (
              <label key={id} className={`choice ${draft[rule] === id ? "on" : ""}`}>
                <input type="radio" name={rule} checked={draft[rule] === id} onChange={() => onRules({ [rule]: id })} />
                <span>{text}{book.live[rule] === id && <em>live today</em>}
                  {draft[rule] === id && waiting && <small>Replaying the month...</small>}
                  {draft[rule] === id && !waiting && left && <small className={left.left ? "no" : "yes"}>{left.left ? `Replayed: leaves ${plural(left.left, "purchase")} wrong, ${money(left.amount)}` : "Replayed: clears this fault"}</small>}
                  {draft[rule] === id && !waiting && rule === "key" && <small className={id === "source" ? "yes" : "no"}>{id === "source" ? "A run can be sent again without harm" : "A run that is sent again posts twice"}</small>}
                </span>
              </label>
            );
          })}
          {rule === "equipment" && <p className="soft">The limit is {money(book.equipment_limit)}. Change it under “Check your own month”.</p>}
        </fieldset>
      ) : <p>No sync rule causes this. Someone changed the line by hand, or the source changed after the sync. The corrections set it back to the source.</p>}
      {list.length > 0 && <h3>The purchases</h3>}
      <ul className="cases">
        {(all ? list : list.slice(0, 4)).map(({ b, fresh }, i) => (
          <li key={i}>
            {fresh && <span className="new">new with your draft</span>}
            {b.refs.map((ref) => { const s = seen(book, ref); return <div key={ref} className="seen"><span className="tag">{s.where}</span><span><b>{ref}</b> {s.what}<small>{day(s.date)}, {s.person}, team {s.team}</small></span><b className="num">{money(s.amount)}</b></div>; })}
            <p>{why(book, b)}</p>
          </li>
        ))}
      </ul>
      {list.length > 4 && <button className="link" onClick={() => setAll(!all)}>{all ? "Show fewer" : `Show all ${list.length}`}</button>}
    </section>
  );
}

function Merchants({ book, draft, sum, onRules }: { book: Book; draft: Rules; sum: Summary; onRules: (r: Partial<Rules>) => void }) {
  const [lines, setLines] = useState<Suggestion[]>([]);
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const ask = async () => {
    setBusy(true);
    try { const got = await suggest(book); setLines(got.lines); setNote(got.note); } catch (e) { setNote(messages(e).join(" ")); } finally { setBusy(false); }
  };
  const map = (more: Record<string, string>) => onRules({ merchants: { ...draft.merchants, ...more } });
  const names = [...new Set([...sum.unmapped.map((m) => m.merchant), ...Object.keys(book.draft.merchants).filter((m) => book.draft.merchants[m] !== book.live.merchants[m]),
    ...sum.now.breaks.filter((b) => b.cause === "account").flatMap((b) => book.cards.filter((c) => b.refs.includes(c.id)).map((c) => c.merchant))])];
  const open = lines.filter((l) => l.account && sum.unmapped.some((m) => m.merchant === l.merchant));
  return (
    <div>
      <p>The sync sends a card charge to the account of its merchant. {sum.unmapped.length ? `${plural(sum.unmapped.length, "merchant has", "merchants have")} none, so the money sits in 9999 Suspense.` : "Each merchant has one."}</p>
      {sum.unmapped.length > 0 && <div className="row"><button className="main" onClick={() => void ask()} disabled={busy}>{busy ? "Asking..." : "Suggest accounts"}</button>{open.length > 1 && <button onClick={() => map(Object.fromEntries(open.map((l) => [l.merchant, l.account!])))}>Use all {open.length}</button>}</div>}
      {note && <p className="soft" role="status">{note}</p>}
      {names.map((name) => {
        const s = lines.find((l) => l.merchant === name), m = sum.unmapped.find((x) => x.merchant === name);
        return (
          <div key={name} className="merchant">
            <label><b>{name}</b>{m && <small>{m.kind}, {plural(m.charges, "charge")}, {money(m.amount)}</small>}
              <select value={draft.merchants[name] ?? ""} onChange={(e) => e.target.value && map({ [name]: e.target.value })}>
                <option value="">no account yet</option>{book.accounts.filter((a) => a.active && a.kind !== "clearing" && a.id !== "9999" && a.id !== "1400").map((a) => <option key={a.id} value={a.id}>{a.id} {a.name}</option>)}
              </select></label>
            {s && m && <p>{s.account ? <>Suggestion: <b>{s.account} {book.accounts.find((a) => a.id === s.account)?.name}</b>. </> : ""}{s.reason} <span className="tag">{s.by === "model" ? "by the model, checked" : "by rules"}</span>{s.account && <button onClick={() => map({ [name]: s.account! })}>Use it</button>}
              {s.rejected && <small>The model's own answer was refused: {s.rejected}.</small>}</p>}
          </div>
        );
      })}
    </div>
  );
}
