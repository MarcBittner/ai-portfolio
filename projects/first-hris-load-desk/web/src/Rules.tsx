import type { TabProps } from "./App";
import { DEFAULT_POLICY, KIND_NAME, ANSWERS_BY, ROLE_NAME, SRC_NAME } from "./core/policy";
import { isIso, money } from "./core/dates";
import { actual } from "./core/roster";
import type { Kind, Owned, OwnerSrc, Policy } from "./core/types";
import { NumberBox, plural } from "./ui";

const FIELDS: Record<Owned, [string, string]> = {
  name: ["Legal name", "The other name is kept as the preferred name."],
  division: ["Division", "Also decides which division a person loads with."],
  type: ["Employment type", "Permanent, fixed term or casual. Employee against contractor is always asked."],
  start: ["Start date", "Used for differences up to the limit below. Larger ones are asked."],
  pay: ["Pay", "Used for differences up to the limit below. Larger ones are asked."],
};

export function Rules({ desk, state, change }: TabProps) {
  const p = state.policy;
  const set = (x: Partial<Policy>) => change((s) => ({ ...s, policy: { ...s.policy, ...x } }));
  const settled = desk.roster.people.filter((x) => x.state !== "out").flatMap((x) => x.settled.map((s) => ({ ...s, who: x.name, division: x.division })));
  const shift = settled.reduce((s, x) => s + x.yearly, 0);
  const paybill = desk.roster.people.filter((x) => x.state !== "out" && x.type !== "Contractor").reduce((s, x) => s + actual(x), 0);
  return (
    <>
      <section>
        <h2>Which system wins when two disagree</h2>
        <div className="scroll"><table className="cards">
          <thead><tr><th>Field</th><th>Taken from</th><th>What it affects</th></tr></thead>
          <tbody>{(Object.keys(FIELDS) as Owned[]).map((f) => (
            <tr key={f}><th scope="row">{FIELDS[f][0]}</th><td data-label="Taken from"><select aria-label={`${FIELDS[f][0]} is taken from`} value={p.owners[f]} onChange={(e) => set({ owners: { ...p.owners, [f]: e.target.value as OwnerSrc } })}><option value="sheet">{SRC_NAME.sheet}</option><option value="payroll">{SRC_NAME.payroll}</option></select></td><td className="wide">{FIELDS[f][1]}</td></tr>
          ))}</tbody>
        </table></div>
      </section>
      <section>
        <h2>When a person has to be asked</h2>
        <div className="grid">
          <NumberBox label="Ask when yearly pay differs by more than" unit="dollars" min={0} max={50000} step={100} value={p.payTolerance} onChange={(n) => set({ payTolerance: n })} />
          <NumberBox label="Ask when start dates differ by more than" unit="days" min={0} max={3650} value={p.startTolerance} onChange={(n) => set({ startTolerance: n })} />
          <NumberBox label="Super rate, to spot salaries that include it" unit="%" min={0} max={30} step={0.5} value={p.superRate} onChange={(n) => set({ superRate: n })} />
          <NumberBox label="Most people held out of one division" unit="%" min={0} max={50} value={p.holdPercent} onChange={(n) => set({ holdPercent: n })} />
        </div>
        <p className={shift ? "news" : "muted"} aria-live="polite">
          Settled by these rules without asking anyone: {plural(settled.length, "difference")}. Compared with what payroll pays now, that moves yearly pay by {money(shift)}. Yearly pay in the roster, with everybody in doubt counted: {money(paybill)}.
        </p>
        <ul className="plain">{settled.map((s) => <li key={s.who + s.text}><b>{s.who}</b>, {s.division}: {s.text}.</li>)}{desk.roster.notes.map((n) => <li key={n}>{n}</li>)}</ul>
      </section>
      <section>
        <h2>Dates and minutes</h2>
        <div className="grid">
          <label className="num"><span>As at</span><input type="date" value={p.asOf} onChange={(e) => isIso(e.target.value) && set({ asOf: e.target.value })} /></label>
          <label className="num"><span>First pay day</span><input type="date" value={p.payDate} onChange={(e) => isIso(e.target.value) && set({ payDate: e.target.value })} /></label>
          <NumberBox label="Pay one person by hand" unit="minutes" min={0} max={240} value={p.holdMinutes} onChange={(n) => set({ holdMinutes: n })} />
          {(Object.keys(p.minutes) as Kind[]).map((k) => <NumberBox key={k} label={`${KIND_NAME[k]} (${ROLE_NAME[ANSWERS_BY[k]].toLowerCase()})`} unit="minutes" min={0} max={240} value={p.minutes[k]} onChange={(n) => set({ minutes: { ...p.minutes, [k]: n } })} />)}
        </div>
        {p.payDate < p.asOf && <p className="alert">The first pay day is before the As at date. Check both dates.</p>}
        <button onClick={() => change((s) => ({ ...s, policy: { ...structuredClone(DEFAULT_POLICY), asOf: s.policy.asOf, payDate: s.policy.payDate } }))}>Put the rules back</button>
      </section>
    </>
  );
}
