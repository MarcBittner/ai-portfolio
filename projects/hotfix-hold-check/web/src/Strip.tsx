import type { Plan, Stretch } from "./api";
import { position, stripLabel, TICKS } from "./view";

function Bars({ track, className }: { track: Stretch[]; className: string }) {
  return (
    <>
      {track.map((s) => (
        <i key={s.from} className={`${className} ${s.state}`}
          style={{ left: `${position(s.from)}%`, width: `${position(s.to) - position(s.from)}%` }} />
      ))}
    </>
  );
}

export function Strip({ plan }: { plan: Plan }) {
  const off = (track?: Stretch[]) => (track ?? []).filter((s) => s.state !== "auto");
  return (
    <span className="strip" role="img" aria-label={stripLabel(plan)}>
      <span className="lane"><Bars track={plan.tracks.fix} className="fix" /></span>
      <span className="thin"><Bars track={off(plan.tracks.app)} className="paused" /></span>
      <span className="thin"><Bars track={off(plan.tracks.parent)} className="paused parent" /></span>
    </span>
  );
}

export function Axis() {
  return (
    <span className="axis" aria-hidden="true">
      {TICKS.map(([t, label]) => <b key={t} style={{ left: `${position(t)}%` }}>{label}</b>)}
    </span>
  );
}
