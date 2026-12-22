import { useCallback, useEffect, useState } from "react";
import type { State } from "../../src/types";
import { api } from "./api";
import { Delivery } from "./Delivery";
import { FlagCard } from "./FlagCard";
import { Warehouse } from "./Warehouse";

export function App() {
  const [state, setState] = useState<State | null>(null);
  const [error, setError] = useState("");

  const call = useCallback(async (path: string, post?: unknown) => {
    try {
      setState(await api<State>(path, post));
      setError("");
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }, []);

  useEffect(() => {
    call("/api/state");
    const timer = setInterval(() => call("/api/state"), 1000);
    return () => clearInterval(timer);
  }, [call]);

  return (
    <main>
      <header>
        <div>
          <h1>Did I just break anything? Is anyone using my new feature?</h1>
          <p>
            Three feature flags on an invented online shop, with simulated traffic. Each answer comes from SQL over the
            event table, comparing users who got the feature with users who did not.
          </p>
        </div>
        <div className="actions">
          <label>
            <input type="checkbox" checked={state?.autoOff ?? false} onChange={(e) => call("/api/auto", { on: e.target.checked })} />
            Turn off broken flags automatically
          </label>
          <button onClick={() => call("/api/reset", {})}>Reset demo</button>
        </div>
      </header>
      {error && <p role="alert" className="error">{error}</p>}
      {!state ? (
        <p>Loading…</p>
      ) : (
        <>
          <section className="cards">
            {state.flags.map((f) => (
              <FlagCard key={f.key} flag={f} release={state.releases[f.key]} change={(patch) => call(`/api/flags/${f.key}`, patch)} />
            ))}
          </section>
          <Delivery fleet={state.fleet} version={state.version} cut={() => call("/api/fleet/cut", {})} />
          <Warehouse flags={state.flags} />
        </>
      )}
    </main>
  );
}
