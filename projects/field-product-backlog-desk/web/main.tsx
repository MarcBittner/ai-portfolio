import { StrictMode, useCallback, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { ROLE_LABEL, ROLES, STAGES, type Board, type Item, type Role } from "../src/domain";
import { EVIDENCE_FOR, nextStage } from "../src/lifecycle";
import type { Plan } from "../src/plan";
import type { Guess } from "../src/roles";
import "./styles.css";

async function post<T>(path: string, body: unknown): Promise<T> {
  const res = await fetch(path, { method: "POST", body: JSON.stringify(body) });
  const data = await res.json();
  if (!res.ok) throw new Error((data as { error: string }).error);
  return data as T;
}

const Tag = ({ role }: { role: Role }) => <span className={`tag ${role}`}>{ROLE_LABEL[role]}</span>;

function App() {
  const [board, setBoard] = useState<Board>();
  const [plan, setPlan] = useState<Plan>();
  const [error, setError] = useState("");
  const [text, setText] = useState("");
  const [stepId, setStepId] = useState("s2");
  const [guess, setGuess] = useState<Guess>();
  const [role, setRole] = useState<Role>("end_user");
  const [itemId, setItemId] = useState("i2");
  const [picked, setPicked] = useState("i1");
  const [evidence, setEvidence] = useState("");
  const [gate, setGate] = useState("");
  const [markdown, setMarkdown] = useState("");

  const fail = (e: Error) => setError(e.message);
  const reset = useCallback(() => {
    setGuess(undefined);
    setGate("");
    setMarkdown("");
    setText("");
    fetch("/api/seed").then((r) => r.json()).then(setBoard).catch(fail);
  }, []);
  useEffect(reset, [reset]);
  useEffect(() => {
    if (!board) return;
    setMarkdown("");
    post<Plan>("/api/plan", { board }).then((p) => { setPlan(p); setError(""); }).catch(fail);
  }, [board]);

  if (!board || !plan) return <main>{error || "Loading..."}</main>;

  const change = (id: string, patch: (i: Item) => Item) =>
    setBoard({ ...board, items: board.items.map((i) => (i.id === id ? patch(i) : i)) });
  const item = board.items.find((i) => i.id === picked)!;
  const target = nextStage(item);
  const field = target ? EVIDENCE_FOR[target] : undefined;

  const sort = () =>
    post<Guess>("/api/classify", { text }).then((g) => { setGuess(g); setRole(g.role); }).catch(fail);

  const record = () => {
    const id = `o${board.observations.length + 1}`;
    setBoard({
      ...board,
      observations: [...board.observations, { id, stepId, role, text, speaker: ROLE_LABEL[role] }],
      items: board.items.map((i) => (i.id === itemId ? { ...i, observationIds: [...i.observationIds, id] } : i)),
    });
    setText("");
    setGuess(undefined);
  };

  const move = () => {
    const next: Item = field && evidence.trim() ? { ...item, evidence: { ...item.evidence, [field]: evidence.trim() } } : item;
    const updated = { ...board, items: board.items.map((i) => (i.id === picked ? next : i)) };
    post<{ ok: boolean; stage: Item["stage"]; missing: string[] }>("/api/advance", { board: updated, itemId: picked })
      .then((r) => {
        setBoard({ ...updated, items: updated.items.map((i) => (i.id === picked ? { ...next, stage: r.stage } : i)) });
        setGate(r.ok ? `Moved to ${r.stage}.` : `Held at ${r.stage}. Missing: ${r.missing.join("; ")}.`);
        setEvidence("");
      })
      .catch(fail);
  };

  return (
    <main>
      <h1>Field product backlog desk</h1>
      <div>
        One product line, from a shift watched on the flight line to a backlog that is sequenced inside its commitments and gated
        from concept to iteration. Keeps who <b>uses</b> it apart from who owns the mission, who buys it and who can authorize it.
      </div>
      <div className="note">{board.product}. Invented data. No outside calls; your changes stay in this browser tab.</div>
      <ol>
        <li>Under <b>Workflow visit</b>, press <b>Use a sample quote</b>, then <b>Who said this?</b> and <b>Record it</b>.</li>
        <li>In <b>Backlog</b>, set capacity to 4 and watch both commitments turn to at risk.</li>
        <li>Under <b>Stage gate</b>, try to move item 1: it is held until there is an evaluation run with the network off.</li>
        <li>Press <b>Show BACKLOG.md</b>: the one file product, growth, delivery and engineering all read.</li>
      </ol>
      <div className="row"><button className="ghost" onClick={reset}>Reset</button>{error && <span className="risk">{error}</span>}</div>

      <section>
        <h2>Workflow visit: where the end user's shift goes</h2>
        <table>
          <thead><tr><th>Step</th><th>Min/shift</th><th>What was said here</th></tr></thead>
          <tbody>
            {board.steps.map((s) => (
              <tr key={s.id}>
                <td>{s.name}</td>
                <td>{s.minutesPerShift}</td>
                <td>{board.observations.filter((o) => o.stepId === s.id).map((o) => (
                  <div key={o.id}><Tag role={o.role} /> "{o.text}" <span className="note">{o.speaker}</span></div>
                ))}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <div className="row">
          <textarea aria-label="Quote from the visit" rows={2} value={text} placeholder="Something you heard on the visit"
            onChange={(e) => { setText(e.target.value); setGuess(undefined); }} />
          <button className="ghost" onClick={() => { setText("I have to walk back to the hangar every time to check the torque value."); setGuess(undefined); }}>Use a sample quote</button>
          <button onClick={sort} disabled={!text.trim()}>Who said this?</button>
        </div>
        {guess && (
          <div className="row">
            <span>{guess.confident ? "Read as" : "Unsure, please check:"}</span>
            <select aria-label="Role" value={role} onChange={(e) => setRole(e.target.value as Role)}>
              {ROLES.map((r) => <option key={r} value={r}>{ROLE_LABEL[r]}</option>)}
            </select>
            <span className="note">by {guess.by}{guess.matched.length ? `, matched "${guess.matched.join('", "')}"` : ""}</span>
            <span>at</span>
            <select aria-label="Step" value={stepId} onChange={(e) => setStepId(e.target.value)}>
              {board.steps.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
            </select>
            <span>supports</span>
            <select aria-label="Backlog item" value={itemId} onChange={(e) => setItemId(e.target.value)}>
              {board.items.map((i) => <option key={i.id} value={i.id}>{i.title}</option>)}
            </select>
            <button onClick={record}>Record it</button>
          </div>
        )}
      </section>

      <section>
        <h2>Backlog: sequenced inside commitments</h2>
        <div className="row">
          <label>Capacity, points a week{" "}
            <input type="number" min={1} max={100} value={board.pointsPerWeek}
              onChange={(e) => { const n = Number(e.target.value); if (n >= 1 && n <= 100) setBoard({ ...board, pointsPerWeek: n }); }} />
          </label>
          {plan.commitments.map((c) => (
            <span key={c.itemId} className={c.onTime ? "ok" : "risk"}>
              {c.label}: due wk {c.dueWeek}, lands wk {c.finishWeek}{c.onTime ? "" : " (at risk)"}
            </span>
          ))}
        </div>
        <table>
          <thead><tr><th>#</th><th>Item</th><th>Stage</th><th>Pts</th><th>Weeks</th><th>Heard from</th><th>Why here</th></tr></thead>
          <tbody>
            {plan.order.map((p, n) => (
              <tr key={p.id}>
                <td>{n + 1}</td>
                <td>{p.title}</td>
                <td>{board.items.find((i) => i.id === p.id)!.stage}</td>
                <td>{p.points}</td>
                <td>{p.startWeek}-{p.finishWeek}</td>
                <td>{p.heardFrom.map((r) => <Tag key={r} role={r} />)}</td>
                <td>{p.reason}{p.warnings.map((w) => <div key={w} className="risk">{w}</div>)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <div className="note">Value is the end user's minutes at stake, plus a weight when the mission owner cares, per point. A buyer's wish alone scores zero.</div>
      </section>

      <section>
        <h2>Stage gate: concept to iteration</h2>
        <div className="row">
          <select aria-label="Item to move" value={picked} onChange={(e) => { setPicked(e.target.value); setGate(""); setEvidence(""); }}>
            {board.items.map((i) => <option key={i.id} value={i.id}>{i.title}</option>)}
          </select>
        </div>
        <div className="row">{STAGES.map((s) => <span key={s} className="tag" style={s === item.stage ? { background: "#1d4ed8", color: "#fff" } : {}}>{s}</span>)}</div>
        <div className="row">
          {field && <input aria-label="Evidence" size={60} value={evidence} onChange={(e) => setEvidence(e.target.value)} placeholder={`Evidence for ${target} (leave empty to see the gate)`} />}
          {target && <button onClick={move}>Move to {target}</button>}
        </div>
        {gate && <p role="status">{gate}</p>}
        {Object.entries(item.evidence).map(([k, v]) => <div key={k} className="note">{k}: {v}</div>)}
      </section>

      <section>
        <h2>Shared view</h2>
        <button onClick={() => post<{ markdown: string }>("/api/backlog", { board }).then((r) => setMarkdown(r.markdown)).catch(fail)}>Show BACKLOG.md</button>
        {markdown && <pre>{markdown}</pre>}
      </section>
    </main>
  );
}

createRoot(document.getElementById("root")!).render(<StrictMode><App /></StrictMode>);
