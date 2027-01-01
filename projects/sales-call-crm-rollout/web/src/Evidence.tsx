import { useState } from "react";
import type { Answers, Plan, Sample } from "./types";
import { answerOf, hours, mark, MODE, money, optionName } from "./words";

type Props = {
  field: string; option: string; plan: Plan; sample: Sample; all: Record<string, Answers>;
  pin: (f: string, o: string | null) => void; close: () => void;
};
const plus = (n: number, show: (n: number) => string) => (Math.round(n) > 0 ? "+" : "") + show(n);
const WHO: Record<string, string> = { rules: "Rules", small: "Small model", large: "Large model", run: "Added run" };

export function Evidence({ field, option, plan, sample, all, pin, close }: Props) {
  const [every, setEvery] = useState(false);
  const row = plan.fields[field];
  const o = row.options.find((x) => x.option === option)!;
  const cases = sample.calls.map((c, i) => ({ c, state: o.states[i], ...answerOf(option, c.id, field, all) }));
  const bad = cases.filter((x) => x.state === "W").concat(cases.filter((x) => x.state === "M"));
  const shown = every ? cases : bad;
  return (
    <section className="evidence">
      <div className="head"><h2>{sample.fields[field]}: {optionName(option).toLowerCase()}</h2><button onClick={close}>Close</button></div>
      <p>{o.right + o.empty} right, {o.wrong} wrong, {o.missed} {o.missed === 1 ? "gap" : "gaps"} in {plan.n} calls. With this reader: <b>{MODE[o.mode].toLowerCase()}</b>.</p>
      {row.chosen === option
        ? <p>This is the one in use. {row.pinned && <button onClick={() => pin(field, null)}>Let the plan choose</button>}</p>
        : <p>If only this field changes: model bill {plus(o.swap.bill, money)}, rep time {plus(o.swap.hours, hours)}, both together {plus(o.swap.total, money)} a month.
          {o.swap.over_budget && ` The bill would be ${money(o.swap.new_bill)}, over the budget.`}{" "}
          <button onClick={() => pin(field, option)}>Use it for {sample.fields[field].toLowerCase()}</button></p>}
      <p><button className="link" onClick={() => setEvery(!every)}>{every ? "Show only mistakes and gaps" : `Show all ${plan.n} calls`}</button></p>
      {!shown.length && <p>No mistake and no gap on these calls.</p>}
      <ul className="cases">{shown.map(({ c, state, by, answer }) => {
        const wrote = state === "W" || state === "R";
        const [a, b, z] = mark(c.text, wrote ? answer?.quote ?? "" : "");
        return <li key={c.id} className={state}>
          <div><b>{c.id}</b>, {c.date}. Label: <b>{c.truth[field] || "not said"}</b>. {wrote
            ? <>{WHO[by]} wrote <b className={state === "W" ? "wrong" : ""}>{answer?.value}</b>.</>
            : answer?.stopped ? <>{WHO[by]} said <b>{answer.value}</b>. Stopped: {answer.stopped}.</> : state === "M" ? "Nothing was found, so the rep types it." : "Rightly left empty."}</div>
          <details open={state === "W"}><summary>Read the call</summary><pre>{a}{b && <mark>{b}</mark>}{z}</pre></details>
        </li>;
      })}</ul>
    </section>
  );
}
