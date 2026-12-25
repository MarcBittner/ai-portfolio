import type { Answer, Escape, Kind, Release } from "./types";
import { ADVICE, MARKS, plural, RESULTS, shortDay, teamReason, weekOf, weeksOf } from "./view";

interface Props { answer: Answer; open: string | null; onOpen: (release: string) => void; onTeam: (team: string, on: boolean) => void }

const KINDS = Object.keys(MARKS) as Exclude<Kind, "waiting">[];

export function Timeline({ answer, open, onOpen, onTeam }: Props) {
  const weeks = weeksOf(answer.releases);
  return (
    <section>
      <h2>Every release of the quarter, replayed</h2>
      <ul className="legend">
        {KINDS.map((k) => <li key={k}><span className={`mark ${k}`}>{MARKS[k].sign}</span> {MARKS[k].label}</li>)}
      </ul>
      <div className="wide">
        <table className="timeline">
          <thead><tr><th>Team</th><th>Gate</th>{weeks.map((w, i) => <th key={w} className="week">{i % 2 ? "" : shortDay(w)}</th>)}<th>With the gate on</th></tr></thead>
          <tbody>
            {answer.teams.map((t) => (
              <tr key={t.team} className={t.on ? "" : "offrow"}>
                <th scope="row">{t.team}</th>
                <td><label className="check"><input type="checkbox" checked={t.on} aria-label={`Gate on for ${t.team}`}
                  onChange={(e) => onTeam(t.team, e.target.checked)} />{t.on ? "on" : "off"}</label></td>
                {weeks.map((w) => (
                  <td key={w} className="week">{answer.releases.filter((r) => r.team === t.team && weekOf(r.date) === w).map((r) => {
                      const mark = MARKS[r.kind as keyof typeof MARKS];
                      return <button key={r.release} className={`mark ${r.kind}`} aria-pressed={open === r.release}
                        title={`${r.release}, ${shortDay(r.date)}: ${mark.label}`} aria-label={`${r.release}: ${mark.label}`}
                        onClick={() => onOpen(r.release)}>{mark.sign}</button>;
                  })}</td>
                ))}
                <td className="advice"><b className={`a-${t.advice}`}>{ADVICE[t.advice]}</b><small>{teamReason(t)}</small></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="hint">Oldest release first. Press a mark to see the test results of that day. Held means somebody would have looked, not that they would have found the defect.</p>
    </section>
  );
}

export function Detail({ release: r, escapes, onClose }: { release: Release; escapes: Escape[]; onClose: () => void }) {
  const mine = escapes.filter((e) => r.escapes.includes(e.id));
  const word = r.kind === "waiting" ? (r.held ? "Hold" : "Go") : r.held ? "Held by this rule" : "Goes out under this rule";
  return (
    <section className="detail">
      <div className="row between"><h2>{r.release}, {r.team}, {shortDay(r.date)}</h2><button onClick={onClose}>Close</button></div>
      <p><b>{word}.</b> {r.gate_off && r.reasons.length > 0 && "The gate is off for this team. If it were on: "}
        {r.reasons.map((x) => x.text).join(" ")} The release says it changed: {r.flows.join(", ")}.</p>
      {mine.map((e) => <p key={e.id} className={e.stopped ? "found ok" : "found bad"}><b>{e.id}, Sev {e.severity}, found {shortDay(e.found)}:</b> {e.what}. {!e.stopped && <><b>Missed.</b> {e.why}</>}</p>)}
      <div className="wide">
        <table className="stack">
          <thead><tr><th>Flow</th><th>Test</th><th>Layer</th><th>Result</th><th>Known that day</th></tr></thead>
          <tbody>
            {r.rows.map((x) => (
              <tr key={x.test}>
                <td>{x.flow}{!r.flows.includes(x.flow) && <small>not listed as changed</small>}</td>
                <td data-label="Test">{x.test}</td><td data-label="Layer">{x.layer}</td>
                <td data-label="Result"><span className={`res ${x.result}`}>{RESULTS[x.result]}</span>{x.excused && <small>excused as noise</small>}</td>
                <td data-label="Known that day">{x.earlier_runs ? `rerun needed in ${x.earlier_reruns} of ${plural(x.earlier_runs, "earlier release")}` : "no earlier run"}</td>
              </tr>
            ))}
            {r.rows.length === 0 && <tr><td colSpan={5}>No test result at all for this release.</td></tr>}
          </tbody>
        </table>
      </div>
    </section>
  );
}
