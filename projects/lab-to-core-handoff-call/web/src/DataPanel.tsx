import { useState } from "react";
import * as api from "./api";
import type { Workspace } from "./types";

export default function DataPanel({ w, apply }: { w: Workspace; apply: (w: Workspace) => Promise<void> }) {
  const [text, setText] = useState(() => JSON.stringify(w, null, 2));
  const [bad, setBad] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const go = async () => {
    setBad([]);
    let next: Workspace;
    try { next = JSON.parse(text); } catch (e) { setBad([`This is not valid JSON: ${(e as Error).message}`]); return; }
    setBusy(true);
    try { await apply(next); } catch (e) { setBad(e instanceof api.Refused ? e.problems : ["The data could not be shown. Compare it with the sample."]); } finally { setBusy(false); }
  };
  const load = async (f?: File) => {
    if (!f) return;
    if (f.size > 600_000) { setBad(["The file is larger than 600 kB."]); return; }
    setText(await f.text()); setBad([]);
  };
  return <section className="box data">
    <h2>Your own prototypes</h2>
    <p>Change the text or load a JSON file of the same form. Prototypes are called <b>capabilities</b> in the data. For each criterion, <b>watches</b> lists the paths its proof depends on; put a platform in front, as in <code>macOS: agent/mac/</code>, when only one platform is concerned. <b>sessions</b> is the load you promise, <b>supportHours</b> the help you owe when the gap is carried.</p>
    <label>Data<textarea rows={16} spellCheck={false} value={text} onChange={(e) => setText(e.target.value)} /></label>
    {bad.length > 0 && <ul className="bad" role="alert">{bad.map((b) => <li key={b}>{b}</li>)}</ul>}
    <div className="row"><button className="main" disabled={busy} onClick={() => void go()}>{busy ? "Checking" : "Check and show"}</button><label className="file">Load a file<input type="file" accept=".json,application/json" onChange={(e) => void load(e.target.files?.[0])} /></label></div>
  </section>;
}
