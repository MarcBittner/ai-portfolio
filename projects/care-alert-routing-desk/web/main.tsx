import { useCallback, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";

type Alert = {
  id: number; messageId: number; kind: string; urgency: "Now" | "Soon"; why: string; state: "OPEN" | "ACKNOWLEDGED" | "CONTACTED";
  dueAt: string; facility: string; patient: string; mrn: string; assignee: string; role: string;
};
type Held = { id: number; facilityCode: string; controlId: string; reason: string; kind: "FACILITY" | "PATIENT"; candidates?: { id: number; label: string }[] };
type Board = { alerts: Alert[]; held: Held[]; counts: { received: number; duplicates: number; held: number; noAlert: number }; now: string };
type Trace = { id: number; raw: string; status: string; reason: string; steps: string[] };
type Receipt = { messageId: number; status: string; reason: string };
type Sample = { label: string; raw: string };

async function call<T>(path: string, body?: unknown): Promise<T> {
  const text = typeof body === "string";
  const res = await fetch(path, body === undefined ? {} : {
    method: "POST",
    headers: { "content-type": text ? "text/plain" : "application/json" },
    body: text ? body : JSON.stringify(body),
  });
  const raw = await res.text();
  const data = raw ? JSON.parse(raw) : null;
  if (!res.ok) throw new Error(data?.error ?? res.statusText);
  return data as T;
}

function due(a: Alert, now: string) {
  const mins = (Date.parse(a.dueAt) - Date.parse(now)) / 60000;
  if (a.state === "CONTACTED") return "Done";
  const h = Math.round(Math.abs(mins) / 60);
  return mins < 0 ? `Overdue by ${h} h` : `Due in ${h} h`;
}

function HeldCard({ m, act, open }: { m: Held; act: (f: () => Promise<Receipt[]>) => void; open: (id: number) => void }) {
  const [name, setName] = useState("");
  const [patient, setPatient] = useState("");
  return (
    <li className="held">
      <strong>{m.reason}</strong>
      <button className="link" onClick={() => open(m.id)}>Message {m.id}</button>
      {m.kind === "FACILITY" ? (
        <form onSubmit={(e) => { e.preventDefault(); act(() => call("/api/facilities", { code: m.facilityCode, name })); }}>
          <label>Facility name for {m.facilityCode}
            <input value={name} required maxLength={80} onChange={(e) => setName(e.target.value)} placeholder="Lakeview Hospital" />
          </label>
          <button>Register and replay</button>
        </form>
      ) : (
        <form onSubmit={(e) => { e.preventDefault(); act(async () => [await call<Receipt>(`/api/messages/${m.id}/patient`, { patientId: Number(patient) })]); }}>
          <label>Which patient is this?
            <select value={patient} required onChange={(e) => setPatient(e.target.value)}>
              <option value="">Choose</option>
              {m.candidates?.map((c) => <option key={c.id} value={c.id}>{c.label}</option>)}
            </select>
          </label>
          <button>Confirm patient and route</button>
        </form>
      )}
    </li>
  );
}

function App() {
  const [board, setBoard] = useState<Board | null>(null);
  const [samples, setSamples] = useState<Sample[]>([]);
  const [draft, setDraft] = useState("");
  const [trace, setTrace] = useState<Trace | null>(null);
  const [note, setNote] = useState<{ bad: boolean; text: string } | null>(null);

  const load = useCallback(async () => setBoard(await call<Board>("/api/board")), []);
  const open = useCallback(async (id: number) => setTrace(await call<Trace>(`/api/messages/${id}`)), []);
  const fail = (e: Error) => setNote({ bad: true, text: e.message });

  useEffect(() => {
    load().catch(fail);
    call<Sample[]>("/api/samples").then(setSamples).catch(fail);
  }, [load]);

  const act = (f: () => Promise<Receipt[]>) => {
    f().then(async (receipts) => {
      setNote({ bad: receipts.some((r) => r.status === "HELD"), text: receipts.map((r) => r.reason).join(". ") });
      await load();
      if (receipts.length) await open(receipts[0].messageId);
    }).catch(fail);
  };

  const move = (a: Alert, state: string) =>
    call(`/api/alerts/${a.id}/state`, { state }).then(load).then(() => open(a.messageId)).catch(fail);

  const reset = () => {
    setTrace(null); setNote(null); setDraft("");
    call("/api/reset", {}).then(load).catch(fail);
  };

  if (!board) return <main><p>{note?.text ?? "Loading"}</p></main>;
  const c = board.counts;
  return (
    <main>
      <header>
        <div>
          <h1>Care alert routing desk</h1>
          <p>A hospital says a patient arrived, was admitted or went home. The right care team member hears about it, once, with a follow-up time.</p>
        </div>
        <button onClick={reset}>Reset sample data</button>
      </header>
      <dl className="counts">
        <div><dt>Messages received</dt><dd>{c.received}</dd></div>
        <div><dt>Open alerts</dt><dd>{board.alerts.filter((a) => a.state !== "CONTACTED").length}</dd></div>
        <div className={c.held ? "warn" : ""}><dt>Held for a person</dt><dd>{c.held}</dd></div>
        <div><dt>Repeats ignored</dt><dd>{c.duplicates}</dd></div>
        <div><dt>No follow-up needed</dt><dd>{c.noAlert}</dd></div>
      </dl>

      <section className="send">
        <h2>Send a hospital event</h2>
        <div className="row">
          {samples.map((s) => <button key={s.label} onClick={() => { setDraft(s.raw); setNote(null); }}>{s.label}</button>)}
        </div>
        <textarea aria-label="HL7 ADT message" rows={4} value={draft} onChange={(e) => setDraft(e.target.value)} placeholder="Pick an event above, or paste an HL7 v2 ADT message" spellCheck={false} />
        <button className="primary" disabled={!draft.trim()} onClick={() => act(async () => [await call<Receipt>("/api/messages", draft)])}>Send message</button>
        {note && <p role="status" className={note.bad ? "note bad" : "note"}>{note.text}</p>}
      </section>

      <div className="cols">
        <section>
          <h2>Care team inbox</h2>
          <table>
            <thead><tr><th>Patient</th><th>Event</th><th>Assigned to</th><th>Follow up</th><th></th></tr></thead>
            <tbody>
              {board.alerts.map((a) => (
                <tr key={a.id} className={a.state === "CONTACTED" ? "done" : ""}>
                  <td><button className="link" onClick={() => open(a.messageId).catch(fail)}>{a.patient}</button><small>{a.mrn}</small></td>
                  <td><span className={`tag ${a.urgency}`}>{a.urgency}</span> {a.kind}<small>{a.facility}. {a.why}</small></td>
                  <td>{a.assignee}<small>{a.role}</small></td>
                  <td>{due(a, board.now)}</td>
                  <td>
                    {a.state === "OPEN" && <button onClick={() => move(a, "ACKNOWLEDGED")}>Acknowledge</button>}
                    {a.state === "ACKNOWLEDGED" && <button onClick={() => move(a, "CONTACTED")}>Mark contacted</button>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
        <aside>
          <section>
            <h2>Held messages</h2>
            {board.held.length === 0 ? <p>Nothing is waiting.</p> : <ul>{board.held.map((m) => <HeldCard key={m.id} m={m} act={act} open={(id) => open(id).catch(fail)} />)}</ul>}
          </section>
          {trace && (
            <section>
              <h2>What happened to message {trace.id}</h2>
              <ol>{trace.steps.map((s, i) => <li key={i}>{s}</li>)}</ol>
              <pre>{trace.raw}</pre>
            </section>
          )}
        </aside>
      </div>
      <footer>All patients, staff and hospitals are invented. Do not paste real patient data.</footer>
    </main>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
