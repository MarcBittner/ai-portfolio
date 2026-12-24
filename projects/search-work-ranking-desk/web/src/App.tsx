import { useCallback, useEffect, useRef, useState } from "react";
import { call } from "./api";
import { DataTab } from "./DataTab";
import { ListTab } from "./ListTab";
import { ResultsTab } from "./ResultsTab";
import type { Apply, Plan, Workspace } from "./types";
import { changes } from "./view";

const KEY = "search-work-ranking-desk";
type Tab = "list" | "results" | "data";
const TABS: [Tab, string][] = [["list", "The list"], ["results", "Results"], ["data", "Data and rules"]];

function saved(): Workspace | null {
  try {
    return JSON.parse(localStorage.getItem(KEY) ?? "null") as Workspace | null;
  } catch {
    return null;
  }
}

function keep(ws: Workspace | null) {
  try {
    if (ws) localStorage.setItem(KEY, JSON.stringify(ws));
    else localStorage.removeItem(KEY);
  } catch {
    // Private windows may refuse storage; the list still works until the tab closes.
  }
}

export function App() {
  const [ws, setWs] = useState<Workspace>();
  const [plan, setPlan] = useState<Plan>();
  const [tab, setTab] = useState<Tab>("list");
  const [selected, setSelected] = useState("R-01");
  const [error, setError] = useState("");
  const [news, setNews] = useState("");
  const good = useRef<{ ws: Workspace; plan: Plan }>();
  const queue = useRef<Promise<unknown>>(Promise.resolve());

  const show = useCallback((next: Workspace, made: Plan, message: string) => {
    good.current = { ws: next, plan: made };
    setWs(next);
    setPlan(made);
    setNews(message);
    setError("");
    keep(next);
  }, []);

  const reset = useCallback(async (message = "") => {
    try {
      const sample = await call<Workspace>("/api/sample");
      show(sample, await call<Plan>("/api/plan", sample), message);
      keep(null);
      setSelected("R-01");
    } catch (e) {
      setError((e as Error).message);
    }
  }, [show]);

  const start = useCallback(async () => {
    const mine = saved();
    if (!mine) return reset();
    try {
      show(mine, await call<Plan>("/api/plan", mine), "");
    } catch (e) {
      const message = (e as Error).message;
      if (message.startsWith("The server did not answer")) setError(message);
      else await reset("The list saved in this browser could not be read, so the sample is shown.");
    }
  }, [reset, show]);
  useEffect(() => void start(), [start]);

  // Edits run one after the other, each on the outcome of the one before.
  const apply: Apply = useCallback((change) => {
    const run = queue.current.then(async () => {
      const before = good.current;
      if (!before) return false;
      try {
        const next = change(before.ws);
        const made = await call<Plan>("/api/plan", next);
        show(next, made, changes(before.plan, made));
        return true;
      } catch (e) {
        setError((e as Error).message);
        return false;
      }
    });
    queue.current = run;
    return run;
  }, [show]);

  return (
    <main>
      <header>
        <div>
          <h1>One list for search work</h1>
          <p>What SEO asks of the development and content teams this month, in what order, and what each job is really worth.</p>
        </div>
        <button className="plain" onClick={() => void reset("The sample data is back.")}>Reset sample data</button>
      </header>
      <nav>
        {TABS.map(([id, name]) => (
          <button key={id} className="tab" aria-current={tab === id ? "page" : undefined} onClick={() => setTab(id)}>{name}</button>
        ))}
      </nav>
      <div aria-live="polite">
        {error && <p className="error" role="alert">{error} {!plan && <button onClick={() => void start()}>Try again</button>}</p>}
        {!error && news && <p className="news">{news}</p>}
      </div>
      {!plan || !ws ? !error && <p>Working out the list…</p> : (
        <>
          {tab === "list" && (
            <ListTab ws={ws} plan={plan} apply={apply} selected={selected} select={setSelected} openResults={() => setTab("results")} />
          )}
          {tab === "results" && <ResultsTab ws={ws} plan={plan} apply={apply} />}
          {tab === "data" && <DataTab key={JSON.stringify(ws.settings) + plan.data.hosts.join() + ws.export} ws={ws} plan={plan} apply={apply} />}
        </>
      )}
      <footer>
        The brand, its sites and all numbers are invented. Your edits stay in this browser. The claims check is a first sort, not
        legal advice.
      </footer>
    </main>
  );
}
