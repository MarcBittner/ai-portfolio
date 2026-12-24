import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { api } from "./api.ts";
import { Dispatch } from "./Dispatch.tsx";
import { Quote } from "./Quote.tsx";
import type { Desk } from "./types.ts";

function App() {
  const [desk, setDesk] = useState<Desk>();
  const [error, setError] = useState<string>();
  const [tab, setTab] = useState<"quote" | "dispatch">("quote");
  const [epoch, setEpoch] = useState(0);

  useEffect(() => { api<Desk>("/api/state").then((r) => (r.error !== undefined ? setError(r.error) : setDesk(r.data))); }, []);

  if (!desk) return <p className="note">{error ?? "Loading the desk…"}</p>;
  return (
    <main>
      <header>
        <h1>Charter quote and dispatch desk</h1>
        <p>Price a charter trip across every tail: positioning, fuel stops and empty legs included. Then watch live flight data and catch the delay that breaks the next departure. Operator, aircraft and rates are invented.</p>
        <nav>
          <button className={tab === "quote" ? "on" : ""} onClick={() => setTab("quote")}>Quote a trip</button>
          <button className={tab === "dispatch" ? "on" : ""} onClick={() => setTab("dispatch")}>
            Dispatch board{desk.conflicts.length > 0 && <span className="count">{desk.conflicts.length}</span>}
          </button>
          <button className="quiet" onClick={async () => { const r = await api<Desk>("/api/reset", {}); if (r.error === undefined) { setDesk(r.data); setEpoch(epoch + 1); } }}>Reset sample data</button>
        </nav>
      </header>
      <div key={epoch}>
        <div hidden={tab !== "quote"}><Quote desk={desk} onBooked={setDesk} /></div>
        {tab === "dispatch" && <Dispatch desk={desk} onChange={setDesk} />}
      </div>
    </main>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
