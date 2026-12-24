import { useEffect, useState } from "react";

interface Props {
  policy: string; org: string; ownLog?: string; busy: boolean;
  onPolicy: (text: string) => Promise<void>; onLog: (text?: string, name?: string) => Promise<void>;
  onOrg: (text: string) => Promise<void>;
}

function File({ label, onText }: { label: string; onText: (text: string, name: string) => void }) {
  return <label className="file">{label}
    <input type="file" accept=".json,application/json" onChange={async (e) => {
      const f = e.target.files?.[0];
      e.target.value = "";
      if (f) onText(await f.text(), f.name);
    }} /></label>;
}

export function Inputs({ policy, org, ownLog, busy, onPolicy, onLog, onOrg }: Props) {
  const [text, setText] = useState(policy);
  const [map, setMap] = useState(org);
  const [log, setLog] = useState("");
  useEffect(() => setText(policy), [policy]);
  useEffect(() => setMap(org), [org]);
  return (
    <section>
      <h2>Bring your own</h2>
      <h3><label htmlFor="policy">Policy, or the output of terraform show -json</label></h3>
      <textarea id="policy" spellCheck={false} rows={18} value={text} onChange={(e) => setText(e.target.value)} />
      <div className="row">
        <button disabled={busy || !text.trim()} onClick={() => void onPolicy(text)}>Replay this policy</button>
        <File label="Open a policy or plan file" onText={(t) => void onPolicy(t)} />
      </div>

      <h3><label htmlFor="log">CloudTrail log</label></h3>
      <p>In use: {ownLog ? <strong>{ownLog}</strong> : "the sample log"}. <a href="/api/sample/log">Download the sample log</a> to
        see the shape. Up to 10,000 records or 6 MB. Reads of S3 objects are in a CloudTrail log only when data events are switched on.</p>
      <textarea id="log" spellCheck={false} rows={5} placeholder='{"Records": [ ... ]}' value={log}
        onChange={(e) => setLog(e.target.value)} />
      <div className="row">
        <button disabled={busy || !log.trim()} onClick={() => void onLog(log, "the pasted log")}>Replay this log</button>
        <File label="Open a log file" onText={(t, n) => void onLog(t, n)} />
        {ownLog && <button className="quiet" disabled={busy} onClick={() => void onLog()}>Back to the sample log</button>}
      </div>

      <details>
        <summary>Organization map: accounts, networks, service roles, workloads and cases</summary>
        <p>What a log cannot say about itself. A call that depends on something missing here is shown as "cannot tell".</p>
        <textarea aria-label="Organization map" spellCheck={false} rows={18} value={map} onChange={(e) => setMap(e.target.value)} />
        <div className="row">
          <button disabled={busy || !map.trim()} onClick={() => void onOrg(map)}>Use this map</button>
          <File label="Open a map file" onText={(t) => void onOrg(t)} />
        </div>
      </details>
    </section>
  );
}
