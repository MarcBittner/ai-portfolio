import { openIntervals } from "./engine/calendar";
import { explainClock, type ClockResult } from "./engine/clock";
import type { ProviderReview, TicketReview } from "./engine/review";
import type { Contract, ServiceCalendar } from "./engine/types";
import { duration, evidence, RULES, when } from "./engine/words";

type Kind = "running" | "void" | "paused" | "elsewhere" | "resolved" | "earlier" | "closed";

const LEGEND: [Kind, string][] = [
  ["running", "Clock runs"],
  ["void", "On hold, but the contract keeps the clock running"],
  ["paused", "Paused"],
  ["elsewhere", "With another team"],
  ["earlier", "Dropped when their clock restarted"],
  ["resolved", "Resolved, then reopened"],
  ["closed", "Outside service hours"],
];

function bars(clock: ClockResult, calendar: ServiceCalendar | null, groups: string[]) {
  const out: { from: number; to: number; kind: Kind }[] = [];
  for (const s of clock.segments) {
    const kind: Kind = s.kind === "running" && s.rule ? "void" : s.kind === "earlier" && !groups.includes(s.group) ? "elsewhere" : s.kind;
    if (kind !== "running" && kind !== "void") {
      out.push({ from: s.from, to: s.to, kind });
      continue;
    }
    let at = s.from;
    for (const [a, b] of openIntervals(calendar, s.from, s.to)) {
      if (a > at) out.push({ from: at, to: a, kind: "closed" });
      out.push({ from: a, to: b, kind });
      at = b;
    }
    if (s.to > at) out.push({ from: at, to: s.to, kind: "closed" });
  }
  return out;
}

function Bar({ label, value, clock, calendar, groups }: { label: string; value: string; clock: ClockResult; calendar: ServiceCalendar | null; groups: string[] }) {
  const span = clock.resolvedAt! - clock.openedAt || 1;
  const at = (x: number) => ((x - clock.openedAt) / span) * 100;
  return (
    <div className="bar-row">
      <div className="bar-label">
        <span>{label}</span> <strong>{value}</strong>
      </div>
      <div className="bar" role="img" aria-label={`${label}: ${value}`}>
        {bars(clock, calendar, groups).map((b, i) => (
          <span key={i} className={`seg ${b.kind}`} style={{ left: `${at(b.from)}%`, width: `${at(b.to) - at(b.from)}%` }} />
        ))}
        {clock.breachedAt && <span className="breach" style={{ left: `${at(clock.breachedAt)}%` }} />}
      </div>
    </div>
  );
}

const FIELD: Record<string, string> = {
  priority: "Priority",
  state: "State",
  hold_reason: "Hold reason",
  assignment_group: "Assigned to",
  comments: "Comment",
  short_description: "Title",
};
const WHO = { caller: "Caller", us: "Our team", provider: "Provider" };

export function TicketDetail({ t, review, contract }: { t: TicketReview; review: ProviderReview; contract: Contract }) {
  const { terms } = review;
  const { lenient } = explainClock(t.ticket, terms, contract);
  const calendarOf = (c: ClockResult) => (terms.levels[c.level]?.allDay ? null : terms.calendar);
  const drawn = lenient.segments.length > 0 && t.contract.segments.length > 0;
  const used = new Set(drawn ? [...(t.steps.length ? bars(lenient, calendarOf(lenient), terms.groups) : []), ...bars(t.contract, calendarOf(t.contract), terms.groups)].map((b) => b.kind) : []);
  const inHours = (c: ClockResult) => (terms.levels[c.level]?.allDay ? "" : " of service hours");
  const waits = Object.entries(t.waits).sort((a, b) => b[1] - a[1]);
  return (
    <div className="detail">
      <h4>
        {t.number}: {t.title || "no title"}
      </h4>
      <ul className="evidence">
        {evidence(t, review, contract).map((e, i) => (
          <li key={i}>
            <strong>{RULES[e.rule].name}.</strong> {e.text}
          </li>
        ))}
      </ul>
      {drawn && (
        <>
          {t.steps.length > 0 && <Bar label={`Their way of counting, as ${lenient.level}:`} value={duration(lenient.minutes) + inHours(lenient)} clock={lenient} calendar={calendarOf(lenient)} groups={terms.groups} />}
          <Bar
            label={`By the contract, as ${t.contract.level}:`}
            value={`${duration(t.contract.minutes)}${inHours(t.contract)}, target ${duration(t.contract.target)}`}
            clock={t.contract}
            calendar={calendarOf(t.contract)}
            groups={terms.groups}
          />
          <div className="axis">
            <span>{when(t.contract.openedAt, contract.timezone)}</span>
            <span>{when(t.contract.resolvedAt!, contract.timezone)}</span>
          </div>
          <ul className="legend">
            {LEGEND.filter(([k]) => used.has(k)).map(([k, text]) => (
              <li key={k}>
                <span className={`key ${k}`} /> {text}
              </li>
            ))}
            {(t.contract.breachedAt || (t.steps.length > 0 && lenient.breachedAt)) && (
              <li>
                <span className="key breach-key" /> Target passed
              </li>
            )}
          </ul>
          {t.steps.length > 0 && <p className="sum">
            {duration(lenient.minutes)}
            {t.steps.map((s) => (
              <span key={s.rule}>
                {" "}
                {s.added < 0 ? "−" : "+"} {duration(s.added)}{" "}
                <em>
                  ({RULES[s.rule].name.toLowerCase()}
                  {s.levelFrom !== s.levelTo ? `, ${s.levelFrom} back to ${s.levelTo}` : ""})
                </em>
              </span>
            ))}{" "}
            = <strong>{duration(t.contract.minutes)}</strong>
          </p>}
          {t.steps.length > 0 && (
            <p className="note">Their way of counting is taken to be: every hold pauses the clock, a ticket that comes back or is reopened starts at zero, and the last priority counts.</p>
          )}
          {Math.abs(t.unexplained) > 5 && t.reported && (
            <p className="note">
              Their report gives {duration(t.reported.minutes)}, which is {duration(t.unexplained)} {t.unexplained > 0 ? "more" : "less"} than their way of
              counting gives here. Ask them for the working.
            </p>
          )}
        </>
      )}
      {waits.length > 0 && (
        <p className="note">
          Who held it while the user waited: {waits.map(([g, m]) => `${g} ${duration(m)}`).join(", ")}.
        </p>
      )}
      <div className="scroll">
        <table className="events">
          <thead>
            <tr>
              <th>Time</th>
              <th>Who</th>
              <th>What the ticket history says</th>
            </tr>
          </thead>
          <tbody>
            {t.ticket.events
              .filter((e) => e.field !== "short_description")
              .map((e) => (
                <tr key={e.line}>
                  <td className="nowrap">{when(e.at, contract.timezone)}</td>
                  <td className="nowrap">{WHO[e.side]}</td>
                  <td>
                    {FIELD[e.field]}: {e.field === "comments" ? `“${e.value}”` : e.value}
                  </td>
                </tr>
              ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
