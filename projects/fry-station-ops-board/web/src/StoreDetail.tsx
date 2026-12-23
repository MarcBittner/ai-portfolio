import { useEffect, useState } from "react";
import { call } from "./api";
import { HourlyBars, Timeline } from "./charts";
import type { Detail, Fleet, Report } from "./types";

export function StoreDetail({ id, version, shift }: { id: string; version: number; shift: Fleet["shift"] }) {
  const [detail, setDetail] = useState<Detail>();
  const [report, setReport] = useState<Report>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let current = true;
    setReport(undefined);
    setError("");
    call<Detail>(`/api/stores/${id}`).then((d) => current && setDetail(d), (e) => current && setError(e.message));
    return () => { current = false; };
  }, [id, version]);

  if (error) return <p role="alert">{error}</p>;
  if (!detail || detail.store.id !== id) return <p>Loading store…</p>;
  const write = async () => {
    setBusy(true);
    try {
      setReport(await call<Report>(`/api/stores/${id}/report`, undefined, "POST"));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="card">
      <h2>{detail.store.name}</h2>
      <Timeline segments={detail.segments} from={shift.from} to={shift.to} />
      {detail.gaps.map((g) => (
        <p key={g.from} className="gap">
          No signal from {g.from} to {g.to} ({g.minutes} min). Not counted as running or stopped.
        </p>
      ))}
      <h3>Baskets by hour</h3>
      <p className="hint">Bar: cooked. Line: forecast.</p>
      <HourlyBars hours={detail.hours} />
      <h3>Faults and what to do</h3>
      {detail.faults.length === 0 ? <p>No faults reported.</p> : (
        <div className="scroll">
          <table>
            <thead><tr><th>Time</th><th>Fault</th><th>Minutes</th><th>Action</th></tr></thead>
            <tbody>
              {detail.faults.map((f) => (
                <tr key={f.from}><td>{f.from} to {f.to}</td><td>{f.label}</td><td>{f.minutes}</td><td>{f.action}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <button onClick={write} disabled={busy}>{busy ? "Writing…" : "Write shift report with AI"}</button>
      {report && (
        <blockquote>
          <p>{report.text}</p>
          <footer>Written by: {report.source}. Check: {report.checked}.</footer>
        </blockquote>
      )}
    </section>
  );
}
