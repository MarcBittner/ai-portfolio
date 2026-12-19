import { useCallback, useEffect, useMemo, useState } from "react";
import { ok } from "./api";
import { AppCtx, Nav, Tab } from "./ctx";
import type { Boot, Detail, Summary } from "./types";
import { Btn } from "./ui";
import ApiView from "./views/ApiView";
import Cases from "./views/Cases";
import Engineering from "./views/Engineering";
import Workflow from "./views/Workflow";

interface WalkStep { id: string; title: string; body: string; go: Partial<Nav> }
const WALK: WalkStep[] = [
  { id: "w1", title: "Find the number that does not add up", body: "Redwood Auto Parts uploaded statements where current assets do not tie. Open its Spread.", go: { tab: "cases", caseId: "redwood-auto", sub: "spread" } },
  { id: "w2", title: "Apply the suggested fix", body: "Code found a swapped pair of digits that closes the gap exactly. Apply it and watch the case re-run.", go: { tab: "cases", caseId: "redwood-auto", sub: "spread" } },
  { id: "w3", title: "Clear a screening hold with a recorded reason", body: "Lumen Freight has an owner who resembles a list entry. Record a disposition; the hold lifts and the audit trail keeps why.", go: { tab: "cases", caseId: "lumen-freight", sub: "overview" } },
  { id: "w4", title: "Settle a large unlabelled line", body: "Bluewater Marine has a lease line the rules will not guess. Take the suggestion and see the leverage numbers update.", go: { tab: "cases", caseId: "bluewater-marine", sub: "spread" } },
  { id: "w5", title: "Change the customer's workflow and replay", body: "Switch to the fintech workflow (statements not spread, looser limits) and replay all six cases to see which decisions change.", go: { tab: "workflow" } },
  { id: "w6", title: "Call the public API, then break the receiver", body: "Post a new applicant with an Idempotency-Key, replay it, then make the webhook receiver flaky and watch signed retries.", go: { tab: "api" } },
  { id: "w7", title: "Break a vendor, then run the eval gate", body: "Make screening time out: cases fail closed and the breaker opens. Then run the labelled eval that gates a release.", go: { tab: "eng" } },
];

export default function App() {
  const [boot, setBoot] = useState<Boot | null>(null);
  const [cases, setCases] = useState<Summary[]>([]);
  const [detail, setDetail] = useState<Detail | null>(null);
  const [nav, setNav] = useState<Nav>({ tab: "cases", caseId: "redwood-auto", sub: "overview" });
  const [done, setDone] = useState<Record<string, boolean>>({});
  const [busy, setBusy] = useState("");
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");
  const [guideOpen, setGuideOpen] = useState(true);

  const mark = useCallback((id: string) => setDone((d) => (d[id] ? d : { ...d, [id]: true })), []);
  const toast = useCallback((s: string) => { setMsg(s); window.setTimeout(() => setMsg((m) => (m === s ? "" : m)), 4500); }, []);
  const go = useCallback((n: Partial<Nav>) => setNav((cur) => ({ ...cur, ...n })), []);

  const reload = useCallback(async (id?: string) => {
    const cid = id ?? nav.caseId;
    const [list, d] = await Promise.all([ok<Summary[]>("GET", "/cases"), ok<Detail>("GET", `/cases/${cid}`)]);
    setCases(list);
    setDetail(d);
  }, [nav.caseId]);

  useEffect(() => {
    ok<Boot>("GET", "/bootstrap").then((b) => { setBoot(b); setCases(b.cases); }).catch((e) => setErr(String(e)));
  }, []);

  useEffect(() => {
    if (!boot) return;
    ok<Detail>("GET", `/cases/${nav.caseId}`).then(setDetail).catch((e) => setErr(String(e)));
  }, [boot, nav.caseId]);

  useEffect(() => { if (nav.tab === "cases" && nav.caseId === "redwood-auto" && nav.sub === "spread") mark("w1"); }, [nav, mark]);

  const nextStep = WALK.find((w) => !done[w.id]);
  const doneCount = WALK.filter((w) => done[w.id]).length;
  const ctx = useMemo(() => (boot ? { boot, cases, detail, nav, go, reload, setDetail, setCases, setBoot, mark, busy, setBusy, toast } : null), [boot, cases, detail, nav, go, reload, mark, busy, toast]);

  if (err) return <main className="boot"><h1>The demo could not start</h1><p>{err}</p></main>;
  if (!boot || !ctx) return <main className="boot"><div className="spin" aria-hidden /><p>Opening a private workspace with six synthetic applicants...</p></main>;

  const tabs: [Tab, string][] = [["cases", "Cases"], ["workflow", "Workflow"], ["api", "API and webhooks"], ["eng", "Engineering"]];
  return (
    <AppCtx.Provider value={ctx}>
      <header className="top">
        <div className="brand"><span className="mark" aria-hidden>K</span><div><b>KYB spreading desk</b><small>synthetic demo · six invented applicants</small></div></div>
        <nav className="main-tabs" aria-label="Sections">
          {tabs.map(([k, t]) => <button key={k} className={nav.tab === k ? "on" : ""} onClick={() => go({ tab: k })}>{t}</button>)}
        </nav>
        <label className="tenant">Customer workflow
          <select value={boot.tenant} onChange={async (e) => {
            await ok("PUT", "/workflow", { tenant: e.target.value });
            setBoot({ ...boot, tenant: e.target.value });
            toast(`Workflow is now ${boot.tenants[e.target.value].name}. Press Replay on the Workflow tab to re-run the cases.`);
          }}>
            {Object.entries(boot.tenants).map(([k, t]) => <option key={k} value={k}>{t.name}</option>)}
          </select>
        </label>
      </header>

      <section className="intro" aria-label="What this is">
        <div className="intro-main">
          <h1>A back-office desk that onboards a business and reads its financial statements, with a source line behind every number.</h1>
          <p>
            A business applies. The workflow checks the entity, its owners and the watch lists, then <b>spreads</b> three years of statements into one standard layout.
            The model drafts; <b>code decides</b> the totals, the policy checks and the recommendation; an analyst reviews what code will not guess.
            Every decision is traced, timed and audited. All businesses, people and numbers are synthetic.
          </p>
          <ul className="fit">
            <li><b>KYB workflows you can customise</b><span>two customers, two workflows, replay shows what changes</span></li>
            <li><b>Financial spreading</b><span>citations, tie-outs, a suggested fix for a keying error</span></li>
            <li><b>Public API and integrations</b><span>idempotent create, signed webhooks, vendor timeouts that fail closed</span></li>
            <li><b>Observability and evaluation</b><span>spans, p50/p95 from SQL, a labelled eval that gates a release</span></li>
          </ul>
        </div>
        <aside className="walk" aria-label="Guided walk">
          <div className="walk-h"><b>Guided walk</b><span>{doneCount} of {WALK.length} done</span><button className="link" onClick={() => setGuideOpen(!guideOpen)}>{guideOpen ? "hide" : "show"}</button></div>
          {guideOpen && (
            <ol>
              {WALK.map((w) => (
                <li key={w.id} className={done[w.id] ? "done" : w === nextStep ? "next" : ""}>
                  <span className="n" aria-hidden>{done[w.id] ? "✓" : WALK.indexOf(w) + 1}</span>
                  <div><b>{w.title}</b>{w === nextStep && <p>{w.body}</p>}</div>
                  {w === nextStep && <Btn kind="primary sm" onClick={() => go(w.go)} testid={`walk-${w.id}`}>Take me there</Btn>}
                </li>
              ))}
            </ol>
          )}
        </aside>
      </section>

      <main className="page">
        {nav.tab === "cases" && <Cases />}
        {nav.tab === "workflow" && <Workflow />}
        {nav.tab === "api" && <ApiView />}
        {nav.tab === "eng" && <Engineering />}
      </main>
      {msg && <div className="toast" role="status">{msg}</div>}
      <footer className="foot">
        Independent portfolio demo built for Accend; not affiliated with Accend and not their product. Every business, person, account and number here is synthetic.
        <span> · <a href="/docs" target="_blank" rel="noreferrer">OpenAPI docs</a></span>
      </footer>
    </AppCtx.Provider>
  );
}
