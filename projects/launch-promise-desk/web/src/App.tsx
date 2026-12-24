import { useEffect, useMemo, useState } from "react";
import { AsksTab } from "./AsksTab";
import { NotesTab } from "./NotesTab";
import { Promises, type Change } from "./Promises";
import { TeamTab } from "./TeamTab";
import { putDeal, readBoard } from "./board";
import { mondayOf, showDate } from "./calendar";
import { evaluate } from "./engine";
import { freshSample, sampleBoard } from "./sample";
import type { Board } from "./types";
import { advise, shifts, type Advice } from "./view";

const KEY = "launch-promise-desk";
const TABS = ["Promises", "New customer from notes", "Asks to Product", "Team and readiness"] as const;
type Tab = (typeof TABS)[number];
const slug = (t: Tab) => t.toLowerCase().replace(/ /g, "-");
const tabFromAddress = (): Tab => TABS.find((t) => `#${slug(t)}` === location.hash) ?? "Promises";

function saved(): Board {
  try {
    const text = localStorage.getItem(KEY);
    const r = text ? readBoard(text) : null;
    if (r && "board" in r) return freshSample(r.board, new Date());
  } catch { /* storage can be switched off; the sample still works */ }
  return sampleBoard(new Date());
}

export function App() {
  const [board, setBoard] = useState(saved);
  const [past, setPast] = useState<Board[]>([]);
  const [change, setChange] = useState<Change | null>(null);
  const [tab, setTabOnly] = useState<Tab>(tabFromAddress);
  const [notesRound, setNotesRound] = useState(0);
  const setTab = (t: Tab) => {
    if (t !== tab) history.pushState(null, "", `#${slug(t)}`);
    setTabOnly(t);
  };
  useEffect(() => {
    const follow = () => setTabOnly(tabFromAddress());
    window.addEventListener("popstate", follow);
    return () => window.removeEventListener("popstate", follow);
  }, []);
  const [picked, setPicked] = useState<string | null>(null);
  const [advice, setAdvice] = useState<Advice | null>(null);
  const result = useMemo(() => evaluate(board), [board]);

  useEffect(() => {
    try {
      localStorage.setItem(KEY, JSON.stringify(board));
    } catch { /* see above */ }
    setAdvice(null);
    const worker = new Worker(new URL("./advice.worker.ts", import.meta.url), { type: "module" });
    worker.onmessage = (e: MessageEvent<Advice>) => setAdvice(e.data);
    // Some browsers refuse workers. The page then stops for a moment, but the advice is the same.
    worker.onerror = () => setAdvice(advise(board));
    worker.postMessage(board);
    return () => worker.terminate();
  }, [board]);

  const commit = (next: Board, title: string) => {
    const after = evaluate(next);
    setChange({ title, from: result.total, to: after.total, shifts: shifts(result, after) });
    setPast([...past.slice(-30), board]);
    setBoard(next);
  };
  const undo = () => {
    setBoard(past[past.length - 1]);
    setPast(past.slice(0, -1));
    setChange(null);
  };
  const reset = () => {
    const sample = sampleBoard(new Date());
    if (JSON.stringify(sample) !== JSON.stringify(board)) commit(sample, "Sample data is back");
    else setChange(null);
    setNotesRound((n) => n + 1);
    setPicked(null);
    setTab("Promises");
  };

  return (
    <>
      <header>
        <div className="brand"><strong>Launch promise desk</strong><span>AI agent go-lives, one regional team, week of {showDate(board.asOf)}</span></div>
        <button onClick={reset}>Reset sample data</button>
        <nav aria-label="Screens">{TABS.map((t) => <button key={t} aria-current={t === tab ? "page" : undefined} onClick={() => setTab(t)}>{t}</button>)}</nav>
      </header>
      <main>
        {board.asOf < mondayOf(new Date()) && <p className="change"><span>This plan starts in the week of {showDate(board.asOf)}, which is over.</span><button onClick={() => commit({ ...board, asOf: mondayOf(new Date()) }, "The plan now starts this week")}>Start it this week</button></p>}
        {tab !== "Promises" && change && <p className="change" role="status"><span><strong>{change.title}.</strong> Money at risk: ${Math.round(change.to).toLocaleString("en-US")}. {change.shifts.length ? `${change.shifts.length} date${change.shifts.length > 1 ? "s" : ""} moved.` : "No date moved."}</span>{past.length > 0 && <button onClick={undo}>Undo</button>}</p>}
        {tab === "Promises" && <Promises board={board} result={result} advice={advice} change={change} commit={commit} undo={past.length ? undo : null} picked={picked} pick={setPicked} />}
        <div hidden={tab !== "New customer from notes"}><NotesTab key={notesRound} board={board} add={(d) => { commit(putDeal(board, d), `${d.name} added`); setPicked(d.id); setNotesRound(notesRound + 1); setTab("Promises"); window.scrollTo(0, 0); }} /></div>
        {tab === "Asks to Product" && <AsksTab board={board} result={result} advice={advice} commit={commit} />}
        {tab === "Team and readiness" && <TeamTab board={board} commit={commit} />}
      </main>
      <footer>Customers, people and figures are invented. Your changes stay in this browser.</footer>
    </>
  );
}
