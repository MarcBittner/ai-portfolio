import { days, long, money, short } from "./dates";
import { installDays, name, roomReady, waits } from "./engine";
import type { Plan, Program } from "./types";

const TICK = 14;

export function Timeline({ p, plan, open, onOpen, onHold }: {
  p: Program; plan: Plan; open: string; onOpen: (id: string) => void; onHold: (id: string, on: boolean) => void;
}) {
  const end = Math.max(...plan.visits.map((x) => x.open), ...p.venues.map((v) => v.target)) + 4;
  const at = (d: number) => `${(Math.min(Math.max(d - p.today, 0), end - p.today) / (end - p.today)) * 100}%`;
  const wide = (a: number, b: number) => `${(Math.max(0, b - Math.max(a, p.today)) / (end - p.today)) * 100}%`;
  const step = Math.max(1, Math.ceil((end - p.today) / TICK / 6)) * TICK;
  const ticks = Array.from({ length: Math.floor((end - p.today - 1) / step) + 1 }, (_, i) => p.today + i * step);
  return (
    <div className="timeline">
      <div className="legend">
        {p.crews.map((c, i) => <span key={c.id}><i className={`crew${i % 6}`} />{c.id}</span>)}
        <span><i className="wait" />room not ready</span>
        <span><i className="late" />open after its date</span>
        <span><i className="due" />date it opens for</span>
      </div>
      <div className="axis"><div>{ticks.map((d) => <span key={d} style={{ left: at(d) }}>{short(d)}</span>)}</div></div>
      {plan.visits.map((x) => {
        const v = p.venues.find((o) => o.id === x.venue)!;
        const crew = p.crews.findIndex((c) => c.id === x.crew);
        const ready = roomReady(v, p.rules);
        const work = x.start + installDays(v, p.rules) - (x.shift ? p.rules.shiftSaves : 0);
        return (
          <div className={`row${x.late ? " islate" : ""}`} key={x.venue}>
            <button className="head" aria-expanded={open === x.venue} onClick={() => onOpen(open === x.venue ? "" : x.venue)}>
              <b>{v.name}</b>{v.hold && <em className="held">held</em>}
              <small>{v.film}, {short(v.target)}</small>
            </button>
            <div className="track">
              <span className="wait" style={{ left: 0, width: wide(p.today, ready) }} title={`Room ready ${long(ready)}`} />
              <span className={`bar crew${crew % 6}`} style={{ left: at(x.start), width: wide(x.start, work) }} title={`${x.crew}: ${long(x.start)} to ${long(work)}`}>{x.crew}</span>
              {x.late > 0 && <span className="late" style={{ left: at(v.target), width: wide(v.target, x.open) }} />}
              <span className="due" style={{ left: at(v.target) }} title={`${v.film}: ${long(v.target)}`} />
            </div>
            <div className="result">
              <b>{x.late ? `${days(x.late)} late` : "On time"}</b>
              <small>{v.pilot ? "ready" : "opens"} {short(x.open)}{x.late ? `, costs ${money(x.loss)}` : ""}</small>
            </div>
            {open === x.venue && (
              <div className="why">
                <p>The crew can start on <b>{short(x.start)}</b>. What it waits for, latest first:</p>
                <ol>
                  {waits(p, plan, x.venue).slice(0, 5).map((w) => (
                    <li key={w.what} className={w.date === x.start ? "sets" : ""}>
                      <span>{short(w.date)}</span> {w.what}{w.date === x.start && <em> sets the date</em>}
                    </li>
                  ))}
                </ol>
                {v.manuals > work && <p>The O&amp;M manuals come out on {short(v.manuals)} and hold the opening.</p>}
                <label className="check"><input type="checkbox" checked={v.hold} onChange={(e) => onHold(v.id, e.target.checked)} /> Hold {name(p, v.id)} to its date, whatever it costs elsewhere</label>
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}
