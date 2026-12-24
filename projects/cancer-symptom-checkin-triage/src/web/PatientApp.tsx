import { useCallback, useEffect, useState } from "react";
import { gql } from "./api.js";
import type { Ref } from "./App.js";
import { Badge, PatientSelect, time } from "./shared.js";

const SYMPTOMS = [
  ["nausea", "Nausea or vomiting"],
  ["diarrhoea", "Diarrhoea"],
  ["fatigue", "Tiredness"],
  ["pain", "Pain"],
  ["mouthSores", "Sore mouth"],
  ["breathlessness", "Breathlessness"],
  ["tingling", "Tingling in hands or feet"],
] as const;
const WORDS = ["None", "Mild", "Moderate", "Severe"];
const NONE = Object.fromEntries(SYMPTOMS.map(([k]) => [k, 0]));

interface Entry { id: number; createdAt: string; level: string; reviewedAt: string | null; reviewedBy: string | null }
interface View {
  patient: { treatment: string; shareSymptoms: boolean; shareAppointments: boolean; caregiver: string; nextAppointment: string };
  checkins: Entry[];
}

const ADVICE: Record<string, string> = {
  red: "Call your oncology helpline now. Do not wait for a reply here.",
  amber: "Your care team will review this within a day. Call the helpline if it gets worse.",
  green: "Saved. Nothing here needs a call today.",
};

export function PatientApp({ roster, patient, onPatient }: { roster: Ref[]; patient: string; onPatient: (id: string) => void }) {
  const [view, setView] = useState<View>();
  const [temperature, setTemperature] = useState("36.8");
  const [grades, setGrades] = useState<Record<string, number>>(NONE);
  const [sent, setSent] = useState<{ level: string; reasons: string[] }>();
  const [error, setError] = useState("");

  const load = useCallback(() => {
    gql<View>(`query($p: ID!) { patientView(patient: $p) {
      patient { treatment shareSymptoms shareAppointments caregiver nextAppointment }
      checkins { id createdAt level reviewedAt reviewedBy } } }`, { p: patient }).then(setView, (e: Error) => setError(e.message));
  }, [patient]);
  useEffect(() => {
    setSent(undefined);
    setGrades(NONE);
    setError("");
    load();
  }, [load]);

  const submit = () =>
    gql<{ level: string; reasons: string[] }>(
      "mutation($p: ID!, $t: Float!, $g: GradesInput!) { submitCheckin(patient: $p, temperature: $t, grades: $g) { level reasons } }",
      { p: patient, t: Number(temperature), g: grades },
    ).then((r) => { setSent(r); setError(""); load(); }, (e: Error) => setError(e.message));

  const share = (symptoms: boolean, appointments: boolean) => {
    if (view) setView({ ...view, patient: { ...view.patient, shareSymptoms: symptoms, shareAppointments: appointments } });
    return gql("mutation($p: ID!, $s: Boolean!, $a: Boolean!) { setSharing(patient: $p, symptoms: $s, appointments: $a) }", { p: patient, s: symptoms, a: appointments })
      .then(load, (e: Error) => { setError(e.message); load(); });
  };

  return (
    <section className="phone">
      <PatientSelect roster={roster} value={patient} onChange={onPatient} />
      {view && <p className="small">{view.patient.treatment}. Next appointment {time(view.patient.nextAppointment)}.</p>}
      <h2>How are you today?</h2>
      <label>
        Temperature (C)
        <input inputMode="decimal" value={temperature} onChange={(e) => setTemperature(e.target.value)} />
      </label>
      {SYMPTOMS.map(([key, label]) => (
        <fieldset key={key}>
          <legend>{label}</legend>
          <div className="grades">
            {WORDS.map((w, i) => (
              <label key={w} className={grades[key] === i ? "chip on" : "chip"}>
                <input type="radio" name={key} checked={grades[key] === i} onChange={() => setGrades({ ...grades, [key]: i })} />
                {w}
              </label>
            ))}
          </div>
        </fieldset>
      ))}
      <button className="wide" onClick={submit}>Send check-in</button>
      {error && <p className="error" role="alert">{error}</p>}
      {sent && (
        <div className={`card ${sent.level}`} role="status">
          <h3><Badge level={sent.level} /> {ADVICE[sent.level]}</h3>
          <ul>{sent.reasons.map((r) => <li key={r}>{r}</li>)}</ul>
        </div>
      )}
      {view && (
        <>
          <h2>Who can see</h2>
          <p className="small">{view.patient.caregiver}</p>
          <label className="check">
            <input type="checkbox" checked={view.patient.shareSymptoms} onChange={(e) => share(e.target.checked, view.patient.shareAppointments)} />
            Share my latest symptoms
          </label>
          <label className="check">
            <input type="checkbox" checked={view.patient.shareAppointments} onChange={(e) => share(view.patient.shareSymptoms, e.target.checked)} />
            Share my next appointment
          </label>
          <h2>Recent check-ins</h2>
          <ul className="plain">
            {view.checkins.map((c) => (
              <li key={c.id}>
                <Badge level={c.level} /> {time(c.createdAt)} {c.reviewedAt ? `seen by ${c.reviewedBy}` : "waiting for review"}
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  );
}
