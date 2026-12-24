import { useCallback, useEffect, useState } from "react";
import { api, type AskResult, type Policy, type RunResult, type Start } from "./api.ts";
import { Drill } from "./Drill.tsx";
import { PolicyEditor } from "./PolicyEditor.tsx";
import { Query } from "./Query.tsx";

const TABS = [["query", "One query"], ["drill", "Break-in drill"], ["policy", "Column policy"]] as const;
type Tab = (typeof TABS)[number][0];

const kept = <T,>(key: string, fallback: T): T => {
  try {
    const v = localStorage.getItem(key);
    return v ? (JSON.parse(v) as T) : fallback;
  } catch {
    return fallback;
  }
};

export function App() {
  const [start, setStart] = useState<Start | null>(null);
  const [tab, setTab] = useState<Tab>("query");
  const [caller, setCaller] = useState("");
  const [policy, setPolicyState] = useState<Policy | null>(null);
  const [sql, setSql] = useState("");
  const [question, setQuestion] = useState("");
  const [result, setResult] = useState<RunResult | null>(null);
  const [asked, setAsked] = useState<AskResult | null>(null);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [round, setRound] = useState(0);

  const work = useCallback(async (name: string, job: () => Promise<void>) => {
    setBusy(name);
    setError("");
    try {
      await job();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy("");
    }
  }, []);

  const run = useCallback(
    (text: string, who: string, rules: Policy) =>
      work("run", async () => {
        setAsked(null);
        setResult(await api.run(text, who, rules));
      }),
    [work],
  );

  const load = useCallback(
    () =>
      work("start", async () => {
        const s = await api.start();
        const first = s.examples[0]!;
        const who = s.callers[0]!.id;
        const rules = kept<Policy>("policy", s.policy);
        setStart(s);
        setCaller(who);
        setPolicyState(rules);
        setSql(first.sql);
        setQuestion(first.question);
        setAsked(null);
        setResult(await api.run(first.sql, who, rules));
      }),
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

  const customer = start.callers.find((c) => c.id === caller)!.name;
  const setPolicy = (p: Policy) => {
    setPolicyState(p);
    localStorage.setItem("policy", JSON.stringify(p));
  };
  const reset = () =>
    work("reset", async () => {
      await api.reset();
      localStorage.removeItem("policy");
      setTab("query");
      setRound((n) => n + 1);
      await load();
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
            <button key={id} aria-current={tab === id ? "page" : undefined} onClick={() => setTab(id)}>{name}</button>
          ))}
        </nav>
      </header>
      <main>
        {error && <p className="error" role="alert">{error}</p>}
        <div hidden={tab !== "query"}>
          <Query
            {...{ start, customer, policy, sql, setSql, question, setQuestion, result, asked, busy }}
            onRun={(text) => void run(text, caller, policy)}
            onAsk={() =>
              void work("ask", async () => {
                const a = await api.ask(question, caller, policy);
                setAsked(a);
                setResult(a.run);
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
              setTab("query");
              void run(sql, caller, policy);
            }}
          />
        </div>
      </main>
      <footer>All platforms, merchants, people and amounts are invented.</footer>
    </>
  );
}
