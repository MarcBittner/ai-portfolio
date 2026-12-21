import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { Provider, useDispatch, useSelector } from "react-redux";
import { STAGES, call, loadBoard, moveCard, resetBoard, setFact, store, type AppDispatch, type Card, type RootState } from "./store";

type Tab = "initiative" | "mentoring" | "delivery";
interface Finding { rule: string; verdict: string; detail: string; fix: string }
interface Note { rule: string; line: number; severity: string; why: string; fix: string }
const tone = (v: string) => (v === "pass" ? "ok" : v === "block" ? "bad" : v === "needs-info" ? "info" : "warn");

function Initiative() {
  const [text, setText] = useState("");
  const [out, setOut] = useState<{ verdict: string; findings: Finding[] }>();
  const [err, setErr] = useState("");
  useEffect(() => { call<unknown>("GET", "/api/initiative").then((r) => setText(JSON.stringify(r.data, null, 2))); }, []);
  const run = async () => {
    setErr(""); setOut(undefined);
    let body: unknown;
    try { body = JSON.parse(text); } catch { return setErr("The text is not valid JSON."); }
    const r = await call<{ verdict: string; findings: Finding[]; error?: string }>("POST", "/api/initiative/check", body);
    if (r.status !== 200) return setErr(r.data.error ?? "Rejected.");
    setOut(r.data);
  };
  const edit = (fn: (o: any) => void) => { try { const o = JSON.parse(text); fn(o); setText(JSON.stringify(o, null, 2)); } catch { setErr("The text is not valid JSON."); } };
  return (
    <section aria-label="Cross-team initiative">
      <div className="card">
        <p>Four teams must land one change together. Each team needs one named owner, each dependency needs an agreed interface contract, and a dependency blocked for more than 3 days escalates.</p>
        <p>
          Try: <button className="act" onClick={() => edit((o) => { o.deps[1].contract = false; })}>Remove a contract</button>{" "}
          <button className="act" onClick={() => edit((o) => { o.deps.push({ from: "identity", to: "data-pipeline", contract: true }); })}>Add a circular dependency</button>{" "}
          <button className="act" onClick={() => edit((o) => { delete o.teams[2].owner; })}>Forget an owner</button>
        </p>
        <textarea aria-label="Initiative JSON" rows={16} value={text} onChange={(e) => setText(e.target.value)} />
        <p><button className="act" onClick={run}>Run the readiness check</button></p>
        {err && <p className="err" role="alert">{err}</p>}
        {out && (
          <div aria-live="polite">
            <p>Verdict: <span className={`pill ${tone(out.verdict)}`}>{out.verdict}</span></p>
            <ul>{out.findings.map((f, i) => <li key={i}><b>{f.rule}</b>: {f.detail}. <i>{f.fix}</i></li>)}</ul>
          </div>
        )}
      </div>
    </section>
  );
}

function Mentoring() {
  const [code, setCode] = useState("");
  const [out, setOut] = useState<{ notes: Note[]; summary: string }>();
  const [err, setErr] = useState("");
  useEffect(() => { call<{ code: string }>("GET", "/api/review/sample").then((r) => setCode(r.data.code)); }, []);
  const run = async () => {
    setErr(""); setOut(undefined);
    const r = await call<{ notes: Note[]; summary: string; error?: string }>("POST", "/api/review", { code });
    if (r.status !== 200) return setErr(r.data.error ?? "Rejected.");
    setOut(r.data);
  };
  return (
    <section aria-label="Mentoring review">
      <div className="card">
        <p>A mid-level developer's pull request. The review does not just flag problems: each note says what breaks, how to fix it, and the summary says what to ask the author first.</p>
        <textarea aria-label="Change under review" rows={10} value={code} onChange={(e) => setCode(e.target.value)} />
        <p><button className="act" onClick={run}>Review this change</button></p>
        {err && <p className="err" role="alert">{err}</p>}
        {out && (
          <div aria-live="polite">
            <p><b>{out.summary}</b></p>
            {out.notes.map((n, i) => (
              <div className="kc" key={i}>
                <span className={`pill ${n.severity === "must" ? "bad" : "warn"}`}>{n.severity === "must" ? "fix before merge" : "should fix"}</span> line {n.line}: <b>{n.rule}</b>
                <div>Why: {n.why}</div><div>Fix: {n.fix}</div>
              </div>
            ))}
          </div>
        )}
      </div>
    </section>
  );
}

function Delivery() {
  const dispatch = useDispatch<AppDispatch>();
  const { board, loading, error, refusal } = useSelector((s: RootState) => s);
  useEffect(() => { dispatch(loadBoard()); }, [dispatch]);
  if (error) return <p className="err" role="alert">{error}</p>;
  if (!board) return <p>{loading ? "Loading the sprint…" : ""}</p>;
  const next = (c: Card) => STAGES[STAGES.indexOf(c.stage) + 1];
  return (
    <section aria-label="Sprint delivery">
      <div className="card">
        <p>Sprint load: <b>{board.committed}</b> of {board.capacity} points, {board.done} deployed{" "}
          <span className={`pill ${board.overCapacity ? "bad" : "ok"}`}>{board.overCapacity ? "over capacity" : "within capacity"}</span>{" "}
          <button className="act" onClick={() => dispatch(resetBoard())}>Reset sprint</button></p>
        <p>A card moves one stage at a time and each gate asks for evidence. Try moving INT-5 to build, then tick its facts and move INT-4 to deployed.</p>
        {refusal && (
          <div role="alert" className="err"><b>{refusal.id} cannot move to {refusal.to}:</b><ul>{refusal.reasons.map((r) => <li key={r}>{r}</li>)}</ul></div>
        )}
      </div>
      <div className="cols">
        {STAGES.map((st) => (
          <div className="col" key={st} aria-label={st}>
            <h3>{st}</h3>
            {board.cards.filter((c) => c.stage === st).map((c) => (
              <div className="kc" key={c.id}>
                <b>{c.id}</b> · {c.points} pts<div>{c.title}</div><div style={{ color: "#5b6675" }}>{c.team}</div>
                {(["contract", "tests", "alert", "rollback"] as const).map((f) => (
                  <label key={f}><input type="checkbox" checked={c[f]} onChange={(e) => dispatch(setFact({ id: c.id, fact: f, value: e.target.checked }))} /> {f}</label>
                ))}
                {next(c) && <button className="act" onClick={() => dispatch(moveCard({ id: c.id, to: next(c) }))}>Move to {next(c)}</button>}
              </div>
            ))}
          </div>
        ))}
      </div>
    </section>
  );
}

function App() {
  const [tab, setTab] = useState<Tab>("initiative");
  const tabs: [Tab, string][] = [["initiative", "1 · Cross-team initiative"], ["mentoring", "2 · Mentoring review"], ["delivery", "3 · Sprint delivery"]];
  return (
    <>
      <header>
        <h1>Integration delivery sprint board</h1>
        <p className="lead">Lead one change across four teams, coach the developers writing it, and carry it from design to deployment in a sprint. All data is made up.</p>
        <nav role="tablist">{tabs.map(([k, label]) => <button key={k} role="tab" aria-selected={tab === k} onClick={() => setTab(k)}>{label}</button>)}</nav>
      </header>
      <main>{tab === "initiative" ? <Initiative /> : tab === "mentoring" ? <Mentoring /> : <Delivery />}</main>
    </>
  );
}

createRoot(document.getElementById("root")!).render(<Provider store={store}><App /></Provider>);
