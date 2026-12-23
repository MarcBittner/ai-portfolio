import { StrictMode, useCallback, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { getState, post, type State } from "./api";
import { Applications } from "./Applications";
import { Programs } from "./Programs";
import { Reports } from "./Reports";
import { Servicing } from "./Servicing";
import "./style.css";

export type Run = (work: () => Promise<string | void>) => Promise<void>;

const TABS = ["Applications", "Servicing and collections", "Program settings", "Reports"] as const;

function App() {
  const [state, setState] = useState<State | null>(null);
  const [tab, setTab] = useState<(typeof TABS)[number]>("Applications");
  const [note, setNote] = useState<{ text: string; bad: boolean } | null>(null);
  const load = useCallback(async () => setState(await getState()), []);

  useEffect(() => {
    load().catch((e: Error) => setNote({ text: e.message, bad: true }));
  }, [load]);

  const run: Run = async (work) => {
    setNote(null);
    try {
      const text = await work();
      await load();
      if (text) setNote({ text, bad: false });
    } catch (e) {
      setNote({ text: (e as Error).message, bad: true });
    }
  };

  return (
    <>
      <header>
        <div>
          <h1>Student loan program desk</h1>
          <p>
            For the finance team running a school&rsquo;s private loan program: decide applications, disburse, service,
            collect and report. All people, schools and figures are invented.
          </p>
        </div>
        <button className="quiet" onClick={() => run(async () => { await post("/api/reset"); return "Demo data reset."; })}>
          Reset demo data
        </button>
      </header>
      <nav>
        {TABS.map((t) => (
          <button key={t} className={t === tab ? "on" : ""} onClick={() => { setTab(t); setNote(null); }}>{t}</button>
        ))}
        {state && <span>Book date {state.book_date}</span>}
      </nav>
      {note && <div role="status" className={note.bad ? "note bad" : "note"}>{note.text}</div>}
      <main>
        {!state ? <p>Loading…</p>
          : tab === "Applications" ? <Applications state={state} run={run} />
          : tab === "Servicing and collections" ? <Servicing state={state} run={run} />
          : tab === "Program settings" ? <Programs state={state} run={run} />
          : <Reports state={state} />}
      </main>
    </>
  );
}

createRoot(document.getElementById("root")!).render(<StrictMode><App /></StrictMode>);
