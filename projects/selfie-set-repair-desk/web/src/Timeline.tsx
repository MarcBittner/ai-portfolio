import { addDays, addMonths, daysBetween, validDay, type Brief, type PhotoSet, type Verdict } from "./rules";
import { day, faultText, keptText, ordinal } from "./words";

export default function Timeline({ set, v, b, open }: { set: PhotoSet; v: Verdict; b: Brief; open: (no: number) => void }) {
  const sent = set.sent.slice(0, 10);
  const rows = set.photos.filter((p) => p.tray === "old" || v.kept.some((k) => k.photo === p && k.role === "old"));
  if (!rows.length) return null;
  const typed = (p: (typeof rows)[number]) => (validDay(p.typed) ? p.typed : undefined);
  const days = rows.flatMap((p) => [typed(p), p.m.camera?.slice(0, 10)]).filter((d): d is string => !!d && d <= sent && d >= set.birth);
  const start = addDays([...days, v.window.from].reduce((a, d) => (d < a ? d : a)), -60), all = Math.max(1, daysBetween(start, sent));
  const x = (d: string) => `${Math.max(0, Math.min(100, (100 * daysBetween(start, d)) / all))}%`;
  const years = Array.from({ length: Number(sent.slice(0, 4)) - Number(start.slice(0, 4)) + 1 }, (_, i) => `${Number(start.slice(0, 4)) + i}-01-01`).filter((d) => d > start && d <= sent);
  const step = Math.ceil(years.length / 7);
  const adult = addMonths(set.birth, b.minAge * 12), late = adult === v.window.from && !v.minor;
  const g = v.gap;
  return (
    <section className="timeline" aria-label="What the old photos prove">
      <h3>What the old photos prove</h3>
      <div className="row gap">
        <span className="no" />
        <div className="track">
          {g.from && g.to && g.from < g.to && <i className={g.ok ? "span ok" : "span short"} style={{ left: x(g.from), right: `calc(100% - ${x(g.to)})` }} />}
        </div>
        <span className="say"><b>{g.months} months proven</b>, {b.gapMonths} wanted</span>
      </div>
      {rows.map((p) => {
        const k = v.kept.find((q) => q.photo === p), o = v.out.find((q) => q.photo === p);
        const cam = p.m.camera?.slice(0, 10), t = typed(p), to = k?.date?.to;
        return (
          <button type="button" className={k ? "row" : "row off"} key={p.no} onClick={() => open(p.no)} aria-label={`Photo ${p.no}`}>
            <span className="no">{p.no}</span>
            <span className="track">
              {late && <i className="before" style={{ width: x(adult) }} />}
              {k?.date?.kind === "copy" && <i className="until" style={{ left: t ? x(t) : 0, right: `calc(100% - ${x(to!)})` }} />}
              {t && (!k || k.date?.kind === "copy") && <i className="dot typed" style={{ left: x(t) }} />}
              {cam && <i className={k ? "dot good" : "dot bad"} style={{ left: x(cam) }} />}
              {k?.date?.kind === "name" && <i className="dot good" style={{ left: x(to!) }} />}
            </span>
            <span className="say">{k ? (k.role === "old" ? keptText(k) : "Used in another tray") : faultText(o!.faults[0], b)}</span>
          </button>
        );
      })}
      <div className="row axis">
        <span className="no" />
        <div className="track">{years.map((d, i) => <i key={d} className="year" style={{ left: x(d) }}>{i % step || daysBetween(start, d) > all * 0.9 ? "" : d.slice(0, 4)}</i>)}</div>
        <span className="say" />
      </div>
      <p className="key"><i className="dot good" /> date proven <i className="dot typed" /> only typed <i className="dot bad" /> camera date of a photo that does not count
        {late && <> <i className="before box" /> before the {ordinal(b.minAge)} birthday, {day(adult)}</>}</p>
    </section>
  );
}
