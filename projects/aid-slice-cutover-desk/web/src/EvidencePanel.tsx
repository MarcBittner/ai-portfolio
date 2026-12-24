import { useState } from "react";
import type { Act } from "./App";
import type { SliceState } from "./types";
import { money, workedOut } from "./view";

export function EvidencePanel({ state, busy, act }: { state: SliceState; busy: boolean; act: Act }) {
  const { evidence } = state;
  const [traffic, setTraffic] = useState(evidence.traffic);
  const [reference, setReference] = useState("");
  return (
    <section className="evidence">
      <h2>Same request, two answers</h2>
      <p>
        {evidence.compared} requests went to both systems. The old one answered the college, the new one was only compared. {evidence.matched} of {evidence.compared} match.
      </p>
      {evidence.differences.map((d) => (
        <div key={d.cause} className="difference">
          <h3>{d.count} differ: {d.title}</h3>
          <p>{d.why}</p>
          <div className="scroll">
            <table>
              <thead><tr><th>Request</th><th className="n">Old answer</th><th className="n">New answer</th><th className="n">Difference</th></tr></thead>
              <tbody>
                {d.samples.map((c, i) => (
                  <tr key={i}>
                    <td>{c.studentId}<span className="sub">{c.kind}, {c.credits} cr of {money(c.annual)} a year</span></td>
                    <td className="n">{money(c.old)}</td><td className="n">{money(c.new)}</td><td className="n">{money(c.new - c.old)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {d.count > d.samples.length && <p>The first {d.samples.length} of {d.count} are shown.</p>}
          {d.cause === "arithmetic" && <p>{workedOut(d.samples[0])}</p>}
          {d.cause === "arithmetic" && (d.accepted ? (
            <p className="note">Accepted under {evidence.acceptedUnder}. The new service pays {money(d.paidMore)} more on these {d.count} requests.</p>
          ) : (
            <p className="note">Keeping the exact amounts would pay {money(d.paidMore)} more on these {d.count} requests. That is a policy decision, not a developer's.</p>
          ))}
        </div>
      ))}
      {state.arithmetic === "exact" && (
        <div className="choices">
          <button disabled={busy} onClick={() => act("POST", "/api/rule/match-old", undefined, { role: "release-lead" }, "The new service now cuts decimals like the old one. The requests were compared again.")}>
            Match the old rule
          </button>
          {!evidence.acceptedUnder && (
            <form onSubmit={(e) => { e.preventDefault(); void act("POST", "/api/rule/accept", { reference }, { role: "policy-officer" }, "The difference is accepted and recorded."); }}>
              <label>Policy reference<input value={reference} maxLength={60} placeholder="Memo 26-14" onChange={(e) => setReference(e.target.value)} /></label>
              <button className="quiet" disabled={busy}>Accept as policy officer</button>
            </form>
          )}
        </div>
      )}
      <h3>What the traffic covered</h3>
      <ul className="kinds">
        {evidence.kinds.map((k) => <li key={k.kind} className={k.count < 3 ? "thin" : ""}>{k.kind} <b>{k.count}</b></li>)}
      </ul>
      <form className="choices" onSubmit={(e) => { e.preventDefault(); void act("POST", "/api/replay", { traffic }, { role: "release-lead" }, "Replayed. Nothing was saved in either database."); }}>
        <label>Traffic
          <select value={traffic} onChange={(e) => setTraffic(e.target.value)}>
            <option value="full-term">Full term, 48 requests</option>
            <option value="ordinary-week">Ordinary week, 42 requests</option>
          </select>
        </label>
        <button className="quiet" disabled={busy}>Replay traffic</button>
      </form>
    </section>
  );
}
