import { useMemo, useState } from "react";
import { levers } from "./model/advise";
import { readLaunch } from "./model/claim";
import { readBeta } from "./model/evidence";
import { DESK_NAME, type Outcome } from "./model/plan";
import { weekOf } from "./model/words";
import { DESKS, type Launch, type Move, type Quarter } from "./model/types";

type NumberProps = { value: number; set: (n: number) => void; max?: number; min?: number; step?: number };

/** Keeps what is being typed, so a field can be empty for a moment. Only valid numbers reach the plan. */
export function NumberInput({ value, set, max = 5000, min = 0, step = 1, label }: NumberProps & { label?: string }) {
  const [draft, setDraft] = useState<string | null>(null);
  return (
    <input type="number" aria-label={label} inputMode="decimal" min={min} max={max} step={step} value={draft ?? value}
      onBlur={() => setDraft(null)}
      onChange={(e) => {
        setDraft(e.target.value);
        const n = e.target.valueAsNumber;
        if (Number.isFinite(n)) set(Math.min(max, Math.max(min, step === 1 ? Math.round(n) : n)));
      }} />
  );
}

export const NumberField = ({ label, ...p }: NumberProps & { label: string }) => <label>{label}<NumberInput {...p} /></label>;

export function Detail({ q, moves, now, id, edit, act }: { q: Quarter; moves: Move[]; now: Outcome; id: string; edit: (l: Launch) => void; act: (m: Move) => void }) {
  const l = q.launches.find((x) => x.id === id)!;
  const row = now.rows.find((r) => r.id === id)!;
  const reading = readLaunch(l);
  const narrowed = moves.some((m) => m.kind === "narrow" && m.launch === id) && !row.medical && reading.tier === "medical";
  const list = useMemo(() => (row.stopped ? [] : levers(q, moves, id)), [q, moves, id, row.stopped]);
  return (
    <section className="card" id="detail">
      <h2>{l.name}</h2>
      <p>{row.why}</p>
      {!row.stopped && (
        <div className="scroll">
          <table>
            <thead><tr><th>What would move it</th><th>Ships</th></tr></thead>
            <tbody>
              <tr><td>As decided now</td><td><b>{weekOf(row.finish)}</b></td></tr>
              {list.map((x) => (
                <tr key={x.label}>
                  <td>{x.label}{x.refused && <small>{x.refused}</small>}</td>
                  <td>{x.refused ? "not allowed" : x.finish === row.finish ? <span className="off">no change</span> : <b className={x.finish !== null && (row.finish === null || x.finish < row.finish) ? "in" : "out"}>{weekOf(x.finish)}</b>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {l.reach > 0 && <>
        <h3>Does it help members?</h3>
        <p>Goal: members who {l.outcome || "reach the outcome"}. {readBeta(l).text}</p>
        <h3>What it tells members</h3>
        <label className="wide">Wording in the app
          <textarea rows={2} maxLength={300} value={l.claim} onChange={(e) => edit({ ...l, claim: e.target.value })} />
        </label>
        <p className={reading.tier === "medical" ? "said no" : "said"}>
          <b>{reading.tier === "medical" ? "Medical wording." : "Wellness wording."}</b> {reading.why}
          {reading.words.length > 0 && <> It reacts to {reading.words.map((w) => `"${w}"`).join(" and ")}.</>}
          {narrowed && <> The plan uses the narrower wording instead.</>}
        </p>
        <label className="wide">Narrower wording
          <textarea rows={2} maxLength={300} value={l.narrowClaim} onChange={(e) => edit({ ...l, narrowClaim: e.target.value })} />
        </label>
        <div className="row">
          <NumberField label="Benefit it keeps, %" value={l.narrowKeeps} max={100} set={(n) => edit({ ...l, narrowKeeps: n })} />
          <label>Ruling by Regulatory
            <select value={l.ruling} onChange={(e) => edit({ ...l, ruling: e.target.value as Launch["ruling"] })}>
              <option value="">none yet, read the words</option><option value="wellness">wellness</option><option value="medical">medical</option>
            </select>
          </label>
        </div>
      </>}
      <h3>Work left</h3>
      <div className="row">
        <NumberField label="Health logic, engineer-weeks" value={l.healthWeeks} max={500} step={0.5} set={(n) => edit({ ...l, healthWeeks: n })} />
        <NumberField label="Ordinary code, engineer-weeks" value={l.ordinaryWeeks} max={500} step={0.5} set={(n) => edit({ ...l, ordinaryWeeks: n })} />
        {DESKS.map((d) => <NumberField key={d} label={`${DESK_NAME[d]} hours`} value={l.review[d]} set={(n) => edit({ ...l, review: { ...l.review, [d]: n } })} />)}
      </div>
      <label className="check"><input type="checkbox" checked={l.must} onChange={(e) => edit({ ...l, must: e.target.checked })} /> Must ship this quarter</label>
      {!row.stopped && <div className="row">
        <button onClick={() => act({ kind: "stop", launch: id })}>Stop it</button>
        <button onClick={() => act({ kind: "first", launch: id })}>Put it first</button>
        {row.medical && <button onClick={() => act({ kind: "narrow", launch: id })}>Use the narrower wording</button>}
      </div>}
    </section>
  );
}
