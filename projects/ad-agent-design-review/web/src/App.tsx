import { useCallback, useEffect, useRef, useState } from "react";
import { api, type Change, Refused } from "./api";
import BuildOrder from "./BuildOrder";
import ReviewPage from "./ReviewPage";
import type { Review, Roadmap, Settings, Start } from "./types";
import { count } from "./view";

type Saved = { designs: string[]; settings: Settings; horizon: number; current: number };
const KEY = "ad-agent-design-review";
const MAX_DESIGNS = 12;

function load(): Saved | null {
  try {
    const s = JSON.parse(localStorage.getItem(KEY) ?? "null");
    const good = s && Array.isArray(s.designs) && s.designs.length && s.designs.every((x: unknown) => typeof x === "string")
      && Array.isArray(s.settings?.built) && typeof s.settings?.weeks === "object" && typeof s.horizon === "number" && s.designs[s.current];
    return good ? s : null;
  } catch {
    return null;
  }
}

export default function App() {
  const [start, setStart] = useState<Start | null>(null);
  const [saved, setSaved] = useState<Saved | null>(null);
  const [reviews, setReviews] = useState<Review[]>([]);
  const [plan, setPlan] = useState<Roadmap | null>(null);
  const [page, setPage] = useState<"review" | "order">("review");
  const [problems, setProblems] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const turn = useRef(0);

  /** Shows a new state only once the server has read it, so a refused design never replaces a good one. */
  const show = useCallback(async (next: Saved, before?: { saved: Saved; reviews: Review[] }): Promise<string[]> => {
    const mine = ++turn.current;
    setBusy(true);
    try {
      const same = before && before.saved.settings === next.settings;
      const [all, order] = await Promise.all([
        Promise.all(next.designs.map((t, i) => (same && before.saved.designs[i] === t ? before.reviews[i] : api.review(t, next.settings)))),
        api.roadmap(next.designs, next.horizon, next.settings),
      ]);
      if (mine !== turn.current) return [];
      setSaved(next); setReviews(all); setPlan(order); setProblems([]);
      try { localStorage.setItem(KEY, JSON.stringify(next)); } catch { /* private window: the page still works */ }
      return [];
    } catch (e) {
      return e instanceof Refused ? e.problems : ["Something went wrong. Try again."];
    } finally {
      if (mine === turn.current) setBusy(false);
    }
  }, []);

  const fresh = (s: Start): Saved => ({ designs: s.designs, settings: { built: [], weeks: {} }, horizon: 52, current: 0 });

  const boot = useCallback(async () => {
    setProblems([]);
    try {
      const s = await api.start();
      setStart(s);
      const old = load();
      if (old && !(await show(old)).length) return;
      setProblems(await show(fresh(s)));
    } catch (e) {
      setProblems(e instanceof Refused ? e.problems : ["Something went wrong. Try again."]);
    }
  }, [show]);
  useEffect(() => { void boot(); }, [boot]);

  if (!start || !saved || !plan) {
    return <main>{problems.length ? <><ul className="problems" role="alert">{problems.map((p) => <li key={p}>{p}</li>)}</ul><button onClick={() => void boot()}>Try again</button></> : <p>Loading the designs</p>}</main>;
  }
  const now = { saved, reviews };
  const swap = (i: number, text: string): Saved => ({ ...saved, designs: saved.designs.map((t, j) => (j === i ? text : t)) });
  const change = async (i: number, c: Change) => {
    try {
      setProblems(await show(swap(i, await api.edit(saved.designs[i], c)), now));
    } catch (e) {
      setProblems(e instanceof Refused ? e.problems : ["Something went wrong. Try again."]);
    }
  };
  const add = (text: string) => {
    const designs = [...saved.designs.slice(0, MAX_DESIGNS - 1), text];
    return show({ ...saved, designs, current: designs.length - 1 }, now);
  };
  const open = (current: number) => { setPage("review"); void show({ ...saved, current }, now); };

  return (
    <>
      <header>
        <strong>Ad agent design review</strong>
        <nav>
          <button aria-current={page === "review" ? "page" : undefined} onClick={() => setPage("review")}>Design review</button>
          <button aria-current={page === "order" ? "page" : undefined} onClick={() => setPage("order")}>Build order</button>
        </nav>
        <button onClick={async () => { setPage("review"); setProblems(await show(fresh(start))); }}>Reset sample data</button>
      </header>
      <main>
        {problems.length > 0 && <ul className="problems" role="alert">{problems.map((p) => <li key={p}>{p}</li>)}</ul>}
        {page === "review" ? <>
          <div className="designs" role="group" aria-label="Designs">
            {reviews.map((r, i) => (
              <button key={i} aria-pressed={i === saved.current} className={r.state} onClick={() => open(i)}>
                {r.name}<span>{r.state === "blocked" ? count(r.findings.length, "open path") : r.state === "over" ? "Over a limit" : "May ship"}</span>
              </button>))}
          </div>
          <ReviewPage start={start} text={saved.designs[saved.current]} review={reviews[saved.current]} settings={saved.settings} busy={busy}
            onChange={(c) => void change(saved.current, c)} onText={(t) => show(swap(saved.current, t), now)} onNew={add} />
        </> : <BuildOrder start={start} plan={plan} settings={saved.settings} onOpen={open}
          onSettings={async (settings) => setProblems(await show({ ...saved, settings }, now))}
          onHorizon={async (horizon) => setProblems(await show({ ...saved, horizon }, now))}
          onValue={(i, n) => void change(i, { value_per_month: n })} />}
      </main>
      <footer>All designs, prices and parties are invented. Your edits stay in this browser.</footer>
    </>
  );
}
