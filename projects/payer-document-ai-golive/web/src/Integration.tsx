import type { State } from "./api";
import type { Act } from "./App";

const NAMES: Record<string, string> = {
  member_id_format: "Member ID", date_format: "Dates", icd10_format: "Diagnosis code",
  as_read: "as read", digits_only: "digits only", iso: "YYYY-MM-DD", us: "MM/DD/YYYY", no_dot: "without the dot",
};

export default function Integration({ state, act, busy }: { state: State; act: Act; busy: boolean }) {
  const failed = state.docs.filter((d) => d.status === "send failed");
  return (
    <>
      <h2>Mapping to the plan's claims system</h2>
      <p className="row">
        {Object.entries(state.choices).map(([key, options]) => (
          <label key={key}>{NAMES[key]}
            <select value={state.mapping[key]} onChange={(e) => act("/api/mapping", "PUT", { [key]: e.target.value })}>
              {options.map((o) => <option key={o} value={o}>{NAMES[o]}</option>)}
            </select>
          </label>
        ))}
      </p>
      {failed.length > 0 && (
        <p className="row">
          {failed.map((d) => (
            <button key={d.id} disabled={busy} onClick={() => act(`/api/docs/${d.id}/send`)}>Retry {d.id}</button>
          ))}
        </p>
      )}
      <p className="row">
        <button className="quiet" disabled={busy}
          onClick={() => act("/api/simulate-webhook", "POST", { forged: false })}>Receive status webhook</button>
        <button className="quiet" disabled={busy}
          onClick={() => act("/api/simulate-webhook", "POST", { forged: true })}>Receive forged webhook</button>
      </p>
      <h2>Delivery log</h2>
      {state.deliveries.length === 0 ? <p>No calls yet. Approve a request on the Review screen.</p> : (
        <div className="scroll">
          <table>
            <thead><tr><th>Request</th><th>Status</th><th>Sent</th><th>Answer</th></tr></thead>
            <tbody>
              {state.deliveries.map((d, i) => (
                <tr key={state.deliveries.length - i}>
                  <td>{d.doc}</td>
                  <td className={d.code < 300 ? "good" : "bad"}>{d.code}</td>
                  <td><code>{JSON.stringify(d.request)}</code></td>
                  <td><code>{JSON.stringify(d.reply)}</code></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
