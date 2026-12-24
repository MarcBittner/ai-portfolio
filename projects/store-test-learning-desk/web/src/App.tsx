import { useEffect, useRef, useState } from "react";
import { post, Refused, sample } from "./api";
import { Ledger } from "./Ledger";
import { NextTest } from "./NextTest";
import { ReleaseCheck } from "./ReleaseCheck";
import type { Desk, Learned, PlayEdit, Rules, StoreEdit } from "./types";
import { RULES } from "./view";

const ON: Rules = { split: true, case_studies: true, few_orders: true, sharing: true };
const KEY = "store-test-learning-desk/1";
type Saved = { csv: string; store: string; edits: Record<string, StoreEdit>; changes: Record<string, PlayEdit>; rules: Rules };
type Tab = "next" | "ledger" | "release";
const TABS: [Tab, string][] = [["next", "Next test"], ["ledger", "Test ledger"], ["release", "Release check"]];

const load = (): Saved | null => {
  try {
    const s = JSON.parse(localStorage.getItem(KEY) ?? "null");
    return s && typeof s.csv === "string" && s.rules && s.edits && s.changes ? s : null;
  } catch { return null; }
};

export function App() {
  const [work, setWork] = useState<Saved | null>(load);
  const [desk, setDesk] = useState<Desk | null>(null);
  const [learned, setLearned] = useState<{ result: Learned; before: string } | null>(null);
  const [tab, setTab] = useState<Tab>("next");
  const [problems, setProblems] = useState<string[]>([]);
  const [round, setRound] = useState(0);
  const latest = useRef(0);

  const reset = async () => {
    try {
      const csv = await sample();
      setProblems([]);
      setLearned(null);
      setWork({ csv, store: "Home 1", edits: {}, changes: {}, rules: ON });
      setRound((n) => n + 1);
    } catch (e) { setProblems(e instanceof Refused ? e.problems : [String(e)]); }
  };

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
              For whoever owns the recommender of an online store platform. It reads the A/B tests all stores have run,
              leaves out the ones that teach a wrong lesson, and says what uplift you may promise.
            </p>
          </div>
          <button className="quiet" onClick={() => void reset()}>Reset sample data</button>
        </div>
        <nav className="wrap" aria-label="Screens">
          {TABS.map(([k, name]) => (
            <button key={k} aria-current={tab === k ? "page" : undefined} onClick={() => setTab(k)}>{name}</button>
          ))}
        </nav>
      </header>
      <main className="wrap">
        {problems.length > 0 && (
          <div className="alert" role="alert">
            <b>Not changed.</b>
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
                key={round} desk={desk} request={request(work)} learned={learned}
                onStore={(store) => { setLearned(null); setWork({ ...work, store }); }}
                onEdit={(e) => setWork({ ...work, edits: { ...work.edits, [desk.store.name]: { ...work.edits[desk.store.name], ...e } } })}
                onPlay={(play, e) => setWork({ ...work, changes: { ...work.changes, [play]: { ...work.changes[play], ...e } } })}
                onRecorded={(csv, result) => { setLearned({ result, before: work.csv }); setWork({ ...work, csv }); }}
                onUndo={() => { if (learned) { setWork({ ...work, csv: learned.before }); setLearned(null); } }}
                onRelease={() => setTab("release")}
              />
            )}
            {tab === "ledger" && (
              <Ledger key={work.csv} csv={work.csv} desk={desk}
                onRead={(csv, store) => { setLearned(null); setWork({ ...work, csv, store, edits: {}, changes: {} }); }} />
            )}
            {tab === "release" && (
              <ReleaseCheck csv={work.csv} rules={work.rules} onRules={(rules) => setWork({ ...work, rules })} />
            )}
          </>
        )}
      </main>
      <footer className="wrap">
        All stores and tests are invented. Your ledger stays in this browser and is sent only to be calculated. Nothing is
        stored on the server.
      </footer>
    </>
  );
}

const request = (w: Saved) => ({ csv: w.csv, rules: w.rules, store: { name: w.store, ...w.edits[w.store] }, changes: w.changes });
