import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { lazy, Suspense, useState } from "react";
import { type Break, call, type Market, type Published, type Rejected, type Series } from "./api";
import { clock, money, signed, type SortKey, visible } from "./format";
import PriceMap from "./PriceMap";

const Chart = lazy(() => import("./Chart"));
const LAYERS = [["lmp", "Price"], ["congestion", "Congestion only"], ["gap", "Gap to day-ahead"]] as const;
const COLUMNS: [SortKey, string][] = [
  ["code", "Node"], ["lmp", "Real-time"], ["day_ahead", "Day-ahead"], ["gap", "Gap"], ["congestion", "Congestion"],
];

export default function App() {
  const client = useQueryClient();
  const [code, setCode] = useState(() => new URLSearchParams(location.search).get("node") ?? "CST_HUB");
  const [hours, setHours] = useState(24);
  const [layer, setLayer] = useState<(typeof LAYERS)[number][0]>("lmp");
  const [zone, setZone] = useState("All");
  const [text, setText] = useState("");
  const [sort, setSort] = useState<SortKey>("gap");

  const market = useQuery({ queryKey: ["market"], queryFn: () => call<Market>("/api/market") });
  const series = useQuery({
    queryKey: ["series", code, hours],
    queryFn: () => call<Series>(`/api/nodes/${encodeURIComponent(code)}/series?hours=${hours}`),
    placeholderData: (previous) => previous,
  });
  const breaks = useQuery({ queryKey: ["breaks"], queryFn: () => call<Break[]>("/api/breaks") });
  const rejected = useQuery({ queryKey: ["rejected"], queryFn: () => call<Rejected[]>("/api/rejected") });
  const refresh = () => client.invalidateQueries();
  const publish = useMutation({ mutationFn: () => call<Published>("/api/intervals/next", "POST"), onSuccess: refresh });
  const reset = useMutation({
    mutationFn: () => call<void>("/api/reset", "POST"),
    onSuccess: () => { publish.reset(); refresh(); },
  });

  const select = (next: string) => {
    setCode(next);
    history.replaceState(null, "", `?node=${next}`);
  };

  if (market.isError) return <p className="error">Could not load prices: {market.error.message}</p>;
  if (!market.data) return <p className="loading">Loading prices…</p>;
  const { nodes, at, timing } = market.data;
  const node = nodes.find((n) => n.code === code);
  const top = [...nodes].sort((a, b) => b.lmp - a.lmp)[0];
  const widest = [...nodes].sort((a, b) => Math.abs(b.gap) - Math.abs(a.gap))[0];
  const hubs = nodes.filter((n) => n.kind === "hub");

  return (
    <main>
      <header>
        <div>
          <h1>Nodal price explorer</h1>
          <p>Where is power expensive right now, and why did real time miss the day-ahead price? Invented market data.</p>
        </div>
        <div className="actions">
          <strong>Market time {clock(at)}</strong>
          <button onClick={() => publish.mutate()} disabled={publish.isPending}>Publish next interval</button>
          <button className="quiet" onClick={() => reset.mutate()} disabled={reset.isPending}>Reset sample data</button>
        </div>
      </header>
      {publish.isError && <p className="error">{publish.error.message}</p>}
      {publish.data && (
        <p className="notice" role="status">
          {clock(publish.data.at)}: {publish.data.accepted} readings stored, {publish.data.rejected.length} rejected.
          {publish.data.rejected.map((r) => ` ${r.node_code} keeps its last price (${r.reason}).`)}
        </p>
      )}

      <section className="tiles">
        <button onClick={() => select(top.code)}><span>Highest price</span><b>{money(top.lmp)}</b><em>{top.code}</em></button>
        <button onClick={() => select(widest.code)}><span>Widest gap to day-ahead</span><b>{signed(widest.gap)}</b><em>{widest.code}</em></button>
        <div><span>Hub average</span><b>{money(hubs.reduce((sum, n) => sum + n.lmp, 0) / hubs.length)}</b><em>{hubs.length} hubs, per MWh</em></div>
        <div><span>Rejected readings</span><b>{market.data.rejected}</b><em>failed validation</em></div>
      </section>

      <div className="columns">
        <section className="card">
          <div className="cardhead">
            <h2>Price map</h2>
            <div className="seg">
              {LAYERS.map(([key, label]) => (
                <button key={key} aria-pressed={layer === key} onClick={() => setLayer(key)}>{label}</button>
              ))}
            </div>
          </div>
          <PriceMap nodes={nodes} layer={layer} selected={code} onSelect={select} />
          <p className="hint">Red is high, blue is below zero, large dots are hubs. Press a dot for its history.</p>
        </section>

        <section className="card">
          <div className="cardhead">
            <h2>{code}</h2>
            <div className="seg">
              {[[24, "24 hours"], [72, "3 days"], [168, "7 days"]].map(([h, label]) => (
                <button key={h} aria-pressed={hours === h} onClick={() => setHours(h as number)}>{label}</button>
              ))}
            </div>
          </div>
          {node && (
            <p className="parts">
              <b>{money(node.lmp)}</b> = energy {money(node.energy)} + congestion {money(node.congestion)} + loss {money(node.loss)}
              {node.stale && <span className="stale">last accepted price</span>}
            </p>
          )}
          {series.isError && <p className="error">{series.error.message}</p>}
          {series.data && (
            <Suspense fallback={<p>Loading chart…</p>}>
              <Chart series={series.data} />
              <p className="hint">
                {series.data.points.length} points at {series.data.bucket_minutes} minute steps from {series.data.timing.rows_read} rows,
                queried in {series.data.timing.query_ms} ms.
              </p>
            </Suspense>
          )}
        </section>
      </div>

      <section className="card">
        <h2>Where real time broke from day-ahead, last 24 hours</h2>
        <ul className="breaks">
          {breaks.data?.map((b) => (
            <li key={b.code}>
              <button onClick={() => select(b.code)}>{b.code}</button>
              <span><b>{signed(b.gap)}</b> at {clock(b.ts)}: {money(b.real_time)} against {money(b.day_ahead)}, mostly {b.driver}</span>
            </li>
          ))}
        </ul>
      </section>

      <section className="card">
        <div className="cardhead">
          <h2>All nodes</h2>
          <div className="filters">
            <label>Search node <input value={text} onChange={(e) => setText(e.target.value)} placeholder="CST_LOAD" /></label>
            <label>Zone <select value={zone} onChange={(e) => setZone(e.target.value)}>
              {["All", "North", "West", "Coast", "South"].map((z) => <option key={z}>{z}</option>)}
            </select></label>
          </div>
        </div>
        <div className="scroll">
          <table>
            <thead>
              <tr>{COLUMNS.map(([key, label]) => (
                <th key={key} aria-sort={sort === key ? "descending" : "none"}><button onClick={() => setSort(key)}>{label}</button></th>
              ))}</tr>
            </thead>
            <tbody>
              {visible(nodes, zone, text, sort).map((n) => (
                <tr key={n.code} className={n.code === code ? "picked" : ""}>
                  <td><button onClick={() => select(n.code)}>{n.code}</button>{n.stale && <span className="stale">stale</span>}</td>
                  <td>{money(n.lmp)}</td><td>{money(n.day_ahead)}</td><td>{signed(n.gap)}</td><td>{money(n.congestion)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="hint">{timing.rows_read} latest prices, queried in {timing.query_ms} ms.</p>
      </section>

      {!!rejected.data?.length && (
        <section className="card">
          <h2>Rejected readings</h2>
          <div className="scroll">
            <table>
              <thead><tr><th>Interval</th><th>Node</th><th>Why it was not stored</th></tr></thead>
              <tbody>
                {rejected.data.map((r) => (
                  <tr key={r.ts + r.node_code}><td>{clock(r.ts)}</td><td>{r.node_code}</td><td className="reason">{r.reason}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </main>
  );
}
