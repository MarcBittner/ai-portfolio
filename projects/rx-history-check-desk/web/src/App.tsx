import { useCallback, useEffect, useState } from "react";
import { call } from "./api";
import { Review } from "./Review";
import type { Detail, QueueItem } from "./types";
import { LEVEL } from "./view";

export function App() {
  const [queue, setQueue] = useState<QueueItem[]>([]);
  const [detail, setDetail] = useState<Detail | null>(null);
  const [error, setError] = useState("");
  const [round, setRound] = useState(0);

  const open = useCallback(async (id: number) => {
    try { setDetail(await call<Detail>(`/api/prescriptions/${id}`)); } catch (e) { setError((e as Error).message); }
  }, []);
  const refresh = useCallback(async () => {
    try {
      const q = await call<QueueItem[]>("/api/queue");
      setQueue(q);
      return q;
    } catch (e) { setError((e as Error).message); return []; }
  }, []);
  useEffect(() => { refresh().then((q) => q[0] && open(q[0].id)); }, [refresh, open, round]);

  const reset = async () => {
    await call("/api/reset", {});
    setDetail(null);
    setRound((n) => n + 1);
  };

  return (
    <main>
      <header>
        <h1>Prescription history check desk</h1>
        <p>Controlled substance prescriptions waiting for a pharmacist. Each one is checked against the patient's fill
          history before it is dispensed. All patients and records are invented.</p>
        <button className="ghost" onClick={reset}>Reset demo data</button>
      </header>
      {error && <p role="alert">{error}</p>}
      <div className="layout">
        <nav aria-label="Prescription queue">
          <h2>Queue</h2>
          {queue.map((q) => (
            <button key={q.id} className={`item ${detail?.rx.id === q.id ? "selected" : ""}`}
              aria-current={detail?.rx.id === q.id} onClick={() => open(q.id)}>
              <b>{q.patient}</b>
              <span>{q.drug} {q.strength_mg} mg</span>
              <span className={`badge ${q.check}`}>{LEVEL[q.check]}</span>
              <small>{q.status}</small>
            </button>
          ))}
        </nav>
        {detail && <Review key={`${round}-${detail.rx.id}`} detail={detail} onChange={(d) => { setDetail(d); refresh(); }} />}
      </div>
    </main>
  );
}
