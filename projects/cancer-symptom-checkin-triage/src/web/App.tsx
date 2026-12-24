import { useCallback, useEffect, useState } from "react";
import { gql } from "./api.js";
import { Access } from "./Access.js";
import { Caregiver } from "./Caregiver.js";
import { PatientApp } from "./PatientApp.js";
import { Worklist } from "./Worklist.js";

const TABS = ["Nurse worklist", "Patient check-in", "Caregiver", "US data access"] as const;
type Tab = (typeof TABS)[number];

export interface Ref {
  id: string;
  name: string;
  region: string;
}

export function App() {
  const [tab, setTab] = useState<Tab>("Nurse worklist");
  const [roster, setRoster] = useState<Ref[]>([]);
  const [patient, setPatient] = useState("P2");
  const [version, setVersion] = useState(0);
  const [error, setError] = useState("");

  const load = useCallback(() => {
    gql<Ref[]>("{ roster { id name region } }").then(
      (r) => {
        setRoster(r);
        setError("");
      },
      (e: Error) => {
        setError(e.message);
        setTimeout(load, 4000);
      },
    );
  }, []);
  useEffect(load, [load]);

  const reset = () =>
    gql("mutation { reset }").then(() => setVersion((v) => v + 1), (e: Error) => setError(e.message));

  return (
    <main>
      <header>
        <h1>Cancer symptom check-ins, one picture for patient, nurse and caregiver</h1>
        <p>A patient on treatment reports symptoms. The nurse sees the urgent ones first. A caregiver sees only what the patient shares. US records open only from inside the US.</p>
        <p className="small">
          Invented people and readings. Not medical advice.{" "}
          <button className="link" onClick={reset}>Reset demo data</button>
        </p>
      </header>
      <nav>
        {TABS.map((t) => (
          <button key={t} className={t === tab ? "tab on" : "tab"} onClick={() => setTab(t)}>{t}</button>
        ))}
      </nav>
      {error && <p className="error">{error}</p>}
      {roster.length > 0 && (
        <div key={version}>
          {tab === "Nurse worklist" && <Worklist />}
          {tab === "Patient check-in" && <PatientApp roster={roster} patient={patient} onPatient={setPatient} />}
          {tab === "Caregiver" && <Caregiver roster={roster} patient={patient} onPatient={setPatient} />}
          {tab === "US data access" && <Access roster={roster} />}
        </div>
      )}
    </main>
  );
}
