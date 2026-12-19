import { createRoot } from "react-dom/client";
import { useCallback, useEffect, useState } from "react";
import { api } from "./api.ts";
import { Overview } from "./overview.tsx";
import { Ingest } from "./ingest.tsx";
import { Perf } from "./perf.tsx";
import { Reliability } from "./reliability.tsx";
import { Built } from "./built.tsx";

const TABS = [
  { id: "inv", label: "Investigation" },
  { id: "ingest", label: "Ingestion and privacy" },
  { id: "perf", label: "Query speed" },
  { id: "slo", label: "Reliability" },
  { id: "built", label: "How it is built" },
] as const;
type Tab = (typeof TABS)[number]["id"];

const STEPS: { k: string; tab: Tab; text: string }[] = [
  { k: "slice", tab: "inv", text: "On the chart, switch to Signups, iOS Safari only. The all-traffic view hides what this one shows." },
  { k: "fix", tab: "inv", text: "Apply the fix: turn the checkout flag off for iOS Safari only." },
  { k: "recover", tab: "inv", text: "Advance the demo clock 3 hours and watch the incident resolve." },
  { k: "dedupe", tab: "ingest", text: "Send a normal pageview, then send the same event again: one stored, one duplicate." },
  { k: "burst", tab: "ingest", text: "Run the burst test: 30,000 events, 429s, lost responses, and the stored count still matches." },
  { k: "perf", tab: "perf", text: "Run the three queries and compare plans and timings." },
  { k: "slo", tab: "slo", text: "Open Reliability to see the SLO the burst just spent." },
];

function Hero({ go, done }: { go: (t: Tab) => void; done: Record<string, boolean> }) {
  const n = STEPS.filter((s) => done[s.k]).length;
  return (
    <section className="hero" data-t="hero">
      <div className="hero-main">
        <p className="eyebrow">Independent demo for the Databuddy founding engineer role</p>
        <h1>Events in, answers out.</h1>
        <p className="lead">A small, working version of the loop an analytics product runs. A fictional notes app, <b>Lumen Notes</b>, sends cookieless events. They are validated, de-duplicated and rate limited, stored in a sorted warehouse with rollups, compared with each metric's own normal, and when something breaks the system says <b>what changed, who it hits, why, and what to do</b>.</p>
        <ul className="why">
          <li><b>Ingestion and reliability:</b> idempotent batched writes, a limiter, an SLO measured on itself.</li>
          <li><b>Query performance:</b> a sort key, rollups and real query plans, with the SQL on screen.</li>
          <li><b>Privacy:</b> no cookies, no stored IP, ids that rotate daily.</li>
          <li><b>Product to production:</b> schema, API, UI and observability in one small TypeScript codebase.</li>
        </ul>
        <p className="muted small">All data is synthetic and generated in code. Independent portfolio demo built for Databuddy; not affiliated with Databuddy and not their product.</p>
      </div>
      <aside className="walk" data-t="walk">
        <h2>Guided walk <span className="muted">{n} of {STEPS.length}</span></h2>
        <ol>
          {STEPS.map((s) => (
            <li key={s.k} className={done[s.k] ? "done" : ""}>
              <button className="linklike" onClick={() => go(s.tab)}>{s.text}</button>
            </li>
          ))}
        </ol>
        <p className="muted small">Each step opens the right tab. Take it in order; it takes about three minutes.</p>
      </aside>
    </section>
  );
}

function App() {
  const [tab, setTab] = useState<Tab>("inv");
  const [meta, setMeta] = useState<any>(null);
  const [done, setDone] = useState<Record<string, boolean>>({});
  const [msg, setMsg] = useState("");
  const refresh = useCallback(async () => { setMeta((await api("/api/meta")).data); }, []);
  useEffect(() => { refresh(); }, [refresh]);
  const mark = useCallback((k: string) => setDone((d) => (d[k] ? d : { ...d, [k]: true })), []);
  const reset = async () => { await api("/api/sim/reset", {}); setDone({}); await refresh(); setMsg("Demo reset to the start."); setTimeout(() => setMsg(""), 2500); setTab("inv"); };
  if (!meta) return <p className="boot">Loading...</p>;
  return (
    <>
      <header className="top">
        <div className="brand"><span className="logo-dot" aria-hidden="true" /> Ingest Desk <span className="muted">for Lumen Notes (synthetic)</span></div>
        <div className="clock" data-t="clock">
          <span>Demo clock <b>{meta.nowLabel} UTC</b></span>
          <span className="muted small">{meta.events.toLocaleString("en-US")} events, {meta.rollupRows.toLocaleString("en-US")} rollup rows</span>
          <button className="btn small-btn" id="reset" onClick={reset}>Reset demo</button>
        </div>
      </header>
      <main>
        {tab === "inv" && <Hero go={setTab} done={done} />}
        <nav className="tabs" aria-label="Sections">
          {TABS.map((t) => <button key={t.id} id={`tab-${t.id}`} className={tab === t.id ? "tab on" : "tab"} aria-current={tab === t.id} onClick={() => setTab(t.id)}>{t.label}</button>)}
        </nav>
        <p className="muted small shared">Shared sandbox: everyone who opens this link sees the same data. Reset demo restores the start. {msg && <b>{msg}</b>}</p>
        {tab === "inv" && <Overview meta={meta} refresh={refresh} done={done} mark={mark} />}
        {tab === "ingest" && <Ingest mark={mark} refresh={refresh} />}
        {tab === "perf" && <Perf mark={mark} />}
        {tab === "slo" && <Reliability mark={mark} />}
        {tab === "built" && <Built />}
      </main>
      <footer className="foot">Independent portfolio demo built for Databuddy; not affiliated with Databuddy and not their product. Synthetic data only. Source and trade-offs: see the README in the repository.</footer>
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
