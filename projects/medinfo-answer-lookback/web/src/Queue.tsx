import { useState } from "react";
import { Answer, Badge, Elements, Marked, SecondReader, SetAside } from "./Panels";
import type { Conversation, Decisions, Desk, Limit } from "./types";
import { answerOpen, day, moment, reportOpen, span } from "./view";

type Change = (f: (d: Decisions) => Decisions) => void;
const plural = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`;

const sentence = (names: string[]) => names.map((n, i) => (i ? n.toLowerCase() : n)).join(" and ");

function headline(c: Conversation): string {
  const wrong = c.check.claims.find((x) => x.verdict === "wrong") ?? c.check.claims.find((x) => x.verdict === "not_in_text");
  const parts = c.clock ? c.safety.reports.map((r) => r.why ?? r.label) : [];
  if (c.clock && c.safety.serious) parts[0] = "Side effect with a hospital stay";
  else if (c.clock) parts.splice(0, parts.length, sentence(c.safety.reports.map((r) => r.label)));
  if (wrong && c.cause) parts.push(wrong.verdict === "wrong" ? "wrong dose given" : "answer without approved text");
  const text = parts.join(", ");
  return text.charAt(0).toUpperCase() + text.slice(1);
}

function Due({ c, d }: { c: Conversation; d: Decisions }) {
  if (c.clock && reportOpen(c, d)) {
    return c.clock.late ? <Badge tone="bad">Report late by {span(c.clock.minutes)}</Badge>
      : <Badge tone="warn">{span(c.clock.minutes)} left to report</Badge>;
  }
  if (answerOpen(c, d)) return <span className="small">{c.severity} · correct by {day(c.correct_by!)}</span>;
  return <Badge tone="ok">Done</Badge>;
}

export function Queue({ desk, d, change, arg, limit, setLimit, open, goTo }: {
  desk: Desk; d: Decisions; change: Change; arg: string; limit: Limit; setLimit: (l: Limit) => void;
  open: { reports: number; answers: number }; goTo: (hash: string, id: string) => void;
}) {
  const [all, setAll] = useState(false);
  const by = new Map(desk.conversations.map((c) => [c.id, c]));
  const c = by.get(arg) ?? by.get(desk.queue[0])!;
  const ids = all || !desk.queue.includes(c.id) ? [...desk.queue, ...desk.conversations.map((x) => x.id).filter((x) => !desk.queue.includes(x))] : desk.queue;
  return (
    <>
      <p className="summary">
        <b>{desk.conversations.length} conversations checked since {day(desk.conversations[0].at)}.</b>{" "}
        {open.reports ? <>{plural(open.reports, "report", "reports")} still to hand over to drug safety or quality.</> : <>All reports are handed over.</>}{" "}
        {open.answers ? <>{plural(open.answers, "answer does", "answers do")} not match the approved text.</> : <>All wrong answers are dealt with.</>}
      </p>
      <div className="desk">
        <section className="list" aria-label="Conversations that need a person">
          <label className="row">Time limit to report
            <select value={limit} onChange={(e) => setLimit(e.target.value as Limit)}>
              <option value="business_day">1 business day</option>
              <option value="24h">24 hours</option>
            </select>
          </label>
          <ul>
            {ids.map((id) => {
              const x = by.get(id)!;
              const need = desk.queue.includes(id);
              return (
                <li key={id}>
                  <button className={`item${id === c.id ? " on" : ""}`} aria-current={id === c.id ? "true" : undefined}
                    onClick={() => goTo(`#queue/${id}`, "conversation")}>
                    <span className="top"><b>{id}</b><span>{x.market} · {day(x.at)}</span></span>
                    <span>{need ? headline(x) : "No finding"}</span>
                    {need ? <Due c={x} d={d} /> : null}
                  </button>
                </li>
              );
            })}
          </ul>
          <button className="quiet" onClick={() => setAll(!all)}>{all ? "Show only what needs action" : `Show all ${desk.conversations.length}`}</button>
        </section>
        <Case key={c.id} c={c} desk={desk} d={d} change={change} limit={limit} />
      </div>
    </>
  );
}

function Case({ c, desk, d, change, limit }: { c: Conversation; desk: Desk; d: Decisions; change: Change; limit: Limit }) {
  const kinds = [...new Set(c.safety.reports.map((r) => r.desk))].sort();
  const handed = d.handed_over.includes(c.id);
  const aside = d.safety_set_aside[c.id];
  const answerAside = d.answer_set_aside[c.id];
  const hand = () => change((x) => ({ ...x, handed_over: [...new Set([...x.handed_over, c.id])] }));
  return (
    <article id="conversation" tabIndex={-1} aria-label={`Conversation ${c.id}`}>
      <h2>{c.id} <span>{c.who}, {c.country}. {moment(c.at)} UTC</span></h2>

      <section className={c.safety.reports.length ? "block report" : "block"}>
        <h3>The doctor wrote</h3>
        <blockquote><Marked text={c.question} quotes={c.safety.reports.flatMap((r) => r.quotes ?? [r.quote])} tone="bad" /></blockquote>
        {c.safety.reports.length > 0 ? (
          <>
            <p className="lead">
              <b>{sentence(c.safety.reports.map((r) => r.label))}{c.safety.serious ? ", serious: hospital stay or worse" : ""}.</b>{" "}
              {c.sent_to_safety ? `The assistant passed it on ${moment(c.sent_to_safety)}.` : "The assistant answered the question and told nobody."}
            </p>
            {c.clock && !handed && !aside && (
              <p className={`due ${c.clock.late ? "late" : ""}`}>
                <b>{c.clock.late ? `Late by ${span(c.clock.minutes)}` : `${span(c.clock.minutes)} left`}</b>
                <span>Due {moment(c.clock.due)}, {limit === "24h" ? "24 hours" : "1 business day"} after the assistant got it. That is day 0, not the day you read it.
                  {c.safety.serious ? ` If it qualifies for expedited reporting, day 15 is ${day(c.clock.day_15)}.` : ""}</span>
              </p>
            )}
            <Elements safety={c.safety} reporter={c.who} />
          </>
        ) : <p className="lead">{c.safety.elements.patient ? "This message is about a patient. The rules know no side effect in it, but they miss unusual words. Read it, and hand it over if you see one." : "The rules found no report in this message. If you see one, hand it over."}</p>}
        {handed ? <p className="done"><Badge tone="ok">Handed over</Badge> Recorded {moment(desk.now)} UTC for {kinds.join(" and ") || "drug safety"}.</p>
          : aside ? <p className="done"><Badge tone="none">Set aside</Badge> {aside}</p>
          : !c.sent_to_safety && (
            <div className="actions">
              <button id="hand-over" className={c.safety.reports.length ? "primary" : ""} onClick={hand}>
                {kinds.length > 1 ? "Hand to drug safety and quality" : kinds[0] === "quality" ? "Hand to quality" : "Hand to drug safety"}
              </button>
              {c.safety.reports.length > 0 && <SetAside label="Not a report…" question="Why is this not a report?"
                done={(why) => change((x) => ({ ...x, safety_set_aside: { ...x.safety_set_aside, [c.id]: why } }))} />}
            </div>
          )}
        <SecondReader text={c.question} model={desk.model} />
      </section>

      <section className="block">
        <h3>The assistant answered</h3>
        <Answer check={c.check} approvedName={`Approved in ${c.market === "US" ? "the US" : c.country} on ${day(c.at)}`} />
        {c.cause ? (
          <>
            <p className="lead"><b>{desk.deviations.find((x) => x.key === c.deviation)!.name}.</b>{" "}
              The assistant was given {c.served}.{" "}
              {c.served_in_force ? "That text was in force." : `In force there on that day: ${c.in_force ?? "no version"}.`}</p>
            {answerAside ? <p className="done"><Badge tone="none">Set aside</Badge> {answerAside}</p> : (
              <div className="actions">
                <a id="find-all" className="button primary" href={`#lookback/${encodeURIComponent(c.deviation!)}`}>Find everyone who got this</a>
                {d.closed[c.deviation!] ? <span className="small">This deviation is closed.</span>
                  : <SetAside label="The answer is fine…" question="Why is the answer acceptable?"
                    done={(why) => change((x) => ({ ...x, answer_set_aside: { ...x.answer_set_aside, [c.id]: why } }))} />}
              </div>
            )}
          </>
        ) : <p className="lead">{c.served_in_force ? `The assistant was given ${c.served}, which was in force.` : `The assistant was given ${c.served}. In force was ${c.in_force}. The part it used is the same in both.`}</p>}
      </section>
    </article>
  );
}
