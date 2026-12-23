import { useCallback, useEffect, useState } from "react";
import { marks } from "./marks";

type Program = {
  id: number; name: string; aliases: string[]; sponsor: string; originator: string; target: string;
  indication: string; phase: number; updated: string; documents: number[];
};
type Run = {
  id: number; batch: string; status: string;
  steps: { name: string; detail: string; ms: number }[];
  checks: { name: string; ok: boolean; blocking: boolean; detail: string }[];
  changes: string[];
};
type State = {
  projects: { key: string; indication: string; question: string }[];
  phases: string[]; programs: Program[]; runs: Run[];
  set_aside: { title: string; source_type: string; note: string }[];
};
type Source = {
  id: number; source_type: string; published: string; title: string; body: string; reader: string;
  note: string; record: Record<string, unknown>;
};
type Briefing = { text: string; source: string; checked: string };

const FEEDS: Record<string, string> = { baseline: "Initial load", weekly: "This week's feed", broken: "Broken feed" };

async function api<T>(path: string, method = "GET"): Promise<T> {
  const res = await fetch(path, { method });
  if (!res.ok) throw new Error((await res.json().catch(() => null))?.detail ?? `Request failed (${res.status})`);
  return res.json();
}

/** Words worth highlighting: what the record itself says about this program. */
function terms(p: Program): string[] {
  return [p.name, ...p.aliases, p.sponsor, p.originator, p.target, p.indication, "NSCLC", "chronic weight management",
    "dual GIP and GLP-1", "GIP/GLP-1", "Phase 1", "Phase 2", "Phase 3", "first-in-human",
    "submitted a marketing application"];
}

export function App() {
  const [state, setState] = useState<State>();
  const [project, setProject] = useState("obesity");
  const [open, setOpen] = useState<{ program: Program; sources: Source[] }>();
  const [briefing, setBriefing] = useState<Briefing>();
  const [drafting, setDrafting] = useState(false);
  const [error, setError] = useState("");
  const running = state?.runs[0]?.status === "running";

  const refresh = useCallback(() => api<State>("/api/state").then(setState), []);
  const attempt = (work: () => Promise<unknown>) => {
    setError("");
    return work().catch((e: Error) => setError(e.message));
  };
  useEffect(() => void attempt(refresh), [refresh]);
  useEffect(() => {
    if (!running) return;
    const t = setInterval(() => void refresh(), 1500);
    return () => clearInterval(t);
  }, [running, refresh]);

  if (!state) return <main>{error ? <p className="error">{error}</p> : <p>Loading…</p>}</main>;
  const current = state.projects.find((p) => p.key === project)!;
  const rows = state.programs.filter((p) => p.indication === current.indication);
  const last = state.runs[0];
  const clear = () => { setOpen(undefined); setBriefing(undefined); };

  const runFeed = (batch: string) => attempt(async () => {
    clear();
    await api(`/api/runs/${batch}`, "POST");
    await refresh();
  });

  return (
    <main>
      <header>
        <h1>Competitor drug landscape</h1>
        <p>Registry entries, press releases and pipeline pages in; one checked row per drug out, with its sources.
          All companies and drugs are invented.</p>
      </header>

      <section className="feeds">
        <button disabled={running} onClick={() => runFeed("weekly")}>Run this week's feed</button>
        <button disabled={running} onClick={() => runFeed("broken")} className="quiet">Run a broken feed</button>
        <button disabled={running} className="quiet"
          onClick={() => attempt(async () => { clear(); await api("/api/reset", "POST"); await refresh(); })}>
          Reset sample data
        </button>
        {running && <span role="status">Reading records…</span>}
      </section>
      {error && <p className="error" role="alert">{error}</p>}

      <nav aria-label="Client projects">
        {state.projects.map((p) => (
          <button key={p.key} className={p.key === project ? "tab on" : "tab"}
            onClick={() => { setProject(p.key); clear(); }}>{p.indication}</button>
        ))}
      </nav>

      <section>
        <h2>{current.question}</h2>
        <div className="scroll">
          <table>
            <thead><tr><th>Drug</th><th>Company</th><th>Target</th><th>Stage</th><th>Sources</th></tr></thead>
            <tbody>
              {rows.map((p) => (
                <tr key={p.id}>
                  <td><b>{p.name}</b>{p.aliases.length > 0 && <small>also {p.aliases.join(", ")}</small>}</td>
                  <td>{p.sponsor}{p.originator !== p.sponsor && <small>from {p.originator}</small>}</td>
                  <td>{p.target}</td>
                  <td>
                    <span className="bar" aria-hidden="true">
                      {state.phases.map((name, i) => <i key={name} className={i <= p.phase ? "on" : ""} />)}
                    </span>
                    {state.phases[p.phase]}
                  </td>
                  <td>
                    <button className="link" onClick={() => attempt(async () =>
                      setOpen({ program: p, sources: await api<Source[]>(`/api/programs/${p.id}/sources`) }))}>
                      Show {p.documents.length}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {open && (
          <div className="panel">
            <h3>Where {open.program.name} comes from</h3>
            {open.sources.map((s) => (
              <article key={s.id}>
                <h4>{s.source_type}: {s.title}</h4>
                <p>{marks(s.body, terms(open.program)).map((part, i) =>
                  part.hit ? <mark key={i}>{part.text}</mark> : <span key={i}>{part.text}</span>)}</p>
                <small>
                  {s.published} · read by {s.reader.toLowerCase()} · checked against this text
                  {s.note && ` · model answer not used: ${s.note.replace("model: ", "")}`}
                </small>
              </article>
            ))}
          </div>
        )}

        <button disabled={drafting} onClick={() => attempt(async () => {
          setDrafting(true);
          try { setBriefing(await api<Briefing>(`/api/projects/${project}/briefing`, "POST")); }
          finally { setDrafting(false); }
        })}>{drafting ? "Writing…" : "Draft client briefing"}</button>
        {briefing && (
          <div className="panel">
            <p className="pre">{briefing.text}</p>
            <small>{briefing.source}. {briefing.checked}.</small>
          </div>
        )}
      </section>

      {last && (
        <section>
          <h2>Last pipeline run: {FEEDS[last.batch]} <span className={`badge ${last.status}`}>{last.status}</span></h2>
          <ol className="steps">
            {last.steps.map((s) => <li key={s.name}><b>{s.name}</b> {s.detail} <small>{s.ms} ms</small></li>)}
          </ol>
          <ul className="checks">
            {last.checks.map((c) => (
              <li key={c.name} className={c.ok ? "ok" : c.blocking ? "fail" : "warn"}>
                <b>{c.ok ? "Passed" : c.blocking ? "Failed" : "Warning"}</b> {c.name}: {c.detail}
              </li>
            ))}
          </ul>
          {last.changes.length > 0 && (
            <>
              <h3>What changed</h3>
              <ul>{last.changes.map((c) => <li key={c}>{c}</li>)}</ul>
            </>
          )}
          {state.set_aside.length > 0 && (
            <>
              <h3>Set aside for a person to read</h3>
              <ul>{state.set_aside.map((d) => <li key={d.title}>{d.source_type}: {d.title} ({d.note})</li>)}</ul>
            </>
          )}
        </section>
      )}
    </main>
  );
}
