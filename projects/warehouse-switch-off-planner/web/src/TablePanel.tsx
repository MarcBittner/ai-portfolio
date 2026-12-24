import type { Answer, Plan, Table } from "./types";
import { CONSTRUCT, join, look, many, month, needs, num, size } from "./view";

type Props = { plan: Plan; table: Table; answer?: Answer; onPick: (t: string) => void; onAnswer: (t: string, a: Answer | null) => void; onAsk: (t: string) => void };

const VERDICT = {
  moves: "Moves", waiting: "Can stay behind, if its owner agrees", follows: "Stays behind with the table it fills", agreed: "Stays behind, its owner agreed",
  lost: "Left behind by mistake",
};

export function Answers({ table, answer, onAnswer }: { table: string; answer?: Answer; onAnswer: Props["onAnswer"] }) {
  return (
    <div className="answers" role="group" aria-label={`Answer for ${table}`}>
      <button aria-pressed={answer === "agreed"} onClick={() => onAnswer(table, answer === "agreed" ? null : "agreed")}>Leave it</button>
      <button aria-pressed={answer === "keep"} onClick={() => onAnswer(table, answer === "keep" ? null : "keep")}>Keep it</button>
    </div>
  );
}

export function TablePanel({ plan, table: t, answer, onPick, onAnswer, onAsk }: Props) {
  const kind = look(t, plan);
  const step = (s: string) => (s.startsWith("job:") ? s.slice(4) : s);
  const jobs = plan.jobs.filter((j) => t.makers.includes(j.name));
  const readers = t.log.filter((l) => l.kind === "reader");
  const system = t.log.filter((l) => l.kind === "system");
  return (
    <aside className="panel" aria-live="polite">
      <p className="kicker">{t.area}, {size(t.size_gb)}</p>
      <h3>{t.name}</h3>
      <p className={`stamp ${kind}`}>{VERDICT[kind]}</p>
      {kind === "lost" && <p>The part of the log in use shows no reader. The whole log does: <strong>{join(plan.lost[t.name])}</strong>.</p>}
      {t.fate.move && (t.fate.path.length > 1 || t.fate.readers[0] !== plan.kept_name) && <>
        <p>Needed by <strong>{join(t.fate.readers)}</strong>.</p>
        <ol className="path"><li>{t.fate.readers[0]}</li>{t.fate.path.map((s) => <li key={s}>{step(s)}</li>)}</ol></>}
      {t.fate.move && t.fate.readers[0] === plan.kept_name && t.fate.path.length === 1 && <p>No reader in the log, but its owner said to keep it.</p>}
      {t.fate.stopped.length > 0 && kind !== "lost" && <p>Only <strong>{join(t.fate.stopped)}</strong> {needs(t.fate.stopped)} it, and you stopped {t.fate.stopped.length === 1 ? "that" : "those"} on the Order screen.</p>}
      {t.fate.follows.length > 0 && <p>The only use left for it is to fill {t.fate.follows.map((f, i) => <span key={f}>{i > 0 && ", "}<button className="link" onClick={() => onPick(f)}>{f}</button></span>)}. {t.fate.follows.length === 1 ? "One answer settles both." : "Each of those owners has a say."}</p>}
      <dl>
        <dt>Read by people and reports</dt>
        <dd>{readers.length ? readers.map((l) => <div key={l.who}>{l.who}: {num(l.runs)} times in {l.months.length === 1 ? month(l.months[0]) : many(l.months.length, "month")}{l.months.length > 1 && `, last in ${month(l.months[l.months.length - 1])}`}</div>)
          : t.fate.move && t.fate.readers[0] !== plan.kept_name ? "Not directly, only through the steps above" : t.fate.stopped.length || kind === "lost" ? "Not directly, only through other tables" : "Nobody in the whole log"}</dd>
        {system.length > 0 && <><dt>Read by the system</dt><dd>{system.map((l) => <div key={l.who}>{l.who}: {num(l.runs)} times. This does not count as use.</div>)}</dd></>}
        <dt>Filled by</dt><dd>{jobs.length ? jobs.map((j) => <div key={j.name}>{j.name}{j.schedule && `, ${j.schedule}`}</div>) : "No job in the files"}</dd>
        {t.fate.move && <><dt>Work to move it</dt><dd>{num(t.days)} days{jobs.length > 0 && `, and ${num(jobs.reduce((a, j) => a + j.days, 0))} for the job that fills it`}
          {jobs.some((j) => j.constructs.length > 0) && ` (changes: ${join([...new Set(jobs.flatMap((j) => j.constructs))].map((c) => CONSTRUCT[c]))})`}</dd></>}
      </dl>
      {t.fate.ask.length > 0 && <p className="note">{join(t.fate.ask)} builds SQL as it runs, so the log cannot prove that it never reads this table.</p>}
      {jobs.map((j) => <details key={j.name}><summary>SQL of {j.name}</summary><pre>{j.text}</pre></details>)}
      {(t.fate.state === "waiting" || t.fate.state === "agreed" || answer) && <div className="do">
        <Answers table={t.name} answer={answer} onAnswer={onAnswer} />
        {!t.fate.move && <button onClick={() => onAsk(t.name)}>Draft the question to its owner</button>}
      </div>}
    </aside>
  );
}
