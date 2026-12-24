import { useEffect, useState } from "react";
import { call, workspace, type Patient } from "./api";
import { Patients } from "./Patients";
import { Sync } from "./Sync";
import { Treat } from "./Treat";

const TABS = ["Treatment", "Patients", "Cloud sync"] as const;

export function App() {
  const [ws, setWs] = useState("");
  const [patients, setPatients] = useState<Patient[]>([]);
  const [tab, setTab] = useState<(typeof TABS)[number]>("Treatment");
  const [code, setCode] = useState("P-1042");
  const [error, setError] = useState("");
  const [generation, setGeneration] = useState(0);
  const load = (id = ws) => call<Patient[]>(id, "/api/patients").then(setPatients).catch((e: Error) => setError(e.message));

  useEffect(() => {
    workspace().then((id) => { setWs(id); load(id); }).catch((e: Error) => setError(e.message));
  }, []);

  return (
    <main>
      <header>
        <h1>Brain stimulation session console</h1>
        <p>For the clinic operator treating depression: keep the coil on target, deliver every pulse or know why not, and get the session to the chart safely.</p>
        <p className="notice">Demonstration with a simulated stimulator and invented patients. Not a medical device.</p>
        <nav>
          {TABS.map((t) => <button key={t} className={t === tab ? "on" : ""} onClick={() => setTab(t)}>{t}</button>)}
          <button onClick={() => call(ws, "/api/reset", undefined, "POST").then(() => { setGeneration(generation + 1); load(); })}>Reset sample data</button>
        </nav>
      </header>
      {error && <p className="alert">{error}</p>}
      {ws && patients.length > 0 && (
        <>
          {/* Stays mounted so switching tabs never stops a running session. */}
          <div hidden={tab !== "Treatment"}><Treat key={generation} ws={ws} patients={patients} code={code} choose={setCode} saved={() => load()} /></div>
          {tab === "Patients" && <Patients patients={patients} code={code} choose={setCode} treat={() => setTab("Treatment")} />}
          {tab === "Cloud sync" && <Sync key={generation} ws={ws} changed={() => load()} />}
        </>
      )}
    </main>
  );
}
