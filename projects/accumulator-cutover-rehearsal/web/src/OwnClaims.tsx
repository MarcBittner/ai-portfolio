import { useState } from "react";
import { post } from "./api";

const EXAMPLE = `time,type,claim,version,member,service_year,deductible,out_of_pocket
2026-10-01 10:00,claim,A,1,F900-1,2026,1000.00,1000.00
2026-10-02 10:00,claim,B,1,F900-1,2026,800.00,800.00
2026-11-05 08:00,claim,C,1,F900-1,2026,0.00,45.00
2026-11-10 09:00,claim,B,2,F900-1,2026,0.00,0.00
2026-11-11 04:00,pharmacy,D,1,F900-2,2026,60.00,60.00
2026-11-11 05:30,pharmacy,D,1,F900-2,2026,60.00,60.00
`;

export function OwnClaims({ claims, use }: { claims: string | null; use: (c: string | null) => void }) {
  const [text, setText] = useState(claims ?? EXAMPLE);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const fill = async (get: () => Promise<string>) => { setError(""); try { setText(await get()); } catch (e) { setError((e as Error).message); } };
  const start = async () => {
    setBusy(true);
    setError("");
    try {
      if (text.length > 600_000) throw new Error("That is too large. At most 600,000 characters fit.");
      await post("/api/run", { claims: text });
      use(text);
    } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  };
  return (
    <section>
      <h2>Play your own claims</h2>
      <ul>
        <li><code>type</code> is claim, pharmacy or lookup. A lookup is a question for the balance. Without any, each member is asked at noon each day.</li>
        <li>A correction repeats the claim with the next <code>version</code> and the new amounts. Amounts of 0 take the claim back.</li>
        <li>Lines before 2 November 2026 are history. The four weeks run to 29 November.</li>
      </ul>
      <textarea aria-label="Claims as CSV" rows={11} spellCheck={false} value={text} onChange={(e) => setText(e.target.value)} />
      {error && <p className="error" role="alert">{error}</p>}
      <div className="row">
        <button className="main" disabled={busy} onClick={start}>Play these claims</button>
        <label className="file">Open a CSV file<input type="file" accept=".csv,.txt,text/csv" onChange={(e) => {
          const f = e.target.files?.[0];
          e.target.value = "";
          if (f) void fill(async () => { if (f.size > 600_000) throw new Error("That file is too large. At most 600 KB fit."); return f.text(); });
        }} /></label>
        <button className="quiet" onClick={() => fill(async () => {
          const r = await fetch("/api/sample-claims").catch(() => null);
          if (!r?.ok) throw new Error("The server did not answer. Try again in a moment.");
          return r.text();
        })}>Fill in five sample families</button>
        {claims && <button className="quiet" onClick={() => use(null)}>Back to the sample</button>}
      </div>
      <p className="hint">Use made-up or masked claims. The text stays in this browser and is sent to be played, not stored.</p>
    </section>
  );
}
