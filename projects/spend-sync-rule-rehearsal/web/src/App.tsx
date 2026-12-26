import { useEffect, useRef, useState } from "react";
import { getSample, messages, postEntries, rehearse } from "./api";
import { Faults } from "./Faults";
import { OwnFiles } from "./OwnFiles";
import { Post } from "./Post";
import { Note, Teams } from "./Results";
import { Rule } from "./Rule";
import type { Book, Cause, Line, Rules, Summary } from "./types";
import { ORDER, money, monthName, plural } from "./words";

const KEY = "spend-sync-1";
/** before: the ledger as it was when a batch broke off, so that sending again repeats the same batch. */
interface State { book: Book; before: Line[] | null; said: string }

const saved = (): State | null => { try { return JSON.parse(sessionStorage.getItem(KEY) ?? "null") as State | null; } catch { return null; } };

export function App() {
  const [state, setState] = useState<State | null>(null);
  const [shown, setShown] = useState<{ state: State; sum: Summary } | null>(null);
  const [past, setPast] = useState<State[]>([]);
  const [problems, setProblems] = useState<string[]>([]);
  const [picked, setPicked] = useState<Cause>("missing");
  const [busy, setBusy] = useState(false);
  const [version, setVersion] = useState(0);
  const turn = useRef(0);

  const work = async (next: State, restored = false) => {
    const mine = ++turn.current;
    setState(next);
    try {
      const sum = await rehearse(next.book);
      if (mine !== turn.current) return;
      setShown({ state: next, sum });
      setProblems([]);
      try { sessionStorage.setItem(KEY, JSON.stringify(next)); } catch { /* no room or a private window: it lives until reload */ }
    } catch (e) {
      if (mine !== turn.current) return;
      if (restored) return void start(true);
      setProblems(messages(e));
    }
  };
  const start = async (clean = false) => {
    const old = clean ? null : saved();
    if (old) return void work(old, true);
    const mine = ++turn.current;
    try {
      const book = await getSample();
      if (mine !== turn.current) return;
      setPast([]);
      setPicked("missing");
      setVersion((v) => v + 1);
      void work({ book, before: null, said: "" });
    } catch (e) { setProblems(messages(e)); }
  };
  useEffect(() => { void start(); }, []);

  if (!state || !shown) return <main><p role="status">{problems[0] ?? "Reading the month..."}</p>{problems.length > 0 && <button onClick={() => void start()}>Try again</button>}</main>;

  const change = (next: State) => { setPast((p) => [...p.slice(-29), state]); void work(next); };
  const undo = () => { const last = past[past.length - 1]; if (!last) return; setPast(past.slice(0, -1)); setVersion(version + 1); void work(last); };
  const setRules = (rules: Partial<Rules>) => change({ book: { ...state.book, draft: { ...state.book.draft, ...rules } }, before: null, said: "" });
  const send = async (drop: boolean) => {
    if (busy) return;
    setBusy(true);
    try {
      const got = await postEntries(state.book, state.before, drop);
      const said = got.dropped
        ? `The connection was cut. ${plural(got.sent, "entry", "entries")} arrived, ${got.left} did not, and the sync got no answer about any of them.`
        : `Done. ${plural(got.sent, "entry", "entries")} posted${got.skipped ? `, ${got.skipped} already there and refused by ${got.skipped === 1 ? "its" : "their"} id` : ""}. None is there twice, and the draft rules are live now.`;
      const book = { ...state.book, ledger: got.ledger };
      change({ book: got.dropped ? book : { ...book, live: book.draft }, before: got.dropped ? state.before ?? state.book.ledger : null, said });
    } catch (e) { setProblems(messages(e)); } finally { setBusy(false); }
  };

  const { sum } = shown;
  const book = shown.state.book;
  const wrong = sum.now.breaks.length;
  const causes = ORDER.filter((c) => [...sum.now.breaks, ...sum.trial.breaks].some((b) => b.cause === c));
  const open = causes.includes(picked) ? picked : causes[0];
  const purchases = new Set(sum.now.breaks.map((b) => b.ref)).size;

  return (
    <main>
      <header>
        <div>
          <h1>Rehearse a spend sync rule before it touches the ledger</h1>
          <p className="lead">For the person who owns the ERP and the card, travel and HR tools around it. The page checks the month against the source systems, shows which sync rule causes each fault, and replays the whole month with a draft of new rules. The sample starts with a draft that has a mistake in it. Company, people and amounts are invented.</p>
        </div>
        <div className="row"><button onClick={undo} disabled={!past.length || busy}>Undo</button><button onClick={() => void start(true)} disabled={busy}>Reset sample data</button></div>
      </header>
      {problems.length > 0 && <section className="problem" role="alert"><b>This did not work.</b><ul>{problems.map((p) => <li key={p}>{p}</li>)}</ul><button onClick={() => void work(state)}>Try again</button></section>}
      <section className={`say ${wrong ? "bad" : "good"}`} aria-live="polite">
        <h2>{wrong ? `${monthName(book.period)} is not ready to close: ${plural(purchases, "purchase")} ${purchases === 1 ? "is" : "are"} wrong in the ledger.` : `${monthName(book.period)} agrees with the card, travel and HR tools.`}</h2>
        <p>{wrong
          ? <>The ledger shows <b>{money(sum.now.spend)}</b> of spend. With the draft rules it would show <b>{money(sum.trial.spend)}</b>{sum.trial.breaks.length ? <>, with {plural(sum.trial.breaks.length, "fault")} left{sum.trial.fresh.length > 0 && <>, <b>{sum.trial.fresh.length} of them new</b></>}. Pick a fault below, then change its rule.</> : ", with no fault left."}</>
          : <>Spend is <b>{money(sum.now.spend)}</b>. Each purchase is there once, on the right team and account.</>}</p>
      </section>
      {causes.length > 0 && (
        <div className="split">
          <Faults sum={sum} picked={open} onPick={setPicked} />
          <Rule key={`${open}-${version}`} book={book} sum={sum} cause={open} onRules={setRules} />
        </div>
      )}
      <Post book={book} sum={sum} said={shown.state.said} broken={shown.state.before !== null} busy={busy} onSend={(drop) => void send(drop)} onPick={setPicked} />
      <div className="split even">
        <Teams sum={sum} period={book.period} />
        <Note book={book} sum={sum} />
      </div>
      <OwnFiles key={`own-${version}`} book={state.book} onBook={(b) => change({ book: b, before: null, said: "" })} />
    </main>
  );
}
