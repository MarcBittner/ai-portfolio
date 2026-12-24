import { useEffect, useState } from "react";
import { call, clock, count, day, things, usePolled, type Overview } from "./api.ts";
import { ExportPage } from "./ExportPage.tsx";
import { KeyPage } from "./KeyPage.tsx";
import { Act, Chip } from "./parts.tsx";
import { Tour } from "./Tour.tsx";

const useHash = () => {
  const [h, set] = useState(location.hash);
  useEffect(() => { const f = () => { set(location.hash); scrollTo(0, 0); }; addEventListener("hashchange", f); return () => removeEventListener("hashchange", f); }, []);
  return h;
};

export function App() {
  const hash = useHash(), [live, setLive] = useState(false), [tour, setTour] = useState<number | null>(null), [round, setRound] = useState(0);
  const { data, error, reload } = usePolled<Overview>("/api/state", live ? 1000 : 6000);
  useEffect(() => { if (data) setLive(data.seats.mine); }, [data]);
  const key = /^#\/key\/([a-z0-9-]+)$/.exec(hash)?.[1];
  return (
    <>
      <header><div className="inner"><a className="brand" href="#/">narrow</a>
        {data?.seats.mine && <span className="live"><i /> live, {data.measured.perSecond.toFixed(1)} calls a second <Act run={async () => { await call("/api/live", undefined, "DELETE"); await reload(); }}>Stop watching</Act></span>}
        <Act run={async () => { await call("/api/reset", {}); setTour(null); location.hash = "#/"; await reload(); setRound(round + 1); }}>Reset sample data</Act></div></header>
      <main key={round} className={tour === null ? "" : "touring"}>
        {!data ? <p className="quiet">{error ?? "Making your own organisation with twelve keys…"}</p>
          : hash === "#/export" ? <ExportPage /> : key ? <KeyPage key={key} name={key} overview={data} refresh={reload} /> : <First o={data} tour={() => setTour(0)} />}
        {data && error && <p className="error" role="alert">{error}</p>}
      </main>
      {tour !== null && data && <Tour step={tour} go={setTour} />}
    </>
  );
}

const left = (t: Overview["measured"]["targets"][number]) => (t.of === 0 ? "no calls yet" : t.bad > t.allowed ? "used up" : `${Math.round((1 - t.bad / t.allowed) * 100)}% left`);

function First({ o, tour }: { o: Overview; tour: () => void }) {
  const { headline: h, measured: m, seats } = o;
  return (
    <>
      <h1>Which pipelines break if you take away the key that can do everything?</h1>
      <p className="lead">{h.keys} keys can each do {h.couldDo} things. In 90 days the busiest one did {h.busiest}. Give them roles by hand today and <span className="stop">{things(h.broken.length, "pipeline")} stop</span>.</p>
      <details className="stops"><summary>Which {h.broken.length}, and why</summary>
        <p className="small">Each key gets the role its name suggests. Then its 90 days of calls run against that role.</p>
        <div className="scroll"><table>
          <thead><tr><th>Key</th><th>Role by hand</th><th>First call refused</th><th className="num">Refused in 90 days</th></tr></thead>
          <tbody>{o.stops.map((s) => <tr key={s.key}><td><code>{s.key}</code></td><td>{s.role}</td><td>{s.operation}: <code>{s.refused[0]}</code> on <code>{s.refused[1] === "org" ? "the organisation" : s.refused[1]}</code></td><td className="num">{things(s.calls, "call")}</td></tr>)}</tbody>
        </table></div>
      </details>
      <div className="row"><a className="button main" href="#/key/ci-publish-2022">Narrow the first key</a><a className="button" href="#/export">Use your own export</a><button className="link" onClick={tour}>3-minute tour</button></div>

      <div className="scroll"><table className="keys">
        <thead><tr><th>Key</th><th className="num">Could do</th><th className="num">Did</th><th>Last used</th><th>State</th><th>What to know</th></tr></thead>
        <tbody>{o.keys.map((k) => (
          <tr key={k.name} onClick={() => { location.hash = `#/key/${k.name}`; }}>
            <td><a href={`#/key/${k.name}`}><code>{k.name}</code></a></td><td className="num could">{k.couldDo}</td>
            <td className="num did">{k.didToday}{k.did > k.didToday && <p className="small nowrap">+{k.did - k.didToday} on old names</p>}</td>
            <td className="nowrap last">{k.lastUsed === null ? "never" : k.live ? clock(k.lastUsed) : day(k.lastUsed)}</td><td className="state"><Chip state={k.state} /></td><td className="know">{k.know}</td>
          </tr>))}</tbody>
      </table></div>
      <p className="small">The company, its three graphs and the callers are invented. The history of {count(m.historyCalls)} calls was made by running the callers against this API with a fast clock. It ends on 14 December 2026.</p>
      <p className="small">{seats.mine ? "You are watching live." : seats.used < seats.of ? `${seats.of - seats.used} of ${seats.of} places for watching live are free.` : `All ${seats.of} places for watching live are taken. One is free in ${Math.ceil(seats.freeInSeconds / 60)} minutes at the latest.`}</p>

      {o.events.length > 0 && <section><h2>What happened</h2><ul className="events">{o.events.map((e) => <li key={e.id}><time>{clock(e.at)}</time> {e.key && <a href={`#/key/${e.key}`}><code>{e.key}</code></a>} {EVENT[e.kind]?.(e.detail) ?? e.kind}</li>)}</ul></section>}

      <section><h2>Measured while it runs</h2>
        <div className="scroll"><table>
          <thead><tr><th>Gateway</th><th className="num">Calls</th><th className="num">Calls a second</th><th className="num">Decision, median</th><th className="num">99th percentile</th></tr></thead>
          <tbody>{m.gateways.map((g) => <tr key={g.gateway}><td>{g.gateway}</td><td className="num">{count(g.calls)}</td><td className="num">{g.perSecond.toFixed(1)}</td><td className="num">{g.p50 === null ? "no calls yet" : `${g.p50.toFixed(2)} ms`}</td><td className="num">{g.p99 === null ? "" : `${g.p99.toFixed(2)} ms`}</td></tr>)}</tbody>
        </table></div>
        <div className="scroll"><table>
          <thead><tr><th>Target, since the start, all visitors</th><th className="num">Calls</th><th className="num">Missed</th><th>Budget</th></tr></thead>
          <tbody>{m.targets.map((t) => <tr key={t.name}><td>{t.name}</td><td className="num">{count(t.of)}</td><td className="num">{count(t.bad)}</td><td>{left(t)}</td></tr>)}</tbody>
        </table></div>
        <p className="small">Visitors press "The owner changes the job" to see a key go back. Each time costs one unexpected refusal, so that budget runs out here. The attacks use up the other one: each is the first call of a new key, which reads the database.</p>
        <p className="small">Memory: {Object.entries(m.memoryMb).filter(([, v]) => v).map(([n, v]) => `${n} ${v} MB`).join(", ")}. <a href="/metrics">Prometheus metrics</a></p>
      </section>
    </>
  );
}

const EVENT: Record<string, (d: any) => string> = {
  "watching": () => "is being watched: the new token decides next to the old key.",
  "narrowed": () => "was narrowed.",
  "went back": (d) => `went back to watching in ${d.backAt - d.refusedAt} ms: ${d.refusals.map((r: any) => r.pair.join(" on ")).join(", ")} was refused.`,
  "suspicious": (d) => `was refused ${d.refusals.map((r: any) => r.pair.join(" on ")).join(", ")}. That can do harm, so it stays narrow until a person decides.`,
  "reports lost": (d) => `Gateway ${d.gateway} lost reports ${d.to ? `of calls ${d.from} to ${d.to}` : `from call ${d.from} on`}. Watching started again.`,
  "revoked": (d) => `was revoked. First refusal: ${d.gateways.map((g: any) => `gateway ${g.gateway} ${g.ms === null ? "none seen" : `after ${g.ms} ms`}`).join(", ")}.`,
};
