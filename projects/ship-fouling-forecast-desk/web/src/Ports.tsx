import { dayCount, span } from "./story";
import type { PortView } from "./types";
import { MONTHS } from "./types";

const TICKS = [1, 2, 4, 8, 16];
// A doubling of days takes the same width everywhere; the ends are half a day and 32 days.
const at = (days: number) => Math.min(100, Math.max(0, (Math.log2(days) + 1) / 6 * 100));

export function Ports({ ports, month, last }: { ports: PortView[]; month: number; last?: string }) {
  return (
    <section className="ports" aria-labelledby="ports-h">
      <h2 id="ports-h">How long a ship can lie still in {MONTHS[month - 1]}</h2>
      <p className="hint">Days at rest until an untreated hull that arrives clean is 20% covered in slime. We assume barnacles can settle from there. The bar and the small numbers are the 80% range for one stay. A wide bar means the fleet knows little about that port.</p>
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
            <span className="value">{dayCount(p.days)}<small><span className="sr">, likely </span>{span(p.soonest, p.latest)}</small></span>
          </li>
        ))}
      </ul>
    </section>
  );
}
