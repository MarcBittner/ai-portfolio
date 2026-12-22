"use client";

import { useCallback, useEffect, useState } from "react";
import { gql } from "../lib/api";
import CareTeam from "./CareTeam";
import Session from "./Session";
import Access from "./Access";

const TABS = ["Patient session", "Outcomes", "Access health"] as const;

export default function Page() {
  const [tab, setTab] = useState<(typeof TABS)[number]>(TABS[0]);
  const [version, setVersion] = useState(0);
  const [patientId, setPatientId] = useState("1");
  const [error, setError] = useState("");

  const reset = useCallback(() => {
    setError("");
    gql("Reset")
      .then(() => {
        setPatientId("1");
        setVersion((v) => v + 1);
      })
      .catch((e: Error) => setError(e.message));
  }, []);

  useEffect(() => window.scrollTo(0, 0), [tab]);

  return (
    <main>
      <header>
        <div>
          <h1>Digital insomnia therapy program</h1>
          <p>Six weeks of cognitive behavioural therapy for insomnia, and the outcomes a health partner pays for.</p>
        </div>
        <button className="quiet" onClick={reset}>
          Reset sample data
        </button>
      </header>
      <nav aria-label="Views">
        {TABS.map((t) => (
          <button key={t} aria-current={t === tab ? "page" : undefined} onClick={() => setTab(t)}>
            {t}
          </button>
        ))}
      </nav>
      {error && <p role="alert">{error}</p>}
      {tab === "Patient session" && <Session key={version} patientId={patientId} onPick={setPatientId} />}
      {tab === "Outcomes" && <CareTeam key={version} />}
      {tab === "Access health" && <Access key={version} />}
      <footer>Invented patients and partners. Not medical advice.</footer>
    </main>
  );
}
