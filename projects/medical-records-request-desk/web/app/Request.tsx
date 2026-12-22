"use client";
import { useState } from "react";
import { api, Detail, Reading } from "./types";

const SPECIAL: [string, string][] = [["psychotherapy", "Psychotherapy notes"], ["sud", "Substance use records"], ["hiv", "HIV results"]];

export default function RequestView({ d, onChange }: { d: Detail; onChange: (d: Detail) => void }) {
  const [names, setNames] = useState<string[]>([]);
  const [reading, setReading] = useState<Reading | null>(null);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const open = d.status !== "Released";

  async function act(label: string, work: () => Promise<void>) {
    setBusy(label);
    setError("");
    try { await work(); } catch (e) { setError((e as Error).message); }
    setBusy("");
  }
  const post = (label: string, path: string, body: unknown) =>
    act(label, async () => onChange(await api<Detail>(`/api/requests/${d.id}/${path}`, body)));

  return (
    <div>
      <section>
        <h2>{d.patient} <span className={`tag ${d.clock.state}`}>{d.status === "Released" ? "Released" : d.clock.days_left < 0 ? `${-d.clock.days_left} days overdue` : `${d.clock.days_left} days left`}</span></h2>
        <p className="muted">Born {d.dob}. From {d.requester} ({d.requester_type}), received {d.received}, due {d.due}.</p>
        <blockquote>{d.letter}</blockquote>
        <p className="muted">Scope on file: {d.scope_types.join(", ") || "none"}; {d.scope_from} to {d.scope_to}.</p>
        <button disabled={!!busy} onClick={() => act("read", async () => setReading(await api<Reading>(`/api/requests/${d.id}/read`, {})))}>
          {busy === "read" ? "Reading..." : "Read the letter with AI"}
        </button>
        {reading && (
          <div role="status">
            <p><b>{reading.source}</b> found: {reading.record_types.join(", ") || "no record type"}; {reading.from ?? "no start"} to {reading.to ?? "no end"}
              {reading.special.length > 0 && <>; asks by name for {reading.special.join(", ")}</>}.</p>
            <p className="muted">{reading.differs.length ? `Differs from the scope on file: ${reading.differs.join(", ")}.` : "Record types agree with the scope on file."}
              {reading.dropped.length > 0 && ` Not used: ${reading.dropped.join("; ")}.`}</p>
          </div>
        )}
      </section>

      <section>
        <h3>1. Permission to disclose</h3>
        <ul>{d.checks.map((c) => <li key={c.name}><span className={`tag ${c.ok ? "ok" : "no"}`}>{c.ok ? "Pass" : "Fail"}</span> {c.name} <span className="muted">{c.detail}</span></li>)}</ul>
        {open && (
          <div className="row">
            <span className="muted">The new form names:</span>
            {SPECIAL.map(([key, label]) => (
              <label key={key}><input type="checkbox" checked={names.includes(key)} onChange={(e) => setNames(e.target.checked ? [...names, key] : names.filter((n) => n !== key))} /> {label}</label>
            ))}
            <button disabled={!!busy} onClick={() => post("auth", "authorization", { names })}>Log a new signed authorization</button>
          </div>
        )}
      </section>

      <section>
        <h3>2. Which chart is this patient?</h3>
        <div className="scroll">
          <table>
            <thead><tr><th>Source and chart</th><th>Name, born, address</th><th>Match</th><th></th></tr></thead>
            <tbody>
              {d.candidates.map((c) => (
                <tr key={c.id} className={d.chart_id === c.id ? "on" : ""}>
                  <td>{c.source}<br /><span className="muted">{c.mrn}</span></td>
                  <td>{c.name}<br /><span className="muted">{c.dob}, {c.address}</span></td>
                  <td>{c.score}/100<br /><span className="muted">{c.why.join(", ")}</span></td>
                  <td>{d.chart_id === c.id ? <span className="tag ok">Confirmed</span> : open && <button disabled={!!busy} onClick={() => post("match", "match", { chart_id: c.id })}>Confirm this chart</button>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section>
        <h3>3. What goes in the package</h3>
        {d.documents.length === 0 ? <p className="muted">Confirm a chart to pull records from every connected source.</p> : (
          <div className="scroll">
            <table>
              <thead><tr><th>Record</th><th>Date</th><th>Pages</th><th>Decision</th></tr></thead>
              <tbody>
                {d.documents.map((x) => (
                  <tr key={x.id}>
                    <td>{x.title}<br /><span className="muted">{x.source}</span></td>
                    <td>{x.service_date}</td><td>{x.pages}</td>
                    <td>{x.withheld ? <><span className="tag no">Withheld</span><br /><span className="muted">{x.withheld}</span></> : <span className="tag ok">Included</span>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {open ? (
          <>
            {d.blockers.length > 0 && <ul className="stop">{d.blockers.map((b) => <li key={b}>{b}</li>)}</ul>}
            <button className="primary" disabled={!!busy || d.blockers.length > 0} onClick={() => post("release", "release", {})}>Release records</button>
          </>
        ) : d.package && (
          <p role="status"><b>Released {d.package.included.length} records, {d.package.pages} pages, to {d.requester}.</b> {d.package.withheld.length} withheld.</p>
        )}
        {error && <p className="stop" role="alert">{error}</p>}
      </section>

      <section>
        <h3>Audit trail</h3>
        <ul>{d.audit.map((a, i) => <li key={i}><span className="muted">{new Date(a.at).toLocaleString()}</span> {a.event}</li>)}</ul>
      </section>
    </div>
  );
}
