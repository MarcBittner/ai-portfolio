import { useCallback, useEffect, useRef, useState } from "react";
import { call, Refused } from "./api";
import { Order } from "./Order";
import { OwnFiles } from "./OwnFiles";
import { Owners } from "./Owners";
import { Scope } from "./Scope";
import type { Answer, Desk, Files, Plan, Terms } from "./types";
import { Verdict } from "./Verdict";
import { many } from "./view";

const TABS = [{ id: "plan", name: "Plan" }, { id: "order", name: "Order" }, { id: "owners", name: "Owners" }, { id: "scope", name: "Scope" }, { id: "files", name: "Files" }];
const KEY = "warehouse-switch-off-planner";
const FUNNEL = "mart.web_funnel";

function saved(): Desk | null {
  try {
    const d = JSON.parse(localStorage.getItem(KEY) ?? "null") as Desk | null;
    return d?.files?.tables && d.files.jobs && d.files.log && d.terms?.owners ? d : null;
  } catch { return null; }
}
function keep(d: Desk | null): boolean {
  try { if (d) localStorage.setItem(KEY, JSON.stringify(d)); else localStorage.removeItem(KEY); return true; } catch { return false; }
}
const wide = window.innerWidth > 760;
const tabNow = () => TABS.find((t) => `#${t.id}` === location.hash)?.id ?? "plan";

export function App() {
  const [desk, setDesk] = useState<Desk | null>(null);
  const [plan, setPlan] = useState<Plan | null>(null);
  const [past, setPast] = useState<Desk[]>([]);
  const [tab, setTab] = useState(tabNow);
  const [picked, setPicked] = useState("mart.year_end_accruals");
  const [asked, setAsked] = useState("");
  const [problems, setProblems] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState("");
  const [sampleFiles, setSampleFiles] = useState<Files | null>(null);
  const turn = useRef(0);
  const wanted = useRef<Desk | null>(null);
  const shown = useRef<Desk | null>(null);
  const failed = useRef(0);

  const show = useCallback(async (next: Desk, before: Desk | null): Promise<boolean> => {
    const mine = ++turn.current;
    wanted.current = next;
    setBusy(true);
    try {
      const p = await call<Plan>("/api/plan", next);
      if (mine !== turn.current) return false;
      shown.current = next;
      setPlan(p); setDesk(next); setProblems([]);
      setNote(keep(next) ? "" : "These files are too big for this browser to remember. The plan works, but will be gone when you close the page.");
      if (before) setPast((s) => [...s.slice(-29), before]);
      return true;
    } catch (e) {
      if (mine !== turn.current) return false;
      wanted.current = shown.current ?? next;
      failed.current = (e as Refused).status;
      setProblems((e as Refused).lines ?? [String(e)]);
      return false;
    } finally { if (mine === turn.current) setBusy(false); }
  }, []);

  const start = useCallback(async () => {
    setProblems([]);
    try {
      const s = await call<Desk>("/api/sample");
      setSampleFiles(s.files);
      const old = saved();
      if (old && (await show(old, null))) return;
      // Only files the server refuses give way to the sample; after a busy or silent server they are tried again.
      if (old && failed.current !== 422) return;
      await show(s, null);
    } catch (e) { setProblems((e as Refused).lines); }
  }, [show]);

  useEffect(() => { void start(); }, [start]);
  useEffect(() => {
    const go = () => { setTab(tabNow()); setProblems([]); window.scrollTo(0, 0); };
    addEventListener("hashchange", go);
    return () => removeEventListener("hashchange", go);
  }, []);

  if (!desk || !plan) return (
    <main className="alone"><h1>Warehouse switch-off planner</h1>
      {problems.length ? <><p className="alarm">{problems.join(" ")}</p><button className="main" onClick={() => void start()}>Try again</button></> : <p>Reading the old warehouse…</p>}</main>);

  // Two quick clicks must build on each other, not on the last answer that came back.
  const latest = () => wanted.current ?? desk;
  const terms = (t: Partial<Terms>) => { const d = latest(); return show({ ...d, terms: { ...d.terms, ...t } }, desk); };
  const answer = (table: string, a: Answer | null) => {
    const owners = { ...latest().terms.owners };
    if (a) owners[table] = a; else delete owners[table];
    return terms({ owners });
  };
  const go = (id: string) => { location.hash = id; };
  const onPlan = () => { if (tab !== "plan") go("plan"); };
  const undo = async () => { const last = past[past.length - 1]; if (last && (await show(last, null))) setPast((s) => s.slice(0, -1)); };
  const reset = async () => {
    try {
      const s = await call<Desk>("/api/sample");
      keep(null);
      setSampleFiles(s.files); setPicked("mart.year_end_accruals"); setAsked("");
      if (await show(s, null)) { setPast([]); go("plan"); }
    } catch (e) { setProblems((e as Refused).lines); }
  };
  const useFiles = async (files: Files) => {
    if (await show({ files, terms: { ...desk.terms, months: 0, stopped: [], owners: {} } }, desk)) { setPicked(""); setAsked(""); go("plan"); }
  };
  const own = sampleFiles !== null && (["tables", "jobs", "log"] as const).some((k) => desk.files[k] !== sampleFiles[k]);
  const t = desk.terms;
  const steps = [
    { do: "Trust only 3 months of log", hint: "Finance's year-end tables fall out of the plan.", on: t.months === 3, run: () => { onPlan(); setPicked("mart.year_end_accruals"); void terms({ months: 3 }); } },
    { do: "Trust the whole log again", hint: "They come back.", on: false, run: () => { onPlan(); setPicked("mart.year_end_accruals"); void terms({ months: 0 }); } },
    { do: "Web team: keep the funnel", hint: "Two big tables return with it, and the date slips.", on: t.owners[FUNNEL] === "keep", run: () => { onPlan(); setPicked(FUNNEL); void answer(FUNNEL, "keep"); } },
    { do: "Add a third engineer", hint: "Back in time.", on: t.engineers === 3, run: () => { onPlan(); void terms({ engineers: 3 }); } },
    { do: "Open the scope sheet", hint: "What to hand over, and what is still open.", on: false, run: () => go("scope") },
  ];
  return (
    <div className="shell">
      <header>
        <h1>Warehouse switch-off planner</h1>
        <nav aria-label="Screens">{TABS.map((s) => <a key={s.id} href={`#${s.id}`} aria-current={tab === s.id ? "page" : undefined}>{s.name}{s.id === "owners" && plan.waiting.length > 0 && <b>{plan.waiting.length}</b>}</a>)}</nav>
        <div className="tools"><button disabled={!past.length || busy} onClick={() => void undo()}>Undo</button><button disabled={busy} onClick={() => void reset()}>Reset sample data</button></div>
        <p className="muted">{own ? "Your own files. They are not stored on the server. Reset brings the sample back." : "Invented data: a building supplies distributor and its 46-table warehouse."}</p>
        {!own && (wide || tab === "plan") && <details className="walk" open={wide}><summary>Try it in five clicks</summary><ol>{steps.map((s) => <li key={s.do}><button aria-pressed={s.on} disabled={busy} onClick={() => { s.run(); if (!wide) document.querySelector("main")?.scrollIntoView(); }}>{s.do}</button><span>{s.hint}</span></li>)}</ol></details>}
      </header>
      <main aria-busy={busy}>
        {tab === "plan" && <p className="ask">For the architect who has to scope a move to a new data platform: can the old warehouse be switched off before its license renews, and which tables really have to move? The answer comes from its own SQL and {many(plan.log_months.length, "month")} of query log.{!own && <> Start with <strong>Try it in five clicks</strong>.</>}</p>}
        {note && <p className="alarm">{note}</p>}
        {problems.length > 0 && tab !== "files" && <div className="alarm" role="alert"><strong>The plan was not changed.</strong> {problems.join(" ")}</div>}
        {tab === "plan" && <Verdict plan={plan} terms={t} picked={picked} onPick={setPicked} onTerms={(x) => void terms(x)} onAnswer={(n, a) => void answer(n, a)} onAsk={(n) => { setAsked(n); go("owners"); }} />}
        {tab === "order" && <Order busy={busy} plan={plan} terms={t} onTerms={(x) => void terms(x)} />}
        {tab === "owners" && <Owners desk={desk} plan={plan} asked={asked} onAsked={setAsked} onAnswer={(n, a) => void answer(n, a)} />}
        {tab === "scope" && <Scope plan={plan} terms={t} />}
        {tab === "files" && <OwnFiles key={desk.files === sampleFiles ? "sample" : "own"} files={desk.files} problems={problems} busy={busy} onUse={(f) => void useFiles(f)} />}
      </main>
    </div>
  );
}
