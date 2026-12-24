import { NumberField } from "./NumberField";
import type { Check, Replay, Terms } from "./types";
import { advice, num } from "./view";

const FIELDS: [keyof Terms, string, number, number][] = [
  ["orders", "Orders a quarter", 1, 10_000_000], ["rate", "Cost of a desk hour, $", 0, 10_000],
  ["running", "Running the agent a quarter, $", 0, 1e9], ["build", "Building it, $", 0, 1e9],
  ["confirm", "Minutes to confirm a booking", 0, 1000], ["audit", "Bookings looked at later, in 100", 0, 100],
  ["repair", "Minutes to undo a wrong one", 0, 100_000], ["accept", "Wrong ones you accept, in 100", 0.1, 50]];

function Squares({ c }: { c: Check }) {
  const all = c.wrong + c.needless;
  const shown = Math.min(all, 30);
  const wrong = Math.min(c.wrong, shown);
  if (!all) return <span className="squares none">none</span>;
  return (
    <span className="squares" role="img" aria-label={`${c.wrong} wrong, ${c.needless} right`}>
      {Array.from({ length: shown }, (_, i) => <i key={i} className={i < wrong ? "w" : ""} />)}
      {all > shown && <small>+{num(all - shown)}</small>}
    </span>
  );
}

type Props = { r: Replay; toggle: (id: string) => void; limit: (v: number | null) => void; terms: (t: Partial<Terms>) => void };

export function Checks({ r, toggle, limit, terms }: Props) {
  const thing = r.own ? "case" : "order";
  return (
    <section>
      <h2>What each check is worth in {r.where}</h2>
      <p className="hint">
        A failed check hands the {thing} to a person. Each square is one {thing} that rests on this check alone:{" "}
        <span className="squares"><i className="w" /></span> the agent would have got it wrong,{" "}
        <span className="squares"><i /></span> the agent was right and a person looked for nothing.
      </p>
      <ul className="checks">
        {r.checks.map((c) => {
          const a = advice(c, r);
          return (
            <li key={c.id} className={c.on ? "" : "off"}>
              <span className="what">
                {c.id === "limit" ? (
                  <><b>{r.own ? "Case" : "Order"} value is not above $</b>
                    <NumberField bare label={`${r.own ? "Case" : "Order"} value limit in dollars`} value={r.line.limit} min={0} max={1e12} empty onChange={limit} /></>
                ) : (
                  <label>
                    <input type="checkbox" role="switch" checked={c.on} disabled={c.control} onChange={() => toggle(c.id)} />
                    <b>{c.name}</b>{c.control && <small className="lock">finance control, stays on</small>}
                  </label>
                )}
              </span>
              <Squares c={c} />
              <span className={`advice ${a.tone}`}>{a.text}</span>
            </li>
          );
        })}
      </ul>
      <h2>Costs and limits</h2>
      <p className="hint">The starting numbers are assumptions. Change one, and the verdict, the hours and the memo change with it.</p>
      <div className="terms">
        {FIELDS.map(([k, label, min, max]) => (
          <NumberField key={k} label={r.own ? label.replace("Orders", "Cases").replace("a booking", "a result").replace("Bookings", "Results") : label}
            value={r.terms[k]} min={min} max={max} onChange={(v) => terms({ [k]: v! })} />
        ))}
      </div>
    </section>
  );
}
