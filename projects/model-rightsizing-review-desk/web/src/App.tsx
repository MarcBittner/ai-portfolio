import { useCallback, useEffect, useRef, useState } from "react";
import { NO_ANSWER, getPlan, getSample } from "./api";
import { Board } from "./Board";
import { ProductView } from "./ProductView";
import { RecordView } from "./RecordView";
import { RequestView } from "./RequestView";
import type { Answer, Review } from "./types";
import { type Change, changes } from "./view";

const KEY = "rightsizing-review-1";
const stored = (): Review | null => {
  try { return JSON.parse(localStorage.getItem(KEY) ?? "null"); } catch { return null; }
};
const keep = (r: Review) => { try { localStorage.setItem(KEY, JSON.stringify(r)); } catch { /* private window: works without */ } };

export type Edit = (title: string, next: (now: Review) => Review, always?: boolean) => Promise<boolean>;

export function App() {
  const [review, setReview] = useState<Review | null>(null);
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [change, setChange] = useState<Change | null>(null);
  const [error, setError] = useState("");
  const [hash, setHash] = useState(location.hash);
  const latest = useRef<{ review: Review; answer: Answer } | null>(null);
  const queue = useRef<Promise<unknown>>(Promise.resolve());
  const [waiting, setWaiting] = useState(0);
  const file = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const on = () => { setHash(location.hash); window.scrollTo(0, 0); };
    addEventListener("hashchange", on);
    return () => removeEventListener("hashchange", on);
  }, []);

  const show = useCallback((a: Answer) => {
    // A released hold is dropped from the file, so that it is reported once and does not come back by itself.
    const gone = new Set(a.released.map((x) => x.id));
    const r = gone.size ? { ...a.review, products: a.review.products.map((p) => (gone.has(p.id) ? { ...p, hold: null } : p)) } : a.review;
    latest.current = { review: r, answer: a };
    setReview(r); setAnswer(a); setError(""); keep(r);
  }, []);

  /** One change at a time, each on top of the one before, so that quick edits never overwrite each other. */
  const inTurn = useCallback(<T,>(job: () => Promise<T>): Promise<T> => {
    setWaiting((n) => n + 1);
    const mine = queue.current.then(job).finally(() => setWaiting((n) => n - 1));
    queue.current = mine.catch(() => undefined);
    return mine;
  }, []);

  const start = useCallback((fresh: boolean) => inTurn(async () => {
    setError("");
    try {
      const mine = fresh ? null : stored();
      if (mine) {
        try { return show(await getPlan(mine)); } catch (e) {
          if ((e as Error).message === NO_ANSWER) throw e; // keep the visitor's own review
        }
      }
      const sample = await getSample();
      show(await getPlan(sample));
    } catch (e) { setError((e as Error).message); }
  }), [show, inTurn]);
  useEffect(() => { void start(false); }, [start]);

  /** Every edit goes through the server's checks first; a refused edit leaves the last good review in place. */
  const edit: Edit = useCallback((title, change, always = false) => inTurn(async () => {
    const before = latest.current;
    if (!before) return false;
    try {
      const next = change(before.review);
      // The same button twice: keep the note that explains the first press.
      if (!always && JSON.stringify(next) === JSON.stringify(before.review)) return true;
      const a = await getPlan(next);
      const names = Object.fromEntries(next.products.map((p) => [p.id, p.name]));
      setChange(changes(title, before.answer, a, names));
      show(a);
      return true;
    } catch (e) {
      setError((e as Error).message);
      return false;
    }
  }), [show, inTurn]);

  const save = () => {
    const url = URL.createObjectURL(new Blob([JSON.stringify(review, null, 1)], { type: "application/json" }));
    const a = Object.assign(document.createElement("a"), { href: url, download: `serving-review-${review!.as_of}.json` });
    a.click();
    URL.revokeObjectURL(url);
  };
  const open = async (f: File | undefined) => {
    if (!f) return;
    let next: Review;
    try { next = JSON.parse(await f.text()); } catch { return setError(`${f.name} is not a JSON file.`); }
    if (await edit(`Opened ${f.name}`, () => next, true)) location.hash = "";
  };

  if (!review || !answer)
    return <main className="page"><p>{error || "Loading the review…"}</p>{error && <button onClick={() => start(false)}>Try again</button>}</main>;

  const [, view, id] = hash.split("/");
  const product = view === "product" ? review.products.find((p) => encodeURIComponent(p.id) === id) : undefined;
  return (
    <>
      <header className="top">
        <a href="#/" className="brand">Model right-sizing review</a>
        <span className="week">Week of {new Date(`${review.as_of}T12:00:00`).toLocaleDateString("en-US", { month: "long", day: "numeric", year: "numeric" })}</span>
        <span className="week" role="progressbar" aria-label="Planning" hidden={!waiting}>Planning again…</span>
        <nav>
          <a className="button" href="#/request">Paste a request</a>
          <a className="button" href="#/record">Decision record</a>
          <button onClick={save}>Save file</button>
          <button onClick={() => file.current?.click()}>Open file</button>
          <input ref={file} type="file" accept=".json,application/json" hidden aria-label="Review file"
            onChange={(e) => { void open(e.target.files?.[0]); e.target.value = ""; }} />
          <button onClick={() => { setChange(null); location.hash = ""; void start(true); }}>Reset sample data</button>
        </nav>
      </header>
      <main className="page">
        {error && <div className="note bad" role="alert"><p><b>Not changed.</b> {error}</p><button onClick={() => setError("")}>Close</button></div>}
        {answer.released.map((r) => <div className="note bad" key={r.id}><p>{r.text}</p></div>)}
        {change && (
          <div className="note change" role="status">
            <div>
              <p><b>{change.title}.</b> {change.cost} {answer.problem ? "" : change.moves.length ? `${change.moves.length} ${change.moves.length === 1 ? "decision" : "decisions"} changed:` : "No decision changed."}</p>
              {change.moves.length > 0 && <ul>{change.moves.map((m) => <li key={m}>{m}</li>)}</ul>}
            </div>
            <button onClick={() => setChange(null)}>Close</button>
          </div>
        )}
        {product ? <ProductView key={product.id} review={review} answer={answer} product={product} edit={edit} />
          : view === "request" ? <RequestView review={review} edit={edit} />
          : view === "record" ? <RecordView review={review} />
          : <Board review={review} answer={answer} edit={edit} />}
        <p className="foot">All products, models, tests and prices are invented. Your review stays in this browser; the server keeps nothing.</p>
      </main>
    </>
  );
}
