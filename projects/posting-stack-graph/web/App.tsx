import { useEffect, useState, type ReactNode } from "react";
import { createRoot } from "react-dom/client";

type Account = { id: number; name: string; score: number; stack: { tech: string; posts: number }[] };
type Overview = { technologies: { tech: string; companies: number; mentions: number }[]; accounts: Account[]; matching_accounts: number };
type Evidence = { total: number; posts: { post: number; month: string; title: string; body: string; start: number; stop: number }[] };
type Compare = { raw: { ms: number; plan: string[] }; rollup: { ms: number; plan: string[] }; rows: number; identical: boolean; speedup: number; posts: number };
type Claim = { type: string; name: string; quote: string; reason?: string; known?: boolean };
type Extraction = {
  rules: { technologies: { name: string; as_written: string }[]; rejected: { name: string; as_written: string; reason: string }[]; projects: { label: string; as_written: string }[] };
  ai: null | { error?: string; kept?: Claim[]; dropped?: Claim[]; tier?: string; model?: string };
};
type Ingest = { description: string; published: boolean; checks: { name: string; value: string; rule: string; ok: boolean; action: string }[] };

const SIGNALS = [["all", "All posts"], ["genai", "GenAI initiative"], ["cloud_migration", "Cloud migration"], ["data_platform", "Data platform rebuild"]];
const SCENARIOS = [["healthy", "Normal batch"], ["empty_bodies", "Page layout changed"], ["volume_drop", "Rate limited"], ["duplicates", "Pagination loop"]];
const SAMPLE =
  "Senior Engineer. Our go-to-market team lives in SFDC, and we need you to react quickly to their requests. We are migrating the reporting stack to Google Cloud and building an LLM-powered account search in Python and FastAPI on top of Postgres.";

async function get<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, init);
  if (!res.ok) throw new Error(`request failed (${res.status})`);
  return res.json();
}

function Section({ n, title, sub, children }: { n: number; title: string; sub: string; children: ReactNode }) {
  return (
    <section>
      <h2><span>{n}</span> {title}</h2>
      <p className="sub">{sub}</p>
      {children}
    </section>
  );
}

function Graph() {
  const [signal, setSignal] = useState("genai");
  const [tech, setTech] = useState("");
  const [view, setView] = useState<Overview>();
  const [pick, setPick] = useState<{ account: Account; tech: string }>();
  const [ev, setEv] = useState<Evidence>();
  const [error, setError] = useState("");

  useEffect(() => {
    let live = true;
    setPick(undefined);
    get<Overview>(`/api/overview?signal=${signal}&tech=${encodeURIComponent(tech)}`).then((v) => live && setView(v), (e) => live && setError(e.message));
    return () => { live = false; };
  }, [signal, tech]);

  useEffect(() => {
    let live = true;
    setEv(undefined);
    if (pick) get<Evidence>(`/api/evidence?signal=${signal}&company=${pick.account.id}&tech=${encodeURIComponent(pick.tech)}`).then((v) => live && setEv(v), (e) => live && setError(e.message));
    return () => { live = false; };
  }, [pick]);

  return (
    <Section n={1} title="Which accounts are doing this, and with what?" sub="Pick a project signal, optionally a technology, then click any count to read the posts behind it.">
      <div className="row">
        {SIGNALS.map(([k, label]) => <button key={k} className={k === signal ? "on" : ""} onClick={() => setSignal(k)}>{label}</button>)}
        <select value={tech} onChange={(e) => setTech(e.target.value)} aria-label="technology">
          <option value="">Any technology</option>
          {view?.technologies.map((t) => <option key={t.tech} value={t.tech}>{t.tech} ({t.companies} companies)</option>)}
        </select>
      </div>
      {error && <p className="bad">{error}</p>}
      {view && <p className="sub">{view.matching_accounts} matching companies. Top {view.accounts.length}:</p>}
      <table>
        <tbody>
          {view?.accounts.map((a) => (
            <tr key={a.id}>
              <th>{a.name}</th>
              <td>{a.stack.map((s) => (
                <button key={s.tech} className={"chip" + (pick?.account.id === a.id && pick.tech === s.tech ? " on" : "")} onClick={() => setPick({ account: a, tech: s.tech })}>
                  {s.tech} <b>{s.posts}</b>
                </button>))}</td>
            </tr>))}
        </tbody>
      </table>
      {pick && ev && (
        <div className="evidence">
          <h3>{pick.account.name} · {pick.tech}: {ev.total} source posts</h3>
          {ev.posts.map((p) => (
            <blockquote key={p.post}>
              <small>post #{p.post} · {p.month} · {p.title}</small><br />
              {p.body.slice(0, p.start)}<mark>{p.body.slice(p.start, p.stop)}</mark>{p.body.slice(p.stop)}
            </blockquote>))}
        </div>)}
    </Section>
  );
}

function Extract() {
  const [text, setText] = useState(SAMPLE);
  const [out, setOut] = useState<Extraction>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const run = async () => {
    setBusy(true); setError(""); setOut(undefined);
    const send = (ai: boolean) => get<Extraction>("/api/extract", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ text, ai }) });
    try {
      setOut(await send(false));
      setOut(await send(true));
    } catch (e) { setError((e as Error).message); }
    setBusy(false);
  };
  return (
    <Section n={2} title="Turn one noisy post into clean facts" sub="Rules answer at once and reject look-alike phrases. A language model reads the same post; a claim is kept only if its quote is really in the text.">
      <textarea value={text} onChange={(e) => setText(e.target.value)} rows={4} maxLength={2000} />
      <div className="row"><button className="go" disabled={busy || text.trim().length < 10} onClick={run}>{busy ? "Reading…" : "Extract"}</button></div>
      {error && <p className="bad">{error}</p>}
      {out && (
        <div className="cols">
          <div>
            <h3>Rules</h3>
            <ul>
              {out.rules.technologies.map((t) => <li key={t.name} className="ok">{t.name} <small>written “{t.as_written}”</small></li>)}
              {out.rules.projects.map((p) => <li key={p.label} className="ok">{p.label} <small>“{p.as_written}”</small></li>)}
              {out.rules.rejected.map((t, i) => <li key={i} className="no">not {t.name}: <small>{t.reason}</small></li>)}
            </ul>
          </div>
          <div>
            <h3>Model</h3>
            {!out.ai && <p className="sub">Waiting for the model. It runs on a small server, so this can take up to a minute.</p>}
            {out.ai?.error && <p className="sub">{out.ai.error}</p>}
            {out.ai?.kept && (
              <>
                <p className="sub">Answered by: {out.ai.model || out.ai.tier || "model"}{out.ai.tier === "fallback" ? " (fallback tier)" : ""}</p>
                <ul>
                  {out.ai.kept.map((c, i) => <li key={i} className="ok">{c.name} <small>“{c.quote}”{c.known ? "" : " · new name, needs review"}</small></li>)}
                  {out.ai.dropped?.map((c, i) => <li key={"d" + i} className="no">dropped {c.name}: <small>{c.reason}</small></li>)}
                </ul>
              </>)}
          </div>
        </div>)}
    </Section>
  );
}

function Speed() {
  const [res, setRes] = useState<Compare>();
  const [busy, setBusy] = useState(false);
  const run = async () => { setBusy(true); try { setRes(await get<Compare>("/api/compare?signal=genai")); } finally { setBusy(false); } };
  return (
    <Section n={3} title="Make the expensive aggregation cheap" sub="The same question answered by joining the raw tables and by reading a pre-computed rollup. Both run now, and the rows are compared.">
      <button className="go" disabled={busy} onClick={run}>Run both queries</button>
      {res && (
        <>
          <p className={res.identical ? "okbox" : "badbox"}>{res.identical ? "Identical results" : "Results differ"}: {res.rows} rows from {res.posts.toLocaleString()} posts. Rollup is {res.speedup}× faster.</p>
          <div className="cols">
            {([["Raw join", res.raw], ["Rollup", res.rollup]] as const).map(([name, q]) => (
              <div key={name}><h3>{name}: {q.ms} ms</h3><pre>{q.plan.join("\n")}</pre></div>))}
          </div>
        </>)}
    </Section>
  );
}

function Alerts() {
  const [res, setRes] = useState<Ingest>();
  const [on, setOn] = useState("");
  const run = async (k: string) => { setOn(k); setRes(await get<Ingest>(`/api/ingest?scenario=${k}`)); };
  return (
    <Section n={4} title="Break a data source" sub="Every batch is checked before it reaches the graph. A bad one is held, and the alert says what to do next.">
      <div className="row">{SCENARIOS.map(([k, label]) => <button key={k} className={k === on ? "on" : ""} onClick={() => run(k)}>{label}</button>)}</div>
      {res && (
        <>
          <p className={res.published ? "okbox" : "badbox"}>{res.description}. {res.published ? "Published to the graph." : "Held back: the graph is unchanged."}</p>
          <ul>{res.checks.map((c) => <li key={c.name} className={c.ok ? "ok" : "no"}>{c.name}: {c.value} <small>(needs {c.rule})</small>{!c.ok && <div><b>Do this:</b> {c.action}</div>}</li>)}</ul>
        </>)}
    </Section>
  );
}

function App() {
  return (
    <main>
      <h1>Job posts → company tech-stack graph</h1>
      <p>Which companies are starting a GenAI project or a cloud migration, and what do they run it on? Each number here opens the exact sentences it came from. All companies and posts are synthetic.</p>
      <Graph />
      <Extract />
      <Speed />
      <Alerts />
    </main>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
