import { useEffect, useRef, useState } from "react";
import { api } from "./api";
import { Case } from "./Case";
import { Form } from "./Form";
import { Week } from "./Week";
import type { FollowUp, Queue, Settings, TrainingRequest } from "./types";

const KEY = "training-request-cause-desk";
interface Work { requests: TrainingRequest[]; settings: Settings }

function saved(): Work | null {
  try {
    const w = JSON.parse(sessionStorage.getItem(KEY) ?? "null");
    return Array.isArray(w?.requests) && w.settings ? w : null;
  } catch { return null; }
}

const BLANK: TrainingRequest = {
  id: "", title: "", sponsor: "Sponsor", ask: "", metric: "", target: 90, audience: 100, course_hours: 200, seat_minutes: 60,
  miss_cost: 0, must_do: false, notes: "", evidence: null, labels: {}, fixes: {},
  csv: "person,opportunities,correct,took_course,skill_check,working_tool,clear_guidance,enough_time,goal_counts_it\n",
};

export function App() {
  const [work, setWork] = useState<Work | null>(null);
  const [queue, setQueue] = useState<Queue | null>(null);
  const [followUps, setFollowUps] = useState<Record<string, FollowUp>>({});
  const [model, setModel] = useState(false);
  const [view, setView] = useState<string | null>(null);
  const [error, setError] = useState("");
  const turn = useRef(0);

  /** The page changes only once the server has accepted the new state; a slower, older answer is ignored. */
  async function commit(next: Work) {
    const mine = ++turn.current;
    const q = await api.queue(next.requests, next.settings);
    if (mine !== turn.current) return;
    setWork(next); setQueue(q); setError("");
    try { sessionStorage.setItem(KEY, JSON.stringify(next)); } catch { /* private mode: the page still works */ }
  }

  async function load(fresh: boolean) {
    setError("");
    try {
      const s = await api.sample();
      setFollowUps(s.follow_ups); setModel(s.model);
      const start = { requests: s.requests, settings: s.settings }, own = fresh ? null : saved();
      if (own) { try { await commit(own); return; } catch { /* unreadable old work: start from the sample */ } }
      await commit(start);
    } catch (e) { setError((e as Error).message); }
  }
  useEffect(() => { void load(false); }, []);
  useEffect(() => { window.scrollTo(0, 0); }, [view]);

  const change = (id: string, part: Partial<TrainingRequest>) =>
    commit({ ...work!, requests: work!.requests.map((r) => (r.id === id ? { ...r, ...part } : r)) });

  const open = view && view !== "new" ? work?.requests.find((r) => r.id === view) : undefined;
  return (
    <main>
      <header>
        <b>Training request cause desk</b>
        <span className="muted">Invented data. Your changes stay in this browser tab.</span>
        <button className="quiet" onClick={() => { setView(null); void load(true); }}>Reset sample data</button>
      </header>
      {error && <p className="error" role="alert">{error} <button className="quiet" onClick={() => void load(false)}>Try again</button></p>}
      {!work || !queue ? !error && <p>Loading the requests…</p>
        : view === "new" ? <section>
          <button className="link" onClick={() => setView(null)}>← All requests</button>
          <h1>Add a request</h1>
          <Form start={BLANK} submit="Check this request" onSave={async (r) => {
            const id = `own-${Date.now()}`;
            await commit({ ...work, requests: [...work.requests, { ...r, id }] });
            setView(id);
          }} />
        </section>
        : open ? <Case key={open.id} request={open} queue={queue} settings={work.settings} model={model} followUp={followUps[open.id]}
          onBack={() => setView(null)} onChange={(p) => change(open.id, p)}
          onRemove={async () => { await commit({ ...work, requests: work.requests.filter((r) => r.id !== open.id) }); setView(null); }} />
        : <Week work={work} queue={queue} onOpen={setView} onSettings={(s) => commit({ ...work, settings: s })} />}
    </main>
  );
}
