import type { State } from "./api";

export default function GoLive({ state, go, pick }: { state: State; go: (t: string) => void; pick: (id: string) => void }) {
  return (
    <>
      <h2 className={state.ready ? "good" : "bad"}>
        {state.ready ? "Ready for production cutover" : "Not ready for production cutover"}
      </h2>
      <div className="cards">
        {state.gate.map((g) => (
          <button key={g.label} className={"card " + (g.ok ? "ok" : "no")} onClick={() => go(g.tab)}>
            <strong>{g.ok ? "Passed" : "Open"}</strong>
            <span>{g.label}</span>
            <small>{g.detail}</small>
          </button>
        ))}
      </div>
      <h2>Requests in the queue</h2>
      <div className="scroll">
        <table>
          <thead><tr><th>Request</th><th>Arrived as</th><th>Member</th><th>Procedure</th><th>Status</th><th>Held because</th></tr></thead>
          <tbody>
            {state.docs.map((d) => (
              <tr key={d.id}>
                <td><button className="link" onClick={() => pick(d.id)}>{d.id}</button></td>
                <td>{d.kind}</td>
                <td>{d.fields.member_name.value || "not read"}</td>
                <td>{d.fields.cpt.value || "not read"}</td>
                <td>{d.status}{d.auth_id ? ` (${d.auth_id})` : ""}</td>
                <td>{d.status === "to review" ? d.problems[0] ?? "nothing, ready to approve" : ""}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <h2>Activity</h2>
      {state.log.length === 0 ? <p>Nothing yet. Open a request and approve it.</p> : (
        <ul>{state.log.slice(0, 8).map((line, i) => <li key={i}>{line}</li>)}</ul>
      )}
    </>
  );
}
