import { useCallback, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import type { Outcome } from "../core/attribution.js";
import { call } from "./api.js";
import { ExperimentPanel, LedgerPanel, type Experiment, type LedgerView } from "./Desk.js";
import { ShopperScreen } from "./ShopperScreen.js";
import "./styles.css";

function App() {
  const [experiment, setExperiment] = useState<Experiment | null>(null);
  const [ledger, setLedger] = useState<LedgerView>({ clicks: [], outcomes: [] });
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [version, setVersion] = useState(0);

  const fail = (e: Error) => setError(e.message);
  const loadLedger = useCallback(() => void call<LedgerView>("/api/ledger").then(setLedger).catch(fail), []);
  const load = useCallback(() => {
    void call<Experiment>("/api/experiment").then(setExperiment).catch(fail);
    loadLedger();
  }, [loadLedger]);
  useEffect(load, [load]);

  const run = async () => {
    setBusy(true);
    await call<Experiment>("/api/experiment/run", {}).then(setExperiment).catch(fail);
    setBusy(false);
  };
  const postback = async (clickId: string, day: number) => {
    await call<Outcome>("/api/postback", { clickId, day, orderId: day ? `ord_late_${clickId}` : undefined })
      .then((o) => setMessage(`Order ${o.orderId}: ${o.status}.`))
      .catch(fail);
    loadLedger();
  };
  const reset = async () => {
    await call("/api/reset", {}).catch(fail);
    setMessage("");
    setError("");
    setVersion((v) => v + 1);
    load();
  };

  return (
    <>
      <header>
        <div>
          <h1>Does the new shopping search earn more?</h1>
          <p>Search offers as a shopper, follow a click to a credited order, then decide whether the new ranking ships. All offers, stores and shoppers are invented.</p>
        </div>
        <button className="quiet" onClick={reset}>Reset sample data</button>
      </header>
      {error ? <p role="alert" className="verdict stop">{error}</p> : null}
      <main>
        <section className="phone">
          <h2>Shopper app</h2>
          <ShopperScreen onLedger={loadLedger} version={version} />
        </section>
        <div className="desk">
          {experiment ? <ExperimentPanel data={experiment} onRun={run} busy={busy} /> : <p>Loading the experiment…</p>}
          <LedgerPanel data={ledger} onPostback={postback} message={message} />
        </div>
      </main>
    </>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
