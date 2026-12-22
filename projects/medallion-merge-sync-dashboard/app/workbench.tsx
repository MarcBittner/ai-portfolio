"use client";

import { useCallback, useEffect, useState } from "react";
import type { inferRouterOutputs } from "@trpc/server";
import type { AppRouter } from "@/server/trpc";
import type { BatchId, DataPath } from "@/lib/schemas";
import { trpc } from "./trpc-client";

type Out = inferRouterOutputs<AppRouter>;
const usd = (n: number) => n.toLocaleString("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 });

export function Workbench() {
  const [status, setStatus] = useState<Out["pipeline"]["status"] | null>(null);
  const [summary, setSummary] = useState<Out["dashboard"]["summary"] | null>(null);
  const [deals, setDeals] = useState<Out["dashboard"]["deals"]>([]);
  const [filters, setFilters] = useState<Out["dashboard"]["filters"]>({ clients: [], months: [] });
  const [own, setOwn] = useState<Out["governance"]["ownership"] | null>(null);
  const [sql, setSql] = useState<Out["pipeline"]["sql"]>([]);
  const [client, setClient] = useState("");
  const [month, setMonth] = useState("");
  const [path, setPath] = useState<DataPath>("mock");
  const [last, setLast] = useState<Out["pipeline"]["load"] | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");

  const refresh = useCallback(async () => {
    const f = { client: client || undefined, month: month || undefined };
    const [st, su, de, fi] = await Promise.all([
      trpc.pipeline.status.query(),
      trpc.dashboard.summary.query(f),
      trpc.dashboard.deals.query(f),
      trpc.dashboard.filters.query(),
    ]);
    setStatus(st);
    setSummary(su);
    setDeals(de);
    setFilters(fi);
  }, [client, month]);

  useEffect(() => {
    trpc.governance.ownership.query().then(setOwn);
    trpc.pipeline.sql.query().then(setSql);
  }, []);
  useEffect(() => {
    refresh().catch((e) => setErr(String(e.message ?? e)));
  }, [refresh]);

  async function load(batch: BatchId) {
    setBusy(true);
    setErr("");
    try {
      setLast(await trpc.pipeline.load.mutate({ batch, path }));
      await refresh();
    } catch (e) {
      setErr(String((e as Error).message));
    } finally {
      setBusy(false);
    }
  }
  async function reset() {
    await trpc.pipeline.reset.mutate();
    setLast(null);
    setClient("");
    setMonth("");
    await refresh();
  }

  const empty = !status || status.readModel.gold === 0;

  return (
    <main>
      <h1>Source exports to one trustworthy dashboard</h1>
      <p className="lead">
        Three source systems export to a warehouse. Each export lands in bronze, is merged through silver into gold with idempotent MERGE loads, synced to a
        read-only read model, and served by typed tRPC to this page. All data is synthetic and generated in code.
      </p>

      <section className="card">
        <h2>Try it (3 minutes)</h2>
        <ol>
          <li>Press <b>1. Load export 1</b>. Every table fills; the dashboard below appears from the read model.</li>
          <li>Press <b>2. Load export 2</b>. It overlaps export 1: some deals changed, some are new, one row is invalid and is quarantined.</li>
          <li>Press <b>3. Replay export 2</b>. Zero rows change anywhere. That is the idempotency proof.</li>
          <li>Switch the data path to <b>live-shaped</b>, reset and load again: the same normalization code gives the same numbers.</li>
        </ol>
        <div className="row">
          <button disabled={busy} onClick={() => load("export-1")}>1. Load export 1</button>
          <button disabled={busy} onClick={() => load("export-2")}>2. Load export 2</button>
          <button disabled={busy} onClick={() => load("export-2")}>3. Replay export 2</button>
          <button className="ghost" disabled={busy} onClick={reset}>Reset</button>
          <label>
            Data path{" "}
            <select value={path} onChange={(e) => setPath(e.target.value as DataPath)}>
              <option value="mock">mock (in-code fixtures)</option>
              <option value="live-shaped">live-shaped (NDJSON export round trip)</option>
            </select>
          </label>
        </div>
        {err && <p className="err">{err}</p>}
        {last && (
          <div className="result" data-testid="last-run">
            <b>Run {last.run.id}: {last.run.batch}{last.run.replay ? " (replay)" : ""}</b>{" "}
            {last.run.changed === 0 ? <span className="ok">0 rows changed in any table: idempotent</span> : <span>{last.run.changed} rows changed</span>}
            <div className="table-wrap"><table>
              <thead><tr><th>Table</th><th>Inserted</th><th>Updated</th><th>Skipped</th><th>Quarantined</th></tr></thead>
              <tbody>
                {last.run.steps.map((s) => (
                  <tr key={s.table}><td>{s.table}</td><td>{s.result.inserted}</td><td>{s.result.updated}</td><td>{s.result.skipped}</td><td>{s.result.quarantined ?? "-"}</td></tr>
                ))}
              </tbody>
            </table></div>
            <p className="small">
              Sync to read model: deals +{last.sync.deals.inserted}/~{last.sync.deals.updated}, gold +{last.sync.gold.inserted}/~{last.sync.gold.updated};
              read model holds {last.sync.rowsInReadModel} rows.
            </p>
          </div>
        )}
      </section>

      <section className="card">
        <h2>Dashboard (reads only the read model)</h2>
        {empty ? (
          <p className="small">Nothing synced yet. Load an export above.</p>
        ) : (
          <>
            <div className="row">
              <label>Client{" "}
                <select value={client} onChange={(e) => setClient(e.target.value)}>
                  <option value="">All</option>
                  {filters.clients.map((c) => <option key={c}>{c}</option>)}
                </select>
              </label>
              <label>Month{" "}
                <select value={month} onChange={(e) => setMonth(e.target.value)}>
                  <option value="">All</option>
                  {filters.months.map((c) => <option key={c}>{c}</option>)}
                </select>
              </label>
            </div>
            {summary && (
              <div className="kpis" data-testid="kpis">
                <div><span>Won</span><b>{usd(summary.totals.won_usd)}</b></div>
                <div><span>Open pipeline</span><b>{usd(summary.totals.open_usd)}</b></div>
                <div><span>Ad spend</span><b>{usd(summary.totals.spend_usd)}</b></div>
                <div><span>Hours</span><b>{summary.totals.hours.toLocaleString()}</b></div>
                <div><span>Spend per won $</span><b>{summary.totals.spend_per_won_dollar ?? "-"}</b></div>
              </div>
            )}
            <div className="table-wrap"><table>
              <thead><tr><th>Client</th><th>Month</th><th>Won</th><th>Open</th><th>Spend</th><th>Hours</th></tr></thead>
              <tbody>
                {summary?.rows.slice(0, 12).map((r) => (
                  <tr key={r.client_month}><td>{r.client}</td><td>{r.month}</td><td>{usd(r.won_usd)}</td><td>{usd(r.open_usd)}</td><td>{usd(r.spend_usd)}</td><td>{r.hours}</td></tr>
                ))}
              </tbody>
            </table></div>
            <h3>Largest deals</h3>
            <div className="table-wrap"><table>
              <thead><tr><th>Deal</th><th>Client</th><th>Stage</th><th>Amount</th></tr></thead>
              <tbody>{deals.map((d) => <tr key={d.deal_id}><td>{d.deal_id}</td><td>{d.client}</td><td>{d.stage}</td><td>{usd(d.amount_usd)}</td></tr>)}</tbody>
            </table></div>
          </>
        )}
      </section>

      <section className="card">
        <h2>Tables, owners and decisions</h2>
        {status && (
          <div className="table-wrap"><table>
            <thead><tr><th>Table</th><th>Layer</th><th>Owning source</th><th>Rows</th></tr></thead>
            <tbody>
              {status.warehouse.map((t) => (
                <tr key={t.table}><td>{t.table}</td><td>{t.layer}</td><td>{t.owner}{own?.tables.find((x) => x.table === t.table)?.adr ? ` (${own.tables.find((x) => x.table === t.table)?.adr})` : ""}</td><td>{t.rows}</td></tr>
              ))}
            </tbody>
          </table></div>
        )}
        {status && <p className="small" data-testid="readmodel">Read model (Postgres stand-in, read-only for the app): {status.readModel.deals} deals, {status.readModel.gold} gold rows, {status.readModel.syncs} syncs.</p>}
        <ul>{own?.adrs.map((a) => <li key={a.id}><b>{a.id} {a.title}.</b> {a.decision}</li>)}</ul>
      </section>

      <section className="card">
        <h2>The MERGE statements the warehouse runs</h2>
        <p className="small">Generated from the same table registry. In this demo the same semantics run in TypeScript so no cloud account is needed.</p>
        {sql.filter((s) => s.table !== "silver_spend" && s.table !== "silver_hours").map((s) => <details key={s.table}><summary>{s.table}</summary><pre>{s.sql}</pre></details>)}
      </section>
    </main>
  );
}
