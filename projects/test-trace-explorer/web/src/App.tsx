import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { dataset, SETS, type Run, type SetId } from "./data";
import { derive } from "./expr";
import { COLORS, Plot, type Series } from "./Plot";
import { differences, formatTime, oddOneOut, valueAt, type Channel } from "./signal";
import { TOUR } from "./tour";
import { clamp, decodeView, encodeView, zoom, type Derived, type View } from "./view";

export function fresh(set: SetId): View {
  const d = dataset(set);
  return { set, run: 0, compare: false, align: d.runs[0].marks[1]?.label ?? "", panels: d.panels, derived: [], t0: 0, t1: d.end };
}

function withDerived(run: Run, derived: Derived[]): Channel[] {
  const out = [...run.channels];
  for (const d of derived) {
    try {
      out.push({ id: d.id, name: `${d.id} = ${d.expr}`, ...derive(d.expr, out) });
    } catch {
      /* a shared link may name a channel this data lacks; the panel then says it is missing */
    }
  }
  return out;
}

export function App() {
  const [view, setView] = useState<View>(() => decodeView(location.hash) ?? fresh("firing"));
  const [cursor, setCursor] = useState<number | null>(null);
  const [drawn, setDrawn] = useState<number[]>([]);
  const [formula, setFormula] = useState("p_inlet - p_chamber");
  const [problem, setProblem] = useState("");
  const [copied, setCopied] = useState("");
  const [step, setStep] = useState<number | null>(null);
  const plots = useRef<HTMLDivElement>(null);

  const data = dataset(view.set);
  const run = data.runs[view.run] ?? data.runs[0];
  const other = data.runs.length > 1 ? data.runs[1 - view.run] ?? data.runs[1] : null;
  const channels = useMemo(() => withDerived(run, view.derived), [run, view.derived]);
  const otherChannels = useMemo(() => (other && view.compare ? withDerived(other, view.derived) : []), [other, view.compare, view.derived]);
  const mark = (r: Run) => r.marks.find((m) => m.label === view.align)?.t ?? 0;
  const shift = other && view.compare ? mark(run) - mark(other) : 0;
  const diffs = useMemo(() => (other && view.compare ? differences(run.channels, other.channels, shift) : []), [run, other, view.compare, shift]);
  const odd = useMemo(() => (view.set === "array" ? oddOneOut(run.channels) : null), [view.set, run]);

  const panels: Series[][] = useMemo(
    () =>
      view.panels.map((ids) =>
        ids[0] === "*"
          ? [...run.channels.map((c): Series => ({ channel: c, color: "#6ee7ff", shift: 0, thin: true })), ...(odd ? [{ channel: odd.channel, color: "#ffb454", shift: 0 }] : [])]
          : ids.flatMap((id, i) => {
              const c = channels.find((x) => x.id === id), o = otherChannels.find((x) => x.id === id);
              if (!c) return [];
              const color = COLORS[i % COLORS.length];
              return [{ channel: c, color, shift: 0 }, ...(o ? [{ channel: o, color: "#8b98ad", shift, dashed: true }] : [])];
            }),
      ),
    [view.panels, channels, otherChannels, shift, run, odd],
  );

  const span = view.t1 - view.t0;
  const minSpan = Math.min(...channels.map((c) => c.dt)) * 10;
  const patch = useCallback((p: Partial<View>) => setView((v) => ({ ...v, ...p })), []);
  const show = useCallback((t0: number, t1: number) => {
    const mid = (t0 + t1) / 2, s = Math.max(minSpan, t1 - t0);
    const [a, b] = clamp(mid - s / 2, mid + s / 2, data.end);
    patch({ t0: a, t1: b });
  }, [minSpan, data.end, patch]);
  const jump = (t: number, width = span) => {
    show(t - Math.min(width, data.end / 4) / 2, t + Math.min(width, data.end / 4) / 2);
    setCursor(t);
  };

  useEffect(() => {
    history.replaceState(null, "", "#" + encodeView(view));
    setCopied("");
  }, [view]);

  const load = (set: SetId) => {
    setView(fresh(set));
    setCursor(null);
    setProblem("");
    setDrawn([]);
  };

  const addDerived = (expr: string) => {
    try {
      derive(expr, channels);
    } catch (e) {
      setProblem((e as Error).message);
      return;
    }
    setProblem("");
    setView((v) => {
      if (v.derived.some((d) => d.expr === expr)) return v;
      if (v.derived.length >= 8 || v.panels.length >= 8) {
        setProblem("Eight derived channels and eight plots at most. Remove a plot first.");
        return v;
      }
      const id = `d${v.derived.length + 1}`;
      return { ...v, derived: [...v.derived, { id, expr }], panels: [...v.panels, [id]] };
    });
  };

  const go = (n: number | null) => {
    setStep(n);
    if (n === null) return;
    const s = TOUR[n];
    const next = s.view();
    setView(next);
    setCursor(s.cursor ?? null);
    setProblem("");
    setDrawn([]);
    setTimeout(() => document.querySelector(s.target)?.scrollIntoView({ behavior: "smooth", block: "start" }), 80);
  };

  const samples = panels.flat().reduce((sum, s) => sum + Math.max(0, Math.min(s.channel.values.length, span / s.channel.dt)), 0);
  const series = panels.reduce((sum, p) => sum + p.length, 0);
  const ms = drawn.slice(0, view.panels.length).reduce((a, b) => a + (b || 0), 0);

  return (
    <main className={step === null ? "" : "touring"}>
      <header>
        <h1>Test trace explorer</h1>
        <p>Look through a test firing, lay it over a good run and find where they part. All data is made up.</p>
        <button className="primary" onClick={() => go(0)}>Start the tour</button>
      </header>

      <section className="card controls">
        <label>
          Data
          <select value={view.set} onChange={(e) => load(e.target.value as SetId)}>
            {SETS.map((s) => (
              <option key={s} value={s}>{{ firing: "Hot fire: 30 s at 1 kHz", pulse: "Pulse capture: 20 µs at 1 ns", history: "Stand history: 3 years, hourly", array: "Strain array: 2,000 channels" }[s]}</option>
            ))}
          </select>
        </label>
        {other && (
          <>
            <label>
              Run
              <select value={view.run} onChange={(e) => patch({ run: Number(e.target.value) })}>
                {data.runs.map((r, i) => <option key={r.id} value={i}>{r.label}</option>)}
              </select>
            </label>
            <label className="check">
              <input type="checkbox" checked={view.compare} onChange={(e) => patch({ compare: e.target.checked })} />
              Lay over {other.label}
            </label>
            {view.compare && (
              <label>
                Line the runs up on
                <select value={view.align} onChange={(e) => patch({ align: e.target.value })}>
                  <option value="">Recording start</option>
                  {run.marks.map((m) => <option key={m.label}>{m.label}</option>)}
                </select>
              </label>
            )}
          </>
        )}
      </section>

      <div className="toolbar" role="toolbar" aria-label="Time range">
        <button onClick={() => show(...zoom(view.t0, view.t1, 0.4, data.end, minSpan))}>Zoom in</button>
        <button onClick={() => show(...zoom(view.t0, view.t1, 2.5, data.end, minSpan))}>Zoom out</button>
        <button aria-label="Earlier" onClick={() => show(view.t0 - span / 3, view.t1 - span / 3)}>◀</button>
        <button aria-label="Later" onClick={() => show(view.t0 + span / 3, view.t1 + span / 3)}>▶</button>
        <button onClick={() => patch({ t0: 0, t1: data.end })}>All</button>
      </div>
      <p className="status" aria-live="polite">
        {formatTime(view.t0, span)} to {formatTime(view.t1, span)} · {series.toLocaleString("en-US")} series, {Math.round(samples).toLocaleString("en-US")} samples in range, drawn in {ms.toFixed(0)} ms
      </p>
      <div className="marks">
        {run.marks.map((m) => <button key={m.label} onClick={() => jump(m.t)}>{m.label}</button>)}
      </div>

      <div id="plots" ref={plots}>
        {view.panels.map((ids, p) => (
          <section className="card plot" key={`${view.set}-${p}-${ids.join()}`}>
            <div className="legend">
              {ids[0] === "*" && odd ? (
                <>
                  <span>2,000 gauges</span>
                  <button className="chip" style={{ borderColor: "#ffb454" }} onClick={() => jump(odd.at, 3)}>Farthest from the rest: {odd.channel.name}. Go there</button>
                </>
              ) : (
                ids.map((id, i) => {
                  const c = channels.find((x) => x.id === id);
                  if (!c) return <span key={id} className="error">{id} is not in this data</span>;
                  const v = cursor === null ? undefined : valueAt(c, cursor);
                  return (
                    <span key={id} className="chip" style={{ borderColor: COLORS[i % COLORS.length] }}>
                      {c.name} {v === undefined ? "" : <b>{Number(v.toPrecision(4))}</b>} <small>{c.unit}</small>
                    </span>
                  );
                })
              )}
              <button className="close" aria-label={`Remove plot ${p + 1}`} onClick={() => patch({ panels: view.panels.filter((_, k) => k !== p) })}>×</button>
            </div>
            <Plot
              series={panels[p]}
              t0={view.t0}
              t1={view.t1}
              marks={run.marks}
              cursor={cursor}
              label={ids.join(", ")}
              onCursor={setCursor}
              onRange={show}
              onDrawn={(t) => setDrawn((d) => Object.assign([...d], { [p]: t }))}
            />
          </section>
        ))}
        <p className="hint">
          {cursor === null ? "Tap a plot to read values. Drag sideways across it to zoom." : `Cursor at ${formatTime(cursor, span)}`}
        </p>
      </div>

      {view.set !== "array" && (
        <div className="row">
          <select
            aria-label="Add a plot"
            value=""
            onChange={(e) => view.panels.length < 8 && patch({ panels: [...view.panels, [e.target.value]] })}
          >
            <option value="" disabled>Add a plot…</option>
            {channels.map((c) => <option key={c.id} value={c.id}>{c.name} ({c.id})</option>)}
          </select>
        </div>
      )}

      {view.set === "firing" && (
        <section className="card" id="derived">
          <h2>Calculate a channel</h2>
          <p>Use channel names with + − * / and abs(x), deriv(x), mavg(x, seconds).</p>
          <form
            className="row"
            onSubmit={(e) => {
              e.preventDefault();
              addDerived(formula);
            }}
          >
            <input aria-label="Formula" value={formula} maxLength={200} onChange={(e) => setFormula(e.target.value)} />
            <button className="primary">Plot it</button>
          </form>
          {problem && <p className="error" role="alert">{problem}</p>}
          <p className="names">{run.channels.map((c) => c.id).join(" · ")}</p>
        </section>
      )}

      {other && (
        <section className="card" id="differs">
          <h2>Where this run parts from the other</h2>
          {!view.compare ? (
            <button onClick={() => patch({ compare: true })}>Compare with {other.label}</button>
          ) : diffs.length === 0 ? (
            <p>No channel leaves the other run by more than 8 % of its span.</p>
          ) : (
            <>
              <p>Earliest first. A channel is listed once it is off by more than 8 % of its span. This is a place to look, not a cause.</p>
              <ul>
                {diffs.map((d) => (
                  <li key={d.id}>
                    <button
                      onClick={() => {
                        if (!view.panels.some((p) => p.includes(d.id)) && view.panels.length < 8) patch({ panels: [[d.id], ...view.panels] });
                        jump(d.first, 2);
                        setTimeout(() => plots.current?.scrollIntoView({ behavior: "smooth" }), 60);
                      }}
                    >
                      <b>{d.name}</b> from {d.first.toFixed(2)} s, up to {Number(d.peak.toPrecision(3))} {d.unit}
                    </button>
                  </li>
                ))}
              </ul>
            </>
          )}
        </section>
      )}

      <section className="card" id="log">
        <h2>Console log, this time range</h2>
        <ul className="log">
          {run.log.filter((l) => l.t >= view.t0 && l.t <= view.t1).map((l) => (
            <li key={l.t + l.text}>
              <button className={l.level} onClick={() => jump(l.t)}>
                <time>{formatTime(l.t, span)}</time> {l.level === "info" ? "" : l.level.toUpperCase() + " "}{l.text}
              </button>
            </li>
          ))}
        </ul>
        {!run.log.some((l) => l.t >= view.t0 && l.t <= view.t1) && <p>No log line in this range.</p>}
      </section>

      <section className="card" id="share">
        <h2>Share this view</h2>
        <p>The address holds the data set, runs, plots, formulas and time range.</p>
        <button
          onClick={() =>
            navigator.clipboard.writeText(location.href).then(
              () => setCopied("Link copied."),
              () => setCopied("Copying was blocked. Copy the address bar instead."),
            )
          }
        >
          Copy link
        </button>{" "}
        <span aria-live="polite">{copied}</span>
      </section>

      <details className="card">
        <summary>Choices made, and what they cost</summary>
        <ul>
          <li><b>Min and max per pixel column</b>, not averages or every n-th sample: a one-sample spike stays visible. The cost is that a thick noisy band hides where most samples sit.</li>
          <li><b>Canvas, not SVG</b>: thousands of series stay drawable. The cost is that hit testing and labels are done by hand.</li>
          <li><b>Time as seconds from the start of the recording</b>: nanosecond captures and multi-year trends share one axis. Absolute timestamps would need whole numbers of nanoseconds.</li>
          <li><b>View in the address, data outside it</b>: a link is small and reopens the same question. It does not freeze the data.</li>
          <li><b>Limits:</b> data is generated in your browser with fixed sample rates. Real telemetry arrives late, with gaps and uneven timestamps, and would be fetched in tiles from a server.</li>
        </ul>
      </details>

      {step !== null && (
        <aside className="tour" role="dialog" aria-label="Guided tour">
          <p><b>{step + 1} of {TOUR.length}. {TOUR[step].title}</b></p>
          <p>{TOUR[step].text}</p>
          <div className="row">
            <button disabled={step === 0} onClick={() => go(step - 1)}>Back</button>
            {step < TOUR.length - 1 ? <button className="primary" onClick={() => go(step + 1)}>Next</button> : <button className="primary" onClick={() => go(null)}>Finish</button>}
            <button onClick={() => go(null)}>Close tour</button>
          </div>
        </aside>
      )}
    </main>
  );
}
