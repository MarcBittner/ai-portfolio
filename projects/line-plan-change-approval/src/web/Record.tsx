import type { View } from "../server/view";
import type { Send } from "./App";

export function RecordPanel({ view, send }: { view: View; send: Send }) {
  const { undo, request, record } = view;
  const why = !request ? "Ask the assistant first." : request.undone ? "This request is already undone."
    : !undo ? "Nothing to undo: you have not said yes to anything." : undo.blocked && `Undo cannot be pressed as things stand: ${undo.blocked}`;
  return (
    <section id="record">
      <h2>The record</h2>
      <p>Who asked, what the assistant proposed, who said yes. Lines are added and never removed until you reset.</p>
      {record.length ? (
        <ol className="record">{record.map((l) => <li key={l.n}><b>{l.who}</b> {l.text}</li>)}</ol>
      ) : <p className="empty">Nothing yet.</p>}
      {undo && !undo.blocked && (
        <div className="preview">
          <p>Pressing it puts back all of this at once:</p>
          <ul>
            {undo.restore.map((r) => <li key={r}>{r}</li>)}
            {!undo.restore.length && <li>nothing: a person has since changed every field it changed</li>}
          </ul>
          {undo.kept.map((k) => <p key={k} className="warn">Kept: {k}.</p>)}
          {undo.warnings.map((w) => <p key={w} className="warn">Going back will break a rule. {w}</p>)}
        </div>
      )}
      <button className="primary" disabled={!undo || !!undo.blocked} onClick={() => send("/api/undo")}>Undo this request</button>
      {why && <p className="fine">{why}</p>}
    </section>
  );
}
