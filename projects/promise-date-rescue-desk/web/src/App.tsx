import { useEffect, useRef, useState } from "react";
import { api } from "./api";
import Editor from "./Editor";
import ImportList from "./ImportList";
import Monday from "./Monday";
import type { Move, Plan, Review } from "./types";

const KEY = "promise-date-rescue-desk-1";
type Saved = { plan: Plan; past: Plan[]; promise: string | null };
type Tab = "review" | "edit" | "import";
const TABS: [Tab, string][] = [["review", "Monday review"], ["edit", "Edit the plan"], ["import", "Bring your own list"]];

const load = (): Saved | null => {
  try {
    const s = JSON.parse(localStorage.getItem(KEY) ?? "null");
    return s?.plan && Array.isArray(s.past) ? s : null;
  } catch {
    return null;
  }
};
const save = (s: Saved) => {
  try {
    localStorage.setItem(KEY, JSON.stringify(s));
  } catch {
    /* private window: the plan then lives until the page is closed */
  }
};
const tabNow = (): Tab => TABS.find(([t]) => `#${t}` === location.hash)?.[0] ?? "review";

export default function App() {
  const [saved, setSaved] = useState<Saved | null>(null);
  const [review, setReview] = useState<Review | null>(null);
  const [tab, setTab] = useState<Tab>(tabNow);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [news, setNews] = useState("");
  const working = useRef(false);

  const during = async (what: string, job: () => Promise<void>) => {
    if (working.current) return;
    working.current = true;
    setBusy(what);
    setError("");
    try {
      await job();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      working.current = false;
      setBusy("");
    }
  };

  const show = async (next: Saved) => {
    const r = await api.review(next.plan, next.promise);
    const now = { ...next, promise: r.promise };
    setReview(r);
    setSaved(now);
    save(now);
    return r;
  };

  const start = (fresh: boolean) => during("Playing the plan forward", async () => {
    const kept = fresh ? null : load();
    setNews("");
    if (kept) {
      try {
        await show(kept);
        return;
      } catch (e) {
        setError(`${(e as Error).message} Press "Reset sample data" to start with the sample.`);
        if (!/did not answer|right now/.test((e as Error).message)) localStorage.removeItem(KEY);
        return;
      }
    }
    await show({ plan: await api.sample(), past: [], promise: null });
  });

  useEffect(() => {
    void start(false);
    const back = () => setTab(tabNow());
    addEventListener("hashchange", back);
    return () => removeEventListener("hashchange", back);
  }, []);

  const go = (t: Tab) => {
    location.hash = t;
    setTab(t);
  };

  const replace = (plan: Plan, text: string) => during("Playing the plan forward", async () => {
    await show({ plan, past: saved ? [...saved.past, saved.plan].slice(-20) : [], promise: saved?.promise ?? null });
    setNews(text);
    go("review");
    scrollTo({ top: 0 });
  });

  const change = (moves: Move[]) => during("Playing the plan forward", async () => {
    if (!saved || !review) return;
    const before = review.chance;
    const { plan } = await api.apply(saved.plan, moves);
    const r = await show({ plan, past: [...saved.past, saved.plan].slice(-20), promise: saved.promise });
    const text = plan.decisions.slice(-moves.length).map((d) => d.en).join(", and ");
    setNews(`Done: ${text}. The chance went from ${before}% to ${r.chance}%.`);
    requestAnimationFrame(() => document.getElementById("news")?.scrollIntoView({ behavior: "smooth" }));
  });

  const undo = () => during("Playing the plan forward", async () => {
    if (!saved?.past.length) return;
    await show({ plan: saved.past[saved.past.length - 1], past: saved.past.slice(0, -1), promise: saved.promise });
    setNews("The last change is undone.");
  });

  return (
    <>
      <header>
        <div className="wrap bar">
          <strong>Promise date rescue desk</strong>
          <nav>{TABS.map(([t, label]) => (
            <button key={t} className={tab === t ? "tab on" : "tab"} aria-current={tab === t ? "page" : undefined} onClick={() => go(t)}>{label}</button>
          ))}</nav>
          <span className="right">
            <button onClick={undo} disabled={!!busy || !saved?.past.length}>Undo last change</button>
            <button onClick={() => { go("review"); void start(true); }} disabled={!!busy}>Reset sample data</button>
          </span>
        </div>
      </header>
      <main className="wrap">
        <div aria-live="polite">
          {error && <p className="error" role="alert">{error}{!review && <> <button onClick={() => void start(false)}>Try again</button></>}</p>}
          {busy && <p className="busy">{busy}…</p>}
        </div>
        {!review && !error && <h1>Which promised date breaks first, and what do you change this Monday?</h1>}
        {saved && review && tab === "review" && (
          <Monday plan={saved.plan} review={review} busy={!!busy} news={news} onChange={change}
            onPick={(id) => during("Playing the plan forward", async () => { setNews(""); await show({ ...saved, promise: id }); })} />
        )}
        {saved && tab === "edit" && <Editor plan={saved.plan} busy={!!busy} onSave={(p) => replace(p, "The plan is changed.")} />}
        {saved && tab === "import" && <ImportList plan={saved.plan} busy={!!busy} during={during} onPlan={replace} />}
      </main>
      <footer className="wrap">The sample squad, its work and its dates are invented. Your plan stays in this browser. The server works out the forecast and keeps no plan.</footer>
    </>
  );
}
