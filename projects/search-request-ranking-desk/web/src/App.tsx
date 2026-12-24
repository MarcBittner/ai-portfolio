import { useEffect, useMemo, useState } from "react";
import { DataView } from "./DataView";
import { buildPlan } from "./engine/plan";
import { changes } from "./engine/view";
import { ListView } from "./ListView";
import { ResultsView } from "./ResultsView";
import { load, sample, save, type State } from "./store";

type Tab = "list" | "results" | "data";
export type Update = (label: string, change: (s: State) => State) => void;

export function App() {
  const [state, setState] = useState<State>(load);
  const [tab, setTab] = useState<Tab>("list");
  const [news, setNews] = useState<{ label: string; lines: string[] } | null>(null);
  const [saved, setSaved] = useState(true);
  const [round, setRound] = useState(0);
  const plan = useMemo(() => buildPlan(state.desk), [state.desk]);
  useEffect(() => { setSaved(save(state)); }, [state]);

  const update: Update = (label, change) => {
    const next = change(state);
    setNews({ label, lines: changes(plan, buildPlan(next.desk)) });
    setState(next);
  };
  const reset = () => { setState(sample()); setNews(null); setTab("list"); setRound((r) => r + 1); };
  const tabs: [Tab, string][] = [["list", "This month's list"], ["results", "Did it work?"], ["data", "Data and rules"]];

  return (
    <div className="page">
      <header>
        <div><strong>Search request ranking desk</strong><span className="muted"> One ranked list for a health site and its shop</span></div>
        <button onClick={reset}>Reset sample data</button>
      </header>
      <nav aria-label="Screens">
        {tabs.map(([t, name]) => <button key={t} aria-current={tab === t ? "page" : undefined} onClick={() => setTab(t)}>{name}</button>)}
      </nav>
      {!saved && <p className="error" role="alert">This browser cannot keep your data, so it is lost when you close the page.</p>}
      {news && (
        <section className="news" aria-live="polite">
          <div><strong>{news.label}</strong><ul>{news.lines.map((l) => <li key={l}>{l}</li>)}</ul></div>
          <button onClick={() => setNews(null)}>Dismiss</button>
        </section>
      )}
      <main key={round}>
        {tab === "list" && <ListView state={state} plan={plan} update={update} />}
        {tab === "results" && <ResultsView state={state} update={update} />}
        {tab === "data" && <DataView state={state} update={update} />}
      </main>
      <footer className="muted">All sites, pages and numbers in the sample are invented. What you load or type stays in this browser. The one exception is a headline you send with "Suggest safer wording".</footer>
    </div>
  );
}
