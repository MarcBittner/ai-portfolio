import { useCallback, useEffect, useRef, useState } from "react";
import { api, type Change, Refused } from "./api";
import BuildOrder from "./BuildOrder";
import ReviewPage from "./ReviewPage";
import type { Review, Roadmap, Settings, Start } from "./types";
import { count } from "./view";

type Saved = { designs: string[]; settings: Settings; horizon: number; current: number };
const KEY = "ad-agent-design-review";
const MAX_DESIGNS = 12;
const ORDER_PAGE = "#build-order";
const pageNow = () => (location.hash === ORDER_PAGE ? "order" : "review");
const said = (e: unknown) => (e instanceof Refused ? e.problems : ["Something went wrong. Try again."]);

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

const state = (r: Review) => (r.state === "blocked" ? count(r.findings.length, "open path") : r.state === "over" ? "Over a limit" : "May ship");

export default function App() {
  const [start, setStart] = useState<Start | null>(null);
  const [saved, setSaved] = useState<Saved | null>(null);
  const [reviews, setReviews] = useState<Review[]>([]);
  const [plan, setPlan] = useState<Roadmap | null>(null);
  const [page, setPage] = useState<"review" | "order">(pageNow);
  const [problems, setProblems] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const latest = useRef<{ saved: Saved; reviews: Review[] } | null>(null);
  const line = useRef<Promise<unknown>>(Promise.resolve());
  const waiting = useRef(0);

  useEffect(() => {
    const follow = () => { setPage(pageNow()); window.scrollTo(0, 0); };
    window.addEventListener("hashchange", follow);
    return () => window.removeEventListener("hashchange", follow);
  }, []);
  const go = (to: "review" | "order") => { location.hash = to === "order" ? ORDER_PAGE : "#design-review"; };

  /** Changes wait their turn, and each starts from the result of the one before, so two quick clicks both count.
   *  A new state shows only once the server has read it, so a refused design never replaces a good one. */
  const change = useCallback((make: (now: Saved) => Saved | Promise<Saved>, first?: Saved): Promise<{ problems: string[]; status: number }> => {
    waiting.current++;
    setBusy(true);
    const work = line.current.then(async () => {
      const before = latest.current;
      const next = await make(first ?? before!.saved);
      const same = before && before.saved.settings === next.settings;
      const [all, order] = await Promise.all([
        Promise.all(next.designs.map((t, i) => (same && before.saved.designs[i] === t ? before.reviews[i] : api.review(t, next.settings)))),
        api.roadmap(next.designs, next.horizon, next.settings),
      ]);
      latest.current = { saved: next, reviews: all };
      setSaved(next); setReviews(all); setPlan(order); setProblems([]);
      try { localStorage.setItem(KEY, JSON.stringify(next)); } catch { /* private window: the page still works */ }
      return { problems: [], status: 200 };
    }).catch((e: unknown) => ({ problems: said(e), status: e instanceof Refused ? e.status : 0 }))
      .finally(() => { if (!--waiting.current) setBusy(false); });
    line.current = work;
    return work;
  }, []);

  const fresh = (s: Start): Saved => ({ designs: s.designs, settings: { built: [], weeks: {} }, horizon: 52, current: 0 });

  const boot = useCallback(async () => {
    setProblems([]);
    try {
      const s = await api.start();
      setStart(s);
      const old = load();
      if (old) {
        const r = await change((x) => x, old);
        if (r.status !== 422) return setProblems(r.problems);
      }
      setProblems((await change((x) => x, fresh(s))).problems);
    } catch (e) {
      setProblems(said(e));
    }
  }, [change]);
  useEffect(() => { void boot(); }, [boot]);

  if (!start || !saved || !plan) {
    return <main>{problems.length ? <><ul className="problems" role="alert">{problems.map((p) => <li key={p}>{p}</li>)}</ul><button onClick={() => void boot()}>Try again</button></> : <p>Loading the designs</p>}</main>;
  }
  const swap = (s: Saved, i: number, text: string): Saved => ({ ...s, designs: s.designs.map((t, j) => (j === i ? text : t)) });
  const tell = async (work: ReturnType<typeof change>) => { setProblems((await work).problems); };
  const edit = (i: number, c: Change) => tell(change(async (s) => swap(s, i, await api.edit(s.designs[i], c))));
  const add = async (text: string) => (await change((s) => {
    const have = s.designs.indexOf(text);
    if (have >= 0) return { ...s, current: have };
    if (s.designs.length >= MAX_DESIGNS) throw new Refused([`This page holds ${MAX_DESIGNS} designs. Replace one with your own in the design file, or press Reset sample data.`]);
    return { ...s, designs: [...s.designs, text], current: s.designs.length };
  })).problems;
  const open = (current: number) => { go("review"); void tell(change((s) => ({ ...s, current }))); };

  return (
    <>
      <header>
        <strong>Ad agent design review</strong>
        <nav>
          <button aria-current={page === "review" ? "page" : undefined} onClick={() => go("review")}>Design review</button>
          <button aria-current={page === "order" ? "page" : undefined} onClick={() => go("order")}>Build order</button>
        </nav>
        <button onClick={() => { go("review"); void tell(change((x) => x, fresh(start))); }}>Reset sample data</button>
      </header>
      <main>
        {problems.length > 0 && <div className="toast" role="alert"><ul>{problems.map((p) => <li key={p}>{p}</li>)}</ul><button onClick={() => setProblems([])}>Close</button></div>}
        {page === "review" ? <>
          <p className="intro">For the architect who decides whether an AI agent may go live on an ad platform. It finds where one party's prices can reach another and where hidden text can move money. Then it works out the cheapest controls that stop both.</p>
          <label className="pick">Design <select value={saved.current} onChange={(e) => open(Number(e.target.value))}>
            {reviews.map((r, i) => <option key={i} value={i}>{r.name}: {state(r)}</option>)}</select></label>
          <div className="designs" role="group" aria-label="Designs">
            {reviews.map((r, i) => (
              <button key={i} aria-pressed={i === saved.current} className={r.state} onClick={() => open(i)}>
                {r.name}<span>{state(r)}</span>
              </button>))}
          </div>
          <ReviewPage start={start} text={saved.designs[saved.current]} review={reviews[saved.current]} settings={saved.settings} busy={busy}
            onChange={(c) => edit(saved.current, c)} onText={async (t) => (await change((s) => swap(s, saved.current, t))).problems} onNew={add} />
        </> : <BuildOrder start={start} plan={plan} settings={saved.settings} onOpen={open}
          onSettings={(alter) => tell(change((s) => ({ ...s, settings: alter(s.settings) })))}
          onHorizon={(horizon) => tell(change((s) => ({ ...s, horizon })))}
          onValue={(i, n) => edit(i, { value_per_month: n })} />}
      </main>
      <footer>All designs, prices and parties are invented. Your edits stay in this browser.</footer>
    </>
  );
}
