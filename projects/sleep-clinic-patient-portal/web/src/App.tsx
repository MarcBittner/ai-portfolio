import { useCallback, useEffect, useState } from "react";
import { gql, PATIENT, type Patient, type QueueItem } from "./api";

const STAGE: Record<string, string> = {
  widen: "Widen the sleep window", hold: "Keep the schedule", tighten: "Tighten the sleep window",
  collecting: "Still collecting nights", "clinician-review": "With your care team", "no-data": "No data yet",
};

function Chart({ p }: { p: Patient }) {
  return (
    <div className="chart" role="img" aria-label="Sleep efficiency by night">
      {p.nights.slice(-7).map((n) => (
        <div key={n.date} className="col" title={`${n.date}: ${n.efficiency}%`}>
          <div className={"bar " + (n.efficiency < 80 ? "low" : n.efficiency < 85 ? "mid" : "ok")} style={{ height: `${Math.round(n.efficiency * 1.05)}px` }} />
          <span>{n.efficiency}%</span>
          <small>{n.date.slice(5)}</small>
        </div>
      ))}
    </div>
  );
}

function Card({ p }: { p: Patient }) {
  const s = p.summary;
  return (
    <section className="card" data-testid="summary">
      <h3>{STAGE[s.stage] ?? s.stage}</h3>
      <p className="advice">{s.advice}</p>
      <p className="meta">7-night average: {s.avgEfficiency}% efficiency · {s.avgLatency} min to fall asleep · {Math.floor(s.avgSleepMin / 60)}h {Math.round(s.avgSleepMin % 60)}m asleep</p>
      <Chart p={p} />
      {p.clinicianNotes.map((n, i) => <p key={i} className="note">Care team: {n}</p>)}
    </section>
  );
}

function LogForm({ p, onSaved }: { p: Patient; onSaved: () => void }) {
  const last = p.nights[p.nights.length - 1]?.date ?? "2026-12-01";
  const next = new Date(Date.parse(last) + 86400000).toISOString().slice(0, 10);
  const [f, setF] = useState({ date: next, latencyMin: 15, awakeMin: 15, sleepMin: 400, timeInBedMin: 450, mood: 3 });
  const [err, setErr] = useState("");
  useEffect(() => setF((x) => ({ ...x, date: next })), [next]);
  const num = (k: keyof typeof f) => (
    <input type="number" value={f[k] as number} onChange={(e) => setF({ ...f, [k]: Number(e.target.value) })} />
  );
  const save = async () => {
    setErr("");
    try {
      await gql(`mutation($p: ID!, $d: String!, $l: Int!, $a: Int!, $s: Int!, $t: Int!, $m: Int!) {
        logNight(patientId: $p, date: $d, latencyMin: $l, awakeMin: $a, sleepMin: $s, timeInBedMin: $t, mood: $m) { id } }`,
        { p: p.id, d: f.date, l: f.latencyMin, a: f.awakeMin, s: f.sleepMin, t: f.timeInBedMin, m: f.mood });
      onSaved();
    } catch (e) { setErr((e as Error).message); }
  };
  return (
    <section className="card">
      <h3>Log last night</h3>
      <div className="grid">
        <label>Date <input value={f.date} onChange={(e) => setF({ ...f, date: e.target.value })} /></label>
        <label>Minutes to fall asleep {num("latencyMin")}</label>
        <label>Minutes awake in the night {num("awakeMin")}</label>
        <label>Minutes asleep {num("sleepMin")}</label>
        <label>Minutes in bed {num("timeInBedMin")}</label>
        <label>Mood 1-5 {num("mood")}</label>
      </div>
      <button onClick={save}>Save night</button>
      {err && <p className="err" role="alert">{err}</p>}
    </section>
  );
}

function PatientView({ patients, reload }: { patients: Patient[]; reload: () => void }) {
  const [id, setId] = useState("p3");
  const p = patients.find((x) => x.id === id);
  if (!p) return null;
  const ask = async () => { await gql(`mutation($p: ID!) { requestReview(patientId: $p) { id } }`, { p: id }); reload(); };
  return (
    <>
      <div className="row">
        <label>Signed in as <select value={id} onChange={(e) => setId(e.target.value)}>{patients.map((x) => <option key={x.id} value={x.id}>{x.name}</option>)}</select></label>
        <span className="meta">{p.program}</span>
      </div>
      <Card p={p} />
      <LogForm p={p} onSaved={reload} />
      <button className="secondary" disabled={p.reviewRequested} onClick={ask}>{p.reviewRequested ? "Review requested" : "Ask my care team to review my diary"}</button>
    </>
  );
}

function ClinicianView({ queue, reload }: { queue: QueueItem[]; reload: () => void }) {
  const [note, setNote] = useState<Record<string, string>>({});
  const [err, setErr] = useState("");
  const resolve = async (id: string) => {
    setErr("");
    try { await gql(`mutation($p: ID!, $n: String!) { resolveReview(patientId: $p, note: $n) { id } }`, { p: id, n: note[id] ?? "" }); reload(); }
    catch (e) { setErr((e as Error).message); }
  };
  if (!queue.length) return <p className="card">Queue is empty.</p>;
  return (
    <>
      {err && <p className="err" role="alert">{err}</p>}
      {queue.map((q) => (
        <section className="card" key={q.patient.id} data-testid="queue-item">
          <h3>{q.patient.name} <small>{q.patient.program}</small></h3>
          <p className="advice">{q.reason}</p>
          <Chart p={q.patient} />
          <div className="row">
            <input placeholder="Clinician note" value={note[q.patient.id] ?? ""} onChange={(e) => setNote({ ...note, [q.patient.id]: e.target.value })} />
            <button onClick={() => resolve(q.patient.id)}>Resolve with note</button>
          </div>
        </section>
      ))}
    </>
  );
}

export function App() {
  const [tab, setTab] = useState<"patient" | "clinician">("patient");
  const [patients, setPatients] = useState<Patient[]>([]);
  const [queue, setQueue] = useState<QueueItem[]>([]);
  const [err, setErr] = useState("");
  const reload = useCallback(async () => {
    try {
      const d = await gql<{ patients: Patient[]; clinicQueue: QueueItem[] }>(
        `{ patients { ${PATIENT} } clinicQueue { reason severity patient { ${PATIENT} } } }`);
      setPatients(d.patients); setQueue(d.clinicQueue);
    } catch (e) { setErr((e as Error).message); }
  }, []);
  useEffect(() => { void reload(); }, [reload]);
  return (
    <main>
      <h1>Sleep clinic: patient diary and clinician queue</h1>
      <p className="meta">One Go GraphQL API behind two consumer-grade screens. All patients are invented; nothing here is medical advice.</p>
      <ol className="try">
        <li><b>Patient tab, Lena:</b> her average is under 85%, so the app says to tighten the sleep window. Log a night with 440 minutes asleep in 450 in bed and watch the advice change.</li>
        <li><b>Enter an impossible night</b> (500 minutes asleep, 450 in bed): the API rejects it.</li>
        <li><b>Ask for a review</b>, then open the <b>Clinician tab</b>: Dev K. is first (six nights under 80%), Lena second.</li>
        <li><b>Resolve</b> Lena's review with a note, then switch back and read the note on her card.</li>
      </ol>
      <nav>
        <button className={tab === "patient" ? "on" : ""} onClick={() => setTab("patient")}>Patient</button>
        <button className={tab === "clinician" ? "on" : ""} onClick={() => setTab("clinician")}>Clinician queue ({queue.length})</button>
      </nav>
      {err && <p className="err" role="alert">{err}</p>}
      {tab === "patient" ? <PatientView patients={patients} reload={reload} /> : <ClinicianView queue={queue} reload={reload} />}
    </main>
  );
}
