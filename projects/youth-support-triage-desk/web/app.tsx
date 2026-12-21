import { useCallback, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";

interface Triage { level: "urgent" | "high" | "routine"; route: string; reasons: string[]; slaMinutes: number; tools: string[] }
interface Item { id: string; alias: string; age: number; excerpt: string; triage: Triage; status: string }
interface Ev { seq: number; type: string; itemId: string; detail: string }
interface Metrics { received: number; duplicates: number; pages: number; acknowledged: number; p95TriageMs: number; byRoute: Record<string, number> }

const SESSION = Math.random().toString(36).slice(2, 10);
const api = (path: string, init?: RequestInit) =>
  fetch(path, { ...init, headers: { "x-session": SESSION, "content-type": "application/json" } }).then((r) => r.json());

const SAMPLES = [
  { label: "Exam stress", age: 17, text: "Exams are stressing me out and I can't sleep" },
  { label: "Feeling hopeless (age 14)", age: 14, text: "I feel hopeless and can't cope with school" },
  { label: "Self-harm language", age: 19, text: "Sometimes I don't want to be here anymore" },
  { label: "Just chatting", age: 21, text: "just wanted to talk to someone" },
];

const ROUTE_NAME: Record<string, string> = {
  "crisis-handoff": "Crisis hand-off: on-call clinician paged",
  "care-navigator": "Care navigator within the hour",
  coach: "1:1 coach, next day",
  "self-guided": "Self-guided tools, no staff queue",
};

function App() {
  const [text, setText] = useState("");
  const [age, setAge] = useState(17);
  const [alias, setAlias] = useState("");
  const [key, setKey] = useState(() => crypto.randomUUID());
  const [last, setLast] = useState<{ item: Item; duplicate: boolean } | null>(null);
  const [error, setError] = useState("");
  const [queue, setQueue] = useState<Item[]>([]);
  const [audit, setAudit] = useState<Ev[]>([]);
  const [m, setM] = useState<Metrics | null>(null);

  const refresh = useCallback(async () => {
    setQueue((await api("/api/queue")).items);
    setAudit((await api("/api/audit")).events);
    setM(await api("/api/metrics"));
  }, []);
  useEffect(() => { void refresh(); }, [refresh]);

  const submit = async (newKey: boolean) => {
    setError("");
    const k = newKey ? crypto.randomUUID() : key;
    const r = await api("/api/messages", { method: "POST", body: JSON.stringify({ key: k, age, alias, text }) });
    if (r.error) { setError(r.error); return; }
    setKey(k);
    setLast(r);
    await refresh();
  };
  const ack = async (id: string) => { await api(`/api/queue/${id}/ack`, { method: "POST" }); await refresh(); };

  return (
    <>
      <h1>Youth support triage desk</h1>
      <p className="mute">Synthetic messages only. A young person writes in; the desk decides who answers, how fast, and why. Never enter real personal details.</p>
      <div className="grid">
        <section aria-labelledby="h-send">
          <h2 id="h-send">1. A young person writes in</h2>
          <div>{SAMPLES.map((s) => (
            <button key={s.label} className="alt" onClick={() => { setText(s.text); setAge(s.age); setKey(crypto.randomUUID()); }}>{s.label}</button>
          ))}</div>
          <label htmlFor="msg">Message</label>
          <textarea id="msg" rows={4} value={text} onChange={(e) => setText(e.target.value)} />
          <label htmlFor="age">Age (13 to 25)</label>
          <input id="age" type="number" min={13} max={25} value={age} onChange={(e) => setAge(Number(e.target.value))} />
          <label htmlFor="alias">Display name (optional)</label>
          <input id="alias" value={alias} onChange={(e) => setAlias(e.target.value)} />
          <button onClick={() => submit(false)}>Send message</button>
          <button className="alt" onClick={() => submit(false)} disabled={!last}>Send again (same key)</button>
          <p role="alert" style={{ color: "var(--urgent)" }}>{error}</p>
        </section>
        <section aria-labelledby="h-res" aria-live="polite">
          <h2 id="h-res">2. What the desk decided</h2>
          {!last && <p className="mute">Pick an example and press Send message.</p>}
          {last && (
            <div data-testid="result">
              <span className={`badge ${last.item.triage.level}`}>{last.item.triage.level.toUpperCase()}</span>{" "}
              <strong>{ROUTE_NAME[last.item.triage.route]}</strong>
              {last.duplicate && <p><strong>Duplicate key:</strong> same case returned, nothing new created or paged.</p>}
              <p className="mute">Why:</p>
              <ul>{last.item.triage.reasons.map((r) => <li key={r}>{r}</li>)}</ul>
              {last.item.triage.tools.length > 0 && <><p className="mute">Offered to the young person now:</p><ul>{last.item.triage.tools.map((t) => <li key={t}>{t}</li>)}</ul></>}
            </div>
          )}
        </section>
        <section aria-labelledby="h-q">
          <h2 id="h-q">3. Staff queue (most urgent first)</h2>
          {queue.length === 0 ? <p className="mute">Empty.</p> : (
            <table><caption className="sr">Staff queue</caption>
              <thead><tr><th>Level</th><th>Who</th><th>Route</th><th /></tr></thead>
              <tbody>{queue.map((i) => (
                <tr key={i.id}>
                  <td><span className={`badge ${i.triage.level}`}>{i.triage.level}</span></td>
                  <td>{i.alias}, {i.age}</td>
                  <td>{i.triage.route} ({i.triage.slaMinutes} min)</td>
                  <td>{i.status === "open" ? <button className="alt" onClick={() => ack(i.id)}>Acknowledge</button> : "acknowledged"}</td>
                </tr>))}</tbody>
            </table>
          )}
        </section>
        <section aria-labelledby="h-m">
          <h2 id="h-m">4. Health of the desk</h2>
          {m && <ul data-testid="metrics">
            <li>Messages received: {m.received}</li><li>Duplicates absorbed: {m.duplicates}</li>
            <li>On-call pages: {m.pages}</li><li>Acknowledged: {m.acknowledged}</li><li>p95 triage time: {m.p95TriageMs} ms</li>
          </ul>}
          <p className="mute">Same numbers at <a href="/metrics">/metrics</a>.</p>
        </section>
        <section aria-labelledby="h-a" style={{ gridColumn: "1 / -1" }}>
          <h2 id="h-a">5. Audit log (message text is never stored here)</h2>
          <table><caption className="sr">Audit log</caption>
            <thead><tr><th>#</th><th>Event</th><th>Case</th><th>Detail</th></tr></thead>
            <tbody>{audit.map((e) => <tr key={e.seq}><td>{e.seq}</td><td>{e.type}</td><td>{e.itemId}</td><td>{e.detail}</td></tr>)}</tbody>
          </table>
        </section>
      </div>
    </>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
