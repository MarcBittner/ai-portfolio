import type { Shared } from "./App";
import { PreviewBox, useTrial } from "./PreviewBox";
import { number, restoreLabel } from "./view";

export function VersionsScreen(props: Shared) {
  const { state } = props;
  const { trial, busy, run } = useTrial(props);
  return (
    <>
      <h1>What was published, and why</h1>
      <p className="lead">Going back is a change like any other. Preview it first to see what would break again.</p>
      <div className="scroll">
        <table className="versions">
          <thead><tr><th>Version</th><th>Published</th><th>Change</th><th>Paid, but turned away</th><th>Let in, but not paid</th><th>Way back</th></tr></thead>
          <tbody>
            {[...state.versions].reverse().map((v) => (
              <tr key={v.number}>
                <td data-label="Version"><b>{v.number}</b></td><td data-label="Published">{new Date(v.at).toLocaleString("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })}</td>
                <td data-label="Change">{v.what}{v.reason && <span className="why">Published in spite of a warning: {v.reason}</span>}</td>
                <td data-label="Paid, but turned away">{number(v.lockedOut)}</td><td data-label="Let in, but not paid">{number(v.leaked)}</td>
                <td data-label="Way back">{v.number === state.version ? "live now" : <button disabled={busy} onClick={() => run({ kind: "restore", version: v.number })}>{restoreLabel(v.number)}</button>}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {trial && <PreviewBox {...props} trial={trial} />}
      <p className="soft kept">Versions are kept in: {state.store}. Your browser holds a copy.</p>
    </>
  );
}
