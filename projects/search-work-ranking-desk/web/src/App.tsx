import { useCallback, useEffect, useRef, useState } from "react";
import { Away, call } from "./api";
import { DataTab } from "./DataTab";
import { ListTab } from "./ListTab";
import { ResultsTab } from "./ResultsTab";
import type { Apply, Plan, Workspace } from "./types";
import { changes } from "./view";

const KEY = "search-work-ranking-desk";
type Tab = "list" | "results" | "data";
const TABS: [Tab, string][] = [["list", "The list"], ["results", "Results"], ["data", "Data and rules"]];

/** The address after # is the tab or the open request, so back, forward and reload keep the place. */
function place(): { tab: Tab; selected: string } {
  const at = location.hash.slice(1);
  if (at === "results" || at === "data") return { tab: at, selected: "" };
  return { tab: "list", selected: /^(R|B|X)-[\w-]+$/.test(at) ? at : "" };
}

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
  const [tab, setTab] = useState<Tab>(() => place().tab);
  const [selected, setSelected] = useState(() => place().selected || "R-01");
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

  useEffect(() => {
    const move = () => {
      const to = place();
      setTab(to.tab);
      if (to.tab === "list") setSelected(to.selected || "R-01");
    };
    window.addEventListener("popstate", move);
    return () => window.removeEventListener("popstate", move);
  }, []);
  const go = useCallback((to: Tab, id = "") => {
    setTab(to);
    if (id) setSelected(id);
    const hash = `#${id || to}`;
    if (location.hash !== hash) history.pushState(null, "", hash);
  }, []);
  const visit = useCallback((to: Tab, id = "") => {
    setNews("");
    setError("");
    go(to, id);
  }, [go]);

  const load = useCallback(async (message: string) => {
    try {
      const sample = await call<Workspace>("/api/sample");
      show(sample, await call<Plan>("/api/plan", sample), message);
      keep(null);
    } catch (e) {
      setError((e as Error).message);
    }
  }, [show]);
  // Waits for edits still on their way, or the last of them would undo the reset.
  const reset = useCallback((message = "") => {
    const run = queue.current.then(() => load(message));
    queue.current = run;
    return run;
  }, [load]);

  const start = useCallback(async () => {
    const mine = saved();
    if (!mine) return reset();
    try {
      show(mine, await call<Plan>("/api/plan", mine), "");
    } catch (e) {
      if (e instanceof Away) setError(e.message);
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
        show(next, made, changes(before.plan, made, [...before.ws.requests, ...next.requests]));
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
          <h1>One ranked list for search work</h1>
          <p>For the SEO lead of a health site and its shop: what the development and content teams do this month, in what order,
            and what each job should bring.</p>
        </div>
        <button className="plain" onClick={() => { go("list", "R-01"); void reset("The sample data is back."); }}>Reset sample data</button>
      </header>
      <nav>
        {TABS.map(([id, name]) => (
          <button key={id} className="tab" aria-current={tab === id ? "page" : undefined} onClick={() => visit(id)}>{name}</button>
        ))}
      </nav>
      <div aria-live="polite" className="say">
        {error && <p className="error" role="alert">{error} {!plan && <button onClick={() => void start()}>Try again</button>}</p>}
        {!error && news && <p className="news">{news}</p>}
      </div>
      {!plan || !ws ? !error && <p>Working out the list…</p> : (
        <>
          {tab === "list" && (
            <ListTab ws={ws} plan={plan} apply={apply} selected={selected} select={(id, quiet) => (quiet ? go : visit)("list", id)}
              openResults={() => visit("results")} />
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
