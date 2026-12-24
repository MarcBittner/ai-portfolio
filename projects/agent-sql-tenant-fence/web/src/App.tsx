import { useCallback, useEffect, useRef, useState } from "react";
import { api, store, type AskResult, type Policy, type RunResult, type Start } from "./api.ts";
import { Drill } from "./Drill.tsx";
import { PolicyEditor } from "./PolicyEditor.tsx";
import { Query } from "./Query.tsx";

const TABS = [["query", "One query"], ["drill", "Break-in drill"], ["policy", "Column policy"]] as const;
type Tab = (typeof TABS)[number][0];

const tabOf = (hash: string): Tab => TABS.find(([id]) => `#${id}` === hash)?.[0] ?? "query";
const go = (tab: Tab) => {
  if (tabOf(location.hash) !== tab) location.hash = tab;
};

/** The visitor's edited policy, unless it was made for other tables than these. */
function keptPolicy(shipped: Policy): Policy {
  try {
    const kept = JSON.parse(store.get("policy") ?? "null") as Policy | null;
    const names = Object.keys(shipped.tables);
    return kept && Object.keys(kept.tables).length === names.length && names.every((t) => kept.tables[t]!.scope.kind && kept.tables[t]!.columns) ? kept : shipped;
  } catch {
    return shipped;
  }
}

export function App() {
  const [start, setStart] = useState<Start | null>(null);
  const [tab, setTab] = useState<Tab>(() => tabOf(location.hash));
  const [caller, setCaller] = useState("");
  const [policy, setPolicyState] = useState<Policy | null>(null);
  const [sql, setSql] = useState("");
  const [question, setQuestion] = useState("");
  const [result, setResult] = useState<{ run: RunResult | null; who: string }>({ run: null, who: "" });
  const [asked, setAsked] = useState<AskResult | null>(null);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [round, setRound] = useState(0);

  useEffect(() => {
    const follow = () => setTab(tabOf(location.hash));
    addEventListener("hashchange", follow);
    return () => removeEventListener("hashchange", follow);
  }, []);

  // Only the newest request may change the screen. A late answer belongs to another customer or query.
  const newest = useRef(0);
  const work = useCallback(async <T,>(name: string, job: () => Promise<T>, show: (value: T) => void) => {
    const mine = ++newest.current;
    setBusy(name);
    setError("");
    try {
      const value = await job();
      if (mine === newest.current) show(value);
    } catch (e) {
      if (mine === newest.current) {
        setError((e as Error).message);
        // The last answer would look like the answer to this request.
        setAsked(null);
        setResult({ run: null, who: "" });
        scrollTo({ top: 0 });
      }
    } finally {
      if (mine === newest.current) setBusy("");
    }
  }, []);

  const run = useCallback(
    (text: string, who: string, rules: Policy) =>
      work("run", () => api.run(text, who, rules), (r) => {
        setAsked(null);
        setResult({ run: r, who });
      }),
    [work],
  );

  const load = useCallback(
    () =>
      work(
        "start",
        async () => {
          const s = await api.start();
          const rules = keptPolicy(s.policy);
          return { s, rules, run: await api.run(s.examples[0]!.sql, s.callers[0]!.id, rules) };
        },
        ({ s, rules, run: r }) => {
          setStart(s);
          setCaller(s.callers[0]!.id);
          setPolicyState(rules);
          setSql(s.examples[0]!.sql);
          setQuestion(s.examples[0]!.question);
          setAsked(null);
          setResult({ run: r, who: s.callers[0]!.id });
        },
      ),
    [work],
  );
  useEffect(() => void load(), [load]);

  if (!start || !policy)
    return (
      <main className="wait">
        <p role="status">{error || "Starting the sample database…"}</p>
        {error && <button onClick={() => void load()}>Try again</button>}
      </main>
    );

  const nameOf = (id: string) => start.callers.find((c) => c.id === id)?.name ?? "";
  const customer = nameOf(caller);
  const setPolicy = (p: Policy) => {
    setPolicyState(p);
    store.set("policy", JSON.stringify(p));
  };
  const reset = () =>
    work("reset", api.reset, () => {
      store.set("policy", null);
      go("query");
      setRound((n) => n + 1);
      void load();
    });

  return (
    <>
      <header>
        <div className="bar">
          <h1>Agent SQL tenant fence</h1>
          <label className="who">
            Agent works for
            <select
              value={caller}
              onChange={(e) => {
                setCaller(e.target.value);
                if (sql.trim()) void run(sql, e.target.value, policy);
              }}
            >
              {start.callers.map((c) => (
                <option key={c.id} value={c.id}>{c.name}</option>
              ))}
            </select>
          </label>
          <button className="quiet" onClick={() => void reset()} disabled={Boolean(busy)}>Reset sample data</button>
        </div>
        <nav aria-label="Views">
          {TABS.map(([id, name]) => (
            <button key={id} aria-current={tab === id ? "page" : undefined} onClick={() => go(id)}>{name}</button>
          ))}
        </nav>
      </header>
      <main>
        {error && <p className="error" role="alert">{error}</p>}
        <div hidden={tab !== "query"}>
          <Query
            {...{ start, customer, policy, sql, setSql, question, setQuestion, asked, busy }}
            result={result.run}
            answeredFor={nameOf(result.who)}
            onRun={(text) => void run(text, caller, policy)}
            onAsk={() =>
              void work("ask", () => api.ask(question, caller, policy), (a) => {
                setAsked(a);
                setResult({ run: a.run, who: caller });
                if (a.attempts.length) setSql(a.attempts.at(-1)!.sql);
              })
            }
            onPolicy={(p) => {
              setPolicy(p);
              void run(sql, caller, p);
            }}
          />
        </div>
        <div hidden={tab !== "drill"}>
          <Drill key={round} caller={caller} customer={customer} policy={policy} />
        </div>
        <div hidden={tab !== "policy"}>
          <PolicyEditor
            {...{ start, policy, setPolicy }}
            onBack={() => {
              go("query");
              void run(sql, caller, policy);
            }}
          />
        </div>
      </main>
      <footer>All platforms, merchants, people and amounts are invented.</footer>
    </>
  );
}
