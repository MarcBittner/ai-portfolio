import type { Answer, Book } from "./types";
import { SHORT, and, applyOption, dayYear, headline, optionNote, optionTitle, plural, reason, regimeOf, title } from "./words";

const TONE = { yes: "good", fix: "warn", plan: "warn", unseen: "warn", no: "bad" } as const;

export function Audits({ book, answer, onUse }: { book: Book; answer: Answer; onUse: (how: (b: Book) => Book) => void }) {
  const use = (how: (b: Book) => Book) => {
    onUse(how);
    document.getElementById("say")?.scrollIntoView({ block: "nearest" });
  };
  const stopped = answer.verdicts.filter((v) => v.go === "no");
  const controls = new Set(answer.split.map((s) => s.control)).size;
  return (
    <section className="top" aria-live="polite">
      <h2 className="say" id="say">{headline(book, answer.verdicts)}
        {" "}{controls ? `${plural(controls, "control")} ${controls === 1 ? "passes" : "pass"} one audit and ${controls === 1 ? "fails" : "fail"} another on the same evidence.` : "No control gets two different answers."}</h2>
      <div className="cards">
        {answer.verdicts.map((v) => {
          const r = regimeOf(book, v.regime);
          return (
            <article key={v.regime} className={TONE[v.go]}>
              <p className="when">{r.name}<span>{v.regime === "soc2" ? `period ends ${dayYear(r.date)}` : `assessment ${dayYear(r.date)}`}</span></p>
              <h3>{title(book, v)}</h3>
              <p>{reason(book, answer, v)}</p>
            </article>
          );
        })}
      </div>
      {stopped.map((v) => (
        <div key={v.regime} className="ways">
          <h3>What would let {SHORT[v.regime]} go ahead</h3>
          {!v.options.length && <p>No single change does. Close {and(v.blockers.map((id) => book.controls.find((c) => c.id === id)!.name)) || "some of the open points"} first.</p>}
          <ul>{v.options.map((o) => (
            <li key={o.kind + (o.system ?? "")}>
              <div><b>{optionTitle(book, v.regime, o)}</b><small>{optionNote(book, v.regime, o)}</small></div>
              <button onClick={() => use((b) => applyOption(b, v.regime, o))}>Use this</button>
            </li>
          ))}</ul>
        </div>
      ))}
    </section>
  );
}
