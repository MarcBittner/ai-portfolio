import type { Check } from "./core/change";
import { clock } from "./core/site";
import type { Shoot } from "./core/types";

interface Props {
  shoots: Shoot[];
  now: number | null;
  time: string;
  setTime: (t: string) => void;
  check: Check | null;
}

const localTime = () => {
  const d = new Date();
  return clock(d.getHours() * 60 + d.getMinutes());
};

export function Day({ shoots, now, time, setTime, check }: Props) {
  const at = now ?? 0;
  const window = check && (check.verdict === "hold" || check.verdict === "go") && check.window.start !== null
    ? { start: check.window.start, end: Math.min(1440, check.window.start + check.need.total) } : null;
  const from = Math.max(0, Math.floor((Math.min(at, ...shoots.map((s) => s.start)) - 30) / 60) * 60);
  const to = Math.min(1440, Math.ceil((Math.max(at, window?.end ?? 0, ...shoots.map((s) => s.end)) + 30) / 60) * 60);
  const place = (a: number, b: number) => ({ left: `${((a - from) / (to - from)) * 100}%`, width: `${((b - a) / (to - from)) * 100}%` });
  const hours = Array.from({ length: (to - from) / 60 + 1 }, (_, i) => from + i * 60);
  const touched = check?.touched ?? [];
  return (
    <section className="panel day">
      <div className="head">
        <h2>On the stages today</h2>
        <div className="actions">
          <label>Time now <input type="time" value={time} onChange={(e) => setTime(e.target.value)} /></label>
          <button className="quiet" onClick={() => setTime(localTime())}>Use my clock</button>
        </div>
      </div>
      <div className="rows">
        {shoots.map((s, i) => {
          const drop = s.uses.filter((u) => check?.restarts.includes(u));
          const hit = s.uses.filter((u) => touched.includes(u));
          return (
            <div className="row" key={i}>
              <span className="who"><b>{s.name}</b> {clock(s.start)} to {clock(s.end)}<small>{hit.length ? `This change touches: ${hit.join(", ")}. ` : ""}{drop.length ? `A safety restart would drop: ${drop.join(", ")}.` : ""}{!hit.length && !drop.length && "Not touched by this change"}</small></span>
              <span className="track">
                <i className={`bar ${hit.length || drop.length ? "hit" : ""}`} style={place(s.start, s.end)} />
                {now !== null && <i className="now" style={place(at, at)} />}
              </span>
            </div>
          );
        })}
        {!shoots.length && <p>No shoots are listed for today.</p>}
        {window && (
          <div className="row">
            <span className="who"><b>Your change</b> {clock(window.start)} to {clock(window.end)}
              {check!.window.short.map((g) => <small key={g.start}>{clock(g.start)} to {clock(g.end)} is too short: {g.end - g.start} of {check!.need.total} min</small>)}
            </span>
            <span className="track">
              {check!.window.short.map((g) => <i key={g.start} className="bar short" style={place(g.start, g.end)} />)}
              <i className="bar slot" style={place(window.start, window.end)} />
              {now !== null && <i className="now" style={place(at, at)} />}
            </span>
          </div>
        )}
        <div className="row axis" aria-hidden="true">
          <span className="who" />
          <span className="track">{hours.slice(0, -1).map((h, i) => <i key={h} className={i % 2 ? "odd" : ""} style={place(h, h)}>{clock(h)}</i>)}</span>
        </div>
      </div>
    </section>
  );
}
