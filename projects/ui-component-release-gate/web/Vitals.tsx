import { useEffect, useRef, useState } from "react";
import { onCLS, onINP, onLCP, onTTFB, type Metric as WV } from "web-vitals";
import { Button } from "./ds";
import { getSpans, record, subscribe, tracedFetch, type Span } from "./trace";

type Variant = "baseline" | "regressed";
interface Row {
  route: string;
  variant: string;
  metric: "LCP" | "CLS" | "INP" | "TTFB";
  samples: number;
  p75: number;
  status: "pass" | "fail";
}
const GOOD = { LCP: 2500, CLS: 0.1, INP: 200, TTFB: 800 } as const;

function beacon(route: string, metric: string, value: number, variant: Variant) {
  void fetch("/api/rum", {
    method: "POST",
    keepalive: true,
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ route, metric, value, variant }),
  });
}

function burn(ms: number) {
  const end = performance.now() + ms;
  while (performance.now() < end) {
    /* blocks the main thread on purpose */
  }
}

function useSpans() {
  const [spans, setSpans] = useState<Span[]>(getSpans());
  useEffect(() => subscribe(() => setSpans(getSpans())), []);
  return spans;
}

export function Vitals() {
  const [page, setPage] = useState<Record<string, number>>({});
  const [rows, setRows] = useState<Row[]>([]);
  const [variant, setVariant] = useState<Variant | null>(null);
  const [lastRun, setLastRun] = useState("");
  const spans = useSpans();
  const clsRef = useRef(0);
  const inpRef = useRef(0);

  const refresh = async () => {
    const r = await tracedFetch("fetch:/api/rum/summary", "/api/rum/summary");
    setRows((await r.json()).rows);
  };

  useEffect(() => {
    const seen = (m: WV) => {
      setPage((p) => ({ ...p, [m.name]: m.value }));
      beacon("page", m.name, m.value, "baseline");
    };
    onLCP(seen);
    onCLS(seen);
    onINP(seen);
    onTTFB(seen);
    void refresh();
  }, []);

  useEffect(() => {
    if (typeof PerformanceObserver === "undefined") return;
    const supported = PerformanceObserver.supportedEntryTypes ?? [];
    const ls = supported.includes("layout-shift")
      ? new PerformanceObserver((l) => {
          for (const e of l.getEntries() as (PerformanceEntry & {
            value: number;
            hadRecentInput: boolean;
          })[])
            if (!e.hadRecentInput) clsRef.current += e.value;
        })
      : null;
    const ev = supported.includes("event")
      ? new PerformanceObserver((l) => {
          for (const e of l.getEntries())
            if (e.name === "click") inpRef.current = Math.max(inpRef.current, e.duration);
        })
      : null;
    ls?.observe({ type: "layout-shift", buffered: false });
    ev?.observe({
      type: "event",
      durationThreshold: 16,
      buffered: false,
    } as PerformanceObserverInit);
    return () => {
      ls?.disconnect();
      ev?.disconnect();
    };
  }, []);

  const run = (v: Variant) => {
    const t = performance.now();
    clsRef.current = 0;
    inpRef.current = 0;
    setVariant(null);
    if (v === "regressed") burn(320);
    setTimeout(() => setVariant(v), 0);
    setTimeout(async () => {
      beacon("checkout-form", "CLS", clsRef.current, v);
      beacon("checkout-form", "INP", inpRef.current, v);
      record(`lab:${v}`, t, performance.now() - t);
      setLastRun(
        `${v}: CLS ${clsRef.current.toFixed(3)}, click response ${Math.round(inpRef.current)} ms`,
      );
      await refresh();
    }, 1400);
  };

  const reset = async () => {
    await fetch("/api/rum/reset", { method: "POST" });
    await refresh();
  };

  return (
    <div>
      <section aria-labelledby="h-page">
        <h2 id="h-page">Your page load, measured by the web-vitals library</h2>
        <table>
          <thead>
            <tr>
              <th scope="col">Metric</th>
              <th scope="col">This session</th>
              <th scope="col">Budget</th>
            </tr>
          </thead>
          <tbody>
            {(Object.keys(GOOD) as (keyof typeof GOOD)[]).map((m) => (
              <tr key={m}>
                <th scope="row">{m}</th>
                <td>
                  {page[m] === undefined
                    ? "waiting (needs a click or tab switch)"
                    : m === "CLS"
                      ? page[m].toFixed(3)
                      : `${Math.round(page[m])} ms`}
                </td>
                <td>{m === "CLS" ? "0.1" : `${GOOD[m]} ms`}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="note">
          Values are sent to this server as they are measured, so the table below is built from real
          visitors, not a fixture.
        </p>
      </section>

      <section aria-labelledby="h-lab">
        <h2 id="h-lab">Regression lab: a checkout form, shipped two ways</h2>
        <p className="note">
          The regressed build blocks the main thread on click and inserts a banner above the form
          without reserving space. The baseline build does neither. Run each one and compare.
        </p>
        <div className="row">
          <Button variant="secondary" onClick={() => run("baseline")}>
            Run baseline build
          </Button>
          <Button variant="danger" onClick={() => run("regressed")}>
            Run regressed build
          </Button>
          <Button variant="secondary" onClick={reset}>
            Clear collected data
          </Button>
        </div>
        <div style={{ minHeight: 1100 }} aria-live="polite">
          {variant === "baseline" && <Lab reserve />}
          {variant === "regressed" && <Lab reserve={false} />}
          {lastRun && <p>Last run: {lastRun}</p>}
        </div>
      </section>

      <section aria-labelledby="h-rum">
        <h2 id="h-rum">Collected p75 against the budget</h2>
        {rows.length === 0 ? (
          <p>Nothing collected yet.</p>
        ) : (
          <table>
            <thead>
              <tr>
                <th scope="col">Route</th>
                <th scope="col">Build</th>
                <th scope="col">Metric</th>
                <th scope="col">Samples</th>
                <th scope="col">p75</th>
                <th scope="col">Gate</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={`${r.route}${r.variant}${r.metric}`}>
                  <td>{r.route}</td>
                  <td>{r.variant}</td>
                  <td>{r.metric}</td>
                  <td>{r.samples}</td>
                  <td>{r.metric === "CLS" ? r.p75.toFixed(3) : `${Math.round(r.p75)} ms`}</td>
                  <td className={r.status}>
                    {r.status === "pass" ? "within budget" : "regression"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>

      <section aria-labelledby="h-trace">
        <h2 id="h-trace">Trace spans from this tab</h2>
        <table>
          <thead>
            <tr>
              <th scope="col">Span</th>
              <th scope="col">Start (ms)</th>
              <th scope="col">Duration (ms)</th>
              <th scope="col">Server-Timing</th>
            </tr>
          </thead>
          <tbody>
            {spans.slice(0, 8).map((s, i) => (
              <tr key={i}>
                <td>{s.name}</td>
                <td>{s.startMs}</td>
                <td>{s.durMs}</td>
                <td>{s.server ?? ""}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="note">
          Spans are also written with performance.measure, so they show up in the browser
          performance panel.
        </p>
      </section>
    </div>
  );
}

function Lab({ reserve }: { reserve: boolean }) {
  const [banner, setBanner] = useState(0);
  useEffect(() => {
    const a = setTimeout(() => setBanner(1), 300);
    const b = setTimeout(() => setBanner(2), 800);
    return () => {
      clearTimeout(a);
      clearTimeout(b);
    };
  }, []);
  return (
    <div>
      <div style={reserve ? { minHeight: 760 } : undefined}>
        {banner >= 1 && (
          <div className="shifter">Shipping notice: delivery times have changed.</div>
        )}
        {banner >= 2 && <div className="shifter">Offer: add roadside cover to this quote.</div>}
      </div>
      <div style={{ minHeight: 300, background: "#f1f5f9", padding: 12 }}>
        <p>Card ending 4242 · Total $182.40</p>
        <p>Deliver to: 12 Harbour Street, Unit 4</p>
        <p>Policy start: 1 January</p>
        <p>Payment schedule: monthly</p>
        <p>Review and confirm below.</p>
      </div>
    </div>
  );
}
