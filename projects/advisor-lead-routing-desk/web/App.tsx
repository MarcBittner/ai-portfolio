import { useEffect, useRef, useState } from "react";
import { api, session, type Advisor, type Arm, type Config, type Eval, type LeadEvent, type Sample } from "./api";
import { LeadCard } from "./LeadCard";
import { Evidence } from "./Evidence";

export function App() {
  const [config, setConfig] = useState<Config>();
  const [form, setForm] = useState<Sample>();
  const [crm, setCrm] = useState("healthy");
  const [bestFit, setBestFit] = useState(true);
  const [useModel, setUseModel] = useState(false);
  const [team, setTeam] = useState<Advisor[]>([]);
  const [events, setEvents] = useState<LeadEvent[]>([]);
  const [leadId, setLeadId] = useState("");
  const [error, setError] = useState("");
  const [evalResult, setEval] = useState<Eval>();
  const [arms, setArms] = useState<Arm[]>([]);
  const source = useRef<EventSource>();

  const loadTeam = () => api<Advisor[]>("/api/advisors").then(setTeam);

  useEffect(() => {
    api<Config>("/api/config").then((c) => {
      setConfig(c);
      setForm(c.samples[0]);
    });
    api<Eval>("/api/eval").then(setEval);
    api<Arm[]>("/api/experiment").then(setArms);
    loadTeam();
    return () => source.current?.close();
  }, []);

  function follow(id: string) {
    source.current?.close();
    setEvents([]);
    setLeadId(id);
    const es = new EventSource(`/api/leads/${id}/events?session=${session}`);
    es.onmessage = (m) => {
      const e: LeadEvent = JSON.parse(m.data);
      setEvents((list) => (list.some((x) => x.seq === e.seq) ? list : [...list, e]));
      if (/routed|notified|dead_lettered|escalated/.test(e.type)) loadTeam();
    };
    source.current = es;
  }

  async function send() {
    if (!form) return;
    setError("");
    try {
      const r = await api<{ id: string; duplicate: boolean }>("/api/leads", { ...form, crm, bestFit, useModel });
      if (r.id !== leadId || !r.duplicate) follow(r.id);
    } catch (e) {
      setError((e as Error).message);
    }
  }

  async function reset() {
    source.current?.close();
    await api("/api/reset", {});
    setEvents([]);
    setLeadId("");
    loadTeam();
  }

  if (!config || !form) return <p className="loading">Loading…</p>;
  const status = events.at(-1)?.status;

  return (
    <main>
      <header>
        <h1>Advisor lead routing desk</h1>
        <p>
          A family asks for help finding senior care. The lead is captured once, summarised by a model that code checks, routed to the
          right advisor, and never dropped when the CRM fails. All people are invented.
        </p>
      </header>

      <section className="samples" aria-label="Sample inquiries">
        {config.samples.map((s) => (
          <button key={s.id} className={s.id === form.id ? "on" : ""} onClick={() => setForm(s)}>
            <b>{s.title}</b>
            <span>{s.shows}</span>
          </button>
        ))}
      </section>

      <div className="grid">
        <section className="panel">
          <h2>1. Family inquiry</h2>
          <textarea aria-label="Inquiry text" rows={6} value={form.text} onChange={(e) => setForm({ ...form, text: e.target.value })} />
          <div className="row">
            <label>
              Metro
              <select value={form.metro} onChange={(e) => setForm({ ...form, metro: e.target.value })}>
                {config.metros.map((m) => <option key={m}>{m}</option>)}
              </select>
            </label>
            <label>
              Language
              <select value={form.language} onChange={(e) => setForm({ ...form, language: e.target.value })}>
                {config.languages.map((m) => <option key={m}>{m}</option>)}
              </select>
            </label>
            <label>
              Advisor CRM
              <select id="crm" value={crm} onChange={(e) => setCrm(e.target.value)}>
                <option value="healthy">healthy</option>
                <option value="flaky">flaky (fails twice)</option>
                <option value="down">down</option>
              </select>
            </label>
          </div>
          <label className="check">
            <input type="checkbox" checked={bestFit} onChange={(e) => setBestFit(e.target.checked)} />
            Feature flag <code>routing.best_fit</code>: prefer specialists
          </label>
          <label className="check">
            <input id="model" type="checkbox" checked={useModel} disabled={!config.modelAvailable} onChange={(e) => setUseModel(e.target.checked)} />
            Summarise with a live model (free and slow; off uses the rules path)
          </label>
          <div className="row">
            <button id="send" className="primary" onClick={send}>Submit inquiry</button>
            <button onClick={reset}>Reset desk</button>
          </div>
          <p className="hint">Press Submit twice with the same text: the second post is ignored.</p>
          {error && <p className="bad">{error}</p>}
        </section>

        <section className="panel">
          <h2>2. Live tracking {status && <span className={`tag ${status}`}>{status}</span>}</h2>
          {!events.length && <p className="hint">Events stream here as the lead moves.</p>}
          <ol className="timeline" aria-live="polite">
            {events.map((e) => (
              <li key={e.seq} className={/failed|dead|duplicate/.test(e.type) ? "warn" : ""}>
                <code>{e.type}</code> <small>+{(e.atMs / 1000).toFixed(1)}s</small>
                <div>{e.detail}</div>
              </li>
            ))}
          </ol>
          {status === "dead-letter" && (
            <button id="replay" className="primary" onClick={() => api(`/api/leads/${leadId}/replay`, {}).then(() => follow(leadId))}>
              Replay from dead-letter queue
            </button>
          )}
        </section>
      </div>

      <LeadCard events={events} />

      <section className="panel">
        <h2>Advisor team</h2>
        <div className="team">
          {team.map((a) => (
            <div key={a.id}>
              <b>{a.name}</b> <small>{a.metros.join(", ")} · {a.languages.join(", ")}</small>
              <meter min={0} max={a.capacity} value={a.open} aria-label={`${a.name} load`} />
              <small>{a.open}/{a.capacity} open · {a.specialties.join(", ")}</small>
            </div>
          ))}
        </div>
      </section>

      <Evidence evalResult={evalResult} arms={arms} />

      <footer>
        <a href="https://github.com/MarcBittner/ai-portfolio/tree/main/projects/advisor-lead-routing-desk">Code and technical details</a>
      </footer>
    </main>
  );
}
