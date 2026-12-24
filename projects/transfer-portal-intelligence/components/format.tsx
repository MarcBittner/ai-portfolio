import Link from "next/link";
import { dayDate, statText } from "@/lib/domain";
import { inches, type AthleteCard } from "@/lib/queries";

export const when = (d: number) => (d < 1 ? `before ${dayDate(1)}` : dayDate(d));
// Whole class names, because Tailwind drops a style whose name it cannot read in the source.
const STATUS: Record<string, [string, string]> = { portal: ["b-portal", "In portal"], committed: ["b-committed", "Committed"], rostered: ["b-rostered", "On roster"] };
export function StatusBadge({ s }: { s: string }) {
  const [style, text] = STATUS[s] ?? STATUS.rostered;
  return <span className={`badge ${style}`}>{text}</span>;
}
export function AthleteRow({ a }: { a: AthleteCard }) {
  return (
    <div className="athlete">
      <div>
        <Link className="nm" href={`/athletes/${a.id}`}>{a.first} {a.last}</Link>
        <div className="muted">{a.sport} · {a.position} · {a.cls} · {a.elig_left} yr eligibility left</div>
      </div>
      <div>
        <StatusBadge s={a.status} />
        <div className="muted">
          {a.status === "committed" ? `${a.origin_name ?? a.juco_school} → ${a.cur_name}` : a.status === "portal" ? `from ${a.origin_name ?? a.juco_school}` : (a.cur_name ?? a.juco_school ?? "")}
        </div>
      </div>
      <div>
        {inches(a.height)} · {a.weight} lb
        <div className="muted">{a.home_town}</div>
      </div>
      <div>
        {statText(a.stat_value, a.stat_label)}
        <div className="muted">{a.prod}{a.agent ? " · agent" : ""}</div>
      </div>
    </div>
  );
}
