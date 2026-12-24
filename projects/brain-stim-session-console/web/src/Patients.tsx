import type { Patient } from "./api";
import { points } from "./view";

function Chart({ patient }: { patient: Patient }) {
  const w = 320, h = 135;
  const pts = points(patient.sessions, patient.planned, w, h);
  const line = (score: number) => h - (h * score) / 27;
  return (
    <svg viewBox={`-28 -10 ${w + 40} ${h + 34}`} className="chart" role="img" aria-label={`PHQ-9 by session for ${patient.code}`}>
      {[0, 5, 10, 15, 20, 27].map((v) => <g key={v}><path d={`M0 ${line(v)}H${w}`} className="gridline" /><text x={-8} y={line(v) + 3} textAnchor="end">{v}</text></g>)}
      <text x={w} y={line(5) - 3} textAnchor="end" className="remit">remission below 5</text>
      <polyline points={pts.map((p) => `${p.x},${p.y}`).join(" ")} />
      {pts.map((p) => <circle key={p.number} cx={p.x} cy={p.y} r={3}><title>Session {p.number}: PHQ-9 {p.score}</title></circle>)}
      <text x={0} y={h + 18}>session 1</text>
      <text x={w} y={h + 18} textAnchor="end">session {patient.planned}</text>
    </svg>
  );
}

export function Patients({ patients, code, choose, treat }: { patients: Patient[]; code: string; choose: (c: string) => void; treat: () => void }) {
  const patient = patients.find((p) => p.code === code);
  return (
    <section>
      <div className="card scroll">
        <table>
          <thead><tr><th>Patient</th><th>Age</th><th>Sessions</th><th>PHQ-9 first</th><th>PHQ-9 latest</th><th>Status</th></tr></thead>
          <tbody>
            {patients.map((p) => (
              <tr key={p.code} className={p.code === code ? "on" : ""}>
                <td><button className="link" onClick={() => choose(p.code)}>{p.code}</button></td>
                <td>{p.age}</td><td>{p.done} of {p.planned}</td><td>{p.baseline ?? "-"}</td><td>{p.latest ?? "-"}</td><td>{p.status}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {patient && (
        <div className="grid">
          <div className="card">
            <h2>{patient.code}: depression score over the course</h2>
            {patient.baseline === null ? <p className="muted">No score yet.</p> : <Chart patient={patient} />}
            <button onClick={treat}>Treat {patient.code}</button>
          </div>
          <div className="card scroll tall">
            <h2>Sessions</h2>
            <table>
              <thead><tr><th>#</th><th>Pulses</th><th>Auto-pauses</th><th>Max offset</th><th>PHQ-9</th><th>Outcome</th></tr></thead>
              <tbody>
                {[...patient.sessions].reverse().map((s, i) => (
                  <tr key={i}><td>{s.number}</td><td>{s.pulses}/{s.planned_pulses}</td><td>{s.pauses}</td><td>{s.max_offset_mm.toFixed(1)} mm</td><td>{s.phq9 ?? "-"}</td><td>{s.outcome}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </section>
  );
}
