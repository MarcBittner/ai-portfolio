import { dayCount } from "./story";
import type { PortView } from "./types";
import { MONTHS } from "./types";

const TICKS = [1, 2, 4, 8, 16];
// A doubling of days takes the same width everywhere; the ends are half a day and 32 days.
const at = (days: number) => Math.min(100, Math.max(0, (Math.log2(days) + 1) / 6 * 100));

export function Ports({ ports, month, last }: { ports: PortView[]; month: number; last?: string }) {
  return (
    <section className="ports" aria-labelledby="ports-h">
      <h2 id="ports-h">How long a ship can lie still in {MONTHS[month - 1]}</h2>
      <p className="hint">Days at rest until an untreated hull that arrives clean is 20% covered in slime. From there barnacles can settle. The bar is the 80% range: a wide bar means the fleet knows little about that port.</p>
      <div className="scale" aria-hidden="true"><span /><span className="axis">{TICKS.map((t) => <i key={t} style={{ left: `${at(t)}%` }}>{t}</i>)}</span><span className="unit">days</span></div>
      <ul>
        {ports.map((p) => (
          <li key={p.name} className={p.name === last ? "last" : ""}>
            <span className="name">{p.name}<small>{p.readings === 0 ? "no reading yet" : `${p.readings} ${p.readings === 1 ? "reading" : "readings"}`}, {Math.round(p.temp)}°C</small></span>
            <span className="axis" aria-hidden="true">
              {TICKS.map((t) => <i key={t} style={{ left: `${at(t)}%` }} />)}
              <b style={{ left: `${at(p.soonest)}%`, width: `${at(p.latest) - at(p.soonest)}%` }} />
              <u style={{ left: `${at(p.days)}%` }} />
            </span>
            <span className="value" title={`${dayCount(p.soonest)} to ${dayCount(p.latest)}`}>{dayCount(p.days)}<span className="sr">, likely {dayCount(p.soonest)} to {dayCount(p.latest)}</span></span>
          </li>
        ))}
      </ul>
    </section>
  );
}
