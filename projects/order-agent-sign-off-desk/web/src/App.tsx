import { useCallback, useEffect, useRef, useState } from "react";
import { post } from "./api";
import { Checks } from "./Checks";
import { Memo } from "./Memo";
import { Orders } from "./Orders";
import { OwnLog } from "./OwnLog";
import { ReadOrder } from "./ReadOrder";
import type { Line, Replay } from "./types";
import { FRESH, load, open, request, save, type State, type Tab, TABS, toggled } from "./view";
import { Verdict } from "./Verdict";

export function App() {
  const [state, setState] = useState<State>(load);
  const [replay, setReplay] = useState<Replay | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(true);
  const [tab, setTab] = useState<Tab>("Checks");
  const [draft, setDraft] = useState<{ text: string; id: string | null } | null>(null);
  const latest = useRef(0);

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

  const reset = () => { setState(FRESH); setDraft(null); setTab("Checks"); };

  if (!replay) {
    return (
      <main className="wait">
        {error ? <><p role="alert">{error}</p><button onClick={() => run(state)}>Try again</button>{" "}
          <button className="quiet" onClick={reset}>Reset sample data</button></>
          : <p>Replaying past orders ...</p>}
      </main>
    );
  }
  const setLine = (line: Line) => setState((s) => ({ ...s, line }));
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
            : `An AI agent reads customers' orders and books them in finance. Here it runs again on ${total} past orders, next to what the order desk really booked. The checks draw the line: an order that fails one goes to a person. Move the line, test it, and see if finance can sign.`}
        </p>
      </header>
      <main aria-busy={busy}>
        {error && <p className="error" role="alert">{error} <button onClick={() => run(state)}>Try again</button></p>}
        <Verdict r={replay} setLine={setLine} go={go} toMemo={() => setTab("Memo")} />
        <nav aria-label="Views">
          {TABS.map((t) => (
            <button key={t} aria-current={t === tab ? "page" : undefined} onClick={() => setTab(t)}>
              {t === "Orders" && replay.own ? "Cases" : t}
            </button>
          ))}
        </nav>
        {tab === "Checks" && (
          <Checks r={replay} toggle={(id) => setLine(toggled(replay.line, id))} limit={(limit) => setLine({ ...replay.line, limit })}
            terms={(t) => setState((s) => ({ ...s, money: { ...replay.terms, ...t } }))} />
        )}
        {tab === "Orders" && (
          <Orders r={replay} thing={thing} readings={state.readings}
            keep={(id, reading) => setState((s) => ({ ...s, line: s.line ?? replay.line, readings: { ...s.readings, [id]: reading } }))}
            change={(text, id) => { setDraft({ text, id }); setTab("Read an order"); }} />
        )}
        {tab === "Read an order" && <ReadOrder r={replay} draft={draft} setDraft={setDraft} />}
        {tab === "Memo" && <Memo r={replay} />}
        {tab === "Your own log" && (
          <OwnLog active={replay.own} log={state.log}
            use={(log) => { setState({ ...FRESH, money: state.money, log }); setTab("Checks"); }} />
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
