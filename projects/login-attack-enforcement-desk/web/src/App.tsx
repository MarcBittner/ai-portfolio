import { useEffect, useState } from "react";
import { call } from "./api";
import { Defense } from "./Defense";
import { Findings } from "./Findings";
import type { State } from "./types";

export function App() {
  const [state, setState] = useState<State | null>(null);
  const [tab, setTab] = useState<"attack" | "backlog">("attack");
  const [error, setError] = useState("");
  const send = async (path: string, body?: unknown, method = "POST") => {
    try {
      setState(await call<State>(path, body, method));
      setError("");
    } catch (e) {
      setError((e as Error).message);
      setState(await call<State>("/api/state"));
    }
  };
  useEffect(() => {
    void send("/api/state", undefined, "GET");
  }, []);
  if (!state) return <main>{error || "Loading…"}</main>;
  return (
    <main>
      <header>
        <div>
          <h1>Login attack desk</h1>
          <p>Credential stuffing is hitting player sign-in on web and mobile. Stop account takeover without locking out real players.</p>
        </div>
        <button onClick={() => send("/api/reset")}>Reset demo</button>
      </header>
      <nav>
        <button className={tab === "attack" ? "on" : ""} onClick={() => setTab("attack")}>Active attack</button>
        <button className={tab === "backlog" ? "on" : ""} onClick={() => setTab("backlog")}>Bounty and fix deadlines</button>
      </nav>
      {error && <p className="error" role="alert">{error}</p>}
      {tab === "attack" ? <Defense state={state} send={send} /> : <Findings state={state} send={send} />}
      <footer>All players, traffic and findings are invented.</footer>
    </main>
  );
}
