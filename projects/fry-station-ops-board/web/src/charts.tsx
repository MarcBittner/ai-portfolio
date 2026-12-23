import type { Hour, Segment } from "./types";
import { share, STATE_LABEL } from "./view";

export function Timeline({ segments, from, to }: { segments: Segment[]; from: string; to: string }) {
  return (
    <figure>
      <svg viewBox="0 0 100 10" preserveAspectRatio="none" className="timeline" role="img" aria-label="Station state through the shift">
        {segments.map((s) => (
          <rect key={s.start} className={s.state} x={share(s.start)} width={share(s.minutes)} y="0" height="10">
            <title>{`${STATE_LABEL[s.state]}, ${s.minutes} min`}</title>
          </rect>
        ))}
      </svg>
      <figcaption>
        <span>{from}</span>
        <span className="key"><i className="up" />Running <i className="fault" />Fault <i className="no_signal" />No signal</span>
        <span>{to}</span>
      </figcaption>
    </figure>
  );
}

export function HourlyBars({ hours }: { hours: Hour[] }) {
  const top = Math.max(1, ...hours.flatMap((h) => [h.forecast, h.cooked]));
  return (
    <div className="bars" role="img" aria-label="Baskets cooked against forecast by hour">
      {hours.map((h) => (
        <div key={h.hour} className="bar">
          <small>{h.cooked}/{h.forecast}</small>
          <div className="track">
            <div className="cooked" style={{ height: `${(100 * h.cooked) / top}%` }} />
            <div className="forecast" style={{ bottom: `${(100 * h.forecast) / top}%` }} />
          </div>
          <small>{h.label}</small>
        </div>
      ))}
    </div>
  );
}
