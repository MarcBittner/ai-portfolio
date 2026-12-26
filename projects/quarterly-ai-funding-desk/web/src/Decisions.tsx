import { Fragment } from "react";
import type { Change } from "./App";
import { NumberField } from "./NumberField";
import type { Agenda, Ask, Desk, Plan, Row } from "./types";
import { inOrder, keepOut, letDecide, list, putIn, usd, WORD } from "./view";

interface Props {
  plan: Plan; agenda: Agenda; open: string; setOpen: (id: string) => void; name: (id: string) => string; change: Change; overrule: (f: (d: Desk) => Desk) => void;
}

export function Decisions({ plan, agenda, open, setOpen, name, change, overrule }: Props) {
  const asks = new Map(agenda.asks.map((a) => [a.id, a]));
  return (
    <section className="panel">
      <h2>Decisions for the committee</h2>
      <p>Press an ask to see how its claim was counted, change its numbers or overrule the desk. For an ask that is not funded,
        "Stands up" is what would count if it joined this plan.</p>
      <div className="scroll">
        <table>
          <thead><tr><th>Ask</th><th>Decision</th><th className="num">Claimed a year</th><th className="num">Stands up</th>
            <th className="num">Security days</th><th>Why, and what happens next</th></tr></thead>
          <tbody>
            {inOrder(plan.asks).map((r) => {
              const a = asks.get(r.id);
              if (!a) return null;
              const on = open === r.id;
              return (
                <Fragment key={r.id}>
                  <tr className={on ? "on" : ""}>
                    <td data-label="Ask"><button className="link" aria-expanded={on} onClick={() => setOpen(on ? "" : r.id)}>{r.name}</button>
                      <small>{[...new Set([`${a.pillar} pillar`, a.sponsor === a.pillar ? "" : a.sponsor, a.stage])].filter(Boolean).join(", ")}</small></td>
                    <td data-label="Decision"><span className={`tag ${r.decision}`}>{WORD[r.decision]}</span></td>
                    <td className="num" data-label="Claimed a year">{usd(a.claimed)}</td>
                    <td className="num" data-label="Stands up">{usd(r.value.stands)}</td>
                    <td className="num" data-label="Security days">{a.security}</td>
                    <td data-label="Why">{r.why}{r.next && <small><b>Next:</b> {r.next}</small>}</td>
                  </tr>
                  {on && <tr className="more"><td colSpan={6}><Detail row={r} ask={a} plan={plan} agenda={agenda} name={name} change={change} overrule={overrule} /></td></tr>}
                </Fragment>
              );
            })}
          </tbody>
        </table>
      </div>
    </section>
  );
}

const EVIDENCE = { measured: "Measured against a baseline", no_baseline: "Measured, but no baseline", estimate: "Estimate only" };
const STAGE = { idea: "Idea, wants a pilot", pilot: "Pilot, wants production", live: "Live, wants a wider roll-out" };

function Detail({ row, ask, plan, agenda, name, change, overrule }: { row: Row; ask: Ask } & Omit<Props, "open" | "setOpen">) {
  const v = row.value;
  const p = agenda.processes.find((x) => x.name === ask.process);
  const set = <K extends keyof Ask>(k: K, x: Ask[K]) =>
    change((d) => ({ ...d, agenda: { ...d.agenda, asks: d.agenda.asks.map((a) => (a.id === ask.id ? { ...a, [k]: x } : a)) } }));
  const setProcess = (k: "hours" | "rate") => (n: number) =>
    change((d) => ({ ...d, agenda: { ...d.agenda, processes: d.agenda.processes.map((x) => (x.name === ask.process ? { ...x, [k]: n } : x)) } }));
  const chosen = agenda.force.includes(ask.id) || agenda.out.includes(ask.id);
  const f = row.if_forced;
  const weight = ask.evidence === "measured" ? 100 : agenda.policy[ask.evidence];
  return (
    <div className="detail">
      <div className="two">
        <div>
          <h3>How the claim was counted</h3>
          {p && <p>{p.hours.toLocaleString("en-US")} hours a year on {p.name.toLowerCase()}, {ask.saving_pct}% saved for {ask.adoption_pct}% of
            the work, is {Math.round(v.hours).toLocaleString("en-US")} hours. At ${p.rate} an hour that is {usd(v.worth - ask.other_cash)}.
            {" "}{ask.cash_pct}% of it leaves the budget.</p>}
          {ask.other_cash > 0 && <p>Other yearly cash: {usd(ask.other_cash)}{ask.cash_source && <>, from ending the {ask.cash_source.toLowerCase()}</>}.</p>}
          <dl>
            <dt>Claimed by the sponsor</dt><dd>{usd(v.claimed)}</dd>
            <dt>Not backed by hours or cash</dt><dd>{usd(-v.not_in_hours)}</dd>
            <dt>Time freed, but no cash lever</dt><dd>{usd(-v.no_lever)}</dd>
            <dt>Not proven yet (counts {weight}%)</dt><dd>{usd(-v.unproven)}</dd>
            {v.twice > 0.5 && <><dt>Already counted for another ask in the plan</dt><dd>{usd(-v.twice)}</dd></>}
            <dt className="sum">Stands up, a year</dt><dd className="sum">{usd(v.stands)}</dd>
            <dt>Running cost{ask.stage === "idea" ? `, as often as the pilot works (${weight}%)` : ""}</dt><dd>{usd(-v.run)}</dd>
            <dt>Cost of this step</dt><dd>{usd(-v.cost)}</dd>
            <dt className="sum">First-year result</dt><dd className="sum">{usd(v.net)}</dd>
          </dl>
        </div>
        <div>
          <h3>Overrule the desk</h3>
          {ask.must_do ? <p>This has to be done: {ask.must_do}. It takes its place before anything else.</p> : <>
            {f && <p>Putting it in would {f.pushes_out.length ? <>push out {list(f.pushes_out.map(name))}</> : <>push nothing out</>}
              {f.brings.length > 0 && <>, bring in {list(f.brings.map(name))}</>} and cost {usd(f.loses)} in the first year.</p>}
            {agenda.force.includes(ask.id) && <p>You put this in.</p>}
            {agenda.out.includes(ask.id) && <p>You kept this out.</p>}
            {!f && !chosen && row.decision !== "fund" && <p>The sponsor may push for it. Put it in and see what gives way.</p>}
            <div className="row">
              {!agenda.force.includes(ask.id) && row.decision !== "fund" && <button className="main" onClick={() => overrule((d) => putIn(d, [ask.id]))}>Fund it anyway</button>}
              {!agenda.out.includes(ask.id) && row.decision === "fund" && <button onClick={() => overrule((d) => keepOut(d, ask.id))}>Keep it out</button>}
              {chosen && <button onClick={() => overrule((d) => letDecide(d, ask.id))}>Let the desk decide</button>}
            </div>
          </>}
          {ask.needs.length > 0 && <p>Cannot start before: {list(ask.needs.map(name))}.</p>}
          {plan.status === "ok" && row.gets_in.length > 0 && <p>Gets into the best plan with {row.gets_in.map((g) =>
            `${g.resource === "funds" ? usd(g.extra) : `${g.extra} more ${g.extra === 1 ? "day" : "days"}`} from ${plan.resources.find((r) => r.resource === g.resource)?.label}`).join(", or ")}.</p>}
        </div>
      </div>
      <details>
        <summary>Change this ask's numbers</summary>
        <div className="fields">
          <label className="field"><span>Evidence</span>
            <select value={ask.evidence} disabled={ask.stage === "idea"} onChange={(e) => void set("evidence", e.target.value as Ask["evidence"])}>
              {Object.entries(EVIDENCE).map(([k, x]) => <option key={k} value={k}>{x}</option>)}</select>
            {ask.stage === "idea" && <small>An idea has not run yet, so it is an estimate.</small>}</label>
          <label className="field"><span>Stage</span>
            <select value={ask.stage} onChange={(e) => {
              const stage = e.target.value as Ask["stage"];
              void change((d) => ({ ...d, agenda: { ...d.agenda, asks: d.agenda.asks.map((a) =>
                (a.id === ask.id ? { ...a, stage, evidence: stage === "idea" ? "estimate" : a.evidence } : a)) } }));
            }}>{Object.entries(STAGE).map(([k, x]) => <option key={k} value={k}>{x}</option>)}</select></label>
          <Owner value={ask.owner} save={(x) => set("owner", x)} />
          <NumberField label="Claimed a year" unit="$" value={ask.claimed} save={(n) => set("claimed", n)} />
          {p && <>
            <NumberField label={`Hours a year, ${p.name.toLowerCase()}`} unit="h" value={p.hours} save={setProcess("hours")} />
            <NumberField label="Cost of an hour" unit="$" value={p.rate} max={10_000} save={setProcess("rate")} />
            <NumberField label="Time saved" unit="%" value={ask.saving_pct} save={(n) => set("saving_pct", n)} />
            <NumberField label="Adoption" unit="%" value={ask.adoption_pct} save={(n) => set("adoption_pct", n)} />
            <NumberField label="Share that leaves the budget" unit="%" value={ask.cash_pct} save={(n) => set("cash_pct", n)} />
          </>}
          <NumberField label="Other yearly cash" unit="$" value={ask.other_cash} save={(n) => set("other_cash", n)} />
          <NumberField label="Running cost a year" unit="$" value={ask.run_cost} save={(n) => set("run_cost", n)} />
          <NumberField label="Cost of this step" unit="$" value={ask.cost} save={(n) => set("cost", n)} />
          <NumberField label="Security review" unit="days" value={ask.security} save={(n) => set("security", n)} />
          <NumberField label="Data engineering" unit="days" value={ask.data} save={(n) => set("data", n)} />
          <NumberField label="AI engineering" unit="days" value={ask.ai} save={(n) => set("ai", n)} />
          <NumberField label="Legal and privacy" unit="days" value={ask.legal} save={(n) => set("legal", n)} />
        </div>
      </details>
    </div>
  );
}

function Owner({ value, save }: { value: string; save: (x: string) => Promise<boolean> }) {
  return (
    <label className="field"><span>Business owner</span>
      <input key={value} defaultValue={value} maxLength={80} placeholder="Nobody yet"
        onBlur={(e) => { const x = e.target.value.trim(); if (x !== value) void save(x); }}
        onKeyDown={(e) => { if (e.key === "Enter") e.currentTarget.blur(); }} /></label>
  );
}
