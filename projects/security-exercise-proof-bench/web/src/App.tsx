import { useCallback, useEffect, useRef, useState } from "react";
import { Answers } from "./Answers";
import { Editor } from "./Editor";
import { Findings } from "./Findings";
import { applyPatch, change, OWN, undo, type Draft, type Exercise, type Patch, type Report, type Typed } from "./model";

const STORE = "proof-bench-drafts-1";
type Drafts = Record<string, Draft>;

async function call<T>(path: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, {
      signal: AbortSignal.timeout(45_000),
      ...(body ? { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) } : {}),
    });
  } catch {
    throw new Error("The bench does not answer. Your draft is safe in this browser. Try again.");
  }
  const d = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(typeof d.detail === "string" ? d.detail : "The bench could not do that. Try again.");
  return d as T;
}

function stored(): Drafts {
  try { return JSON.parse(localStorage.getItem(STORE) ?? "{}"); } catch { return {}; }
}

export default function App() {
  const [chapter, setChapter] = useState("");
  const [order, setOrder] = useState<string[]>([]);
  const [drafts, setDrafts] = useState<Drafts>({});
  const [open, setOpen] = useState("");
  const [reports, setReports] = useState<Record<string, Report>>({});
  const [dirty, setDirty] = useState<Record<string, boolean>>({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [said, setSaid] = useState("");
  const [rev, setRev] = useState(0);
  const [editing, setEditing] = useState<Record<string, boolean>>({ own: true });
  const turn = useRef(0);
  const top = useRef<HTMLDivElement>(null);

  const keep = (next: Drafts) => {
    setDrafts(next);
    try { localStorage.setItem(STORE, JSON.stringify(next)); } catch { /* A full or blocked store only costs the memory between visits. */ }
  };

  const check = useCallback(async (d: Draft) => {
    const mine = ++turn.current;
    setBusy(true);
    setError("");
    try {
      const r = await call<Report>("/api/prove", { exercise: d.ex, changes: d.changes });
      if (mine !== turn.current) return;
      setReports((x) => ({ ...x, [d.ex.id]: r }));
      setDirty((x) => ({ ...x, [d.ex.id]: false }));
    } catch (e) {
      if (mine === turn.current) setError((e as Error).message);
    } finally {
      if (mine === turn.current) setBusy(false);
    }
  }, []);

  const load = useCallback(async (old: Drafts) => {
    setError("");
    try {
      const s = await call<{ chapter: string; exercises: Exercise[] }>("/api/samples");
      const all: Drafts = {};
      for (const ex of [...s.exercises, OWN]) all[ex.id] = old[ex.id]?.ex ? old[ex.id] : { ex, changes: [], past: [] };
      setChapter(s.chapter);
      setOrder([...s.exercises.map((e) => e.id), OWN.id]);
      keep(all);
      setOpen((o) => o || s.exercises[0].id);
      const rs = await Promise.all(Object.values(all).map((d) =>
        call<Report>("/api/prove", { exercise: d.ex, changes: d.changes }).then((r) => [d.ex.id, r] as const).catch(() => null)));
      setReports(Object.fromEntries(rs.filter((x) => x !== null)));
      setDirty({});
    } catch (e) {
      setError((e as Error).message);
    }
  }, []);

  useEffect(() => { void load(stored()); }, [load]);

  const d = drafts[open];
  const report = reports[open];

  const put = (next: Draft) => keep({ ...drafts, [open]: next });
  const fix = (label: string, patch: Patch) => {
    const next = change(d, applyPatch(d.ex, patch), label);
    put(next);
    setRev(rev + 1);
    setSaid(`Done: ${label}.`);
    void check(next);
    top.current?.scrollIntoView({ block: "start", behavior: "smooth" });
  };
  const edit = (ex: Exercise) => {
    turn.current++;
    setBusy(false);
    const first = !dirty[open];
    put(first ? change(d, ex, "Edited by hand") : { ...d, ex });
    setDirty({ ...dirty, [open]: true });
    setSaid("");
  };
  const add = (answers: Typed[]) => {
    const next = { ...d, ex: { ...d.ex, answers: [...d.ex.answers, ...answers].slice(-40) } };
    put(next);
    void check(next);
  };
  const pick = (id: string) => {
    if (id === open) return;
    turn.current++;
    setBusy(false);
    setOpen(id);
    setSaid("");
    setError("");
    if (!reports[id] && drafts[id]) void check(drafts[id]);
  };
  const reset = async () => {
    turn.current++;
    setBusy(false);
    setReports({});
    setSaid("");
    await load({});
    setRev(rev + 1);
    setSaid("Sample data is back as it was.");
  };

  if (!d) return (
    <main className="wait">
      <p role="status">{error || "Running the exercises of the chapter…"}</p>
      {error && <button className="main" onClick={() => void load(stored())}>Try again</button>}
    </main>
  );

  return (
    <>
      <header>
        <div>
          <h1>Security exercise proof bench</h1>
          <p>Before a security lesson goes to learners, this bench answers its exercise the way they will: right in another way, and
            wrong in the usual ways. Then it says if the exercise can go out.</p>
        </div>
        <button onClick={() => void reset()}>Reset sample data</button>
      </header>
      <nav aria-label="Exercises">
        <span className="chapter">Draft chapter: {chapter}</span>
        <div className="tabs">
          {order.map((id) => (
            <button key={id} className={id === open ? "tab on" : "tab"} aria-current={id === open} onClick={() => pick(id)}>
              <span>{id === "own" ? "Your own exercise" : drafts[id].ex.title}</span>
              <small className={reports[id]?.ready ? "ok" : "bad"}>
                {!reports[id] ? "not checked" : reports[id].ready ? "ready" : `${reports[id].findings.length} to fix`}
              </small>
            </button>
          ))}
        </div>
      </nav>
      <main>
        <div ref={top} className="anchor" />
        {error && <p className="error" role="alert">{error} <button onClick={() => void check(d)}>Run the checks</button></p>}
        {dirty[open] && !error && (
          <p className="stale" role="status">The draft changed since the last check.
            <button className="main" disabled={busy} onClick={() => void check(d)}>Run the checks</button></p>
        )}
        <div className="columns">
          <section className="left" aria-busy={busy}>
            {report ? <Findings report={report} draft={d} busy={busy || !!dirty[open]} said={said} fix={fix}
              undo={() => { const u = undo(d); put(u); setRev(rev + 1); setSaid("The last change is undone."); void check(u); }} />
              : <p>{busy ? "Running the checks…" : "Not checked yet."}</p>}
          </section>
          <div className="right">
            <Editor key={open + rev} ex={d.ex} report={report} edit={edit} run={() => void check(d)} busy={busy} dirty={!!dirty[open]}
              editing={!!editing[open]} setEditing={(on) => setEditing({ ...editing, [open]: on })} />
          </div>
          {report && <div className="below">
            <Answers key={open + "a"} ex={d.ex} report={report} busy={busy} add={add}
              suggest={() => call<{ answers: Typed[]; note: string }>("/api/suggest", { exercise: d.ex })} />
            <Note key={open + "n"} text={report.note} />
          </div>}
        </div>
      </main>
      <footer>All accounts, addresses and lessons are invented. Your drafts stay in this browser; the server keeps none.</footer>
    </>
  );
}

function Note({ text }: { text: string }) {
  const [state, setState] = useState("");
  const box = useRef<HTMLTextAreaElement>(null);
  useEffect(() => setState(""), [text]);
  const copy = async () => {
    try { await navigator.clipboard.writeText(text); setState("Copied."); }
    catch { box.current?.select(); setState("Select the text and copy it."); }
  };
  return (
    <section className="note">
      <h2>Note for the author of the exercise</h2>
      <p>Written from the findings above. It holds what is open, what you changed and any new log.</p>
      <textarea ref={box} readOnly value={text} rows={12} aria-label="Note for the author" />
      <p><button onClick={() => void copy()}>Copy the note</button> <span role="status">{state}</span></p>
    </section>
  );
}
