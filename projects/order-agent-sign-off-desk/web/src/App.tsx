import { useCallback, useEffect, useRef, useState } from "react";
import { post } from "./api";
import { Checks } from "./Checks";
import { Memo } from "./Memo";
import { Orders } from "./Orders";
import { OwnLog } from "./OwnLog";
import { ReadOrder } from "./ReadOrder";
import type { Line, Replay } from "./types";
import { FRESH, load, open, request, save, type State, type Tab, TABS, tabOf, slug, toggled } from "./view";
import { Verdict } from "./Verdict";

export function App() {
  const [state, setState] = useState<State>(load);
  const [replay, setReplay] = useState<Replay | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(true);
  const [tab, setTab] = useState<Tab>(() => tabOf(location.hash));
  const [draft, setDraft] = useState<{ text: string; id: string | null } | null>(null);
  const latest = useRef(0);
  const nav = useRef<HTMLElement>(null);

  // each tab has its own address, so the back button leads to the tab before and not off the page
  useEffect(() => {
    const follow = () => setTab(tabOf(location.hash));
    window.addEventListener("hashchange", follow);
    return () => window.removeEventListener("hashchange", follow);
  }, []);
  const show = (t: Tab) => { if (t !== tab) { location.hash = slug(t); setTab(t); } };
  const jump = (t: Tab) => { show(t); requestAnimationFrame(() => nav.current?.scrollIntoView({ block: "start", behavior: "smooth" })); };

  const run = useCallback((s: State) => {
    const mine = ++latest.current;
    setBusy(true);
    post<Replay>("/api/replay", request(s))
      .then((r) => {
        if (mine === latest.current) { setReplay(r); setError(""); }
      })
      .catch((e: Error) => mine === latest.current && setError(e.message))
      .finally(() => mine === latest.current && setBusy(false));
  }, []);
  useEffect(() => { save(state); run(state); }, [state, run]);

  const reset = () => { setState(FRESH); setDraft(null); show("Checks"); window.scrollTo(0, 0); };

  if (!replay) {
    return (
      <main className="wait">
        {error ? <><p role="alert">{error}</p><button onClick={() => run(state)}>Try again</button>{" "}
          <button className="quiet" onClick={reset}>Reset sample data</button></>
          : <p>Replaying past orders ...</p>}
      </main>
    );
  }
  // works on the newest line, so that two quick presses both count
  const setLine = (change: (l: Line) => Line) => setState((s) => ({ ...s, line: change(s.line ?? replay.line) }));
  const go = (period: string) => setState((s) => open(s, period, replay.periods[0].id, s.line ?? replay.line));
  const total = replay.periods.reduce((n, p) => n + p.cases, 0).toLocaleString("en-US");
  const thing = replay.own ? "case" : "order";

  return (
    <>
      <header>
        <div className="top">
          <h1>{replay.own ? "What may your agent finish without a person?" : "Which purchase orders may the agent book without a person?"}</h1>
          <button className="quiet" onClick={reset}>Reset sample data</button>
        </div>
        <p className="lead">
          {replay.own
            ? `Your log: ${total} past cases. The checks draw the line: a case that fails one goes to a person. The page prices each check and says whether the line holds.`
            : `For whoever signs off an AI agent in finance. The agent reads customers' orders and books them. Here it runs again on ${total} past orders, next to what the order desk booked. The checks draw the line: an order that fails one goes to a person. Move the line, test it on later months, and see if you can sign.`}
        </p>
      </header>
      <main aria-busy={busy}>
        {error && <p className="error" role="alert">{error} <button onClick={() => run(state)}>Try again</button></p>}
        <Verdict r={replay} setLine={setLine} go={go} toMemo={() => jump("Memo")} />
        <nav aria-label="Views" ref={nav}>
          {TABS.map((t) => (
            <button key={t} aria-current={t === tab ? "page" : undefined} onClick={() => show(t)}>
              {t === "Orders" && replay.own ? "Cases" : t}
            </button>
          ))}
        </nav>
        {tab === "Checks" && (
          <Checks r={replay} toggle={(id) => setLine((l) => toggled(l, id))} limit={(limit) => setLine((l) => ({ ...l, limit }))}
            terms={(t) => setState((s) => ({ ...s, money: { ...s.money, ...t } }))} />
        )}
        {tab === "Orders" && (
          <Orders r={replay} thing={thing} readings={state.readings}
            keep={(id, reading) => setState((s) => ({ ...s, line: s.line ?? replay.line, readings: { ...s.readings, [id]: reading } }))}
            change={(text, id) => { setDraft({ text, id }); jump("Read an order"); }} />
        )}
        {tab === "Read an order" && <ReadOrder r={replay} draft={draft} setDraft={setDraft} />}
        {tab === "Memo" && <Memo r={replay} />}
        {tab === "Your own log" && (
          <OwnLog active={replay.own} log={state.log}
            use={(log) => { setState({ ...FRESH, money: state.money, log }); show("Checks"); window.scrollTo(0, 0); }} />
        )}
      </main>
      <footer>
        The company, its customers and all orders are invented. {replay.model
          ? "Rules read the orders. A language model is connected and reads an order when you ask it to."
          : "No language model is connected, so rules read the orders."} Nothing you enter is stored on the server.
      </footer>
    </>
  );
}
