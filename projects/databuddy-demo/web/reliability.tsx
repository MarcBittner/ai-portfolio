import { useEffect, useState } from "react";
import { api, nf } from "./api.ts";

export function Reliability({ mark }: { mark: (k: string) => void }) {
  const [s, setS] = useState<any>(null);
  useEffect(() => {
    let alive = true;
    const tick = async () => { const r = await api("/api/ingest/stats"); if (alive) { setS(r.data); mark("slo"); } };
    tick();
    const t = setInterval(tick, 3000);
    return () => { alive = false; clearInterval(t); };
  }, []);
  if (!s) return <p className="boot">Reading counters...</p>;
  const sli = s.slo.sli * 100;
  const left = Math.max(0, s.slo.budgetTotal - s.slo.budgetUsed);
  const rej = Object.entries(s.rejected as Record<string, number>);
  return (
    <div className="stack">
      <section className="card" data-t="slo">
        <div className="card-h"><h2>The ingestion API's own SLO</h2><span className="muted">measured on the requests this demo has served since it started</span></div>
        <p>Objective: <b>99%</b> of /api/collect requests answer in under <b>{s.slo.thresholdMs} ms</b> without a server error. Run the burst test on the Ingest tab and come back: the numbers below are live, not scripted. 429 responses are the limiter working, so they do not count against the budget.</p>
        <div className="tiles">
          <div className="tile"><span className="k">SLI now</span><b className={sli >= 99 ? "good-t" : "bad-t"}>{s.slo.total ? sli.toFixed(2) : "no traffic"}{s.slo.total ? "%" : ""}</b><span className="muted">{nf(s.slo.good)} good of {nf(s.slo.total)} requests</span></div>
          <div className="tile"><span className="k">Error budget left</span><b>{s.slo.total ? nf(left) : "0"}</b><span className="muted">of {nf(s.slo.budgetTotal)} allowed slow or failed requests</span></div>
          <div className="tile"><span className="k">/collect latency</span><b>{s.collect.p50} / {s.collect.p95} / {s.collect.p99} ms</b><span className="muted">p50 / p95 / p99, last 4,000 requests</span></div>
          <div className="tile"><span className="k">Write queue</span><b>{nf(s.queueDepth)}</b><span className="muted">events waiting; flushed every 250 ms or at 2,000</span></div>
        </div>
      </section>
      <div className="grid2">
        <section className="card" data-t="counters">
          <div className="card-h"><h2>What the front door did</h2></div>
          <table className="t"><tbody>
            <tr><td>Requests</td><td className="r">{nf(s.requests)}</td></tr>
            <tr><td>Events accepted</td><td className="r">{nf(s.accepted)}</td></tr>
            <tr><td>Duplicates absorbed</td><td className="r">{nf(s.duplicates)}</td></tr>
            <tr><td>Requests rate limited (429)</td><td className="r">{nf(s.rateLimited)}</td></tr>
            <tr><td>Dropped: automated user agent</td><td className="r">{nf(s.dropped.bot)}</td></tr>
            <tr><td>Dropped: Do Not Track</td><td className="r">{nf(s.dropped.dnt)}</td></tr>
            {rej.map(([k, v]) => <tr key={k}><td>Rejected: {k}</td><td className="r">{nf(v)}</td></tr>)}
            <tr><td>Warehouse flushes / rows</td><td className="r">{nf(s.flushes)} / {nf(s.flushedRows)}</td></tr>
          </tbody></table>
          <p className="muted small">Limit: {nf(s.limit.perSecond)} events/s per site with a burst of {nf(s.limit.capacity)}.</p>
        </section>
        <section className="card" data-t="routes">
          <div className="card-h"><h2>Latency by route</h2></div>
          <table className="t">
            <thead><tr><th>Route</th><th className="r">Calls</th><th className="r">p50</th><th className="r">p95</th><th className="r">p99</th></tr></thead>
            <tbody>{s.routes.map((r: any) => <tr key={r.route}><td><code>{r.route}</code></td><td className="r">{nf(r.count)}</td><td className="r">{r.p50}</td><td className="r">{r.p95}</td><td className="r">{r.p99}</td></tr>)}</tbody>
          </table>
          <p className="muted small">Milliseconds. /api/perf is slow on purpose: it runs the full-scan query seven times. Every route is timed by one hook; a slow route shows up here before a user reports it.</p>
        </section>
      </div>
    </div>
  );
}
