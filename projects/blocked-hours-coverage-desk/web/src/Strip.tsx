import { useState } from "react";
import { count, type Review, type StripRow } from "./api";

/** Parts of a site's day in which nobody of the team is at work. */
function holes(site: StripRow, team: StripRow[]): [number, number][] {
  let open: [number, number][] = [[site.from, site.to]];
  for (const t of team) {
    open = open.flatMap(([a, b]): [number, number][] => t.to <= a || t.from >= b ? [[a, b]]
      : [[a, t.from], [t.to, b]].filter(([x, y]) => y > x) as [number, number][]);
  }
  return open;
}

export function Strip({ r }: { r: Review }) {
  const [at, setAt] = useState(0);
  const day = r.strip[Math.min(at, r.strip.length - 1)];
  if (!day) return null;
  const low = Math.floor(Math.min(...day.rows.map((x) => x.from))), high = Math.ceil(Math.max(...day.rows.map((x) => x.to)));
  const x = (h: number) => `${((h - low) / (high - low)) * 100}%`;
  const sites = day.rows.filter((q) => q.kind === "site"), team = day.rows.filter((q) => q.kind !== "site");
  const ticks = Array.from({ length: Math.floor((high - low) / 3) + 1 }, (_, i) => low + i * 3);
  return (
    <section>
      <h2>Who is at work when</h2>
      <p className="hint">Red: the site is at work and nobody in support is. Hours are in UTC, so the sites line up.
        {r.strip.length > 1 && " The gap changes in the weeks when only one side has moved its clocks."}</p>
      {r.strip.length > 1 && <div className="row">{r.strip.map((d, i) => <button key={d.day} aria-pressed={d === day} onClick={() => setAt(i)}>{d.day}</button>)}</div>}
      <div className="strip" role="img" aria-label={sites.map((s) => `${s.name}: ${gap(s, team)}`).join(". ")}>
        {[...sites, ...team].map((row) => (
          <div key={row.name} className="line">
            <div className="who"><b>{row.name}</b><small>{row.local} local{row.kind === "site" && <>, <em>{gap(row, team)}</em></>}</small></div>
            <div className="track">
              <i className={row.kind} style={{ left: x(row.from), width: `calc(${x(row.to)} - ${x(row.from)})` }} />
              {row.kind === "site" && holes(row, team).map(([a, b]) => <i key={a} className="hole" style={{ left: x(a), width: `calc(${x(b)} - ${x(a)})` }} />)}
            </div>
          </div>))}
        <div className="line"><div className="who" /><div className="track ticks">{ticks.map((h) => <span key={h} style={{ left: x(h) }}>{(((h % 24) + 24) % 24).toString().padStart(2, "0")}</span>)}</div></div>
      </div>
    </section>
  );
}

function gap(site: StripRow, team: StripRow[]): string {
  const n = Math.round(holes(site, team).reduce((s, [a, b]) => s + b - a, 0) * 10) / 10;
  return n ? `${count(n, "hour")} a day without support` : "covered all day";
}
