import { useCallback, useEffect, useRef, useState } from "react";
import * as api from "./api";
import Releases from "./Releases";
import TestBench from "./TestBench";
import TryRequest from "./TryRequest";
import type { Definition, Report, Runner, Sample, Workspace } from "./types";
import { fresh, restore } from "./view";

const KEY = "agent-prompt-release-bench.v1";
const TABS = ["Test bench", "Try a request", "Releases"] as const;
type Tab = (typeof TABS)[number];
const slug = (t: Tab) => "#" + t.toLowerCase().replaceAll(" ", "-");
const here = (): Tab => TABS.find((t) => slug(t) === location.hash) ?? "Test bench";

export default function App() {
  const [sample, setSample] = useState<Sample>();
  const [work, setWork] = useState<Workspace>();
  const [report, setReport] = useState<Report>();
  const [runner, setRunner] = useState<Runner>("rules");
  const [testing, setTesting] = useState(false);
  const [error, setError] = useState("");
  const [tab, showTab] = useState<Tab>(here);
  const [picked, setPicked] = useState<string>();
  const [resets, setResets] = useState(0);
  const turn = useRef(0);

  const start = useCallback(() => {
    setError("");
    api.getSample().then((s) => {
      setSample(s);
      setWork(restore(localStorage.getItem(KEY)) ?? fresh(s));
    }, (e: Error) => setError(e.message));
  }, []);
  useEffect(start, [start]);

  // The tab lives in the address, so Back, Forward and Reload stay inside the bench.
  const setTab = (t: Tab) => { if (t !== here()) location.hash = slug(t); };
  useEffect(() => {
    const move = () => { showTab(here()); scrollTo(0, 0); };
    addEventListener("hashchange", move);
    return () => removeEventListener("hashchange", move);
  }, []);

  // A second tab of the same browser follows the first, so neither publishes over the other.
  useEffect(() => {
    const follow = (e: StorageEvent) => {
      const w = e.key === KEY ? restore(e.newValue) : null;
      if (w) { setRunner("rules"); setWork(w); }
    };
    addEventListener("storage", follow);
    return () => removeEventListener("storage", follow);
  }, []);

  const save = useCallback((w: Workspace) => {
    try { localStorage.setItem(KEY, JSON.stringify(w)); } catch { /* private mode: the work lives until the tab closes */ }
    setRunner("rules");
    setWork(w);
  }, []);

  const live = work?.versions.at(-1);
  const draft = work?.draft, cases = work?.cases, published = live?.definition;
  const test = useCallback(async (as: Runner) => {
    if (!published || !draft || !cases) return;
    const mine = ++turn.current;
    setTesting(true);
    setError("");
    try {
      const r = await api.compare({ published, draft, cases, runner: as });
      if (mine === turn.current) { setReport(r); setRunner(as); }
    } catch (e) {
      if (mine === turn.current) { setReport(undefined); setError((e as Error).message); }
    } finally {
      if (mine === turn.current) setTesting(false);
    }
  }, [published, draft, cases]);
  useEffect(() => {
    turn.current++;
    if (!draft) return;
    setTesting(true);
    const t = setTimeout(() => test("rules"), 200);
    return () => clearTimeout(t);
  }, [test, draft]);

  const reset = () => { if (sample) { save(fresh(sample)); setPicked(undefined); setResets(resets + 1); setTab("Test bench"); } };
  const setDraft = (d: Definition) => work && save({ ...work, draft: d });

  return (
    <>
      <header>
        <div>
          <p className="product">Agent prompt release bench</p>
          <p className="agent">Agent under test: purchase card requests, from email to reply</p>
        </div>
        <nav>
          {TABS.map((t) => <button key={t} className={t === tab ? "tab on" : "tab"} aria-current={t === tab ? "page" : undefined} onClick={() => setTab(t)}>{t}</button>)}
          <button className="plain" onClick={reset} disabled={!sample}>Reset sample data</button>
        </nav>
      </header>
      <main>
        {error && <p className="error" role="alert">{error} <button onClick={() => (sample ? test("rules") : start())}>Try again</button></p>}
        {!sample || !work || !live ? !error && <p className="wait">Loading the bench…</p> : <>
          {tab === "Test bench" && (report
            ? <TestBench sample={sample} work={work} live={live} report={report} runner={runner} testing={testing} picked={picked} setPicked={setPicked}
              setDraft={setDraft} save={save} test={test} published={() => setTab("Releases")} />
            : testing && <p className="wait">Running the tests…</p>)}
          {/* Kept in the page while hidden, so a pasted email survives a look at another tab. */}
          <div hidden={tab !== "Try a request"}><TryRequest key={resets} sample={sample} work={work} save={save} open={(id) => { setPicked(id); setTab("Test bench"); }} /></div>
          {tab === "Releases" && <Releases work={work} save={save} edit={() => setTab("Test bench")} />}
        </>}
      </main>
      <footer>All units, vendors, requests and handbook text are invented. Your work stays in this browser.</footer>
    </>
  );
}
