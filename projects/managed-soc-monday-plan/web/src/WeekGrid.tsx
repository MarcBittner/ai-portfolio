import { useEffect, useRef, useState } from "react";
import { emptyHours, sayHours } from "./note.ts";
import { count, Week, zoneName } from "./plan.ts";
import type { Result, Verdict } from "./plan.ts";
import { addDays, clock, DAY, MINUTE, sayDate, toUtc, wallClock } from "./time.ts";
import { HOME_ZONE, SEVERITIES } from "./types.ts";
import type { Cause } from "./types.ts";

export const CAUSES: { key: Cause; label: string; say: string }[] = [
  { key: "nobody", label: "Nobody on shift", say: "nobody was on shift for at least half of the allowed time" },
  { key: "us-only", label: "US-only client, no US analyst on", say: "no US analyst was on shift for at least half of the allowed time" },
  { key: "busy", label: "Everyone busy", say: "analysts who could take it were on other alerts" },
];
const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

interface Bar {
  name: string;
  detail: string;
  spans: [number, number][];
  kind: "us" | "other" | "call";
}

/** Each shift on the Eastern clock of the planned week. */
function bars(week: Week, result: Result): Bar[] {
  const { move, night, hire } = result.plan;
  const span = (start: number, length: number): [number, number][] =>
    start + length > 1440 ? [[start, 1440], [0, start + length - 1440]] : [[start, start + length]];
  const out: Bar[] = week.book.shifts.flatMap((s, i) => {
    const heads = s.heads + Number(hire === i);
    if (!heads) return [];
    const own = s.start + (move?.shift === i ? move.minutes : 0);
    const et = (wallClock(toUtc(addDays(week.monday, 2), own, s.zone), HOME_ZONE) % DAY) / MINUTE;
    const local = s.zone === HOME_ZONE ? "" : `, ${clock(own)} ${zoneName(s.zone, week.monday)}`;
    return [{ name: s.name, detail: `${heads} on${local}`, spans: span(et, s.hours * 60), kind: s.us ? "us" as const : "other" as const }];
  });
  if (night !== "none" && week.night) {
    out.push({
      name: night === "staffed" ? "US night" : "US on call", detail: night === "staffed" ? "1 on" : "1, US-only clients",
      spans: span(week.night.start, week.night.hours * 60), kind: night === "staffed" ? "us" : "call",
    });
  }
  return out;
}

const waited = (v: Verdict) => {
  if (!Number.isFinite(v.picked)) return "never picked up";
  const m = Math.round((v.picked - v.opened) / MINUTE);
  return m < 120 ? `${m} min` : `${Math.floor(m / 60)} h ${m % 60} min`;
};

export function WeekGrid({ week, result }: { week: Week; result: Result }) {
  const [chosen, setChosen] = useState<string | null>(null);
  const detail = useRef<HTMLDivElement>(null);
  // The grid is taller than a phone screen, so the hour that was pressed is brought into view.
  useEffect(() => {
    detail.current?.scrollIntoView({ block: "nearest" });
  }, [chosen]);
  const cells = new Map<string, Verdict[]>();
  for (const v of result.verdicts) {
    if (!v.late) continue;
    const wall = v.alert.wall;
    const key = `${Math.floor(wall / 1440)}-${Math.floor((wall % 1440) / 60)}`;
    cells.set(key, [...(cells.get(key) ?? []), v]);
  }
  const empty = emptyHours(result);
  const [day, hour] = (chosen ?? "").split("-").map(Number);
  const listed = chosen ? cells.get(chosen) ?? [] : [];
  const sla = new Map(week.book.clients.map((c) => [c.name, c.sla]));

  return (
    <section className="week" aria-labelledby="week-title">
      <h2 id="week-title">Where the late pick-ups fall</h2>
      <p className="quiet">
        Hours are Eastern. A number is how many alerts opened in that hour are picked up after the contract time. Press an hour to see them.
      </p>
      <ul className="legend">
        {CAUSES.map((c) => (
          <li key={c.key}><i className={`swatch ${c.key}`} />{c.label}: <b>{result.causes[c.key]}</b></li>
        ))}
      </ul>
      <div className="roster">
        {bars(week, result).map((b) => (
          <div className="bar-row" key={b.name}>
            <span className="bar-name">{b.name} <small>{b.detail}</small></span>
            <span className="track">
              {b.spans.map(([from, to]) => (
                <i key={from} className={`bar ${b.kind}`} style={{ left: `${from / 14.4}%`, width: `${(to - from) / 14.4}%` }} title={`${clock(from)} to ${clock(to)} ET`} />
              ))}
            </span>
          </div>
        ))}
        <div className="bar-row ticks" aria-hidden="true">
          <span />
          <span className="track">{[0, 6, 12, 18].map((h) => <b key={h} style={{ left: `${h / 0.24}%` }}>{clock(h * 60)}</b>)}</span>
        </div>
      </div>
      {empty.length > 0 && <p className="gap">Nobody is on shift from {sayHours(empty)} ET.</p>}
      <div className="grid" role="group" aria-label="Late pick-ups by day and hour">
        {Array.from({ length: 24 }, (_, h) => (
          <span key={h} className="hour" style={{ "--h": h + 2, "--d": 1 } as React.CSSProperties}>{String(h).padStart(2, "0")}</span>
        ))}
        {DAYS.map((name, d) => (
          <span key={name} className="day" style={{ "--h": 1, "--d": d + 2 } as React.CSSProperties}>{name}</span>
        ))}
        {DAYS.flatMap((name, d) => Array.from({ length: 24 }, (_, h) => {
          const key = `${d}-${h}`;
          const late = cells.get(key) ?? [];
          const top = CAUSES.map((c) => [c.key, late.filter((v) => v.cause === c.key).length] as const).sort((a, b) => b[1] - a[1])[0];
          const { us, other } = result.cover[d][h];
          const bare = us + other === 0;
          return (
            <button
              key={key} type="button" aria-pressed={chosen === key}
              className={`cell ${late.length ? top[0] : bare ? "bare" : ""}`}
              style={{ "--h": h + 2, "--d": d + 2 } as React.CSSProperties}
              aria-label={`${name} ${clock(h * 60)} ET: ${late.length} late, ${us} US analysts, ${other} other analysts`}
              onClick={() => setChosen(chosen === key ? null : key)}
            >
              {late.length || ""}
            </button>
          );
        }))}
      </div>
      {chosen && (
        <div className="hour-detail" aria-live="polite" ref={detail}>
          <h3>
            {DAYS[day]} {sayDate(addDays(week.monday, day))}, {clock(hour * 60)} to {hour === 23 ? "24:00" : clock(hour * 60 + 60)} ET
          </h3>
          <p>
            On shift: {count(result.cover[day][hour].us, "US analyst")}, {count(result.cover[day][hour].other, "analyst")} outside the US.{" "}
            {listed.length ? `${count(listed.length, "alert")} picked up late.` : "No alert from this hour is late."}
          </p>
          {listed.length > 0 && (
            <div className="scroll">
              <table>
                <thead><tr><th>Alert</th><th>Client</th><th>Severity</th><th>Rule</th><th>Waited</th><th>Contract</th><th>Why late</th></tr></thead>
                <tbody>
                  {listed.map((v) => (
                    <tr key={v.alert.id}>
                      <th scope="row">{v.alert.id}</th><td data-label="Client">{v.alert.client}</td><td data-label="Severity">{SEVERITIES[v.alert.severity]}</td><td data-label="Rule">{v.alert.rule}</td>
                      <td data-label="Waited">{waited(v)}</td><td data-label="Contract">{sla.get(v.alert.client)![v.alert.severity]} min</td>
                      <td data-label="Why late">{CAUSES.find((c) => c.key === v.cause)!.say}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </section>
  );
}
