import { useState } from "react";
import * as api from "./api";
import type { Desk, Start } from "./types";

const LIMIT = 900_000;

export default function OwnFile({ desk, start, change }: { desk: Desk; start: Start; change: (next: (d: Desk) => Desk) => void }) {
  const [text, setText] = useState("");
  const [name, setName] = useState("pasted accounts");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const use = async () => {
    if (busy) return;
    if (!text.trim()) return setError("Choose a file or paste some rows first.");
    if (new Blob([JSON.stringify(text)]).size > LIMIT) return setError("That file is too large. The limit is 900 KB.");
    setBusy(true); setError(null);
    try {
      await api.assess({ ...desk, csv: text });
      change((d) => ({ ...d, csv: text, file: name }));
      setText("");
      scrollTo({ top: 0, behavior: "smooth" });
    } catch (e) {
      setError(e instanceof Error ? e.message : "The file could not be read.");
    } finally { setBusy(false); }
  };

  return (
    <section className="own">
      <h2>Judge the rules on your own accounts</h2>
      <p>A CSV file with one row per account. The earlier half of the weeks sets thresholds, the later half judges them.
        The file is sent to be worked out and is not stored on the server. It stays in this browser until you reset.</p>
      <div className="row">
        <a className="button plain" href="/api/sample-file" download>Download the sample file</a>
        <label className="button plain">Choose a file<input type="file" accept=".csv,text/csv,text/plain" onChange={async (e) => {
          const file = e.target.files?.[0];
          e.target.value = "";
          if (!file) return;
          if (file.size > LIMIT) return setError("That file is too large. The limit is 900 KB.");
          setText(await file.text()); setName(file.name.slice(0, 60)); setError(null);
        }} /></label>
        {desk.csv && <button onClick={() => change((d) => ({ ...d, csv: null, file: null }))}>Go back to the sample accounts</button>}
      </div>
      <label className="field paste"><span>Or paste rows, first line with the column names</span>
        <textarea rows={5} value={text} spellCheck={false} onChange={(e) => { setText(e.target.value); setName("pasted accounts"); }}
          placeholder={"account,week,decisions,solver_matches,verdict,appeal\nP-1,1,2400,1500,cleared,\nP-2,2,3100,2950,confirmed,upheld"} /></label>
      <button className="main" disabled={busy} onClick={use}>Use these accounts</button>
      {error && <div className="alert" role="alert">{error}</div>}
      <details><summary>Columns the file may have</summary>
        <div className="wide"><table><tbody>
          <tr><td>account, week</td><td>Needed. Week is a whole number.</td></tr>
          <tr><td>verdict</td><td>confirmed, cleared or empty</td></tr>
          <tr><td>appeal</td><td>upheld, overturned or empty</td></tr>
          <tr><td>taken_usdt</td><td>What the account took from other players</td></tr>
          <tr><td>withdrew_after_h</td><td>Hours from the flag to the withdrawal, empty if the money is still there</td></tr>
          <tr><td>solver_matches</td><td>Decisions that match the solver. With decisions it gives both solver signals.</td></tr>
          {start.signals.filter((s) => !s.id.startsWith("solver")).map((s) => <tr key={s.id}><td>{s.id}</td><td>{s.about}</td></tr>)}
        </tbody></table></div></details>
    </section>
  );
}
