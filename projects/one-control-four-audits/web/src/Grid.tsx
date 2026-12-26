import type { Answer, Book } from "./types";
import { SHORT, square } from "./words";

export function Grid({ book, answer, picked, onPick }: { book: Book; answer: Answer; picked: string; onPick: (id: string) => void }) {
  const split = new Set(answer.split.map((s) => s.control));
  const pick = (id: string) => {
    onPick(id);
    if (window.innerWidth < 1000) setTimeout(() => document.getElementById("detail")?.scrollIntoView({ block: "start" }), 0);
  };
  return (
    <section className="panel">
      <h2>What the evidence is worth in each audit</h2>
      <p className="soft">Press a control to see why. "Two answers" marks a reading that passes one audit and fails another.</p>
      <div className="scroll" tabIndex={0} role="region" aria-label="Controls by audit, scrolls sideways">
        <table className="grid">
          <thead><tr><th scope="col">Control</th>{book.regimes.map((r) => <th key={r.id} scope="col">{SHORT[r.id]}</th>)}</tr></thead>
          <tbody>
            {book.controls.map((c) => (
              <tr key={c.id} className={c.id === picked ? "picked" : ""} onClick={() => pick(c.id)}>
                <th scope="row"><button className="link" aria-pressed={c.id === picked}>{c.name}</button>{split.has(c.id) && <small className="two">two answers</small>}</th>
                {book.regimes.map((r) => {
                  const s = square(answer.cells.find((x) => x.control === c.id && x.regime === r.id)!);
                  return <td key={r.id} className={`t-${s.tone}`}>{s.text}</td>;
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
