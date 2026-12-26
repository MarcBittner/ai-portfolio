import type { Plan, Row, Start } from "./types";
import { pieces } from "./view";

interface Props {
  info: Start; text: string; plan: Plan | null; label: string | null; active: Row | null; busy: string;
  onText: (t: string) => void; onEdit: () => void; onRead: (r: "auto" | "wrong") => void;
}

function readBy(info: Start, plan: Plan, label: string | null) {
  if (!plan.model_ops) return <><b>Read by fixed rules, not by AI.</b> {label ?? "No model is connected"}.</>;
  if (label === "Planted wrong reading") {
    return <><b>Planted wrong reading.</b> It stands in for a careless AI answer, written by hand to show the checks.</>;
  }
  return <><b>Read by AI ({label}).</b> Each change was checked against the words of the order and against the fixed rules.</>;
}

export function OrderPanel({ info, text, plan, label, active, busy, onText, onEdit, onRead }: Props) {
  const span = active && active.start !== null && active.end !== null ? [active.start, active.end] as [number, number] : null;
  return (
    <section className="panel order" aria-label="Court order">
      <h2><span className="step">1</span> The order that just came in</h2>
      <div className="picks" role="group" aria-label="Sample orders">
        {info.orders.map((o) => <button key={o.id} aria-pressed={o.text === text} disabled={!!busy} onClick={() => onText(o.text)}>{o.title}</button>)}
      </div>
      {plan ? (
        <>
          <div className="paper" tabIndex={0} aria-label="Order with the used sentences marked">
            {pieces(text, plan, span).map((p, i) => p.tone || p.active
              ? <mark key={i} className={`${p.tone} ${p.active ? "active" : ""}`}>{p.text}</mark> : <span key={i}>{p.text}</span>)}
          </div>
          <p className="by">{readBy(info, plan, label)}</p>
          <button onClick={onEdit} disabled={!!busy}>Edit the order</button>
        </>
      ) : (
        <>
          <label className="hint" htmlFor="order">Use the sample, or paste an order of your own.</label>
          <textarea id="order" className="paper" value={text} maxLength={12000} spellCheck={false} onChange={(e) => onText(e.target.value)} />
          <div className="go">
            <button className="main" disabled={!!busy || !text.trim()} onClick={() => onRead("auto")}>
              {busy === "read" ? "Reading…" : "Read the order"}</button>
            {text === info.orders[0].text &&
              <button disabled={!!busy} onClick={() => onRead("wrong")}>Try a wrong AI reading</button>}
          </div>
        </>
      )}
    </section>
  );
}
