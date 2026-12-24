import { useState } from "react";
import { post } from "./api";

type Props = { active: boolean; log: string | null; use: (log: string | null) => void };
const EXAMPLE = `case,month,minutes,value,wrong,stopped_by,note
T-1,2026-08,14,120,no,,
T-2,2026-08,22,900,yes,Refund above policy,agent would have paid twice
T-3,2026-08,9,60,no,New customer,
T-4,2026-09,12,75,no,,
`;

export function OwnLog({ active, log, use }: Props) {
  const [text, setText] = useState(log ?? EXAMPLE);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const load = async (get: () => Promise<string>) => {
    setError("");
    try { setText(await get()); } catch (e) { setError((e as Error).message); }
  };
  const start = async () => {
    setBusy(true);
    setError("");
    try {
      if (text.length > 600_000) throw new Error("That is too large. At most 600,000 characters fit.");
      await post("/api/replay", { log: text });
      use(text);
    } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  };
  return (
    <section>
      <h2>Use the replay log of your own agent</h2>
      <p>One line for each past case: what a person spent on it, whether the agent's result was wrong, and which checks failed.</p>
      <ul>
        <li><code>stopped_by</code> names the checks that failed, with ; between them. In a file that is separated by ; use | there.</li>
        <li><code>wrong</code> is yes or no. <code>note</code> is optional.</li>
        <li>The first month in the alphabet is the one the line is set on. The others are tests.</li>
      </ul>
      <textarea aria-label="Replay log as CSV" value={text} rows={12} spellCheck={false} onChange={(e) => setText(e.target.value)} />
      {error && <p className="error" role="alert">{error}</p>}
      <div className="row">
        <button className="main" disabled={busy} onClick={start}>Use this log</button>
        <label className="file">Open a CSV file<input type="file" accept=".csv,.txt,text/csv" onChange={(e) => {
          const f = e.target.files?.[0];
          e.target.value = "";
          if (f) void load(async () => { if (f.size > 600_000) throw new Error("That file is too large. At most 600 KB fit."); return f.text(); });
        }} /></label>
        <button className="quiet" onClick={() => load(async () => {
          const r = await fetch("/api/sample-log").catch(() => null);
          if (!r?.ok) throw new Error("The server did not answer. Try again in a moment.");
          return r.text();
        })}>Fill in the sample as a log</button>
        {active && <button className="quiet" onClick={() => use(null)}>Back to the sample orders</button>}
      </div>
      <p className="hint">The log stays in this browser. It is sent to be worked out and not stored.</p>
    </section>
  );
}
