import { useEffect, useState } from "react";

interface Finding { key: string; category: string; severity: string; blocking: boolean; file: string; line: number; evidence: string; title: string; plain: string; fix: string; due?: string; overdue?: boolean }
interface AppRow {
  id: string; name: string; builder: string; team: string; purpose: string; files: Record<string, string>; fixable: string[];
  stage: string; hash: string; findings: Finding[]; blocking: number; signoff: { by: string; hash: string } | null; stale: boolean;
  secretsGranted: string[]; secretsUsed: string[]; live: { hash: string; secrets: string[] } | null; liveFindings: Finding[];
}
interface State { apps: AppRow[]; reviewers: string[]; log: { id: number; at: string; actor: string; app: string; action: string }[] }
type Post = (url: string, body?: unknown) => Promise<boolean>;

const TABS = ["Release queue", "Live apps", "Ask", "Check a file"] as const;
const slug = (s: string) => s.toLowerCase().replace(/[^a-z]+/g, "-");

async function call(url: string, body?: unknown) {
  const res = await fetch(url, body === undefined ? undefined : { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  const data = await res.json();
  if (!res.ok) throw new Error(data.error);
  return data;
}

export function App() {
  const [state, setState] = useState<State | null>(null);
  const [tab, setTab] = useState<(typeof TABS)[number]>("Release queue");
  const [selected, setSelected] = useState("payouts");
  const [error, setError] = useState("");

  const load = () => call("/api/state").then(setState, (e) => setError(e.message));
  useEffect(() => void load(), []);

  const post: Post = async (url, body = {}) => {
    setError("");
    try {
      setState(await call(url, body));
      return true;
    } catch (e) {
      setError((e as Error).message);
      return false;
    }
  };

  if (!state) return <main><p>{error || "Loading..."}</p></main>;
  const app = state.apps.find((a) => a.id === selected) ?? state.apps[0]!;
  const overdue = state.apps.flatMap((a) => a.liveFindings).filter((f) => f.overdue).length;

  return (
    <main>
      <header>
        <div>
          <h1>Release desk: apps our teams built with AI</h1>
          <p>Producers, editors and studio staff build their own tools with coding agents. None reaches production until the security audit is clean and Information Systems signs off. All apps and people here are invented.</p>
        </div>
        <button className="quiet" onClick={() => { setSelected("payouts"); void post("/api/reset"); }}>Reset sample data</button>
      </header>
      <nav>
        {TABS.map((t) => (
          <button key={t} className={t === tab ? "tab on" : "tab"} onClick={() => { setTab(t); setError(""); }}>
            {t}{t === "Live apps" && overdue > 0 && <span className="pill critical">{overdue} overdue</span>}
          </button>
        ))}
      </nav>
      {error && <p className="error" role="alert">{error}</p>}
      {tab === "Release queue" && (
        <div className="split">
          <ul className="apps">
            {state.apps.map((a) => (
              <li key={a.id}>
                <button className={a.id === app.id ? "row on" : "row"} onClick={() => { setSelected(a.id); setError(""); }}>
                  <strong>{a.name}</strong>
                  <span>{a.builder}</span>
                  <span className={`stage ${slug(a.stage)}`}>{a.stage}{a.stage === "Needs fixes" ? ` (${a.blocking})` : ""}</span>
                </button>
              </li>
            ))}
          </ul>
          <Detail key={app.id} app={app} reviewers={state.reviewers} post={post} />
        </div>
      )}
      {tab === "Live apps" && <Live state={state} post={post} open={(id) => { setSelected(id); setTab("Release queue"); }} />}
      {tab === "Ask" && <Ask />}
      {tab === "Check a file" && <Check />}
      <section>
        <h2>Audit log</h2>
        {state.log.length === 0 ? <p className="muted">No actions yet.</p> : (
          <div className="scroll"><table>
            <thead><tr><th>Time</th><th>Who</th><th>App</th><th>What happened</th></tr></thead>
            <tbody>{state.log.map((l) => <tr key={l.id}><td>{new Date(l.at).toLocaleTimeString()}</td><td>{l.actor}</td><td>{l.app}</td><td>{l.action}</td></tr>)}</tbody>
          </table></div>
        )}
      </section>
    </main>
  );
}

function FindingCard({ f, action }: { f: Finding; action?: React.ReactNode }) {
  return (
    <li className="finding">
      <div className="findhead">
        <span className={`pill ${f.severity}`}>{f.severity}</span>
        <strong>{f.title}</strong>
        <span className="muted">{f.category}{f.line ? ` · ${f.file} line ${f.line}` : ""}</span>
      </div>
      <p>{f.plain}</p>
      {f.line > 0 && <code>{f.evidence}</code>}
      <p className="fix">Fix: {f.fix}</p>
      {action}
    </li>
  );
}

function Detail({ app, reviewers, post }: { app: AppRow; reviewers: string[]; post: Post }) {
  const [reviewer, setReviewer] = useState(reviewers[0]!);
  const [path, setPath] = useState(app.findings.find((f) => f.line)?.file ?? Object.keys(app.files)[0]!);
  const [draft, setDraft] = useState(app.files[path]!);
  useEffect(() => setDraft(app.files[path]!), [path, app.files[path]]);
  const signed = app.signoff?.hash === app.hash;
  const steps: [string, boolean][] = [["Pull request", true], ["Security audit", app.blocking === 0], ["Human sign-off", signed || app.stage === "Live"], ["Deploy", app.stage === "Live"]];
  const unused = app.secretsGranted.filter((s) => !app.secretsUsed.includes(s));

  return (
    <div className="detail">
      <h2>{app.name}</h2>
      <p>{app.purpose} <span className="muted">Built by {app.builder}, {app.team}. Version {app.hash}.</span></p>
      <ol className="steps">{steps.map(([name, done]) => <li key={name} className={done ? "done" : ""}>{done ? "✓ " : ""}{name}</li>)}</ol>
      <div className="actions">
        <label>Sign off as{" "}
          <select value={reviewer} onChange={(e) => setReviewer(e.target.value)}>
            {[...reviewers, app.builder].map((r) => <option key={r}>{r}</option>)}
          </select>
        </label>
        <button onClick={() => post(`/api/apps/${app.id}/signoff`, { reviewer })}>Sign off</button>
        <button onClick={() => post(`/api/apps/${app.id}/deploy`)}>Deploy</button>
      </div>
      {app.stale && app.stage !== "Live" && <p className="error">The code changed after {app.signoff!.by} signed off, so that sign-off no longer counts.</p>}
      {signed && app.stage !== "Live" && <p className="ok">Signed off by {app.signoff!.by}.</p>}
      <p className="secrets">
        Secrets requested: {app.secretsGranted.join(", ") || "none"}.
        {unused.length > 0 && <> <strong>Not used by the code, removed at deploy: {unused.join(", ")}.</strong></>}
      </p>
      <h3>Audit findings ({app.findings.length})</h3>
      {app.findings.length === 0 && <p className="ok">The audit is clean.</p>}
      <ul className="findings">
        {app.findings.map((f, i) => (
          <FindingCard key={f.key} f={f} action={app.fixable.includes(f.file) && app.findings.findIndex((x) => x.file === f.file) === i
            ? <button onClick={async () => { setPath(f.file); await post(`/api/apps/${app.id}/fix`, { path: f.file }); }}>Apply fix to {f.file}</button>
            : undefined} />
        ))}
      </ul>
      <h3>Code in this pull request</h3>
      <label>File{" "}
        <select value={path} onChange={(e) => setPath(e.target.value)}>{Object.keys(app.files).map((p) => <option key={p}>{p}</option>)}</select>
      </label>
      <textarea aria-label="Code" spellCheck={false} rows={14} value={draft} onChange={(e) => setDraft(e.target.value)} />
      <button disabled={draft === app.files[path]} onClick={() => post(`/api/apps/${app.id}/edit`, { path, content: draft })}>Save and re-audit</button>
    </div>
  );
}

function Live({ state, post, open }: { state: State; post: Post; open: (id: string) => void }) {
  const live = state.apps.filter((a) => a.live);
  return (
    <section>
      <p>Every live app is scanned again as new security notices appear. Fix deadlines: critical 7 days, high 30, medium 90, low 180.</p>
      <button onClick={() => post("/api/scan")}>Run weekly scan</button>
      <div className="scroll"><table>
        <thead><tr><th>App</th><th>Secrets it holds</th><th>Finding</th><th>Severity</th><th>Fix by</th></tr></thead>
        <tbody>
          {live.flatMap((a) => (a.liveFindings.length ? a.liveFindings : [null]).map((f, i) => (
            <tr key={a.id + i}>
              <td><button className="link" onClick={() => open(a.id)}>{a.name}</button></td>
              <td>{a.live!.secrets.join(", ") || "none"}</td>
              <td>{f ? f.title : "Clean"}</td>
              <td>{f && <span className={`pill ${f.severity}`}>{f.severity}</span>}</td>
              <td>{f && <>{f.due}{f.overdue && <span className="pill critical">overdue</span>}</>}</td>
            </tr>
          )))}
        </tbody>
      </table></div>
    </section>
  );
}

const EXAMPLES = ["What can't ship yet?", "Which fixes are overdue?", "Who can read the payroll key?"];

function Ask() {
  const [question, setQuestion] = useState("");
  const [reply, setReply] = useState<{ lines: string[]; lookup: string | null; by: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const run = async (q: string) => {
    setQuestion(q);
    setBusy(true);
    try {
      setReply(await call("/api/ask", { question: q }));
    } catch (e) {
      setReply({ lines: [(e as Error).message], lookup: null, by: "" });
    }
    setBusy(false);
  };
  return (
    <section>
      <p>Ask in plain words instead of reading a dashboard. A language model only picks one of four read-only lookups. It cannot sign off, deploy or change anything, and the answer is written from the records.</p>
      <div className="actions">{EXAMPLES.map((q) => <button key={q} className="quiet" onClick={() => run(q)}>{q}</button>)}</div>
      <form onSubmit={(e) => { e.preventDefault(); if (question) void run(question); }}>
        <input aria-label="Question" value={question} onChange={(e) => setQuestion(e.target.value)} placeholder="Ask about your apps" maxLength={300} />
        <button disabled={busy}>Ask</button>
      </form>
      {busy && <p className="muted">Looking...</p>}
      {reply && !busy && (
        <div className="reply">
          <ul>{reply.lines.map((l) => <li key={l}>{l}</li>)}</ul>
          {reply.lookup && <p className="muted">Lookup: <code className="inline">{reply.lookup}</code>, chosen by {reply.by}.</p>}
        </div>
      )}
    </section>
  );
}

const SAMPLE = `export default async function handler(req, res) {
  const rows = await db.query(\`select * from orders where id = \${req.query.id}\`);
  res.json(rows);
}
`;

function Check() {
  const [path, setPath] = useState("api/orders.ts");
  const [content, setContent] = useState(SAMPLE);
  const [findings, setFindings] = useState<Finding[] | null>(null);
  return (
    <section>
      <p>Paste a TypeScript route, a SQL file or a package.json and run the same audit. The code is read, never run.</p>
      <label>File name <input value={path} onChange={(e) => setPath(e.target.value)} /></label>
      <textarea aria-label="Code to check" spellCheck={false} rows={10} value={content} onChange={(e) => setContent(e.target.value)} />
      <button onClick={async () => setFindings((await call("/api/check", { path, content })).findings)}>Run audit</button>
      {findings && (findings.length === 0 ? <p className="ok">No findings for this file.</p> : <ul className="findings">{findings.map((f) => <FindingCard key={f.key} f={f} />)}</ul>)}
    </section>
  );
}
