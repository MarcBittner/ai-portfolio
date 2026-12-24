import { useEffect, useState } from "react";
import { gql } from "./api.js";
import type { Ref } from "./App.js";
import { Badge, PatientSelect, time } from "./shared.js";

interface View {
  caregiver: string;
  patientName: string;
  symptoms: { level: string; reasons: string[]; createdAt: string } | null;
  nextAppointment: string | null;
}

export function Caregiver({ roster, patient, onPatient }: { roster: Ref[]; patient: string; onPatient: (id: string) => void }) {
  const [view, setView] = useState<View>();
  const [error, setError] = useState("");
  useEffect(() => {
    gql<View>("query($p: ID!) { caregiverView(patient: $p) { caregiver patientName symptoms { level reasons createdAt } nextAppointment } }", { p: patient })
      .then(setView, (e: Error) => setError(e.message));
  }, [patient]);

  return (
    <section className="phone">
      <PatientSelect roster={roster} value={patient} onChange={onPatient} />
      {error && <p className="error">{error}</p>}
      {view && (
        <>
          <h2>{view.caregiver}, caring for {view.patientName}</h2>
          {view.symptoms ? (
            <div className={`card ${view.symptoms.level}`}>
              <h3><Badge level={view.symptoms.level} /> Check-in of {time(view.symptoms.createdAt)}</h3>
              <ul>{view.symptoms.reasons.map((r) => <li key={r}>{r}</li>)}</ul>
              {view.symptoms.level === "red" && <p><strong>Help them call the oncology helpline now.</strong></p>}
            </div>
          ) : (
            <p className="note">Symptoms are not shared with you.</p>
          )}
          <p>{view.nextAppointment ? `Next appointment: ${time(view.nextAppointment)}` : "Appointments are not shared with you."}</p>
          <p className="small">The server leaves unshared parts out of its answer. The patient changes this on the Patient check-in tab.</p>
        </>
      )}
    </section>
  );
}
