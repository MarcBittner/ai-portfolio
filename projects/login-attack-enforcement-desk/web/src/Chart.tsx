import type { Totals } from "./types";

export function Chart({ minutes }: { minutes: Totals["minutes"] }) {
  const top = Math.max(...minutes.map((m) => m.players + m.stopped + m.through));
  const h = (n: number) => (n / top) * 120;
  return (
    <figure>
      <svg viewBox="0 0 600 122" preserveAspectRatio="none" role="img" aria-label="Sign-in attempts per minute">
        {minutes.map((m, i) => (
          <g key={i} transform={`translate(${i * 10},0)`}>
            <rect className="players" y={121 - h(m.players)} width="8" height={h(m.players)} />
            <rect className="stopped" y={121 - h(m.players) - h(m.stopped)} width="8" height={h(m.stopped)} />
            <rect className="through" y={121 - h(m.players) - h(m.stopped) - h(m.through)} width="8" height={h(m.through)} />
          </g>
        ))}
      </svg>
      <figcaption>
        Sign-ins per minute, last hour: <i className="players" /> players <i className="through" /> attack getting through{" "}
        <i className="stopped" /> attack stopped
      </figcaption>
    </figure>
  );
}
