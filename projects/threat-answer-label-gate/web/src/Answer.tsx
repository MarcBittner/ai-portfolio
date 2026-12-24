import type { AnswerCheck, Side } from "./types";
import { itemsOf, pieces, tone, worst } from "./view";

const NAMES = { critical: "critical", major: "major", minor: "minor", not_found: "not in the sources", agree: "backed by a source" } as const;

export function Answer({ side, text, check, open, onOpen }: {
  side: Side; text: string; check: AnswerCheck; open: string | null; onOpen: (id: string) => void;
}) {
  const items = itemsOf(check);
  const missing = items.filter((i) => i.start < 0);
  return (
    <section className="answer" aria-label={`Answer ${side}`}>
      <h2>Answer {side}</h2>
      <p className="counts">
        {(Object.keys(NAMES) as (keyof typeof NAMES)[]).filter((k) => check.counts[k]).map((k) =>
          <span key={k} className={`tag ${k}`}>{check.counts[k]} {NAMES[k]}</span>)}
      </p>
      <div className="prose">
        {pieces(text, items).map((p, n) => {
          if (!p.items.length) return <span key={n}>{p.text}</span>;
          const t = worst(p.items);
          const target = p.items.find((i) => tone(i) === t)!;
          return (
            // A button box cannot wrap inside a sentence, a span can.
            <span key={n} role="button" tabIndex={0} className={`mark ${t}${p.items.some((i) => i.id === open) ? " open" : ""}`}
              title={t === "unread" ? "No checkable claim found. Read it yourself." : NAMES[t]} onClick={() => onOpen(target.id)}
              onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); onOpen(target.id); } }}>{p.text}</span>
          );
        })}
      </div>
      {missing.length > 0 && (
        <div className="missing">
          <h3>Left out</h3>
          {missing.map((i) => (
            <button key={i.id} type="button" className={`mark ${tone(i)}${i.id === open ? " open" : ""}`} onClick={() => onOpen(i.id)}>
              {i.read ? i.title : i.text}</button>
          ))}
        </div>
      )}
    </section>
  );
}
