import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import type { Nurse, UnitId } from "../src/domain.ts";
import type { Action, Change, Option, PresetId, UnitPlan, Verdict } from "../src/engine.ts";
import type { evaluate } from "../src/evals.ts";
import type { Reading } from "../src/note.ts";

interface View { label: string; units: UnitPlan[]; nurses: Nurse[]; presets: Record<PresetId, { label: string }> }
type NoteResult = Reading & { source: string; message: string };
interface Entry { unit: string; text: string; reason: string; override: boolean }

const SAMPLES = [
  { label: "ICU sick call", note: "Ana called out sick for ICU tonight." },
  { label: "Surge from the ED", note: "Two admits coming to ICU. Bed 3 in step-down is on a vent now. Ben is not coming." },
  { label: "Bad flu night", note: "Med-surg has 5 admits. Tele is getting four admissions. Pia called out. Nia is sick." },
];

async function api<T>(path: string, payload?: unknown): Promise<T> {
  const r = await fetch(path, payload ? { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(payload) } : undefined);
  if (!r.ok) throw new Error(`${path} answered ${r.status}`);
  return r.json() as Promise<T>;
}

const money = (n: number) => (n ? `$${n.toLocaleString("en-US")}` : "$0");
const KIND = { float: "Float", call_in: "Call in", agency: "Book" };
const AUTH = { auto: "Engine can run this", manager: "Needs charge nurse approval", director: "Needs director approval" };

function App() {
  const [changes, setChanges] = useState<Change[]>([]);
  const [preset, setPreset] = useState<PresetId>("balanced");
  const [view, setView] = useState<View>();
  const [sel, setSel] = useState<UnitId>("icu");
  const [note, setNote] = useState(SAMPLES[0].note);
  const [reading, setReading] = useState<NoteResult>();
  const [busy, setBusy] = useState(false);
  const [log, setLog] = useState<Entry[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    api<View>("/api/plan", { changes, preset }).then(setView).catch((e) => setError(e.message));
  }, [changes, preset]);

  const read = (useModel: boolean) => {
    setBusy(true);
    setError("");
    api<NoteResult>("/api/note", { note, changes, useModel }).then(setReading).catch((e) => setError(e.message)).finally(() => setBusy(false));
  };

  if (!view) return <main>{error || "Loading the shift..."}</main>;

  const name = (id: string) => view.nurses.find((n) => n.id === id)?.name ?? id;
  const unitName = (id: UnitId) => view.units.find((u) => u.unit.id === id)!.unit.name;
  const describe = (c: Change) =>
    c.type === "call_out" ? `${name(c.nurseId)} calls out`
    : c.type === "census" ? `${unitName(c.unit)}: ${c.delta > 0 ? "+" : ""}${c.delta} patients`
    : `${unitName(c.unit)}: +${c.delta} patient needing one-to-one care`;

  const apply = () => {
    const next = [...changes, ...reading!.changes];
    setChanges(next);
    setReading(undefined);
    setLog([]);
    api<View>("/api/plan", { changes: next, preset }).then((v) => {
      const worst = v.units.filter((u) => u.gap > 0).sort((a, b) => a.unit.ratio - b.unit.ratio)[0];
      if (worst) setSel(worst.unit.id);
    });
  };
  const reset = () => { setChanges([]); setReading(undefined); setLog([]); setSel("icu"); };

  const current = view.units.find((u) => u.unit.id === sel)!;
  const gaps = view.units.reduce((s, u) => s + u.gap, 0);

  return (
    <main>
      <h1>Shift staffing decision engine</h1>
      <p>A nurse calls out. Who should float, who should be called in, and why? Rules decide, every recommendation explains itself, and the charge nurse can overrule it.</p>
      <p className="mute">Invented hospital and people. {view.label}.</p>

      <h2>1. What just changed?</h2>
      <div className="row">
        {SAMPLES.map((s) => (
          <button key={s.label} className={note === s.note ? "on" : ""} onClick={() => { setNote(s.note); reset(); }}>{s.label}</button>
        ))}
      </div>
      <textarea id="note" rows={2} value={note} maxLength={600} onChange={(e) => { setNote(e.target.value); setReading(undefined); }} aria-label="Charge nurse note" />
      <div className="row">
        <button id="read" className="primary" disabled={busy || !note.trim()} onClick={() => read(false)}>Read the note</button>
        <button id="read-model" disabled={busy || !note.trim()} onClick={() => read(true)}>{busy ? "Reading..." : "Read it with the live model"}</button>
        <button onClick={reset}>Reset shift</button>
      </div>
      {error && <div className="msg bad">{error}</div>}
      {reading && (
        <div className="card" id="reading">
          <p className="mute">{reading.message}</p>
          {reading.changes.length ? <ul>{reading.changes.map((c, i) => <li key={i}>{describe(c)}</li>)}</ul> : <p>No staffing change found.</p>}
          {reading.rejected.map((r, i) => <p key={i} className="mute">Discarded "{r.line}": {r.reason}.</p>)}
          <button id="apply" className="primary" disabled={!reading.changes.length} onClick={apply}>Confirm and recalculate</button>
        </div>
      )}

      <h2>2. The house right now {gaps ? <span className="tag hard">{gaps} nurse{gaps > 1 ? "s" : ""} short</span> : <span className="tag auto">fully staffed</span>}</h2>
      <div className="units">
        {view.units.map((u) => (
          <button key={u.unit.id} className={`unit ${u.status} ${sel === u.unit.id ? "sel" : ""}`} onClick={() => setSel(u.unit.id)}>
            <b>{u.unit.name}</b>
            <span className="big">{u.have} / {u.need}</span> nurses
            <span className="mute" style={{ display: "block" }}>{u.unit.census} patients, 1:{u.unit.ratio}{u.unit.oneToOne ? `, ${u.unit.oneToOne} one-to-one` : ""}</span>
          </button>
        ))}
      </div>

      <h2>3. Recommendation for {current.unit.name}</h2>
      <div className="row">
        <span className="mute">What to favor:</span>
        {(Object.keys(view.presets) as PresetId[]).map((p) => (
          <button key={p} className={preset === p ? "on" : ""} onClick={() => { setPreset(p); setLog([]); }}>{view.presets[p].label}</button>
        ))}
      </div>
      {!current.gap && <div className="card">{current.unit.name} meets its ratio. Pick a sample above, read the note and confirm it.</div>}
      {current.actions.map((a) => <Recommendation key={a.option.id} a={a} unitName={unitName} onApprove={() => decideIt(a.option, "")} />)}
      {current.uncovered > 0 && <div className="msg bad">{current.uncovered} gap(s) cannot be filled within the safety rules. Escalate to the house supervisor.</div>}
      {current.gap > 0 && <Options key={`${sel}-${preset}-${changes.length}`} unit={current} unitName={unitName} onChoose={decideIt} />}

      {log.length > 0 && (
        <>
          <h2>Decision log</h2>
          <div className="card" id="log">
            {log.map((e, i) => (
              <p key={i}><span className={`tag ${e.override ? "policy" : "auto"}`}>{e.override ? "override" : "followed"}</span> {e.unit}: {e.text}{e.reason && <span className="mute"> ("{e.reason}")</span>}</p>
            ))}
            <p className="mute">Overrides with their reasons are the feedback that tunes the ranking.</p>
          </div>
        </>
      )}

      <Checks />
      <p className="mute">
        <a href="https://github.com/MarcBittner/ai-portfolio/tree/main/projects/shift-staffing-decision-engine#technical-details">How it works (technical details)</a>
      </p>
    </main>
  );

  async function decideIt(o: Option, reason: string): Promise<Verdict> {
    const v = await api<Verdict>("/api/decide", { changes, preset, unit: sel, optionId: o.id, reason });
    if (v.ok)
      setLog((l) => [...l, { unit: unitName(sel), text: `${KIND[o.kind]} ${o.kind === "agency" ? "agency nurse" : o.who}`, reason: v.followedEngine ? "" : reason, override: !v.followedEngine }]);
    return v;
  }
}

function Recommendation({ a, unitName, onApprove }: { a: Action; unitName: (id: UnitId) => string; onApprove: () => Promise<Verdict> }) {
  const [done, setDone] = useState(false);
  const o = a.option;
  return (
    <div className="card rec">
      <div className="row" style={{ justifyContent: "space-between" }}>
        <h3>{KIND[o.kind]} {o.kind === "agency" ? "agency nurse" : o.who}{o.from ? ` from ${unitName(o.from)}` : ""}</h3>
        <span className={`tag ${a.authority}`}>{AUTH[a.authority]}</span>
      </div>
      <ul>{a.why.map((w) => <li key={w}>{w}</li>)}</ul>
      {a.insteadOf && <p className="mute">{a.insteadOf}</p>}
      <p className="mute">{a.authorityWhy}.</p>
      <button className="primary approve" disabled={done} onClick={() => onApprove().then((v) => setDone(v.ok))}>{done ? "Approved" : "Approve"}</button>
    </div>
  );
}

function Options({ unit, unitName, onChoose }: { unit: UnitPlan; unitName: (id: UnitId) => string; onChoose: (o: Option, reason: string) => Promise<Verdict> }) {
  const [reason, setReason] = useState("");
  const [result, setResult] = useState<Verdict>();
  const [all, setAll] = useState(false);
  const picked = new Set(unit.actions.map((a) => a.option.id));
  const rest = unit.options.filter((o) => !picked.has(o.id));
  const allowed = rest.filter((o) => !o.blocks.length);
  const blocked = rest
    .filter((o) => o.blocks.length && !o.blocks.some((b) => b.rule === "competency"))
    .sort((a, b) => Number(b.blocks.some((x) => x.level === "policy")) - Number(a.blocks.some((x) => x.level === "policy")));
  const shown = all ? rest : [...allowed.slice(0, 3), ...blocked.slice(0, 4)];
  return (
    <div className="card" id="options">
      <h3>Overrule it: other options, and why they were not picked</h3>
      <input id="reason" placeholder="Reason for overriding (required)" value={reason} maxLength={300} onChange={(e) => setReason(e.target.value)} />
      {result && (
        <div id="verdict" className={`msg ${result.ok ? "" : "bad"}`}>
          {result.ok ? `Override recorded: ${result.option.who}.` : `${result.reason} ${result.rules.map((r) => r.text).join(". ")}`}
        </div>
      )}
      <div className="scroll">
        <table>
          <thead><tr><th>Option</th><th>Extra cost</th><th>Arrives</th><th>Why not</th><th></th></tr></thead>
          <tbody>
            {shown.map((o) => (
              <tr key={o.id} data-option={o.id}>
                <td>{KIND[o.kind]} {o.kind === "agency" ? "agency nurse" : o.who}{o.from ? <span className="mute"> from {unitName(o.from)}</span> : null}</td>
                <td>{money(o.extraCost)}</td>
                <td>{o.arrivesInMin} min</td>
                <td>
                  {o.blocks.length
                    ? o.blocks.map((b) => <div key={b.rule}><span className={`tag ${b.level}`}>{b.level === "hard" ? "safety rule" : "policy"}</span> {b.text}</div>)
                    : <span className="mute">Allowed, ranked lower: {o.penalties.map((p) => `${p.label} ${p.points}`).join(", ")}</span>}
                </td>
                <td><button onClick={() => onChoose(o, reason).then(setResult)}>Choose</button></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <button onClick={() => setAll(!all)}>{all ? "Show fewer" : `Show all ${rest.length}`}</button>
    </div>
  );
}

function Checks() {
  const [r, setR] = useState<ReturnType<typeof evaluate>>();
  const [busy, setBusy] = useState(false);
  return (
    <>
      <h2>4. Can it be trusted?</h2>
      <div className="row">
        <button id="checks" disabled={busy} onClick={() => { setBusy(true); api<ReturnType<typeof evaluate>>("/api/eval").then(setR).finally(() => setBusy(false)); }}>
          {busy ? "Running..." : "Run the checks"}
        </button>
      </div>
      {r && (
        <div className="card" id="eval">
          <p><span className={r.safety.violations ? "fail" : "pass"}>{r.safety.violations} safety rule violations</span> in {r.safety.actions.toLocaleString("en-US")} recommended actions across {r.safety.shifts} randomly generated shifts and {r.safety.presets} priority settings.</p>
          <div className="scroll"><table><tbody>
            {r.cases.map((c) => <tr key={c.name}><td>Decision: {c.name}</td><td className={c.pass ? "pass" : "fail"}>{c.pass ? "pass" : "fail"}</td></tr>)}
            {r.notes.map((c) => <tr key={c.note}><td>Note reader: "{c.note}"</td><td className={c.pass ? "pass" : "fail"}>{c.pass ? "pass" : "fail"}</td></tr>)}
          </tbody></table></div>
          <p className="mute">These are regression checks on hand-written cases, run against the built-in rules. They do not score the live model.</p>
        </div>
      )}
    </>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
