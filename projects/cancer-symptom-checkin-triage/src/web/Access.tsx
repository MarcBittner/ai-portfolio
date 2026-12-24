import { useCallback, useEffect, useState } from "react";
import { gql } from "./api.js";
import type { Ref } from "./App.js";
import { Badge, PatientSelect, time } from "./shared.js";

const STAFF = [
  { id: "eng-uk", label: "Engineer on the UK team, London" },
  { id: "eng-us", label: "Engineer in US hours, Virginia" },
  { id: "nurse-uk", label: "Priya Shah, nurse, England" },
  { id: "nurse-us", label: "Dana Ruiz, nurse, Florida" },
];

interface Opened {
  patient: { name: string; clinic: string };
  checkins: { id: number; createdAt: string; temperature: number; level: string; reasons: string[]; reviewedAt: string | null; overdue: boolean }[];
}
interface Row { id: number; at: string; actor: string; location: string; patientId: string; action: string; allowed: boolean }

export function Access({ roster }: { roster: Ref[] }) {
  const [staff, setStaff] = useState("eng-uk");
  const [patient, setPatient] = useState("P1");
  const [record, setRecord] = useState<Opened>();
  const [note, setNote] = useState("");
  const [error, setError] = useState("");
  const [audit, setAudit] = useState<Row[]>([]);

  const log = useCallback(() => {
    gql<Row[]>("{ audit { id at actor location patientId action allowed } }").then(setAudit, (e: Error) => setError(e.message));
  }, []);
  useEffect(log, [log]);
  useEffect(() => { setRecord(undefined); setNote(""); setError(""); }, [staff, patient]);

  const run = <T,>(query: string, done: (value: T) => void) =>
    gql<T>(query, { a: staff, p: patient }).then(
      (v) => { done(v); setError(""); log(); },
      (e: Error) => { setError(e.message); setRecord(undefined); setNote(""); log(); },
    );

  return (
    <section>
      <p>Support case: a US clinic says a red check-in was not reviewed in time. Who may open the record?</p>
      <div className="row">
        <label>
          Working as
          <select value={staff} onChange={(e) => setStaff(e.target.value)}>
            {STAFF.map((s) => <option key={s.id} value={s.id}>{s.label}</option>)}
          </select>
        </label>
        <PatientSelect roster={roster} value={patient} onChange={setPatient} />
      </div>
      <div className="row">
        <button onClick={() => run<Opened>(`mutation($a: ID!, $p: ID!) { openRecord(actor: $a, patient: $p) {
          patient { name clinic } checkins { id createdAt temperature level reasons reviewedAt overdue } } }`, setRecord)}>Open record</button>
        <button onClick={() => run<string>("mutation($a: ID!, $p: ID!) { handover(actor: $a, patient: $p) }", setNote)}>Write handover note</button>
      </div>
      {error && <p className="error" role="alert">{error}</p>}
      {note && <pre aria-label="Handover note">{note}</pre>}
      {record && (
        <>
          <h3>{record.patient.name}, {record.patient.clinic}</h3>
          <div className="scroll">
            <table>
              <thead><tr><th>Sent</th><th>Level</th><th>Temp</th><th>Why</th><th>Review</th></tr></thead>
              <tbody>
                {record.checkins.map((c) => (
                  <tr key={c.id}>
                    <td>{time(c.createdAt)}</td>
                    <td><Badge level={c.level} /></td>
                    <td>{c.temperature.toFixed(1)}</td>
                    <td>{c.reasons.join("; ")}</td>
                    <td>{c.reviewedAt ? time(c.reviewedAt) : c.overdue ? <span className="late">overdue</span> : "waiting"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
      <h2>Access log</h2>
      <div className="scroll">
        <table>
          <thead><tr><th>When</th><th>Who</th><th>From</th><th>Patient</th><th>Action</th><th>Result</th></tr></thead>
          <tbody>
            {audit.map((r) => (
              <tr key={r.id}>
                <td>{time(r.at)}</td><td>{r.actor}</td><td>{r.location}</td><td>{r.patientId}</td><td>{r.action}</td>
                <td className={r.allowed ? "" : "late"}>{r.allowed ? "allowed" : "refused"}</td>
              </tr>
            ))}
            {audit.length === 0 && <tr><td colSpan={6}>No record has been opened yet.</td></tr>}
          </tbody>
        </table>
      </div>
    </section>
  );
}
