import { useMemo } from "react";
import { say } from "./dates.ts";
import { Copy } from "./Copy.tsx";
import { asFiled, oneMoreRound, outcome, signed, steps, usual } from "./plan.ts";
import type { Outcome } from "./plan.ts";
import type { Expected, Plan, Studio } from "./types.ts";
import { callList, count, craftWord, listed, money, refusedText, stepText, withoutText } from "./words.ts";

interface Props {
  s: Studio;
  given: Studio;
  plan: Plan;
  o: Outcome;
  found: boolean;
  busy: boolean;
  expected: Expected;
  refused: string[];
  onRefuse: (key: string) => void;
  onAllow: (key: string) => void;
}

const NO = { hold: "Client says no", check: "Client says no", late: "Client says no", free: "None to book", order: "" };

export function PlanPanel({ s, given, plan, o, found, busy, expected, refused, onRefuse, onAllow }: Props) {
  const list = useMemo(() => steps(given, { studio: s, plan, outcome: o }, expected), [given, s, plan, o, expected]);
  const other = useMemo(() => usual(s, expected), [s, expected]);
  const more = useMemo(() => oneMoreRound(s, plan, o, expected), [s, plan, o, expected]);
  const jobs = signed(s);
  const kept = (x: Outcome) => jobs.filter((j) => x.runs[j.name].launch && !x.runs[j.name].late).length;
  const lost = (x: Outcome) => jobs.filter((j) => x.runs[j.name].broken).length;
  const pair = other.two.plan.freelance.flatMap((n, c) => (n ? [`${n === 2 ? "both " : ""}${craftWord(c)}`] : []));
  const answers = [
    { name: "As it stands", x: other.asIs.outcome },
    { name: "Earliest date first", x: other.byDate.outcome },
    { name: `Two freelancers, the best pair (${pair.join(" and ")})`, x: other.two.outcome },
    { name: found ? "The plan above" : "Your plan above", x: o },
  ];
  const all = jobs.length <= 6;
  return (
    <section className="plan" aria-live="polite">
      <div className="bar">
        <h2>{found ? "The cheapest plan" : "Your own plan"}: {money(o.cost.total)}</h2>
        <Copy text={callList(s, plan, o, list)} label="Copy the plan" />
      </div>
      <ol className="steps">
        {list.map((step) => {
          const t = stepText(s, plan, o, step);
          return (
            <li key={step.kind + step.refuse}>
              <div><b>{t.what}</b><p>{t.how} {withoutText(step)}</p></div>
              <span className="price">{step.cost ? money(step.cost) : "no cost"}</span>
              {step.refuse ? <button disabled={busy} onClick={() => onRefuse(step.refuse)}>{NO[step.kind]}</button> : <span />}
            </li>
          );
        })}
        {!list.length && <li><div><b>Nothing to change.</b><p>Every launch runs as it stands.</p></div></li>}
      </ol>
      {refused.length > 0 && (
        <ul className="refused">
          {refused.map((key) => (
            <li key={key}>Ruled out: {refusedText(key)}. <button className="plain" disabled={busy} onClick={() => onAllow(key)}>Allow it again</button></li>
          ))}
        </ul>
      )}
      <p className="fine">
        {found ? (all
          ? "Weighed: every order of the launches, each hold and hand check your data allows, and up to two freelancers. Fewest lost launches first, then lowest cost."
          : "With more than six launches not every order is tried, only those with one launch moved. A cheaper plan may exist.")
          : "You changed this plan by hand. Press Find the cheapest plan to compare."}
        {" "}Cost is late weeks, fee that waits, reviewer days and freelancers.
      </p>
      <div className="two">
        <div>
          <h3>Against the usual answers</h3>
          <div className="scroll">
            <table>
              <thead><tr><th>Answer</th><th>Dates kept</th><th>Lost</th><th>Cost</th></tr></thead>
              <tbody>
                {answers.map((a, i) => (
                  <tr key={a.name} className={i === 3 ? "ours" : ""}>
                    <th scope="row">{a.name}</th><td className="num">{kept(a.x)} of {jobs.length}</td>
                    <td className={lost(a.x) ? "num late" : "num"}>{lost(a.x)}</td><td className="num">{money(a.x.cost.total)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="fine">Lost is a launch with no date, or a fixed date missed. A launch with no date has no price here, so a row that has one costs more than it says.</p>
        </div>
        <div>
          <h3>If one launch needs one more test round</h3>
          <ul className="more">
            {more.map((m) => (
              <li key={m.name} className={m.fixedMissed.length ? "bad" : ""}>
                <b>{m.name}:</b> {!m.hit.length ? "no other date moves, and its own still holds."
                  : m.fixedMissed.length ? `${listed(m.fixedMissed)} ${m.fixedMissed.length === 1 ? "misses its fixed date" : "miss their fixed dates"}, ${money(m.extra)} more.`
                    : `${listed(m.hit)} ${m.hit.length === 1 ? "slips" : "slip"} further, ${money(m.extra)} more.`}
              </li>
            ))}
            {!more.length && <li>No launch has a test round to go.</li>}
          </ul>
          {more.some((m) => m.fixedMissed.length) && <p className="fine">Watch the marked ones first: their next test result decides a fixed date.</p>}
        </div>
      </div>
      <Pitches s={s} plan={plan} o={o} given={given} expected={expected} />
    </section>
  );
}

function Pitches({ s, plan, o, given, expected }: Pick<Props, "s" | "plan" | "o" | "given" | "expected">) {
  const pitches = s.jobs.filter((j) => !j.signed);
  if (!pitches.length) return null;
  const first = outcome(given, asFiled(given), expected);
  return (
    <div className="pitch">
      <h3>What you can promise a new client</h3>
      {pitches.map((j) => {
        const [with_, safe, asIs] = [o, outcome(s, plan, expected, { [j.name]: 1 }), first].map((x) => x.runs[j.name].launch);
        const fits = with_ && with_ <= j.promised;
        return (
          <p key={j.name}>
            <b>{j.name}, {j.work.toLowerCase()}:</b> the client asks for {say(j.promised)}. {with_ ? <>
              With this plan the earliest date is <b className={fits ? "good" : "late"}>{say(with_)}</b>
              {safe && <>, or {say(safe)} with one test round in hand</>}. </> : "With this plan there is no date to offer. "}
            {asIs ? `As it stands it would be ${say(asIs)}.` : "As it stands there is none."} Signed work keeps its people; the pitch gets what is left,
            on the team's estimate of {count(j.planned, "round")}.
          </p>
        );
      })}
    </div>
  );
}
