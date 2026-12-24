import { useEffect, useRef, useState } from "react";
import After from "./After";
import read from "./api";
import Decide from "./Decide";
import Inputs from "./Inputs";
import type { Assessment, Scenario } from "./types";
import { clock } from "./view";

const KEY = "fail-over-or-hold";
const TABS = { decide: "Decide", after: "After the cutover", inputs: "Services and configurations" };
type Tab = keyof typeof TABS;
const inAddress = () => (location.hash.slice(1) in TABS ? location.hash.slice(1) : "decide") as Tab;

function saved(): Scenario | null {
  try {
    const s = JSON.parse(localStorage.getItem(KEY) ?? "null");
    return Array.isArray(s?.services) && s.services.length && typeof s.east_conf === "string" && typeof s.now === "string" ? s : null;
  } catch {
    return null;
  }
}

export default function App() {
  const [s, setS] = useState<Scenario | null>(saved);
  const [a, setA] = useState<Assessment | null>(null);
  const [tab, setTab] = useState<Tab>(inAddress);
  const [error, setError] = useState("");
  const [news, setNews] = useState("");
  const [busy, setBusy] = useState(false);
  const [retry, setRetry] = useState(0);
  const latest = useRef(s);
  latest.current = s;

  async function reset() {
    try {
      const sample = await read<Scenario>("/api/sample");
      setS(sample);
      setNews("");
      setError("");
      setRetry((n) => n + 1);
    } catch (e) {
      setError((e as Error).message);
    }
  }
  useEffect(() => { if (!s) reset(); }, []);
  useEffect(() => {
    const follow = () => { setTab(inAddress()); window.scrollTo(0, 0); };
    window.addEventListener("hashchange", follow);
    return () => window.removeEventListener("hashchange", follow);
  }, []);
  const go = (t: Tab) => { location.hash = t; };

  useEffect(() => {
    if (!s) return;
    try { localStorage.setItem(KEY, JSON.stringify(s)); } catch { /* too large for this browser: the page still works */ }
    const stop = new AbortController();
    const t = setTimeout(() => read<Assessment>("/api/assess", s, stop.signal)
      .then((r) => { setA(r); setError(""); })
      .catch((e) => { if (!stop.signal.aborted) setError(e.message); }), 200);
    return () => { clearTimeout(t); stop.abort(); };
  }, [s, retry]);

  const change = (c: Partial<Scenario>) => { setNews(""); setS((old) => old && { ...old, ...c }); };

  async function applyFix(id: string) {
    const asked = s;
    setBusy(true);
    try {
      const r = await read<{ west_conf: string; line: number; title: string }>("/api/fix", { scenario: s, fix_id: id });
      if (latest.current === asked) {
        change({ west_conf: r.west_conf });
        setNews(`Done: ${r.title}. The ${s!.west_name} configuration changed in the object at line ${r.line}, and the plan was worked out again.`);
      }
    } catch (e) {
      setError((e as Error).message);
    }
    setBusy(false);
  }

  // An answer for services that were since added or removed must not be shown against the new list.
  const fits = s && a && a.services.length === s.services.length && a.services.every((x, i) => x.id === s.services[i].id);
  return (
    <>
      <header>
        <div>
          <h1>Fail over or hold?</h1>
          <p>For the incident lead: one site is failing. Which services go to the standby, which stay, and what must be fixed there first?</p>
          {s && <p className="incident">{s.title}. {clock(s.now, 0)} UTC, minute {s.elapsed} of the outage.</p>}
        </div>
        <button onClick={reset}>Reset sample data</button>
      </header>
      <nav>{(Object.keys(TABS) as Tab[]).map((t) => <button key={t} aria-current={t === tab ? "page" : undefined} onClick={() => go(t)}>{TABS[t]}</button>)}</nav>
      <main>
        {error && <p className="error" role="alert">{error} {a && "The plan shown is from before this change."} <button onClick={() => (s ? setRetry((n) => n + 1) : reset())}>Try again</button></p>}
        {news && <p className="news" role="status">{news} <button onClick={() => setNews("")}>Close</button></p>}
        {!s && !error && <p>Loading the sample incident.</p>}
        {s && tab === "inputs" && <Inputs s={s} change={change} />}
        {s && !fits && !error && tab !== "inputs" && <p>Working out the plan.</p>}
        {s && fits && tab === "decide" && <Decide s={s} a={a} busy={busy} change={change} applyFix={applyFix} />}
        {s && fits && tab === "after" && <After key={retry} s={s} a={a} replan={(next, text) => { setS(next); go("decide"); setNews(text); }} />}
      </main>
      <footer>Invented sites, users and addresses. Your inputs are stored only in this browser. The advice is arithmetic on the inputs you see, not a measurement.</footer>
    </>
  );
}
