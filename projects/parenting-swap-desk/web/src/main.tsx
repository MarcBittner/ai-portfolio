import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import type { State } from "../../src/app.js";
import { api } from "./api.js";
import { Desk } from "./Desk.js";
import { Release, Scorecard } from "./Quality.js";
import "./style.css";

const TABS = ["Swap request", "Release check", "Pilot scorecard"] as const;

function App() {
  const [tab, setTab] = useState<(typeof TABS)[number]>("Swap request");
  const [state, setState] = useState<State>();
  const [run, setRun] = useState(0);
  useEffect(() => void api<State>("/api/state").then(setState), []);
  if (!state) return <main>Loading…</main>;
  return (
    <main>
      <h1>Parenting time swap desk</h1>
      <p>Turns a tense "can you take her Friday?" message into a calm, checked swap request. A parent reviews it, the other parent answers, and only then does the shared calendar change.</p>
      <p className="muted">Invented family: Dana (you), Sam, and their daughter Noor. Today in this demo is Monday, January 4, 2027. Visitors share this data.</p>
      <nav>
        {TABS.map((t) => (
          <button key={t} aria-pressed={t === tab} onClick={() => setTab(t)}>{t}</button>
        ))}
        <button onClick={() => void api<State>("/api/reset", {}).then((s) => { setState(s); setRun((n) => n + 1); })}>Reset sample data</button>
      </nav>
      {tab === "Swap request" && <Desk key={run} state={state} onState={setState} />}
      {tab === "Release check" && <Release />}
      {tab === "Pilot scorecard" && <Scorecard state={state} />}
    </main>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
