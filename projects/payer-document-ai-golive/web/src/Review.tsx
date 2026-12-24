import { useState } from "react";
import { call, type Fields, type State } from "./api";
import type { Act } from "./App";
import Source from "./Source";

type Sample = { fields: Fields; reader: string; problems: string[] };

export default function Review(
  { state, act, busy, docId, setDocId }:
  { state: State; act: Act; busy: boolean; docId: string; setDocId: (id: string) => void },
) {
  const doc = state.docs.find((d) => d.id === docId) ?? state.docs[0];
  const [field, setField] = useState("service_date");
  const [value, setValue] = useState("");
  const [reason, setReason] = useState("");
  const [text, setText] = useState("Member ID: LMH-440128\nPatient: Dana Whitlock\nCPT 73721\nDate of service: 01/20/2027");
  const [sample, setSample] = useState<Sample | null>(null);
  const [sampleError, setSampleError] = useState("");

  const readSample = async (reader: string) => {
    setSampleError("");
    try {
      setSample(await call<Sample>("/api/try", "POST", { text, with: reader }));
    } catch (e) {
      setSample(null);
      setSampleError((e as Error).message);
    }
  };

  return (
    <>
      <label>Request
        <select value={doc.id} onChange={(e) => setDocId(e.target.value)}>
          {state.docs.map((d) => <option key={d.id} value={d.id}>{d.id}, {d.status}</option>)}
        </select>
      </label>
      <div className="split">
        <section>
          <h2>Source document</h2>
          <Source text={doc.text} fields={doc.fields} />
        </section>
        <section>
          <h2>What was read</h2>
          <p className="muted">Read by {doc.reader}</p>
          <div className="scroll">
            <table>
              <thead><tr><th>Field</th><th>Value</th><th>Where from</th></tr></thead>
              <tbody>
                {Object.entries(state.labels).map(([key, label]) => (
                  <tr key={key}>
                    <td>{label}</td>
                    <td>{doc.fields[key].value || "not read"}</td>
                    <td>
                      {doc.overrides[key]
                        ? `reviewer: ${doc.overrides[key].reason}`
                        : doc.fields[key].rejected
                          ? `dropped "${doc.fields[key].rejected}", not in the document`
                          : doc.fields[key].quote ? `"${doc.fields[key].quote}"` : ""}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {doc.problems.length > 0
            ? <ul className="bad">{doc.problems.map((p) => <li key={p}>{p}</li>)}</ul>
            : <p className="good">All plan checks pass.</p>}
          <p className="row">
            <button disabled={busy || doc.problems.length > 0 || !["to review", "send failed"].includes(doc.status)}
              onClick={() => act(`/api/docs/${doc.id}/send`)}>Approve and send</button>
            <button className="quiet" disabled={busy || doc.status !== "to review"}
              onClick={() => act(`/api/docs/${doc.id}/read`, "POST", { with: "model" })}>
              {busy ? "Working…" : "Read with AI model"}
            </button>
            <button className="quiet" disabled={busy || doc.status !== "to review"}
              onClick={() => act(`/api/docs/${doc.id}/read`, "POST", { with: "rules" })}>Read with rules</button>
          </p>
          <h3>Override a value</h3>
          <p className="row">
            <select aria-label="Field to override" value={field} onChange={(e) => setField(e.target.value)}>
              {Object.entries(state.labels).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
            </select>
            <input placeholder="Right value" value={value} onChange={(e) => setValue(e.target.value)} />
            <input placeholder="Reason" value={reason} onChange={(e) => setReason(e.target.value)} />
            <button className="quiet" disabled={busy}
              onClick={() => act(`/api/docs/${doc.id}/override`, "POST", { field, value, reason })}>Override</button>
          </p>
        </section>
      </div>
      <h2>Try a prospect's sample</h2>
      <p>For a pre-sales call. Use invented data only. Nothing is stored.</p>
      <textarea aria-label="Sample document" rows={5} value={text} onChange={(e) => setText(e.target.value)} />
      <p className="row">
        <button onClick={() => readSample("rules")}>Read sample</button>
        <button className="quiet" onClick={() => readSample("model")}>Read sample with AI model</button>
      </p>
      {sampleError && <p className="error">{sampleError}</p>}
      {sample && (
        <>
          <p className="muted">Read by {sample.reader}</p>
          <div className="scroll">
            <table>
              <tbody>
                {Object.entries(state.labels).map(([key, label]) => (
                  <tr key={key}><th>{label}</th><td>{sample.fields[key].value || "not read"}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
          <ul className="bad">{sample.problems.map((p) => <li key={p}>{p}</li>)}</ul>
        </>
      )}
    </>
  );
}
