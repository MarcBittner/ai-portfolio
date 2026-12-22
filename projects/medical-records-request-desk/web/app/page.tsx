"use client";
import { useCallback, useEffect, useState } from "react";
import RequestView from "./Request";
import { api, Detail, Queue } from "./types";

export default function Desk() {
  const [queue, setQueue] = useState<Queue | null>(null);
  const [detail, setDetail] = useState<Detail | null>(null);
  const [status, setStatus] = useState("Open");
  const [q, setQ] = useState("");
  const [cursors, setCursors] = useState<string[]>([""]);
  const [error, setError] = useState("");
  const after = cursors[cursors.length - 1];

  const load = useCallback(async () => {
    try {
      const p = new URLSearchParams({ status, q, after });
      setQueue(await api<Queue>(`/api/queue?${p}`));
      setError("");
    } catch (e) { setError((e as Error).message); }
  }, [status, q, after]);
  useEffect(() => { load(); }, [load]);

  const show = async (id: number) => {
    try { setDetail(await api<Detail>(`/api/requests/${id}`)); } catch (e) { setError((e as Error).message); }
  };
  const first = queue?.rows[0]?.id;
  useEffect(() => { if (!detail && first) show(first); }, [detail, first]);

  const reset = async () => {
    await api("/api/reset", {});
    setDetail(null); setStatus("Open"); setQ(""); setCursors([""]);
    await load();
  };

  return (
    <>
      <header>
        <h1>Medical records request desk</h1>
        <p>A request for a patient&apos;s records must reach the right chart, under valid permission, with nothing extra, on time. All people and records here are invented.</p>
      </header>
      <main>
        <section>
          <h2>Request queue</h2>
          {queue && (
            <div className="tiles">
              <div className="tile">Open<b>{queue.counts.open}</b></div>
              <div className="tile">Overdue<b>{queue.counts.overdue}</b></div>
              <div className="tile">Due in 7 days<b>{queue.counts.soon}</b></div>
              <div className="tile">Released<b>{queue.counts.released.toLocaleString()}</b></div>
            </div>
          )}
          <div className="row">
            <input aria-label="Search patient" placeholder="Search patient" value={q} onChange={(e) => { setQ(e.target.value); setCursors([""]); }} />
            <select aria-label="Status" value={status} onChange={(e) => { setStatus(e.target.value); setCursors([""]); }}>
              <option>Open</option><option>Released</option>
            </select>
            <button onClick={reset}>Reset sample data</button>
          </div>
          {error && <p className="stop" role="alert">{error}</p>}
          <div className="scroll">
            <table>
              <thead><tr><th>Patient</th><th>Requester</th><th>Due</th></tr></thead>
              <tbody>
                {queue?.rows.map((r) => (
                  <tr key={r.id} className={`pick ${detail?.id === r.id ? "on" : ""}`} onClick={() => show(r.id)}>
                    <td><button onClick={() => show(r.id)}>{r.patient}</button></td>
                    <td>{r.requester}<br /><span className="muted">{r.purpose}</span></td>
                    <td><span className={`tag ${r.clock.state}`}>{r.due}</span></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="row">
            <button disabled={cursors.length === 1} onClick={() => setCursors(cursors.slice(0, -1))}>Previous page</button>
            <button disabled={!queue?.next} onClick={() => queue?.next && setCursors([...cursors, queue.next])}>Next page</button>
          </div>
        </section>
        <div>{detail ? <RequestView key={detail.id} d={detail} onChange={(d) => { setDetail(d); load(); }} /> : <section>Loading...</section>}</div>
      </main>
    </>
  );
}
