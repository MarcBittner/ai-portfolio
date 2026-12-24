import type { Checked } from "./types";
import { fields, marked } from "./view";

export function OrderView({ c }: { c: Checked }) {
  const stops = c.fails.filter((f) => f.active);
  const idle = c.fails.filter((f) => !f.active);
  const wrong = c.desk?.wrong ?? [];
  const tone = c.person ? "warn" : wrong.length ? "bad" : "good";
  return (
    <div className="order">
      <div>
        <h3>The order as it came in</h3>
        <pre className="paper">{marked(c.text, c.kept).map((p, i) => p.field ? <mark key={i} title={p.field}>{p.text}</mark> : p.text)}</pre>
        <p className="hint">Marked: what was read, by {c.source}.</p>
        {c.trouble && <p className="error" role="alert">{c.trouble}. Rules read this order instead.</p>}
        {c.refused.length > 0 && <p className="error">Refused, because it does not stand in the order: {c.refused.join("; ")}</p>}
        {c.sent && <details><summary>What was sent to the model</summary><pre className="paper">{c.sent}</pre></details>}
      </div>
      <div>
        <div className={`decision ${tone}`}>
          <h3>{c.person ? "A person decides" : wrong.length ? "The agent books this, and it is wrong" : "The agent books this alone"}</h3>
          {c.blocked && <p>{c.blocked}.</p>}
          {stops.length > 0 && <ul>{stops.map((f) => <li key={f.id}><b>{f.name}: no.</b> {f.why}</li>)}</ul>}
          {!c.person && !wrong.length && <p>No check in use has anything against it.</p>}
          {idle.length > 0 && <p>Fails too, but the check is off: {idle.map((f) => `${f.name} (${f.why})`).join("; ")}</p>}
        </div>
        <div className="scroll">
          <table>
            <thead><tr><th></th><th>Order</th><th>Quote and account</th>{c.desk && <th>Desk booked</th>}</tr></thead>
            <tbody>
              {fields(c).map((f) => (
                <tr key={f.field} className={f.bad ? "bad" : ""}>
                  <th scope="row">{f.field}</th><td>{f.order}</td><td>{f.record || "-"}</td>{c.desk && <td>{f.desk || "-"}</td>}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {c.desk && <p><b>Desk log, {c.desk.minutes} minutes:</b> {c.desk.note}</p>}
        {wrong.length > 0 && <p><b>If the agent had booked it:</b> {wrong.join("; ")}</p>}
      </div>
    </div>
  );
}
