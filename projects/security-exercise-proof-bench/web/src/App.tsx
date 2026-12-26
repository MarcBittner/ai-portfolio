import { useCallback, useEffect, useRef, useState } from "react";
import { Answers } from "./Answers";
import { Editor } from "./Editor";
import { Findings } from "./Findings";
import { applyPatch, change, OWN, readDrafts, undo, type Draft, type Exercise, type Patch, type Report, type Typed } from "./model";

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

const stored = (): Drafts => {
  try { return readDrafts(localStorage.getItem(STORE)); } catch { return {}; }
};

export default function App() {
  const [chapter, setChapter] = useState("");
  const [order, setOrder] = useState<string[]>([]);
  const [drafts, setDrafts] = useState<Drafts>({});
  const [open, setOpen] = useState("");
  const [reports, setReports] = useState<Record<string, Report>>({});
  const [dirty, setDirty] = useState<Record<string, boolean>>({});
  const [running, setRunning] = useState<Record<string, boolean>>({});
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [failed, setFailed] = useState("");
  const [said, setSaid] = useState("");
  const [rev, setRev] = useState(0);
  const [editing, setEditing] = useState<Record<string, boolean>>({ own: true });
  // A reply can arrive after the visitor went on, so replies read the newest drafts here, and each exercise counts its own checks.
  const now = useRef<Drafts>({});
  const turns = useRef<Record<string, number>>({});
  const top = useRef<HTMLDivElement>(null);

  const keep = useCallback((next: Drafts) => {
    now.current = next;
    setDrafts(next);
    try { localStorage.setItem(STORE, JSON.stringify(next)); } catch { /* A full or blocked store only costs the memory between visits. */ }
  }, []);

  const check = useCallback(async (id: string) => {
    const d = now.current[id];
    const mine = turns.current[id] = (turns.current[id] ?? 0) + 1;
    setRunning((x) => ({ ...x, [id]: true }));
    setErrors((x) => ({ ...x, [id]: "" }));
    try {
      const r = await call<Report>("/api/prove", { exercise: d.ex, changes: d.changes });
      if (mine !== turns.current[id]) return;
      setReports((x) => ({ ...x, [id]: r }));
      setDirty((x) => ({ ...x, [id]: false }));
    } catch (e) {
      if (mine === turns.current[id]) setErrors((x) => ({ ...x, [id]: (e as Error).message }));
    } finally {
      if (mine === turns.current[id]) setRunning((x) => ({ ...x, [id]: false }));
    }
  }, []);

  const load = useCallback(async (old: Drafts) => {
    setFailed("");
    try {
      const s = await call<{ chapter: string; exercises: Exercise[] }>("/api/samples");
      const all: Drafts = {};
      for (const ex of [...s.exercises, OWN]) all[ex.id] = old[ex.id] ?? { ex, changes: [], past: [] };
      setChapter(s.chapter);
      setOrder([...s.exercises.map((e) => e.id), OWN.id]);
      keep(all);
      setOpen((o) => o || (all[location.hash.slice(1)] ? location.hash.slice(1) : s.exercises[0].id));
      await Promise.all(Object.keys(all).map(check));
    } catch (e) {
      setFailed((e as Error).message);
    }
  }, [check, keep]);

  useEffect(() => { void load(stored()); }, [load]);
  useEffect(() => {
    const go = () => {
      const id = location.hash.slice(1);
      setOpen((o) => (now.current[id] ? id : id ? o : Object.keys(now.current)[0] ?? o));
      setSaid("");
    };
    addEventListener("hashchange", go);
    return () => removeEventListener("hashchange", go);
  }, []);

  const d = drafts[open];
  const report = reports[open];
  const busy = !!running[open];
  const error = errors[open] || failed;

  const put = (next: Draft) => keep({ ...now.current, [open]: next });
  const fix = (label: string, patch: Patch) => {
    put(change(d, applyPatch(d.ex, patch), label));
    setRev(rev + 1);
    setSaid(`Done: ${label}.`);
    void check(open);
    top.current?.scrollIntoView({ block: "start", behavior: "smooth" });
  };
  const edit = (ex: Exercise) => {
    turns.current[open] = (turns.current[open] ?? 0) + 1;
    setRunning({ ...running, [open]: false });
    put(dirty[open] ? { ...d, ex } : change(d, ex, "Edited by hand"));
    setDirty({ ...dirty, [open]: true });
    setSaid("");
  };
  const add = (answers: Typed[]) => {
    const old = now.current[open];
    put({ ...old, ex: { ...old.ex, answers: [...old.ex.answers, ...answers].slice(-40) } });
    void check(open);
  };
  const reset = async () => {
    await load({ own: now.current.own });
    setRev((n) => n + 1);
    setSaid("The samples are back as they were. Your own exercise is unchanged.");
    top.current?.scrollIntoView({ block: "start" });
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
          <p>For curriculum managers in cyber security. The bench answers an exercise the way learners will, right and wrong,
            and says if it can go out.</p>
        </div>
      </header>
      <nav aria-label="Exercises">
        <span className="chapter">Draft chapter: {chapter}</span>
        <div className="tabs">
          {order.map((id) => (
            <button key={id} className={id === open ? "tab on" : "tab"} aria-current={id === open} onClick={() => { location.hash = id; }}>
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
        {error && <p className="error" role="alert">{error} <button onClick={() => void (failed ? load(now.current) : check(open))}>Run the checks</button></p>}
        {dirty[open] && !error && (
          <p className="stale" role="status">The draft changed since the last check.
            <button className="main" disabled={busy} onClick={() => void check(open)}>Run the checks</button></p>
        )}
        <div className="columns">
          <section className="left" aria-busy={busy}>
            {report ? <Findings report={report} draft={d} busy={busy || !!dirty[open]} said={said} fix={fix}
              undo={() => { put(undo(d)); setRev(rev + 1); setSaid("The last change is undone."); void check(open); }} />
              : <p>{busy ? "Running the checks…" : "Not checked yet."}</p>}
          </section>
          <div className="right">
            <Editor key={open + rev} ex={d.ex} report={report} edit={edit} run={() => void check(open)} busy={busy} dirty={!!dirty[open]}
              editing={!!editing[open]} setEditing={(on) => setEditing({ ...editing, [open]: on })} />
          </div>
          {report && <div className="below">
            <Answers key={open + "a"} ex={d.ex} report={report} busy={busy} add={add}
              suggest={() => call<{ answers: Typed[]; note: string }>("/api/suggest", { exercise: d.ex })} />
            <Note key={open + "n"} text={report.note} />
          </div>}
        </div>
      </main>
      <footer>
        <p>All accounts, addresses and lessons are invented. Your drafts stay in this browser; the server keeps none.</p>
        <button onClick={() => void reset()}>Reset the samples</button>
      </footer>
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
