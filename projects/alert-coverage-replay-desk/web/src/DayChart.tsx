import { DAY, clock, offset, type Desk } from "./model";
import { utc, type Hole, type Slot } from "./words";

const zoneText = (m: number) => `UTC${m < 0 ? "−" : "+"}${Math.floor(Math.abs(m) / 60)}${m % 60 ? ":" + String(Math.abs(m) % 60).padStart(2, "0") : ""}`;
const pct = (m: number) => `${(m / DAY) * 100}%`;
/** A bar that passes midnight is drawn as two. */
function pieces(start: number, length: number) {
  const end = start + length;
  return end <= DAY ? [[start, end]] : [[start, DAY], [0, end - DAY]];
}

export function DayChart({ desk, slots, weekend, hole }: { desk: Desk; slots: Slot[]; weekend: boolean; hole: Hole | null }) {
  const people = Math.max(1, ...slots.map((s) => s.people));
  const late = Math.max(1, ...slots.map((s) => s.critical + s.high));
  const band = hole && hole.weekend === weekend ? <span className="band" style={{ left: pct(hole.from), width: pct(hole.to - hole.from) }} /> : null;
  return (
    <div className="day">
      <div className="lane head"><span className="label">UTC</span>
        <span className="cells">{[0, 3, 6, 9, 12, 15, 18, 21].map((h) => <span key={h} className="hour" style={{ left: pct(h * 60) }}>{String(h).padStart(2, "0")}</span>)}</span>
      </div>
      {desk.sites.map((site) => (
        <div className="lane" key={site.name}>
          <span className="label">{site.name}<small>{zoneText(offset(site.zone, desk.clocks))}</small></span>
          <span className="cells tall">
            {band}
            {desk.shifts.filter((s) => s.site === site.name && (weekend ? s.weekend : s.weekday) > 0).flatMap((s) =>
              pieces(utc(desk, s.site, s.start), s.length).map(([a, b], i) => (
                <span key={s.id + i} className="shift" style={{ left: pct(a), width: pct(b - a) }} title={`${s.name}: ${clock(s.start)} to ${clock(s.start + s.length)} local`}>
                  {b - a > 200 && <>{clock(s.start)}–{clock(s.start + s.length)} · {weekend ? s.weekend : s.weekday} people</>}
                </span>
              )))}
            {desk.work.filter((w) => w.site === site.name && w.people > 0 && (w.weekend || !weekend)).flatMap((w) =>
              pieces(utc(desk, w.site, w.start), w.length).map(([a, b], i) => (
                <span key={w.id + i} className="work" style={{ left: pct(a), width: pct(b - a) }} title={`${w.name}: ${clock(w.start)} to ${clock(w.start + w.length)} local, ${w.people} people`} />
              )))}
          </span>
        </div>
      ))}
      <div className="lane"><span className="label">People on the queue<small>most: {Number(people.toFixed(1))}</small></span>
        <span className="cells plot">{band}
          {slots.map((s, i) => <span key={i} className="col" style={{ left: pct(i * 30) }} title={`${clock(i * 30)} UTC: ${Number(s.people.toFixed(1))} people`}>
            <i className="people" style={{ height: `${(s.people / people) * 100}%` }} /></span>)}
        </span>
      </div>
      <div className="lane"><span className="label">Late alerts<small>most in half an hour: {Math.max(...slots.map((s) => s.critical + s.high))}</small></span>
        <span className="cells plot">{band}
          {slots.map((s, i) => <span key={i} className="col" style={{ left: pct(i * 30) }} title={`${clock(i * 30)} UTC: ${s.critical} critical and ${s.high} high alerts late`}>
            {s.high > 0 && <i className="high" style={{ height: `${(s.high / late) * 100}%` }} />}
            {s.critical > 0 && <i className="critical" style={{ height: `${(s.critical / late) * 100}%` }} />}</span>)}
        </span>
      </div>
      <ul className="legend">
        <li><i className="shift" />Shift, with local times</li><li><i className="work" />Other work, off the queue</li><li><i className="critical" />Critical, late</li><li><i className="high" />High, late</li>
        {band && <li><i className="band" />Worst time</li>}
      </ul>
    </div>
  );
}
