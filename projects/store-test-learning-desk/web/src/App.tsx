import { useEffect, useRef, useState } from "react";
import { post, Refused, sample } from "./api";
import { Ledger } from "./Ledger";
import { NextTest } from "./NextTest";
import { ReleaseCheck } from "./ReleaseCheck";
import type { Desk, Learned, PlayEdit, Rules, StoreEdit } from "./types";
import { RULES } from "./view";

const ON: Rules = { split: true, case_studies: true, few_orders: true, sharing: true };
const KEY = "store-test-learning-desk/1";
type Recorded = { result: Learned; before: string; rules: Rules };
type Saved = { learned?: Recorded; csv: string; store: string; edits: Record<string, StoreEdit>; changes: Record<string, PlayEdit>; rules: Rules };
type Tab = "next" | "ledger" | "release";
const TABS: [Tab, string][] = [["next", "Next test"], ["ledger", "Test ledger"], ["release", "Release check"]];

const tabNow = (): Tab => TABS.find(([k]) => `#${k}` === location.hash)?.[0] ?? "next";

const load = (): Saved | null => {
  try {
    const s = JSON.parse(localStorage.getItem(KEY) ?? "null");
    return s && typeof s.csv === "string" && s.rules && s.edits && s.changes ? s : null;
  } catch { return null; }
};

export function App() {
  const [work, setWork] = useState<Saved | null>(load);
  const [desk, setDesk] = useState<Desk | null>(null);
  const [tab, setTab] = useState<Tab>(tabNow);
  const [problems, setProblems] = useState<string[]>([]);
  const [round, setRound] = useState(0);
  const latest = useRef(0);

  const reset = async () => {
    try {
      const csv = await sample();
      setProblems([]);
      setWork({ csv, store: "Home 1", edits: {}, changes: {}, rules: ON });
      setRound((n) => n + 1);
    } catch (e) { setProblems(e instanceof Refused ? e.problems : [String(e)]); }
  };

  // The screen is in the address, so the browser's back button goes to the previous screen.
  const go = (t: Tab) => { location.hash = t; };
  useEffect(() => {
    const moved = () => { setTab(tabNow()); window.scrollTo(0, 0); };
    window.addEventListener("hashchange", moved);
    return () => window.removeEventListener("hashchange", moved);
  }, []);

  useEffect(() => { if (!work) void reset(); }, []);

  useEffect(() => {
    if (!work) return;
    try { localStorage.setItem(KEY, JSON.stringify(work)); } catch { /* private window: the work lives in this tab only */ }
    const mine = ++latest.current;
    const wait = setTimeout(async () => {
      try {
        const d = await post<Desk>("/api/desk", request(work));
        if (mine === latest.current) { setDesk(d); setProblems([]); }
      } catch (e) {
        if (mine === latest.current) setProblems(e instanceof Refused ? e.problems : [String(e)]);
      }
    }, desk ? 150 : 0);
    return () => clearTimeout(wait);
  }, [work]);

  const off = work ? RULES.filter((r) => !work.rules[r.key]) : [];

  return (
    <>
      <header>
        <div className="wrap top">
          <div>
            <h1>What should this store test next?</h1>
            <p>
              For the team whose AI tells online stores what to change. It learns from the A/B tests all stores ran, leaves out
              the misleading ones, and says what uplift to expect. Start with <b>See the evidence</b>. All data here is invented.
            </p>
          </div>
          <button className="quiet" onClick={() => void reset()}>Reset sample data</button>
        </div>
        <nav className="wrap" aria-label="Screens">
          {TABS.map(([k, name]) => (
            <button key={k} aria-current={tab === k ? "page" : undefined} onClick={() => go(k)}>{name}</button>
          ))}
        </nav>
      </header>
      <main className="wrap">
        {problems.length > 0 && (
          <div className="alert" role="alert">
            <b>The page could not be updated.</b>
            <ul>{problems.map((p) => <li key={p}>{p}</li>)}</ul>
          </div>
        )}
        {off.length > 0 && work && tab !== "release" && (
          <div className="alert soft">
            Switched off: {off.map((r) => r.name.toLowerCase()).join("; ")}. The advice below is made without it.{" "}
            <button className="link" onClick={() => setWork({ ...work, rules: ON })}>Switch all rules on</button>
          </div>
        )}
        {!desk || !work ? <p className="muted">{problems.length ? "Nothing to show yet." : "Reading the ledger…"}</p> : (
          <>
            {tab === "next" && (
              <NextTest
                key={round} desk={desk} request={request(work)} learned={work.learned ?? null}
                stale={!!work.learned && RULES.some((r) => work.rules[r.key] !== work.learned?.rules[r.key])}
                onStore={(store) => setWork({ ...work, store, learned: undefined })}
                onEdit={(e) => setWork({ ...work, edits: { ...work.edits, [desk.store.name]: { ...work.edits[desk.store.name], ...e } } })}
                onPlay={(play, e) => setWork({ ...work, changes: { ...work.changes, [play]: { ...work.changes[play], ...e } } })}
                onRecorded={(csv, result) => setWork({ ...work, csv, learned: { result, before: work.csv, rules: work.rules } })}
                onUndo={() => { if (work.learned) setWork({ ...work, csv: work.learned.before, learned: undefined }); }}
                onRelease={() => go("release")}
              />
            )}
            {tab === "ledger" && (
              <Ledger key={work.csv} csv={work.csv} desk={desk}
                onRead={(csv, store) => setWork({ ...work, csv, store, edits: {}, changes: {}, learned: undefined })} />
            )}
            {tab === "release" && (
              <ReleaseCheck csv={work.csv} rules={work.rules} onRules={(rules) => setWork({ ...work, rules })} />
            )}
          </>
        )}
      </main>
      <footer className="wrap">
        All stores and tests are invented. The ledger is kept in this browser and sent to the server for each calculation. The server
        keeps no copy.{desk?.model ? " Write the note sends the figures of that one change to a language model." : ""}
      </footer>
    </>
  );
}

const request = (w: Saved) => ({ csv: w.csv, rules: w.rules, store: { name: w.store, ...w.edits[w.store] }, changes: w.changes });
