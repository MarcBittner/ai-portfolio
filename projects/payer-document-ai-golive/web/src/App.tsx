import { useEffect, useState } from "react";
import { call, type State } from "./api";
import GoLive from "./GoLive";
import Guide from "./Guide";
import Integration from "./Integration";
import Review from "./Review";
import Tests from "./Tests";

const TABS = [
  ["golive", "Go-live"],
  ["review", "Review"],
  ["integration", "Integration"],
  ["tests", "Test set"],
  ["guide", "Security and guide"],
] as const;

export type Act = (path: string, method?: string, body?: unknown) => Promise<void>;

export default function App() {
  const [state, setState] = useState<State | null>(null);
  const [tab, setTab] = useState("golive");
  const [docId, setDocId] = useState("PA-7001");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const act: Act = async (path, method = "POST", body) => {
    setBusy(true);
    setError("");
    try {
      setState(await call<State>(path, method, body));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  useEffect(() => {
    act("/api/state", "GET");
  }, []);

  if (!state) return <main><p>{error || "Loading the go-live desk…"}</p></main>;

  const open = (next: string) => {
    setTab(next);
    setError("");
  };

  return (
    <main>
      <header>
        <div>
          <h1>Payer document AI go-live desk</h1>
          <p>
            {state.plan} is putting AI reading of prior authorization requests into its claims system. Invented plan,
            members and documents.
          </p>
        </div>
        <button className="quiet" onClick={() => act("/api/reset")}>Start over</button>
      </header>
      <nav>
        {TABS.map(([id, label]) => (
          <button key={id} className={tab === id ? "on" : ""} onClick={() => open(id)}>{label}</button>
        ))}
      </nav>
      {error && <p className="error" role="alert">{error}</p>}
      {tab === "golive" && <GoLive state={state} go={open} pick={(id) => { setDocId(id); open("review"); }} />}
      {tab === "review" && <Review state={state} act={act} busy={busy} docId={docId} setDocId={setDocId} />}
      {tab === "integration" && <Integration state={state} act={act} busy={busy} />}
      {tab === "tests" && <Tests state={state} act={act} />}
      {tab === "guide" && <Guide state={state} />}
    </main>
  );
}
