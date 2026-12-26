import { useState } from "react";
import { call, type Sample } from "./api.ts";

export function OwnLog({ own, busy, onUse }: { own: boolean; busy: boolean; onUse: (runs: string, cases: string) => void }) {
  const [runs, setRuns] = useState("");
  const [cases, setCases] = useState("");
  const [says, setSays] = useState("");
  const load = async () => {
    try {
      const s = await call<Sample>("/api/sample");
      setRuns(s.runs); setCases(s.cases); setSays("The sample is in both boxes. Change any line, then judge it.");
    } catch (e) { setSays((e as Error).message); }
  };
  const file = (set: (t: string) => void) => async (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0];
    e.target.value = "";
    if (!f) return;
    if (f.size > 2_000_000) { setSays("That file is over 2 MB. Send fewer runs."); return; }
    set(await f.text()); setSays(`${f.name} is in the box.`);
  };
  return <section>
    <h2>Use your own run log</h2>
    <p>One line per run. Columns: <code>approach, case, run, group, outcome, cost, seconds, trace</code>. Only approach, case and outcome are required.
      Outcome is <code>right</code>, <code>wrong</code>, <code>critical</code> or <code>dropped</code>. List the simplest approach first.
      Cases that tend to fail together, such as one customer's, share a <code>group</code>. {own && <b>You are looking at your own log now.</b>}</p>
    <div className="two">
      <label>Run log (CSV)
        <textarea value={runs} spellCheck={false} onChange={(e) => setRuns(e.target.value)}
          placeholder={"approach,case,run,group,outcome,cost,seconds,trace\nPrompt A,m1,1,Client X,right,0.01,3.2,read=ok>decide=ok"} />
        <input type="file" accept=".csv,.txt,text/csv" aria-label="Load a run log file" onChange={file(setRuns)} /></label>
      <label>Case list (CSV, optional, finds copied cases)
        <textarea value={cases} spellCheck={false} onChange={(e) => setCases(e.target.value)}
          placeholder={"case,used_for,text\nm1,test,the text of the case\nt1,tuning,the text of an example"} />
        <input type="file" accept=".csv,.txt,text/csv" aria-label="Load a case list file" onChange={file(setCases)} /></label>
    </div>
    <p className="acts"><button className="main" disabled={busy || !runs.trim()} onClick={() => onUse(runs, cases)}>Judge this log</button>
      <button onClick={load}>Put the sample in the boxes</button> <span role="status">{says}</span></p>
    <p className="small">Your log is sent to this server for the sum and is not stored there. Up to 12,000 runs, 1,000 cases and 8 approaches.</p>
  </section>;
}
