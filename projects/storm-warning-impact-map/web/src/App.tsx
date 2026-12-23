import { useCallback, useEffect, useState } from "react";
import { api } from "./api";
import MapView from "./MapView";
import type { Hazard, Impact, Ring, State } from "./types";
import { attention, chart, HAZARD, rise } from "./view";

export default function App() {
  const [state, setState] = useState<State>();
  const [hazard, setHazard] = useState<Hazard>("flood");
  const [ring, setRing] = useState<Ring>([]);
  const [drawing, setDrawing] = useState(false);
  const [impact, setImpact] = useState<Impact>();
  const [minutes, setMinutes] = useState(60);
  const [note, setNote] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [gaugeId, setGaugeId] = useState("SBL2");

  const run = useCallback(async (work: () => Promise<void>) => {
    setBusy(true);
    setError("");
    try {
      await work();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }, []);

  useEffect(() => {
    void run(async () => setState(await api<State>("/api/state")));
  }, [run]);

  useEffect(() => {
    setImpact(undefined);
    if (ring.length < 3) return;
    let current = true;
    api<Impact>("/api/impact", { hazard, ring })
      .then((r) => current && (setImpact(r), setError("")))
      .catch((e: Error) => current && setError(e.message));
    return () => {
      current = false;
    };
  }, [ring, hazard, state?.step]);

  const onPoint = useCallback((p: [number, number]) => setRing((r) => [...r, p]), []);

  const clear = () => {
    setRing([]);
    setDrawing(false);
    setNote("");
    setError("");
  };

  if (!state) return <main>{error ? <p role="alert">{error}</p> : <p>Loading the map…</p>}</main>;

  const gauge = state.gauges.find((g) => g.id === gaugeId) ?? state.gauges[0];
  const plot = chart(gauge, 300, 120);
  const alerts = attention(state);

  return (
    <main>
      <header>
        <div>
          <h1>Storm warning impact map</h1>
          <p>Draw a flood or thunderstorm warning and see who is inside it before it goes out. All data is invented.</p>
        </div>
        <div className="actions">
          <strong className="clock">{state.time}</strong>
          <button className="primary" disabled={busy || state.step >= state.last_step}
            onClick={() => run(async () => setState(await api<State>("/api/feed/next", {})))}>
            Receive next readings
          </button>
          <button disabled={busy}
            onClick={() => run(async () => { setState(await api<State>("/api/reset", {})); clear(); })}>
            Reset sample data
          </button>
        </div>
      </header>

      <div className={alerts.length ? "banner warn" : "banner"} role="status">
        {alerts.length ? alerts.map((a) => <div key={a}>{a}</div>) : "No unwarned hazard in the latest readings."}
      </div>

      <div className="split">
        <section aria-label="Map">
          <MapView state={state} draft={ring} drawing={drawing} onPoint={onPoint} onGauge={setGaugeId} />
          <p className="legend">
            <i className="dot normal" /> gauge normal <i className="dot action" /> action stage <i className="dot flood" /> flood stage
            <i className="dot site" /> school, hospital or other site <i className="dot cell" /> storm cell
          </p>
        </section>

        <section className="card" aria-label="New warning">
          <h2>New warning</h2>
          <div className="row">
            {(Object.keys(HAZARD) as Hazard[]).map((h) => (
              <label key={h}>
                <input type="radio" name="hazard" checked={hazard === h} onChange={() => { setHazard(h); clear(); }} />
                {HAZARD[h]}
              </label>
            ))}
          </div>
          <div className="row">
            <button disabled={busy}
              onClick={() => run(async () => {
                const s = await api<{ ring: Ring | null; why: string }>(`/api/suggest?hazard=${hazard}`);
                setDrawing(false);
                setRing(s.ring ?? []);
                setNote(s.why);
              })}>
              Suggest area
            </button>
            <button aria-pressed={drawing} onClick={() => { if (!drawing) clear(); setDrawing(!drawing); }}>
              {drawing ? "Finish drawing" : "Draw area"}
            </button>
            <button disabled={!ring.length} onClick={clear}>Clear</button>
          </div>
          {drawing && <p className="note">Click the map to place corners, in order. {ring.length} placed.</p>}
          {note && <p className="note">{note}</p>}
          {error && <p className="error" role="alert">{error}</p>}
          {impact ? (
            <>
              <dl className="stats">
                <div><dt>People (estimate)</dt><dd>{impact.people.toLocaleString("en-US")}</dd></div>
                <div><dt>Listed sites</dt><dd>{impact.sites.length}</dd></div>
                <div><dt>Area, km²</dt><dd>{impact.km2.toLocaleString("en-US")}</dd></div>
              </dl>
              <div className="scroll">
                <table>
                  <caption>Sites inside the area</caption>
                  <thead><tr><th>Site</th><th>Type</th>{hazard === "storm" && <th>Storm arrives</th>}</tr></thead>
                  <tbody>
                    {impact.sites.map((s) => (
                      <tr key={s.name}>
                        <td>{s.name}</td><td>{s.kind}</td>{hazard === "storm" && <td>about {s.arrives_min} min</td>}
                      </tr>
                    ))}
                    {!impact.sites.length && <tr><td colSpan={3}>No listed site is inside.</td></tr>}
                  </tbody>
                </table>
              </div>
              <div className="scroll">
                <table>
                  <caption>Counties touched</caption>
                  <thead><tr><th>County</th><th>Share of county</th><th>People (estimate)</th></tr></thead>
                  <tbody>
                    {impact.counties.map((c) => (
                      <tr key={c.name}><td>{c.name}</td><td>{Math.round(c.share * 100)}%</td><td>{c.people.toLocaleString("en-US")}</td></tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <p className="note">People are estimated from each county's population, spread evenly over its area.</p>
              <div className="row">
                <label>Lasts
                  <select value={minutes} onChange={(e) => setMinutes(Number(e.target.value))}>
                    {[30, 45, 60, 120].map((m) => <option key={m} value={m}>{m} minutes</option>)}
                  </select>
                </label>
                <button className="primary" disabled={busy}
                  onClick={() => run(async () => {
                    setState(await api<State>("/api/warnings", { hazard, ring, minutes }));
                    clear();
                  })}>
                  Issue warning
                </button>
              </div>
            </>
          ) : (
            !drawing && <p className="note">Press Suggest area or Draw area to see who would be affected.</p>
          )}
        </section>
      </div>

      <section className="card">
        <h2>Warnings</h2>
        <p className="note">Active warnings are also published as <a href="/api/warnings.geojson">GeoJSON</a> for other map tools.</p>
        <div className="scroll">
          <table>
            <thead><tr><th>No.</th><th>Hazard</th><th>Issued</th><th>Expires</th><th>Status</th><th>People</th><th>Sites</th><th>Counties</th><th></th></tr></thead>
            <tbody>
              {state.warnings.map((w) => (
                <tr key={w.id}>
                  <td>{w.id}</td><td>{HAZARD[w.hazard]}</td><td>{w.issued}</td><td>{w.expires}</td>
                  <td><span className={`tag ${w.status}`}>{w.status}</span></td>
                  <td>{w.people.toLocaleString("en-US")}</td><td>{w.sites}</td><td>{w.counties.join(", ")}</td>
                  <td>
                    {w.status === "active" && (
                      <button disabled={busy}
                        onClick={() => run(async () => setState(await api<State>(`/api/warnings/${w.id}/cancel`, {})))}>
                        Cancel
                      </button>
                    )}
                  </td>
                </tr>
              ))}
              {!state.warnings.length && <tr><td colSpan={9}>None issued yet.</td></tr>}
            </tbody>
          </table>
        </div>
      </section>

      <div className="split">
        <section className="card">
          <h2>River gauges</h2>
          <div className="scroll">
            <table>
              <thead><tr><th>Gauge</th><th>Stage, ft</th><th>Flood stage</th><th>Change in 1 hour</th><th>Status</th></tr></thead>
              <tbody>
                {state.gauges.map((g) => (
                  <tr key={g.id} className={g.id === gauge.id ? "selected" : ""}>
                    <td><button className="link" onClick={() => setGaugeId(g.id)}>{g.name}</button></td>
                    <td>{g.stage.toFixed(1)}</td><td>{g.flood_ft}</td>
                    <td>{rise(g) > 0 ? "+" : ""}{rise(g).toFixed(1)}</td>
                    <td><span className={`tag ${g.status}`}>{g.status}</span></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
        <section className="card">
          <h2>{gauge.name}</h2>
          <svg className="chart" viewBox="-4 -4 308 128" role="img" aria-label={`Water level, now ${gauge.stage} ft, flood stage ${gauge.flood_ft} ft`}>
            <line x1="0" x2="300" y1={plot.floodY} y2={plot.floodY} className="floodline" />
            <line x1="0" x2="300" y1={plot.actionY} y2={plot.actionY} className="actionline" />
            <polyline points={plot.line} className="water" />
          </svg>
          <p className="note">
            {gauge.series[0].time} to {state.time}. Blue: water level ({plot.min} to {plot.max} ft).
            Red line: flood stage {gauge.flood_ft} ft. Amber line: action stage {gauge.action_ft} ft.
            Rain in the last 15 minutes: {gauge.series[gauge.series.length - 1].rain} in.
          </p>
        </section>
      </div>

      <section className="card">
        <h2>Messages the feed rejected</h2>
        <div className="scroll">
          <table>
            <thead><tr><th>Received</th><th>Source</th><th>Reason</th></tr></thead>
            <tbody>
              {state.rejected.map((r, i) => <tr key={i}><td>{r.time}</td><td>{r.source}</td><td>{r.reason}</td></tr>)}
              {!state.rejected.length && <tr><td colSpan={3}>None so far.</td></tr>}
            </tbody>
          </table>
        </div>
      </section>
    </main>
  );
}
