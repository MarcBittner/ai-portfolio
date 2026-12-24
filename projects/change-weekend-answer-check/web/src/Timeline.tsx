import type { Grade, Scenario } from "./types";
import { clock, place, range, ticks } from "./view";

export function Timeline({ g, sc, picked, onPick }: {
  g: Grade; sc: Scenario; picked: string | null; onPick: (change: string) => void;
}) {
  const span = range(g);
  const live = g.findings.filter((f) => !f.disputed && f.kind === "rule");
  return (
    <div className="scroll">
      <div className="timeline">
        <div className="row axis" aria-hidden="true">
          <span />
          <div className="track">
            {ticks(span).map((t) => (
              <span key={t} className="tick" style={{ left: place(span, t, t).left }}>
                {t % 1440 === 0 ? clock(sc.first_day, t) : clock(sc.first_day, t).slice(4)}
              </span>
            ))}
          </div>
        </div>
        {g.steps.map((s) => {
          const wrong = live.filter((f) => f.change === s.change);
          const noWayBack = wrong.some((f) => f.rule === "backout");
          const end = s.start === null ? 0 : s.start + s.minutes;
          return (
            <button key={s.change} className={`row step ${picked === s.change ? "picked" : ""}`} onClick={() => onPick(s.change)}
              aria-label={`${s.change} ${s.title}: ${s.start_text ? `${s.start_text} to ${s.end_text}, ${s.owner ?? "no owner"}` : s.deferred ? "left out" : "not read"}${wrong.length ? ", breaks a rule" : ""}`}>
              <span className="who"><b>{s.change}</b> {s.title}</span>
              <div className="track">
                {g.times.windows.map((w) => <i key={w[0]} className="window" style={place(span, w[0], w[1])} />)}
                {g.times.freezes.filter((f) => f.changes.includes(s.change)).map((f, i) => (
                  <i key={i} className="freeze" style={place(span, f.from, f.to)} title={`${f.system} frozen`} />
                ))}
                {s.change in g.times.backup && (
                  <i className="mark backup" style={{ left: place(span, g.times.backup[s.change], span[1]).left }} title="Backup ready" />
                )}
                {s.change in g.times.due && (
                  <i className="mark due" style={{ left: place(span, g.times.due[s.change], span[1]).left }} title="Due" />
                )}
                {s.start !== null ? (
                  <>
                    <i className={`work ${wrong.length ? "bad" : ""}`} style={place(span, s.start, end)}>
                      <em>{s.owner ?? "no owner"}</em>
                    </i>
                    <i className={`back ${noWayBack ? "bad" : ""}`} style={place(span, end, end + s.backout)} />
                  </>
                ) : (
                  <span className="none">{s.deferred ? "Left out by the answer" : "No start time read"}</span>
                )}
              </div>
            </button>
          );
        })}
        <div className="legend">
          <span><i className="work" /> work</span>
          <span><i className="work bad" /> breaks a rule</span>
          <span><i className="back" /> time to back out</span>
          <span><i className="window" /> change window</span>
          <span><i className="freeze" /> frozen</span>
          <span><i className="mark backup" /> backup ready</span>
          <span><i className="mark due" /> due</span>
        </div>
      </div>
    </div>
  );
}
