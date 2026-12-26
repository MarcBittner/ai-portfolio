import { useCallback, useEffect, useRef, useState } from "react";
import { Answers } from "./Answers.tsx";
import { getBoard, getSample, readOne, replies, send, type Board, type Done, type State, type Step, type Texts } from "./api.ts";
import { People } from "./People.tsx";
import { RulesBox } from "./RulesBox.tsx";
import { TablesPage } from "./TablesPage.tsx";
import { TradeBoard } from "./TradeBoard.tsx";
import { answer, headline, numbers, spareFor } from "./words.ts";

const KEY = "open-visits-1";
const saved = (): State | null => {
  try {
    const s = JSON.parse(sessionStorage.getItem(KEY) ?? "null") as State | null;
    return s && typeof s.customers === "string" && Array.isArray(s.log) && Array.isArray(s.rules?.order) ? s : null;
  } catch { return null; }
};
type Tab = "week" | "tables";
const tabOf = (): Tab => (location.hash === "#tables" ? "tables" : "week");
const setTab = (t: Tab) => { if (tabOf() !== t) location.hash = t === "tables" ? "tables" : ""; };

export function App() {
  const [state, setState] = useState<State | null>(saved);
  const [shown, setShown] = useState<{ state: State; board: Board } | null>(null);
  const [error, setError] = useState("");
  const [tab, showTab] = useState<Tab>(tabOf);
  const [draft, setDraft] = useState<Texts | null>(null);
  const [round, setRound] = useState(0);
  const [working, setWorking] = useState(false);
  const [reader, setReader] = useState<{ source: string; why: string } | null>(null);
  const turn = useRef(0);

  useEffect(() => {
    const follow = () => showTab(tabOf());
    addEventListener("hashchange", follow);
    return () => removeEventListener("hashchange", follow);
  }, []);

  const reset = useCallback(async () => {
    const mine = ++turn.current;
    setError(""); setWorking(false);
    try {
      const s = await getSample();
      if (mine !== turn.current) return;
      setShown(null); setDraft(null); setReader(null); setState(s); setTab("week"); setRound((r) => r + 1);
    } catch (e) { if (mine === turn.current) setError((e as Error).message); }
  }, []);
  useEffect(() => { if (!state) void reset(); }, [state, reset]);

  useEffect(() => {
    if (!state) return;
    try { sessionStorage.setItem(KEY, JSON.stringify(state)); } catch { /* the page works without it */ }
    const stop = new AbortController();
    getBoard(state, stop.signal).then((board) => { setShown({ state, board }); setError(""); })
      .catch((e: Error) => { if (e.name !== "AbortError") setError(e.message); });
    return () => stop.abort();
  }, [state, round]);

  const act = async (what: (s: State) => Promise<Done>) => {
    if (!state || working) return false;
    const mine = ++turn.current;
    setWorking(true); setError("");
    try {
      const got = await what(state);
      if (mine !== turn.current) return false;
      if (got.source) setReader({ source: got.source, why: got.why });
      setState((s) => s && { ...s, log: [...state.log, ...got.steps] }); // a rule may have changed meanwhile
      return true;
    } catch (e) {
      if (mine === turn.current) setError((e as Error).message);
      return false;
    } finally { if (mine === turn.current) setWorking(false); }
  };
  const add = (step: Step) => state && setState({ ...state, log: [...state.log, step] });
  const busy = working || shown?.state !== state;

  return (
    <>
      <header>
        <p className="brand">Outreach by open visits</p>
        <nav>
          <button className={tab === "week" ? "tab on" : "tab"} onClick={() => setTab("week")}>This week</button>
          <button className={tab === "tables" ? "tab on" : "tab"} onClick={() => setTab("tables")} disabled={!state}>Customers and visits</button>
        </nav>
        <button className="quiet" onClick={reset}>Reset sample data</button>
      </header>
      <main>
        {error && <div className="problem" role="alert"><p><b>That did not work.</b> {error}</p><p><button onClick={() => (state ? setRound((r) => r + 1) : void reset())}>Try again</button></p></div>}
        {tab === "tables" && state
          ? <TablesPage key={round} draft={draft ?? state} setDraft={setDraft} check={async (t) => {
              const mine = ++turn.current;
              const next = { ...state, ...t, log: [] };
              await getBoard(next);
              if (mine !== turn.current) return;
              setDraft(null); setReader(null); setState(next); setTab("week"); scrollTo(0, 0);
            }} />
          : shown && state ? <Week key={round} state={state} board={shown.board} busy={busy} working={working} reader={reader}
              setRules={(rules) => setState({ ...state, rules })} add={add} act={act} />
            : !error && <p className="wait">Counting the open visits…</p>}
      </main>
    </>
  );
}

interface Props {
  state: State; board: Board; busy: boolean; working: boolean; reader: { source: string; why: string } | null;
  setRules: (r: State["rules"]) => void; add: (s: Step) => void; act: (what: (s: State) => Promise<Done>) => Promise<boolean>;
}

function Week({ state, board, busy, working, reader, setRules, add, act }: Props) {
  const n = numbers(board);
  const spare = spareFor(board);
  const urgent = board.talks.filter((t) => t.urgent);
  return (
    <>
      <section className="lead" aria-busy={busy}>
        <p className="who">For the office of a heating and plumbing company whose AI agent texts customers to fill open visits.</p>
        <h1 role="status">{headline(board)}</h1>
        <p className="answer">{answer(board)}</p>
        <p className="acts">
          {board.can_answer && <button className="go" disabled={busy} onClick={() => act(replies)}>{working ? "Reading the replies…" : "Let the replies come in"}</button>}
          {spare && <button className="go" disabled={busy} onClick={() => setRules({ ...state.rules, keep: { ...state.rules.keep, [spare.trade]: spare.keep - 1 } })}>Use a visit kept for emergencies</button>}
          {!board.pending && n.wave > 0 && <button className={board.can_answer ? undefined : "go"} disabled={busy} onClick={() => act((s) => send(s, false))}>Send these texts</button>}
          {!board.pending && n.wave > 0 && n.wave < n.due && <button className="risky" disabled={busy} onClick={() => act((s) => send(s, true))}>Text everyone instead</button>}
        </p>
        <p className="small">Homeowners, technicians and replies are invented. No text message is sent.</p>
        {urgent.length > 0 && <p className="urgent"><b>Call now:</b> {urgent.map((t) => `${t.name} wrote "${(t.talk.find((x) => x.urgent) ?? t.talk[0]).text}"`).join(". ")}</p>}
      </section>
      <div className="trades">
        {board.trades.map((t) => <TradeBoard key={t.trade} t={t} limit={state.rules.limit_percent / 100} pending={board.pending}
          visits={board.visits.filter((v) => v.trade === t.trade)} busy={busy} change={(visit, out) => add({ kind: out ? "out" : "back", visit })} />)}
      </div>
      <Answers board={board} busy={busy} working={working} reader={reader} handled={(id) => add({ kind: "handled", id })} read={(id, text) => act((s) => readOne(s, id, text))} />
      <div className="split">
        <People board={board} />
        <RulesBox rules={state.rules} board={board} change={setRules} />
      </div>
    </>
  );
}
