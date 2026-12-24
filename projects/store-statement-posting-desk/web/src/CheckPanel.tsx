import { useState, type ChangeEvent } from "react";
import { api, ApiError, plural, type CheckResult } from "./api";
import { Cause } from "./Cause";

export function CheckPanel() {
  const [text, setText] = useState("");
  const [result, setResult] = useState<CheckResult | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);

  const run = async (work: () => Promise<void>) => {
    setBusy(true); setError(null); setResult(null);
    try { await work(); } catch (e) { setError(e instanceof ApiError ? e : new ApiError(String(e), [], 0)); }
    setBusy(false);
  };
  const load = (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    void run(async () => {
      if (file.size > 1_000_000) throw new ApiError("This file is over the limit of 1 MB.", [], 0);
      setText(await file.text());
    });
  };

  return (
    <article>
      <h2>Check your own export</h2>
      <p>Paste one store's transactions as JSON, or load the example and edit it. The same rules run on it, and it is not stored. The example shows the field names.</p>
      <div className="row">
        <button onClick={() => run(async () => setText(JSON.stringify(await api.example(), null, 2)))} disabled={busy}>Load a failing sale</button>
        <label className="file">Open a file<input type="file" accept=".json,application/json" onChange={load} /></label>
        <button className="primary" onClick={() => run(async () => setResult(await api.check(text)))} disabled={busy || !text.trim()}>Check this export</button>
      </div>
      <textarea aria-label="Export as JSON" spellCheck={false} value={text} onChange={(e) => setText(e.target.value)}
        placeholder='{ "store": { ... }, "transactions": [ ... ], "settlements": [ ... ], "journal": [ ... ], "shifts": [ ... ], "stock": [ ... ] }' />
      {error && <div className="notice bad" role="alert"><b>{error.message}</b>{error.reasons.length > 0 && <ul>{error.reasons.map((r) => <li key={r}>{r}</li>)}</ul>}</div>}
      {result && <>
        <div className={`notice ${result.ready ? "good" : "warn"}`} role="status">
          <b>{result.ready ? `${plural(result.sales, "sale")} can post.` : `Held by ${plural(result.total, "cause")}.${result.total > result.causes.length ? ` The first ${result.causes.length} are below.` : ""}`}</b>
          {result.notSupplied.length > 0 && ` Not supplied, so not compared: ${result.notSupplied.join(", ")}.`}
        </div>
        {result.causes.map((c) => <Cause key={c.id} cause={c} busy={false} />)}
      </>}
    </article>
  );
}
