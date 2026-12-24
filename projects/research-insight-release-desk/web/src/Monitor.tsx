import { useEffect, useState } from "react";
import { api, type Monitor as Data, type Study, type Trace } from "./api";

export default function Monitor({ study }: { study: Study }) {
  const [data, setData] = useState<Data>();
  const [trace, setTrace] = useState<Trace>();
  const [gold, setGold] = useState<string[]>([]);
  const [note, setNote] = useState("");
  const load = () => api<Data>("/api/monitor").then(setData).catch((e) => setNote(e.message));
  useEffect(() => { load(); }, []);
  const openTrace = (id: number) => {
    setNote("");
    api<Trace>(`/api/trace/${id}`).then((t) => {
      setTrace(t);
      setGold(study.cases.find((c) => c.question === t.question)?.gold ?? []);
    }).catch((e) => setNote(e.message));
  };
  const addCase = () =>
    api<{ id: string }>("/api/cases", { question: trace!.question, gold })
      .then((c) => { setNote(`Added as ${c.id}. Run the release check again to include it.`); load(); })
      .catch((e) => setNote(e.message));
  const reset = () => api("/api/cases", undefined, "DELETE").then(() => { setNote("Added cases removed."); load(); });
  if (!data) return <section><p>{note || "Loading..."}</p></section>;
  return (
    <section>
      <h2>Alerts</h2>
      <div className="cards">
        {data.alerts.map((a) => (
          <details key={a.metric} className={a.days_over.length ? "alert" : ""}>
            <summary>
              <b>{a.name}</b>
              <span>limit {a.limit}{a.unit}, today {a.latest}{a.unit}</span>
              <span className={a.days_over.length ? "bad" : "good"}>
                {a.days_over.length ? `over on day ${a.days_over.join(", ")}` : "within limit"}
              </span>
            </summary>
            <ol>{a.runbook.map((s) => <li key={s}>{s}</li>)}</ol>
          </details>
        ))}
      </div>
      <h2>Seven days of answers</h2>
      <p className="muted">Days 1 to 7 are invented traffic. Your own questions are added to day 7.</p>
      <div className="scroll">
        <table>
          <thead><tr>{Object.keys(data.days[0]).map((k) => <th key={k}>{k.replace(/_/g, " ")}</th>)}</tr></thead>
          <tbody>{data.days.map((d) => <tr key={d.day}>{Object.entries(d).map(([k, v]) => <td key={k}>{v}</td>)}</tr>)}</tbody>
        </table>
      </div>
      <details><summary>The SQL behind this table</summary><pre>{data.sql}</pre></details>
      <h2>Traces to look at</h2>
      <div className="scroll">
        <table>
          <thead><tr><th>Trace</th><th>Day</th><th>Question</th><th>Problem</th><th>ms</th></tr></thead>
          <tbody>
            {data.traces.map((t) => (
              <tr key={t.id}>
                <td><button className="link" onClick={() => openTrace(t.id)}>open {t.id}</button></td>
                <td>{t.day}</td><td>{t.question}</td>
                <td>{t.status === "error" ? "model error" : t.flag || "none"}</td><td>{t.latency_ms}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {trace && (
        <div className="panel">
          <h3>Trace {trace.id}: {trace.question}</h3>
          {trace.detail ? (
            <>
              <div className="scroll">
                <table>
                  <thead><tr><th>Step</th><th>ms</th><th>What happened</th></tr></thead>
                  <tbody>{trace.detail.spans.map((s) => <tr key={s.name}><td>{s.name}</td><td>{s.ms}</td><td>{s.detail}</td></tr>)}</tbody>
                </table>
              </div>
              <p><b>Model wrote:</b> {trace.detail.raw}</p>
              <p><b>User saw:</b> {trace.detail.answer}</p>
            </>
          ) : (
            <p className="muted">Invented sample traffic keeps only the totals. Ask a question to get a trace with steps.</p>
          )}
          <p><b>Make it a test case.</b> Tick the responses a correct answer must rest on. Tick none if the study cannot answer.</p>
          <div className="ticks">
            {study.responses.map((r) => (
              <label key={r.id} title={r.text}>
                <input type="checkbox" checked={gold.includes(r.id)}
                  onChange={(e) => setGold(e.target.checked ? [...gold, r.id] : gold.filter((g) => g !== r.id))} />
                {r.id} {r.topic}
              </label>
            ))}
          </div>
          <button className="primary" onClick={addCase}>Add to test cases</button>
        </div>
      )}
      {note && <p className="warn">{note}</p>}
      {data.cases.length > 0 && (
        <p>Added cases: {data.cases.map((c) => c.id).join(", ")} <button onClick={reset}>Reset</button></p>
      )}
    </section>
  );
}
