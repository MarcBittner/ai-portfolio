import type { Workspace } from "./types";
import { daysLeft, KIND, showDate } from "./view";

interface Props { work: Workspace; busy: boolean; onDone: (id: string, done: boolean) => void; onRemove: (id: string) => void }

export function Calendar({ work, busy, onDone, onRemove }: Props) {
  const names = new Map(work.entries.map((e) => [e.id, e.name]));
  return (
    <div className="scroll">
      <table className="calendar">
        <thead><tr><th>Deadline</th><th>Date</th><th>Where the date comes from</th><th>Done</th></tr></thead>
        <tbody>
          {work.entries.map((e) => {
            const late = !e.done && !!e.date && e.date < work.today;
            return (
              <tr key={e.id} className={e.done ? "finished" : ""}>
                <td><b>{e.name}</b>{e.id.startsWith("own-") && <button className="small" disabled={busy} onClick={() => onRemove(e.id)}>Remove</button>}</td>
                <td>{showDate(e.date)}{e.date && !e.done && <small className={late ? "late" : ""}>{daysLeft(e.date, work.today)}</small>}</td>
                <td>{KIND[e.kind]}<small>{e.kind === "rule"
                  ? `${e.days} days ${e.direction} “${names.get(e.anchor)}”, ${e.source}` : e.source}</small></td>
                <td><input type="checkbox" aria-label={`${e.name} is done`} checked={e.done} disabled={busy}
                  onChange={(x) => onDone(e.id, x.target.checked)} /></td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
