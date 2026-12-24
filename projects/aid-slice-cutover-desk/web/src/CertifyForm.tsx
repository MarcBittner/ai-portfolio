import { useState } from "react";
import type { Act } from "./App";
import type { SliceState } from "./types";
import { campuses, money } from "./view";

export function CertifyForm({ state, busy, act }: { state: SliceState; busy: boolean; act: Act }) {
  const [id, setId] = useState(state.rows[0].studentId);
  const [credits, setCredits] = useState("7.5");
  const [status, setStatus] = useState("C");
  const [note, setNote] = useState("");
  const [failAt, setFailAt] = useState("none");
  const [campus, setCampus] = useState(state.rows[0].campus);
  const row = state.rows.find((r) => r.studentId === id)!;
  const now = state.owner === "new" ? row.new : row.old;

  return (
    <section className="certify">
      <h2>Certify a student, and break the relay</h2>
      <p>
        {id} has {now.credits} credits, {now.status === "C" ? "certified" : "withdrawn"}, {money(now.amount)} this term (version {now.version}).
      </p>
      <form onSubmit={(e) => {
        e.preventDefault();
        void act("PUT", `/api/certifications/${id}`, { credits: credits.trim() === "" ? null : Number(credits), status, note, version: now.version, failAt }, { role: "campus-officer", campus },
          failAt === "none" ? "Saved. The checks at the top show whether DB2 could take it." : "Saved. The college got its answer. Look at the relay.");
      }}>
        <label>Student
          <select value={id} onChange={(e) => { setId(e.target.value); setCampus(state.rows.find((r) => r.studentId === e.target.value)!.campus); }}>
            {state.rows.map((r) => <option key={r.studentId} value={r.studentId}>{r.studentId}, {campuses[r.campus]}</option>)}
          </select>
        </label>
        <label>Signed in as officer of
          <select value={campus} onChange={(e) => setCampus(e.target.value)}>
            {Object.entries(campuses).map(([k, name]) => <option key={k} value={k}>{name}</option>)}
          </select>
        </label>
        <label>Status
          <select value={status} onChange={(e) => setStatus(e.target.value)}>
            <option value="C">Certified</option>
            <option value="W">Withdrawn</option>
          </select>
        </label>
        <label>Credits<input type="number" min={0} max={24} step={0.5} required value={credits} onChange={(e) => setCredits(e.target.value)} /></label>
        <label className="full">Note<input value={note} maxLength={120} onChange={(e) => setNote(e.target.value)} /></label>
        <label className="full">Relay failure
          <select value={failAt} onChange={(e) => setFailAt(e.target.value)}>
            <option value="none">None</option>
            <option value="before-send">Stops before it sends the change</option>
            <option value="after-send">Stops after sending, before it notes that</option>
            <option value="after-apply">Stops after writing the copy, before the offset</option>
          </select>
        </label>
        <button disabled={busy}>Save certification</button>
      </form>
    </section>
  );
}
