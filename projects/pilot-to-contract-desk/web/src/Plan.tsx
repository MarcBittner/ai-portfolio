import type { Answer, Desk, Pick, Summary } from "./types.ts";
import { handled, money, percent } from "./words.ts";

const LEVELS = [0, 0.5, 0.6, 0.7, 0.8, 0.9];

export function Demands({ d, a, busy, onChange }: { d: Desk; a: Answer; busy: boolean; onChange: (part: Partial<Desk>) => void }) {
  const bars = [...new Set([0.8, 0.85, 0.88, 0.9, 0.92, 0.94, 0.95, 0.96, 0.97, 0.98, d.bar])].sort();
  return (
    <section className="demands">
      <h2>What the client asks for</h2>
      <label>Right, of the cases handled without a person
        <select value={d.bar} disabled={busy} onChange={(e) => onChange({ bar: Number(e.target.value), plan: null })}>
          {bars.map((b) => <option key={b} value={b}>{percent(b)}</option>)}
        </select>
      </label>
      <fieldset>
        <legend>No person may touch these cases</legend>
        {a.kinds.map((k) => (
          <label key={k.name} className="tick">
            <input type="checkbox" disabled={busy} checked={d.forced.includes(k.name)} onChange={(e) =>
              onChange({ plan: null, forced: e.target.checked ? [...d.forced, k.name] : d.forced.filter((x) => x !== k.name) })} />
            {k.name}
          </label>
        ))}
      </fieldset>
    </section>
  );
}

export function PlanTable({ a, asked, busy, onPlan }: { a: Answer; asked: Record<string, Pick> | null; busy: boolean; onPlan: (p: Record<string, Pick>) => void }) {
  const plan = a.plan!;
  const set = (name: string, part: Partial<Pick>) => onPlan(Object.fromEntries(plan.kinds.map((k) => {
    const next = { design: k.design, threshold: k.threshold, ...(k.name === name ? part : {}) };
    return [k.name, next.design ? next : { design: null, threshold: 0 }];
  })));
  return (
    <section>
      <h2>{plan.by_hand ? "Your own plan" : "The plan behind it"}</h2>
      <p className="text">
        Half of the pilot chose this plan. The counts below come from the other half. Change a design or a hand-over level and it is measured again.
        {plan.by_hand && " A plan you tune by looking at these counts will look a little better than it is."}
      </p>
      <ul className="plan">
        {plan.kinds.map((k) => (
          <li key={k.name} className={k.design ? undefined : "people"}>
            <div><b>{k.name}</b><small>{handled(k)}</small></div>
            <label>Design
              <select value={(asked?.[k.name] ?? k).design ?? ""} disabled={busy} onChange={(e) => set(k.name, { design: e.target.value || null })}>
                <option value="">People</option>
                {a.designs.map((d) => <option key={d.name}>{d.name}</option>)}
              </select>
            </label>
            <label>Hand over below
              <select value={(asked?.[k.name] ?? k).threshold} disabled={busy || !k.design} onChange={(e) => set(k.name, { threshold: Number(e.target.value) })}>
                {LEVELS.map((l) => <option key={l} value={l}>{l ? `${percent(l)} confidence` : "never"}</option>)}
              </select>
            </label>
            <div className="counts">{k.design ? <><b>{k.right} of {k.alone} right</b><small>{k.alone} of {k.measured} handled alone</small></> : <small>{k.measured} cases measured</small>}</div>
          </li>
        ))}
      </ul>
    </section>
  );
}

export function Compare({ d, a }: { d: Desk; a: Answer }) {
  const row = (name: string, text: string, s: Summary | null, ours = false) => (
    <tr className={ours ? "ours" : undefined}>
      <th scope="row">{name}<small>{text}</small></th>
      {s?.sign ? (
        <><td data-label="You could sign"><b>{s.sign.right}% right</b></td><td data-label="Without a person">{s.sign.alone}%</td><td data-label="Client saves a month">{money(s.saving)}</td><td data-label="You expect to pay back a month">{money(s.credit)}</td></>
      ) : <td colSpan={4}>Does not reach {percent(d.bar)} on the half that chooses.</td>}
    </tr>
  );
  return (
    <section>
      <h2>Three contracts, priced</h2>
      <div className="scroll">
        <table className="stack">
          <thead><tr><th>Contract</th><th>You could sign</th><th>Without a person</th><th>Client saves a month</th><th>You expect to pay back a month</th></tr></thead>
          <tbody>
            {row("The draft", `${a.draft.design} for each case, no hand-over`, a.draft)}
            {row("One design for all", a.single ? `${a.single.design}, hand over below ${percent(a.single.threshold)}` : "one design and one hand-over level", a.single)}
            {row(a.plan?.by_hand ? "Your own plan" : "A design for each kind", "with its own hand-over level", a.plan, true)}
          </tbody>
        </table>
      </div>
      <p className="fine">
        The draft is measured on the whole pilot, the other two on the half that checks. The pay-back is the {money(d.credit)} credit for a month under {percent(d.bar)}, times the chance that the true rate is under it.
        The saving takes off run cost and the cost of mistakes. A negative saving means the mistakes cost the client more than the work saved.
      </p>
    </section>
  );
}

export function More({ d, a }: { d: Desk; a: Answer }) {
  const people = (k: Answer["kinds"][number]) => a.plan?.kinds.find((p) => p.name === k.name)?.design === null;
  const alone = a.kinds.filter((k) => (a.plan ? people(k) : k.measured < k.to_prove || d.forced.includes(k.name)));
  if (!a.more.length && !alone.length) return null;
  return (
    <section>
      <h2>Where more test cases would help</h2>
      {a.more.length > 0 && (
        <ul className="more">
          {a.more.map((m) => (
            <li key={m.name}>
              <b>{m.name}</b>
              <span>{m.needed ? `${m.needed} more checked cases would let you sign ${m.goal}%.` : `200 more checked cases would not reach ${m.goal}%.`}</span>
            </li>
          ))}
        </ul>
      )}
      {alone.length > 0 && (
        <ul className="more">
          {alone.map((k) => (
            <li key={k.name}>
              <b>{k.name}</b>
              <span>
                {k.measured} checked cases. {k.measured < k.to_prove
                  ? `Too few for ${percent(d.bar)}: on its own this kind needs ${k.to_prove} without one mistake, and as many again to choose the design.`
                  : a.plan?.by_hand ? "Enough to judge. In your plan people do these." : a.plan ? "Enough to judge. The plan still does better with people here." : "Enough to judge. More cases alone would not change the answer much."}
              </span>
            </li>
          ))}
        </ul>
      )}
      <p className="fine">This assumes that new cases turn out like the ones you have. They may not.</p>
    </section>
  );
}
