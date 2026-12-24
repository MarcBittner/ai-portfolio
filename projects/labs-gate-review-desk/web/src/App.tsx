import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, call } from "./api";
import { BetPage } from "./BetPage";
import { DataPage } from "./DataPage";
import { Gate } from "./Gate";
import { MinutesPage } from "./MinutesPage";
import type { Edit, Plan, Review } from "./types";

const STORE = "labs-gate-review-1";
interface History { review: Review | null; past: Review[] }
interface Sample { review: Review; model: boolean; standards: string[] }

function saved(): Review | null {
  try {
    const r = JSON.parse(localStorage.getItem(STORE) ?? "null") as Review | null;
    return r && Array.isArray(r.bets) && r.hubs && r.rules && r.calls && typeof r.log === "string" ? r : null;
  } catch {
    return null;
  }
}

function useHash() {
  const [hash, set] = useState(location.hash);
  useEffect(() => {
    const on = () => { set(location.hash); scrollTo(0, 0); };
    addEventListener("hashchange", on);
    return () => removeEventListener("hashchange", on);
  }, []);
  return hash;
}

export function App() {
  const hash = useHash();
  const [sample, setSample] = useState<Sample | null>(null);
  const [{ review, past }, setHistory] = useState<History>({ review: null, past: [] });
  const [plan, setPlan] = useState<Plan | null>(null);
  const [planned, setPlanned] = useState<Review | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [round, setRound] = useState(0);
  const lastGood = useRef<Review | null>(null);

  useEffect(() => {
    if (sample) return;
    let on = true;
    call<Sample>("/api/sample").then((s) => { if (on) { setSample(s); setHistory((h) => (h.review ? h : { review: saved() ?? s.review, past: [] })); setError(null); } },
      (e) => on && setError(e));
    return () => { on = false; };
  }, [sample, round]);

  useEffect(() => {
    if (!review) return;
    const stop = new AbortController();
    const wait = setTimeout(() => {
      call<Plan>("/api/review", review, stop.signal).then((p) => {
        setPlan(p); setPlanned(review); setError(null);
        lastGood.current = review;
        try { localStorage.setItem(STORE, JSON.stringify(review)); } catch { /* a full or blocked store only costs the reload */ }
      }, (e) => { if (!stop.signal.aborted) setError(e); });
    }, plan ? 120 : 0);
    return () => { clearTimeout(wait); stop.abort(); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [review, round]);

  // An edit works on the newest review, not on the one the page last drew: the answer may still be on its way.
  const change = useCallback((edit: Edit) => setHistory((h) => (h.review ? { review: edit(h.review), past: [...h.past.slice(-29), h.review] } : h)), []);
  const undo = () => setHistory((h) => (h.past.length ? { review: h.past[h.past.length - 1], past: h.past.slice(0, -1) } : h));
  const reset = () => { if (sample) { change(() => sample.review); location.hash = "#/"; } };
  const again = () => {
    const good = lastGood.current ?? sample?.review;
    if (error?.refused && good) setHistory((h) => ({ ...h, review: good }));
    setRound((n) => n + 1);
  };

  const id = /^#\/bet\/([\w-]+)$/.exec(hash)?.[1];
  const shown = planned ?? review;
  const bet = shown?.bets.find((b) => b.id === id);
  const result = plan?.bets.find((b) => b.id === id);

  return (
    <>
      <header className="top">
        <a className="brand" href="#/">Labs Gate Review Desk</a>
        <nav>
          <a href="#/" aria-current={!hash || hash === "#/" ? "page" : undefined}>Gate review</a>
          <a href="#/minutes" aria-current={hash === "#/minutes" ? "page" : undefined}>Minutes</a>
          <a href="#/data" aria-current={hash === "#/data" ? "page" : undefined}>Your own data</a>
        </nav>
        <div className="tools">
          <button onClick={undo} disabled={!past.length}>Undo</button>
          <button onClick={reset} disabled={!sample}>Reset sample data</button>
        </div>
      </header>
      <main>
        {error && <div className="error" role="alert"><span>{error.message}</span>
          <button onClick={again}>{error.refused ? "Go back to the last good numbers" : "Try again"}</button></div>}
        {!plan || !shown || !sample || !review ? !error && <p className="muted">Reading the gateway log…</p>
          : hash === "#/minutes" ? <MinutesPage text={plan.minutes} />
          : hash === "#/data" ? <DataPage review={review} change={change} />
          : id ? bet && result ? <BetPage key={bet.id} bet={bet} result={result} review={shown} plan={plan} change={change} undo={undo} standards={sample.standards} />
            : <p>There is no such bet in this review. <a href="#/">Back to the gate review</a></p>
          : <Gate review={shown} plan={plan} change={change} />}
      </main>
      <footer>The drug maker, its squads, people and figures are invented. Your changes stay in this browser.</footer>
    </>
  );
}
