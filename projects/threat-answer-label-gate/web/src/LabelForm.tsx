import type { Block, Choice, Scores, Side } from "./types";

const CHOICES: [Choice, string][] = [["A", "A is better"], ["B", "B is better"], ["same", "About the same"], ["neither", "Neither: send for a rewrite"]];

export function LabelForm({ choice, scores, note, blocks, saved, busy, onChoice, onScores, onNote, onSave }: {
  choice: Choice | null; scores: Scores; note: string; blocks: Block[]; saved: string; busy: boolean;
  onChoice: (c: Choice) => void; onScores: (s: Scores) => void; onNote: (n: string) => void; onSave: () => void;
}) {
  const score = (side: Side, what: "accuracy" | "usefulness", name: string) => (
    <label>{name}
      <select value={scores[side][what]} onChange={(e) => onScores({ ...scores, [side]: { ...scores[side], [what]: Number(e.target.value) } })}>
        {[1, 2, 3, 4, 5].map((n) => <option key={n}>{n}</option>)}
      </select>
    </label>
  );
  return (
    <section className="label" id="label" aria-label="Your label">
      <h2>Your label</h2>
      <div className="choices" role="radiogroup" aria-label="Preference">
        {CHOICES.map(([c, name]) => (
          <label key={c} className={choice === c ? "on" : ""}><input type="radio" name="choice" checked={choice === c} onChange={() => onChoice(c)} /> {name}</label>
        ))}
      </div>
      <div className="scores">
        {score("A", "accuracy", "Accuracy A")}{score("A", "usefulness", "Usefulness A")}
        {score("B", "accuracy", "Accuracy B")}{score("B", "usefulness", "Usefulness B")}
        <small>5 is best. Accuracy starts at the highest score the findings allow.</small>
      </div>
      <label className="note">Note
        <textarea rows={2} maxLength={2000} value={note} onChange={(e) => onNote(e.target.value)} />
      </label>
      <button type="button" className="main" disabled={!choice || busy} onClick={onSave}>Save label</button>
      {!choice && <small> Choose one of the four first.</small>}
      <div aria-live="polite">
        {blocks.length > 0 && (
          <div className="refused"><b>Label refused</b><ul>{blocks.map((b, n) => <li key={n}>{b.text}</li>)}</ul></div>
        )}
        {saved && <div className="saved"><b>Label saved</b><p>{saved}</p></div>}
      </div>
    </section>
  );
}
