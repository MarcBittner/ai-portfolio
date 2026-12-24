import type { Shared } from "./App";
import { PreviewBox, useTrial } from "./PreviewBox";
import { number } from "./view";

export function VersionsScreen(props: Shared) {
  const { state } = props;
  const { trial, busy, run } = useTrial(props);
  return (
    <>
      <h1>What was published, and why</h1>
      <p className="lead">Going back is a change like any other: it is replayed first, and it says what would break again.</p>
      <div className="scroll">
        <table>
          <thead><tr><th>Version</th><th>Published</th><th>Change</th><th>Paid, but turned away</th><th>Let in, but not paid</th><th></th></tr></thead>
          <tbody>
            {[...state.versions].reverse().map((v) => (
              <tr key={v.number}>
                <td><b>{v.number}</b></td><td>{new Date(v.at).toLocaleString("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })}</td>
                <td>{v.what}{v.reason && <span className="why">Published in spite of a warning: {v.reason}</span>}</td>
                <td>{number(v.lockedOut)}</td><td>{number(v.leaked)}</td>
                <td>{v.number === state.version ? "live now" : <button disabled={busy} onClick={() => run({ kind: "restore", version: v.number })}>Go back to version {v.number}</button>}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {trial && <PreviewBox {...props} trial={trial} />}
      <p className="soft">Versions are kept in: {state.store}. Your browser holds a copy.</p>
    </>
  );
}
