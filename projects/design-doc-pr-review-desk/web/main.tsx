import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";

type Line = { n: number; kind: string; text: string };
type Finding = { rule: string; severity: string; file: string; line: number; message: string; teach: string };
type Detail = {
  id: number; title: string; author: string; level: string; description: string; verdict: string;
  files: { path: string; lines: Line[] }[]; findings: Finding[]; process: string[];
  comments: { id: number; file: string; line: number; body: string }[];
  doc: { id: string; title: string; status: string; decision: string; context: string; tradeoffs: string[] } | null;
};
type Summary = { id: number; title: string; author: string; level: string; verdict: string; designDoc: string | null; comments: number };
type Doc = { id: string; title: string; status: string; context: string; decision: string; tradeoffs: string[]; prs: number[] };

const j = (u: string, o?: RequestInit) => fetch(u, o).then(async (r) => ({ ok: r.ok, body: await r.json() }));
const label = (v: string) => v.replace(/-/g, " ");

function PrView({ id, onChange }: { id: number; onChange: () => void }) {
  const [d, setD] = useState<Detail | null>(null);
  const [note, setNote] = useState("");
  const load = () => j(`/api/prs/${id}`).then((r) => setD(r.body));
  useEffect(() => { setD(null); load(); }, [id]);
  if (!d) return <div className="card">Loading…</div>;
  const hit = (f: string, n: number) => d.findings.some((x) => x.file === f && x.line === n);
  const send = async (f: Finding) => {
    const r = await j(`/api/prs/${id}/comments`, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ file: f.file, line: f.line, body: f.teach, rule: f.rule }) });
    setNote(r.ok ? `Comment posted on ${f.file}:${f.line}` : r.body.error);
    load(); onChange();
  };
  return (
    <div>
      <div className="card">
        <h2 style={{ margin: 0 }}>#{d.id} {d.title}</h2>
        <p>{d.description}</p>
        <span className="tag">{d.author} · {d.level}</span> <span className={`tag ${d.verdict}`}>{label(d.verdict)}</span>
        {d.process.map((p) => <div className="find" key={p}>Process: {p}</div>)}
      </div>
      {d.doc && (
        <div className="card" data-testid="doc">
          <b>Design doc {d.doc.id}: {d.doc.title}</b> <span className="tag">{d.doc.status}</span>
          <p style={{ margin: "6px 0" }}><b>Decision.</b> {d.doc.decision}</p>
        </div>
      )}
      {d.findings.length > 0 && (
        <div className="card">
          <b>Review findings ({d.findings.length})</b>
          {d.findings.map((f) => (
            <div key={f.rule + f.line} className={`find ${f.severity}`}>
              <b>{f.message}</b> <span className="tag">{f.file}:{f.line}</span>
              <div>{f.teach}</div>
              <button className="act" onClick={() => send(f)}>Post as comment</button>
            </div>
          ))}
          {note && <div role="status">{note}</div>}
        </div>
      )}
      {d.files.map((f) => (
        <div key={f.path}>
          <b>{f.path}</b>
          <div className="diff">
            {f.lines.map((l) => (
              <div key={l.n}>
                <div className={`row ${l.kind} ${hit(f.path, l.n) ? "hit" : ""}`}><span className="n">{l.n}</span><span>{l.kind === "add" ? "+" : l.kind === "del" ? "-" : " "}{l.text}</span></div>
                {d.comments.filter((c) => c.file === f.path && c.line === l.n).map((c) => <div className="cm" key={c.id}>{c.body}</div>)}
              </div>
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}

function Docs() {
  const [docs, setDocs] = useState<Doc[]>([]);
  const [err, setErr] = useState("");
  const load = () => j("/api/docs").then((r) => setDocs(r.body));
  useEffect(() => { load(); }, []);
  const accept = async (id: string) => { const r = await j(`/api/docs/${id}/accept`, { method: "POST" }); setErr(r.ok ? "" : `${id}: ${r.body.error}`); load(); };
  return (
    <div style={{ gridColumn: "1 / -1" }}>
      {err && <div className="find" role="alert">{err}</div>}
      {docs.map((d) => (
        <div className="card" key={d.id}>
          <b>{d.id} · {d.title}</b> <span className="tag">{d.status}</span>
          <p><b>Context.</b> {d.context}</p>
          <p><b>Decision.</b> {d.decision}</p>
          <ul>{d.tradeoffs.map((t) => <li key={t}>{t}</li>)}</ul>
          <div>Pull requests: {d.prs.length ? d.prs.map((p) => `#${p}`).join(", ") : "none yet"}</div>
          {d.status === "draft" && <button className="act" onClick={() => accept(d.id)}>Accept</button>}
        </div>
      ))}
    </div>
  );
}

function App() {
  const [prs, setPrs] = useState<Summary[]>([]);
  const [sel, setSel] = useState(101);
  const [tab, setTab] = useState<"prs" | "docs">("prs");
  const load = () => j("/api/prs").then((r) => setPrs(r.body));
  useEffect(() => { load(); }, []);
  return (
    <>
      <header>
        <h1>Design doc and pull request review desk</h1>
        <p>Every change is read against the decision it implements. Findings come with the reason, so a review teaches as it blocks.</p>
      </header>
      <main>
        <nav style={{ gridColumn: "1 / -1" }}>
          <button className="act" onClick={() => setTab("prs")}>Pull requests</button>
          <button className="act" onClick={() => setTab("docs")}>Design docs</button>
          <span> Try: open #101, post two findings as comments, then check #103 and the Design docs tab.</span>
        </nav>
        {tab === "docs" ? <Docs /> : (
          <>
            <aside>
              {prs.map((p) => (
                <button key={p.id} className={`pr ${sel === p.id ? "sel" : ""}`} onClick={() => setSel(p.id)}>
                  <b>#{p.id} {p.title}</b><br />
                  <span className="tag">{p.author} · {p.level}</span> <span className={`tag ${p.verdict}`}>{label(p.verdict)}</span>
                  {p.comments > 0 && <span className="tag"> {p.comments} comment{p.comments > 1 ? "s" : ""}</span>}
                </button>
              ))}
            </aside>
            <PrView id={sel} onChange={load} />
          </>
        )}
      </main>
    </>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
