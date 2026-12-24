import type { State } from "./api";

export default function Guide({ state }: { state: State }) {
  return (
    <>
      <h2>Security and requirements answers</h2>
      <div className="scroll">
        <table>
          <thead><tr><th>What the plan asks for</th><th>Met</th><th>Answer</th></tr></thead>
          <tbody>
            {state.requirements.map((r) => (
              <tr key={r.need}>
                <td>{r.need}</td>
                <td className={r.met ? "good" : "bad"}>{r.met ? "Yes" : "No"}</td>
                <td>{r.answer}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <h2>Integration guide for the plan's team</h2>
      <p>Written from the current mapping and rules version, with a reviewer training checklist.</p>
      <p><a className="button" href="/api/guide">Download the guide</a></p>
    </>
  );
}
