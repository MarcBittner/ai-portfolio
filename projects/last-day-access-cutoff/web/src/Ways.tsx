import { closesAt } from "./engine/model";
import { clock } from "./engine/time";
import { why } from "./engine/text";
import type { Finishes, Way } from "./engine/types";

const END = 14 * 1440;
const TICKS: [number, string][] = [[15, "15 min"], [60, "1 h"], [480, "8 h"], [1440, "1 day"], [END, "14 days"]];
/** Minutes and weeks have to fit on one line, so the scale is logarithmic. The last tenth means "no end". */
const place = (m: number) => (m === Infinity ? 100 : Math.min(90, (90 * Math.log1p(Math.max(0, m) / 4)) / Math.log1p(END / 4)));

interface Props {
  ways: Way[]; finishes: Finishes; forced: string[]; target: number; leaves: number;
  editing: string | null; onEdit: (id: string) => void;
}

export function Ways({ ways, finishes, forced, target, leaves, editing, onEdit }: Props) {
  const rows = ways.map((w) => ({ w, at: closesAt(w, ways, finishes, forced) }))
    .sort((a, b) => (a.at === b.at ? b.w.records - a.w.records : b.at > a.at ? 1 : -1));
  return (
    <div className="scroll">
      <table className="ways">
        <thead>
          <tr>
            <th scope="col">Way in</th>
            <th scope="col" className="num">Members</th>
            <th scope="col" className="time">
              Open after leaving
              <span className="axis" aria-hidden="true">
                {TICKS.map(([m, label]) => <i key={m} style={{ left: `${place(m)}%` }}>{label}</i>)}
              </span>
            </th>
            <th scope="col"><span className="sr">Edit</span></th>
          </tr>
        </thead>
        <tbody>
          {rows.map(({ w, at }) => {
            const late = w.records > 0 && at > target;
            return (
              <tr key={w.id} className={late ? "late" : ""}>
                <th scope="row">{w.name}</th>
                <td className="num">{w.uncounted ? "?" : w.records.toLocaleString("en-US")}</td>
                <td className="time">
                  <span className="track" aria-hidden="true">
                    <span className={`bar ${at === Infinity ? "endless" : ""}`} style={{ width: `${place(at)}%` }} />
                    <span className="limit" style={{ left: `${place(target)}%` }} />
                  </span>
                  <b>{at === Infinity ? "No end" : `Until ${clock(leaves, at)}`}</b>
                  <small>{why(w, ways, finishes, forced, leaves)}</small>
                </td>
                <td>
                  <button className="plain" aria-expanded={editing === w.id} aria-label={`Edit ${w.name}`} onClick={() => onEdit(w.id)}>Edit</button>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
