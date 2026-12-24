import { useEffect, useRef } from "react";
import type { Case, Outcome, Review } from "./types";
import { day, duration, eventName, lanes, place, when } from "./view";

export const OUTCOME: Record<Outcome, string> = {
  contest: "Contest", in_their_favour: "In their favour", cannot_prove: "Not provable", agreed_missed: "Missed, agreed",
  agreed_met: "Met, agreed",
};
const GROUPS: [Outcome, string][] = [
  ["contest", "They say met. The contract says missed."],
  ["in_their_favour", "They say missed. The contract says met."],
  ["cannot_prove", "Our record has a hole. Do not contest."],
  ["agreed_missed", "Both say missed"],
  ["agreed_met", "Both say met"],
];
const CLAUSES: Record<string, { label: string; options: [string | boolean, string][] }> = {
  pause_needs: { label: "A clock pause counts", options: [
    ["received_question", "only while we owe an answer"], ["any_pause", "whenever they press pause"]] },
  automatic_ack_counts: { label: "An automatic acknowledgement", options: [
    [false, "is not triage"], [true, "counts as triage"]] },
  starts_at: { label: "The clock starts", options: [
    ["alert_fired", "when our SIEM raises the alert"], ["case_opened", "when they open the case"]] },
  downgrades_count: { label: "A lowered severity counts", options: [
    ["before_deadline", "if no deadline had passed"], ["always", "always"], ["never", "never"]] },
};

const figure = (c: Case) => {
  const missedTriage = c.triage && !c.triage.met;
  const clock = c.escalate && !(missedTriage && c.escalate.met) ? c.escalate : c.triage;
  if (!clock) return "no clock";
  return clock.minutes === null ? "never" : duration(clock.minutes);
};

export function Cases({ review, picked, pick, read }: {
  review: Review; picked: string | null; pick: (id: string) => void; read: (clause: string, value: string | boolean) => void;
}) {
  const queue = useRef<HTMLDivElement>(null), detail = useRef<HTMLDivElement>(null);
  // On a phone the case sits far below the list, so a tap would seem to do nothing.
  const show = (el: HTMLElement | null) => {
    if (matchMedia("(max-width: 980px)").matches) requestAnimationFrame(() => el?.scrollIntoView());
  };
  const arrived = useRef(picked);
  useEffect(() => { if (arrived.current) show(detail.current); }, []);
  const chosen = review.cases.find((c) => c.id === picked) ?? review.cases[0];
  return (
    <>
      <div className="desk">
        <div className="queue" ref={queue}>
          {GROUPS.map(([outcome, title]) => {
            const group = review.cases.filter((c) => c.outcome === outcome);
            if (!group.length) return null;
            const list = group.map((c) => (
              <button key={c.id} className="row" aria-pressed={c.id === chosen.id} onClick={() => { pick(c.id); show(detail.current); }}>
                <span><b>{c.id}</b> {c.alert_type}</span>
                <span className="took">{c.severity}, {figure(c)}</span>
              </button>));
            return outcome === "agreed_met" || outcome === "agreed_missed"
              ? <details key={outcome}><summary>{title} ({group.length})</summary>{list}</details>
              : <section key={outcome}><h2>{title} ({group.length})</h2>{list}</section>;
          })}
        </div>
        <div className="shown" ref={detail}>
          <button className="quiet back" onClick={() => show(queue.current)}>Back to the list of cases</button>
          <Detail c={chosen} review={review} />
        </div>
      </div>
      <section className="terms">
        <div>
          <h2>How the contract is read</h2>
          <p>These four clauses decide most disputes. Change one to see what the claim is worth without it.</p>
          {Object.entries(CLAUSES).map(([key, { label, options }]) => (
            <label key={key} className="clause">
              <span>{label}</span>
              <select value={String(review.reading[key])}
                onChange={(e) => read(key, options.find(([v]) => String(v) === e.target.value)![0])}>
                {options.map(([v, text]) => (
                  <option key={String(v)} value={String(v)}>
                    {text}{v === review.contract_reading[key] ? " (contract)" : ""}
                  </option>))}
              </select>
              <small>{review.clauses[key].length
                ? `Decides ${review.clauses[key].join(", ")}` : "No contested case rests on this alone"}</small>
            </label>))}
        </div>
        <div>
          <h2>Attainment and credit</h2>
          <div className="scroll">
            <table className="levels">
              <thead><tr><th>Severity</th><th>Cases</th><th>They report</th><th>Contract</th><th>Target</th><th>Credit</th></tr></thead>
              <tbody>
                {review.levels.map((l) => (
                  <tr key={l.severity}>
                    <td>{l.severity}</td><td>{l.cases}</td><td>{l.reported_percent}%</td>
                    <td className={l.credit_percent ? "bad" : ""}>{l.contract_percent}%</td>
                    <td>{l.target_percent}%</td><td>{l.credit_percent ? `${l.credit_percent}% of the fee` : "none"}</td>
                  </tr>))}
              </tbody>
            </table>
          </div>
        </div>
      </section>
    </>
  );
}

function Detail({ c, review }: { c: Case; review: Review }) {
  const drawn = lanes(c);
  const zone = review.time_zone;
  return (
    <article className="case">
      <div className="title">
        <h2>{c.id}: {c.alert_type}</h2>
        <span className={`stamp ${c.outcome}`}>{OUTCOME[c.outcome]}</span>
      </div>
      <p className="sub">{c.severity} severity, asset {c.asset}, {c.incident ? "a real incident" : "no incident"}</p>
      {drawn && drawn.lanes.length > 0 && (
        <figure>
          {drawn.lanes.map((lane) => (
            <div className="lane" key={lane.name}>
              <span>{lane.name}</span>
              <div className="track">
                {lane.bars.map((b, i) => (
                  <i key={i} className={b.kind} title={b.label} style={{ left: `${b.left}%`, width: `${b.width}%` }} />))}
              </div>
              <b>{lane.end}</b>
            </div>))}
          <div className="lane marks">
            <span>Log rows</span>
            <div className="track">
              {drawn.marks.map((m) => (
                <em key={m.n} style={{ left: `${m.left}%` }} title={`${eventName(m.e)}, ${when(m.e.time, zone)}`}>{m.n}</em>))}
            </div>
            <b>{duration(drawn.span)}</b>
          </div>
          <figcaption>
            <span><i className="in" /> running, inside the limit</span><span><i className="over" /> past the limit</span>
            <span><i className="pause" /> clock stopped</span><span><i className="us" /> with us</span>
          </figcaption>
        </figure>)}
      <ul className="why">{c.why.map((w) => <li key={w.text}>{w.text}</li>)}</ul>
      {c.if_confirmed && (
        <p className="note">Their reply claims proof for this case. {c.if_confirmed === c.outcome
          ? "Even if it is true, the ruling stays."
          : `If our own record agrees, the ruling becomes "${OUTCOME[c.if_confirmed]}".`}</p>)}
      {c.split && (
        <p className="note">Where the time went: {duration(c.split.provider)} with the provider,{" "}
          {c.split.handoff > 0 && `${duration(c.split.handoff)} sent but not seen, `}{duration(c.split.us)} with us.</p>)}
      {c.notice && (
        <div className="legal">
          <h3>Ask Legal: when did our notification clock start?</h3>
          {c.notice.provider_knew && c.notice.customer_by_provider ? <>
            <p>The provider knew on <b>{when(c.notice.provider_knew, zone)}</b>
              {c.notice.we_knew && <>, we knew on <b>{when(c.notice.we_knew, zone)}</b></>}. Under HIPAA, what an agent
              knows counts as known by us (45 CFR 164.404 and 164.410). Whether the provider is our agent is a question for Legal.</p>
            <p>Customer contracts, {review.customer_notice_hours} hours: by <b>{when(c.notice.customer_by_provider, zone)}</b> if
              it counts from them{c.notice.customer_by_us && <>, by <b>{when(c.notice.customer_by_us, zone)}</b> if it
              counts from us</>}. HIPAA outer limit, 60 days: {day(c.notice.outer_limit)}.</p></>
            : <p>We knew on <b>{c.notice.we_knew && when(c.notice.we_knew, zone)}</b>. Customer
              contracts, {review.customer_notice_hours} hours: by <b>{c.notice.customer_by_us && when(c.notice.customer_by_us, zone)}</b>.
              HIPAA outer limit, 60 days: {day(c.notice.outer_limit)}.</p>}
          {c.notice.passed && <p>The first of these dates had passed before this report arrived. Check that the notice went out.</p>}
        </div>)}
      <h3>The log, provider and ours together</h3>
      <div className="scroll">
        <table className="log">
          <thead><tr><th>Row</th><th>Time ({place(zone)})</th><th>Who</th><th>What</th><th>Record</th></tr></thead>
          <tbody>
            {c.events.map((e, i) => (
              <tr key={i} className={e.proof === "claimed" ? "claimed" : ""}>
                <td>{i + 1}</td><td>{when(e.time, zone)}</td>
                <td>{{ siem: "Our SIEM", provider: "Provider", us: "Us" }[e.by]}</td>
                <td>{eventName(e)}{e.detail && ["finding", "clock_paused"].includes(e.event) ? `: ${e.detail}` : ""}</td>
                <td>{[e.reference, e.proof === "claimed" ? "claimed, not counted" : e.proof].filter(Boolean).join(", ")}</td>
              </tr>))}
          </tbody>
        </table>
      </div>
    </article>
  );
}
