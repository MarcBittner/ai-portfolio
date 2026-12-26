import { useEffect, useRef, useState } from "react";
import { Refused, assess, getSample } from "./api";
import { Audits } from "./Audits";
import { Calendar, Note } from "./Calendar";
import { Detail } from "./Detail";
import { Grid } from "./Grid";
import { OwnData } from "./OwnData";
import type { Answer, Book, Evidence } from "./types";

const KEY = "four-audits-1";
type Friday = { as_of: string; evidence: Evidence[] };
const saved = (): Book | null => { try { return JSON.parse(sessionStorage.getItem(KEY) ?? "null") as Book | null; } catch { return null; } };
const equal = (a: Book, b: Book) => JSON.stringify(a) === JSON.stringify(b);
const same = (a: Evidence, b: Evidence) => a.control === b.control && a.system === b.system && a.date === b.date && a.value === b.value;

export function App() {
  const [book, setBook] = useState<Book | null>(null);
  const [shown, setShown] = useState<{ book: Book; answer: Answer } | null>(null);
  const [friday, setFriday] = useState<Friday | null>(null);
  const [past, setPast] = useState<Book[]>([]);
  const [problems, setProblems] = useState<string[]>([]);
  const [picked, setPicked] = useState<string>("mfa");
  const [version, setVersion] = useState(0);
  const turn = useRef(0);
  const now = useRef<Book | null>(null);

  const work = async (next: Book, restored = false) => {
    const mine = ++turn.current;
    now.current = next;
    setBook(next);
    try {
      const answer = await assess(next);
      if (mine !== turn.current) return;
      setShown({ book: next, answer });
      setProblems([]);
      try { sessionStorage.setItem(KEY, JSON.stringify(next)); } catch { /* private window: the book lives until reload */ }
    } catch (e) {
      if (mine !== turn.current) return;
      if (restored && e instanceof Refused) return void start(true);
      setProblems(e instanceof Refused ? e.problems : [(e as Error).message]);
    }
  };
  const start = async (clean = false) => {
    const mine = ++turn.current;
    try {
      const s = await getSample();
      if (mine !== turn.current) return;
      setFriday(s.friday);
      const before = now.current;
      if (clean && before && !equal(before, s.book)) setPast((p) => [...p.slice(-49), before]);
      setPicked("mfa");
      setVersion((v) => v + 1);
      const old = clean ? null : saved();
      void work(old ?? s.book, Boolean(old));
    } catch (e) { setProblems([(e as Error).message]); }
  };
  useEffect(() => { void start(); }, []);

  if (!book || !shown || !friday) return <main><p role="status">{problems[0] ?? "Reading the evidence..."}</p>{problems.length > 0 && <button onClick={() => void start()}>Try again</button>}</main>;

  // Takes a function, so that a press while the last answer is on its way builds on the newest book.
  const change = (how: (b: Book) => Book) => {
    const before = now.current!, next = how(before);
    if (equal(before, next)) return;
    setPast((p) => [...p.slice(-49), before]);
    void work(next);
  };
  const undo = () => { const last = past[past.length - 1]; setPast(past.slice(0, -1)); setVersion(version + 1); void work(last); };
  const loaded = friday.evidence.every((e) => book.evidence.some((x) => same(x, e)));
  const fits = friday.evidence.every((e) => book.controls.some((c) => c.id === e.control && c.systems.includes(e.system)));
  const loadFriday = () => { change((b) => ({ ...b, as_of: b.as_of > friday.as_of ? b.as_of : friday.as_of, evidence: [...b.evidence, ...friday.evidence.filter((e) => !b.evidence.some((x) => same(x, e)))] })); setPicked("crypto"); };
  const { answer } = shown;
  const control = shown.book.controls.some((c) => c.id === picked) ? picked : shown.book.controls[0].id;

  return (
    <main>
      <header>
        <div>
          <h1>One control set, four audits</h1>
          <p className="lead">For the head of security who owes SOC 2, ISO 27001, FedRAMP and CMMC at the same time. One set of evidence is tested against all four. See which audit can go ahead on its date, and press <b>Use this</b> on a way out for one that cannot. Then load Friday's evidence and see what changes. Company and evidence are invented.</p>
        </div>
        <div className="row">
          <button className="main" onClick={loadFriday} disabled={loaded || !fits}>{loaded ? "Friday's evidence is in" : "Load Friday's evidence"}</button>
          <button onClick={undo} disabled={!past.length}>Undo</button>
          <button onClick={() => void start(true)}>Reset sample data</button>
        </div>
      </header>
      {problems.length > 0 && <section className="problem" role="alert"><b>The figures below are from before your last change.</b><ul>{problems.map((p) => <li key={p}>{p}</li>)}</ul><div className="row"><button onClick={() => void work(book)}>Try again</button>{past.length > 0 && <button onClick={undo}>Undo the change</button>}</div></section>}
      <Audits book={shown.book} answer={answer} onUse={change} />
      <div className="split">
        <Grid book={shown.book} answer={answer} picked={control} onPick={setPicked} />
        <Detail key={`${control}-${version}`} book={shown.book} answer={answer} control={control} onChange={change} />
      </div>
      <Calendar book={shown.book} answer={answer} />
      <Note book={shown.book} answer={answer} />
      <OwnData key={`own-${version}`} book={book} onChange={change} />
    </main>
  );
}
