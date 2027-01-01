import { useEffect, useState } from "react";
import type { Mode, OrderRow, Priced, Route, StepMoney } from "./types";
import { euro } from "./view";

export function Num({ label, value, min, max, unit, onChange }: {
  label: string; value: number; min: number; max: number; unit?: string; onChange: (n: number) => void;
}) {
  const [text, setText] = useState(String(value));
  useEffect(() => { setText((t) => (Number(t) === value && t !== "" ? t : String(value))); }, [value]);
  const bad = text.trim() === "" || !(Number(text) >= min && Number(text) <= max);
  return (
    <label className="num">
      <span>{label}</span>
      <span className="field">
        <input inputMode="decimal" value={text} aria-invalid={bad} onChange={(e) => {
          const t = e.target.value.replace(",", ".");
          setText(t);
          if (t.trim() !== "" && Number(t) >= min && Number(t) <= max) onChange(Number(t));
        }} />
        {unit && <em>{unit}</em>}
      </span>
      {bad && <small role="alert">Between {min} and {max.toLocaleString("en-GB")}. The last good number still counts.</small>}
    </label>
  );
}

export const Chip = ({ mode }: { mode: Mode | "hand" }) =>
  mode ? <span className={`chip ${mode}`}>{{ alone: "goes in alone", confirm: "clerk confirms", hand: "clerk does it" }[mode]}</span> : null;

export function Bar({ who, r, n }: { who: string; r: Route; n: number }) {
  const handed = n - r.answered;
  const part = (k: string, v: number) => (v ? <i className={k} style={{ flexGrow: v }} /> : null);
  return (
    <span className="tally">
      <span className="who">{who}</span>
      <span className="bar" aria-hidden="true">{part("right", r.right)}{part("wrong", r.wrong)}{part("handed", handed)}</span>
      <span className="nums">{r.right} right, <b className={r.wrong ? "bad" : ""}>{r.wrong} wrong</b>, {handed} no answer</span>
    </span>
  );
}

export function Verdict({ p, one = "order", chosen = "In the plan" }: { p: Priced; one?: string; chosen?: string }) {
  const pick = p.options.find((o) => o.shape === p.shape)!;
  return (
    <>
      <ul className="why">{p.why.map((w) => <li key={w}>{w}</li>)}</ul>
      {p.needed && (
        <p className="needed">
          {p.needed.more === null ? `The ${p.needed.who} is too often wrong to ever drop the clerk at these prices.`
            : `The clerk can stop confirming the ${p.needed.who} after about ${p.needed.more.toLocaleString("en-GB")} more answers in a row without a mistake.`}
        </p>
      )}
      <div className="scroll">
        <table className="ways">
          <caption>Four ways to do this step, on the careful count</caption>
          <thead><tr><th>Way</th><th className="r">Per {one}</th><th className="r">Per month</th><th className="r">Clerk minutes</th></tr></thead>
          <tbody>
            {p.options.map((o) => (
              <tr key={o.shape} className={o === pick ? "chosen" : ""}>
                <td>{o === pick && <b>{chosen}: </b>}{o.says}</td>
                <td className="r">{euro(o.per_order, 2)}</td><td className="r">{euro(o.month)}</td>
                <td className="r">{o.clerk_minutes.toFixed(1)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}

export function StepPrices({ value, onChange }: { value: StepMoney; onChange: (s: StepMoney) => void }) {
  const set = (k: keyof StepMoney) => (n: number) => onChange({ ...value, [k]: n });
  return (
    <div className="prices">
      <Num label="Clerk does it by hand" unit="min" value={value.minutes} min={0} max={600} onChange={set("minutes")} />
      <Num label="Clerk confirms an answer" unit="sec" value={value.confirm} min={0} max={3600} onChange={set("confirm")} />
      <Num label="One mistake costs" unit="€" value={value.mistake} min={0} max={1_000_000} onChange={set("mistake")} />
      <Num label="Keeping the lookup or rule" unit="€/month" value={value.rule_keep} min={0} max={1_000_000} onChange={set("rule_keep")} />
      <Num label="Keeping the model" unit="€/month" value={value.model_keep} min={0} max={1_000_000} onChange={set("model_keep")} />
    </div>
  );
}

const MARK = { right: "right", wrong: "wrong", handed: "no answer" };

export function Orders({ rows, plain }: { rows: OrderRow[]; plain: string }) {
  const [open, setOpen] = useState<string | null>(null);
  return (
    <div className="orders">
      {rows.map((r) => (
        <div key={r.id} className="order">
          <button className="orderline" aria-expanded={open === r.id} onClick={() => setOpen(open === r.id ? null : r.id)}>
            <b>{r.id}</b><span>{r.customer}</span>
            <span>Desk entered <b>{r.desk}</b></span>
            <span className={r.rule_grade}>{plain}: {r.rule || MARK[r.rule_grade]}</span>
            <span className={r.model_grade}>Model: {r.model || MARK[r.model_grade]}</span>
          </button>
          {open === r.id && (
            <div className="mail">
              <p>From {r.from}, received {r.received}</p>
              <pre>{r.body}</pre>
              <p>{plain}: {MARK[r.rule_grade]}, {r.rule_why}. Model: {MARK[r.model_grade]}, {r.model_why}.</p>
            </div>
          )}
        </div>
      ))}
    </div>
  );
}
