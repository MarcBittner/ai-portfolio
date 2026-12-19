import { useState } from "react";
import { api, nf } from "./api.ts";

export function Perf({ mark }: { mark: (k: string) => void }) {
  const [days, setDays] = useState(7);
  const [res, setRes] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const run = async (d = days) => { setBusy(true); try { setRes((await api(`/api/perf?days=${d}`)).data); mark("perf"); } finally { setBusy(false); } };
  const max = res ? Math.max(...res.variants.map((v: any) => v.ms)) : 1;
  return (
    <div className="stack">
      <section className="card" data-t="perf">
        <div className="card-h"><h2>The same dashboard question, three ways</h2><span className="muted">pageviews by country, timed live on the server</span></div>
        <p>A dashboard asks this on every load. The table holds about {nf(res?.variants?.[0]?.rowsRead ?? 347000)} events, sorted by (site, time) the way a ClickHouse MergeTree is sorted by its ORDER BY. The answers are identical; the work is not. Each timing is the median of 7 runs on this container, including the engine's own query plan.</p>
        <div className="form">
          <label>Window<select value={days} onChange={(e) => { const d = Number(e.target.value); setDays(d); run(d); }}><option value={1}>Last 1 day</option><option value={7}>Last 7 days</option><option value={14}>Last 14 days</option></select></label>
          <button className="btn primary" id="perf-run" disabled={busy} onClick={() => run()}>{busy ? "Running..." : res ? "Run again" : "Run the three queries"}</button>
        </div>
        {res && (
          <>
            <p className={res.match ? "callout good" : "callout"} data-t="perf-summary">{res.match ? `All three return the same answer (top: ${res.variants[0].top.map((t: any) => `${t.country} ${nf(t.n)}`).join(", ")}). The rollup is about ${nf(res.speedup)} times faster than the unsorted read.` : "The answers differ. This is a bug."}</p>
            <div className="variants">
              {res.variants.map((v: any) => (
                <div className="variant" key={v.id} data-variant={v.id}>
                  <h3>{v.name}</h3>
                  <div className="bar"><svg viewBox="0 0 100 8" preserveAspectRatio="none" role="img" aria-label={`${v.ms} ms`}><rect width="100" height="8" className="bar-bg" /><rect width={Math.max(1.5, (v.ms / max) * 100)} height="8" className="bar-fg" /></svg><b>{v.ms} ms</b></div>
                  <p className="muted small">{nf(v.rowsRead)} rows read</p>
                  <pre className="code">{v.sql}</pre>
                  <p className="small"><b>Query plan:</b></p>
                  <pre className="code plan">{v.plan.join("\n")}</pre>
                  <p className="muted small">{v.note}</p>
                </div>
              ))}
            </div>
          </>
        )}
        {!res && <p className="muted">Run it to see the SQL, the engine's plan and the timings side by side.</p>}
      </section>
      <section className="card">
        <div className="card-h"><h2>What it costs</h2></div>
        <p>The rollups are not free. Each stored event is one row in the sorted table plus one upsert into each of four rollup tables, all in one transaction per batch, so reads get cheap by moving work to the write path. That is the same bargain as a ClickHouse materialized view: inserts must come in large batches (hence the queue) and each rollup answers only the questions it was designed for. A new question that no rollup covers falls back to the sorted table, which is still a range read, never a full scan.</p>
      </section>
    </div>
  );
}
