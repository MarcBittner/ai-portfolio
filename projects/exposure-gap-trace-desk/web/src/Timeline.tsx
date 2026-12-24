import type { Person, Pick, Row, State } from "./api";
import { STATES } from "./text";

const DAY = 86_400_000, LEFT = 86, WIDTH = 860, ROW = 34, TOP = 26;
const COLORS = ["#c3d4ec", "#cfe3d2", "#e6d8c3", "#dccfe6", "#d5dde0"];

export const stateOf = (r: Row): State | "RISK" | null => r.now === "OK" && r.after === "WRONG" ? "RISK" : r.now ?? (r.after === "WRONG" ? "RISK" : null);

export function Mark({ state, x = 8, y = 8 }: { state: State | "RISK"; x?: number; y?: number }) {
  const cross = `M${x - 5} ${y - 5}l10 10M${x + 5} ${y - 5}l-10 10`;
  if (state === "OK") return <circle className="ok" cx={x} cy={y} r="4" />;
  if (state === "MISSING") return <circle className="missing" cx={x} cy={y} r="5" />;
  if (state === "OLD") return <path className="old" d={`M${x} ${y - 7}l7 7l-7 7l-7 -7z`} />;
  return <path className={state === "RISK" ? "risk" : "wrong"} d={cross} />;
}

/** Entries in order lie at the bottom, errors above them and the chosen one on top, because marks of one day overlap. */
const layer = (r: Row, chosen: boolean) => chosen ? 2 : stateOf(r) === "OK" ? 0 : 1;

/** Every mark is also a button in the table below, for each person that can be chosen there, so the chart itself is a picture for a screen reader. */
export function Timeline({ people, sites, pick, onPick }: { people: Person[]; sites: string[]; pick: Pick | null; onPick: (p: Pick) => void }) {
  const at = (day: string) => Date.parse(day) / DAY;
  const all = people.flatMap((p) => [...p.stays.flatMap((s) => [at(s.from), at(s.to)]), ...p.rows.map((r) => at(r.day))]);
  const first = Math.min(...all) - 1, last = Math.max(...all) + 1;
  const x = (day: string) => LEFT + ((at(day) - first) / (last - first)) * (WIDTH - LEFT - 8);
  const tall = TOP + people.length * ROW + 4;
  const ticks: string[] = [], step = Math.max(1, Math.ceil((last - first) / 30.4 / 8));
  for (const d = new Date(first * DAY); d.getTime() / DAY < last; d.setUTCMonth(d.getUTCMonth() + step)) {
    d.setUTCDate(1);
    if (d.getTime() / DAY >= first) ticks.push(d.toISOString().slice(0, 10));
  }
  return (
    <div className="scroll">
      <svg className="timeline" viewBox={`0 0 ${WIDTH} ${tall}`} role="img" aria-label="Stays, samples and results of each person over time. The table below holds the same data.">
        {ticks.map((t) => (
          <g key={t}>
            <line className="tick" x1={x(t)} x2={x(t)} y1={TOP - 6} y2={tall} />
            <text x={x(t) + 4} y={14}>{new Date(t).toLocaleDateString("en-US", { month: "short", year: "numeric", timeZone: "UTC" })}</text>
          </g>
        ))}
        {people.map((p, n) => {
          const y = TOP + n * ROW + ROW / 2, chosen = pick?.person === p.label;
          const open = p.rows.find((r) => stateOf(r) !== "OK") ?? p.rows[0];
          return (
            <g key={p.label}>
              <g className="who" onClick={() => open && onPick({ person: p.label, item: open.id })}>
                <rect className={chosen ? "row chosen" : "row"} x="0" y={y - ROW / 2 + 1} width={WIDTH} height={ROW - 2} />
                <text className="label" x="8" y={y + 5}>{p.label}</text>
              </g>
              {p.stays.map((s) => (
                <rect key={s.from + s.site} fill={COLORS[sites.indexOf(s.site) % COLORS.length]} x={x(s.from)} y={y - 9} width={Math.max(3, x(s.to) - x(s.from))} height="18">
                  <title>{`${s.site}, ${s.from} to ${s.to}`}</title>
                </rect>
              ))}
              {[...p.rows].sort((a, b) => layer(a, chosen && pick?.item === a.id) - layer(b, chosen && pick?.item === b.id)).map((r) => {
                const state = stateOf(r);
                return state && (
                  <g key={r.id} className={chosen && pick?.item === r.id ? "mark on" : "mark"} onClick={() => onPick({ person: p.label, item: r.id })}>
                    <title>{`${r.id}, ${r.day}: ${STATES[state]}`}</title>
                    <circle className="hit" cx={x(r.day)} cy={y} r="11" />
                    <Mark state={state} x={x(r.day)} y={y} />
                  </g>
                );
              })}
            </g>
          );
        })}
      </svg>
    </div>
  );
}
