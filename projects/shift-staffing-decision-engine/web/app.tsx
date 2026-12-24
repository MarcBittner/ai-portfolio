import { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import type { Nurse, UnitId } from "../src/domain.ts";
import { type Action, type Change, type LogEntry, type Option, type PresetId, type ShiftEvent, staffed, type UnitPlan, type Verdict } from "../src/engine.ts";
import type { evaluate } from "../src/evals.ts";
import { type Reading, SAMPLES } from "../src/note.ts";

interface View { label: string; units: UnitPlan[]; nurses: Nurse[]; presets: Record<PresetId, { label: string }>; log: LogEntry[] }
type NoteResult = Reading & { source: string; message: string };

async function api<T>(path: string, payload?: unknown): Promise<T> {
  const r = await fetch(path, payload ? { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(payload) } : undefined);
  if (!r.ok) throw new Error(`${path} answered ${r.status}`);
  return r.json() as Promise<T>;
}

const money = (n: number) => (n ? `$${n.toLocaleString("en-US")}` : "$0");
const KIND = { float: "Float", call_in: "Call in", agency: "Book" };
const AUTH = { auto: "Engine can run this", manager: "Needs charge nurse approval", director: "Needs director approval" };

function App() {
  const [changes, setChanges] = useState<ShiftEvent[]>([]);
  const [preset, setPreset] = useState<PresetId>("balanced");
  const [view, setView] = useState<View>();
  const [settled, setSettled] = useState(false);
  const [sel, setSel] = useState<UnitId>("icu");
  const [note, setNote] = useState(SAMPLES[0].note);
  const [reading, setReading] = useState<NoteResult>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const house = useRef<HTMLHeadingElement>(null);

  useEffect(() => {
    let current = true;
    setSettled(false);
    api<View>("/api/plan", { changes, preset })
      .then((v) => { if (current) { setView(v); setSettled(true); } })
      .catch((e) => { if (current) setError(e.message); });
    return () => { current = false; };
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
    api<View>("/api/plan", { changes: next, preset }).then((v) => {
      const worst = v.units.filter((u) => u.gap > 0).sort((a, b) => a.unit.ratio - b.unit.ratio)[0];
      if (worst) setSel(worst.unit.id);
      house.current?.scrollIntoView({ behavior: "smooth" });
    }).catch((e) => setError(e.message));
  };
  const reset = () => { setChanges([]); setReading(undefined); setError(""); setSel("icu"); setPreset("balanced"); setNote(SAMPLES[0].note); };
  const pick = (text: string) => {
    setNote(text);
    setPreset("balanced");
    setReading(undefined);
    setError("");
    if (changes.length && changes[changes.length - 1].type !== "new_shift") setChanges([...changes, { type: "new_shift" }]);
  };

  const current = view.units.find((u) => u.unit.id === sel)!;
  const covered = view.log.filter((e) => !e.earlier && e.unit === sel).at(-1);
  const gaps = view.units.reduce((s, u) => s + u.gap, 0);

  return (
    <main>
      <h1>Shift staffing decision engine</h1>
      <p>A nurse calls out. Who should float, who should be called in, and why? Rules decide, every recommendation explains itself, and the charge nurse can overrule it.</p>
      <p><b>Start here:</b> press <b>Read the note</b>, then <b>Confirm and recalculate</b>. You will see who should cover the gap, and you decide.</p>
      <p className="mute">Invented hospital and people. {view.label}.</p>

      <h2>1. What just changed?</h2>
      <div className="row">
        {SAMPLES.map((s) => (
          <button key={s.label} className={note === s.note ? "on" : ""} onClick={() => pick(s.note)}>{s.label}</button>
        ))}
      </div>
      <p className="mute">Each sample starts the shift over: fully staffed, favoring Balanced.</p>
      <textarea id="note" rows={2} value={note} maxLength={600} onChange={(e) => { setNote(e.target.value); setReading(undefined); }} aria-label="Charge nurse note" />
      <div className="row">
        <button id="read" className="primary" disabled={busy || !note.trim()} onClick={() => read(false)}>Read the note</button>
        <button id="read-model" disabled={busy || !note.trim()} onClick={() => read(true)}>{busy ? "Reading..." : "Read it with the live model"}</button>
        <button id="reset" onClick={reset}>Reset</button>
      </div>
      {error && <div className="msg bad">{error}</div>}
      {reading && (
        <div className="card" id="reading">
          <p className="mute">{reading.message}</p>
          {reading.changes.length ? <ul>{reading.changes.map((c, i) => <li key={i}>{describe(c)}</li>)}</ul> : (
            <p>No staffing change found. A note needs the first name of a nurse on tonight's shift who is out, or a unit with up to nine admits or discharges, or a patient who needs one-to-one care.</p>
          )}
          {reading.rejected.map((r, i) => <p key={i} className="mute">Discarded "{r.line}": {r.reason}.</p>)}
          <button id="apply" className="primary" disabled={!reading.changes.length} onClick={apply}>Confirm and recalculate</button>
        </div>
      )}

      <h2 ref={house}>2. The house right now {gaps ? <span className="tag hard">{gaps} nurse{gaps > 1 ? "s" : ""} short</span> : <span className="tag auto">fully staffed</span>}</h2>
      <div className="units">
        {view.units.map((u) => (
          <button key={u.unit.id} className={`unit ${u.status} ${sel === u.unit.id ? "sel" : ""}`} onClick={() => setSel(u.unit.id)}>
            <b>{u.unit.name}</b>
            <span><span className="big">{u.have} of {u.need}</span> needed</span>
            <span className="mute">{u.have > u.need ? `${u.have - u.need} spare, ` : ""}{u.unit.census} patients, 1:{u.unit.ratio}{u.unit.oneToOne ? `, ${u.unit.oneToOne} one-to-one` : ""}</span>
          </button>
        ))}
      </div>

      <h2>3. Recommendation for {current.unit.name}</h2>
      <p className="mute" id="on-unit">On the unit: {staffed(view.nurses, sel).map((n) => n.home === sel ? n.name : `${n.name} (from ${unitName(n.home)})`).join(", ")}.</p>
      <div className="row">
        <span className="mute">What to favor:</span>
        {(Object.keys(view.presets) as PresetId[]).map((p) => (
          <button key={p} className={preset === p ? "on" : ""} onClick={() => setPreset(p)}>{view.presets[p].label}</button>
        ))}
      </div>
      {!current.gap && (
        <div className="card" id="covered">
          {covered
            ? `Gap filled: ${title(covered.option)}. ${current.unit.name} now has ${current.have} of ${current.need} nurses needed.${gaps ? " Another unit is still short: pick it above." : ""}`
            : `${current.unit.name} meets its ratio. ${gaps ? "Pick a unit that is short to see its recommendation." : "Pick a sample above, read the note and confirm it."}`}
        </div>
      )}
      {current.actions.map((a) => <Recommendation key={a.option.id} a={a} ready={settled} unitName={unitName} onApprove={() => decideIt(a.option, "")} />)}
      {current.uncovered > 0 && <div className="msg bad">{current.uncovered} gap(s) cannot be filled within the safety rules. Escalate to the house supervisor.</div>}
      {current.gap > 0 && <Options key={`${sel}-${preset}-${changes.length}`} unit={current} ready={settled} unitName={unitName} onChoose={decideIt} />}

      {view.log.length > 0 && (
        <>
          <h2>Decision log</h2>
          <div className="card" id="log">
            {view.log.map((e, i) => (
              <p key={i} className={e.earlier ? "mute" : ""}><span className={`tag ${e.followedEngine ? "auto" : "policy"}`}>{e.followedEngine ? "followed" : "override"}</span> {unitName(e.unit)}: {title(e.option)}, {e.option.arrivesInMin} min to arrive{e.earlier && " (before the shift was started over)"}{e.reason && <span className="mute"> ("{e.reason}")</span>}</p>
            ))}
            <p className="mute">Overrides with their reasons would be the feedback for tuning the ranking. Nothing tunes it in this demo.</p>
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
    setSettled(false);
    const choice = { preset, unit: sel, optionId: o.id, reason };
    try {
      const v = await api<Verdict>("/api/decide", { changes, ...choice });
      if (v.ok) setChanges((now) => (now === changes ? [...now, { type: "decision", ...choice }] : now));
      else setSettled(true);
      return v;
    } catch (e) {
      setSettled(true);
      const reason = e instanceof Error ? e.message : "The decision could not be sent.";
      return { ok: false, reason, rules: [] };
    }
  }
}

const title = (o: Option) => `${KIND[o.kind]} ${o.kind === "agency" ? "agency nurse" : o.who}`;

function Recommendation({ a, ready, unitName, onApprove }: { a: Action; ready: boolean; unitName: (id: UnitId) => string; onApprove: () => Promise<Verdict> }) {
  const [refused, setRefused] = useState("");
  const o = a.option;
  return (
    <div className="card rec">
      <div className="row" style={{ justifyContent: "space-between" }}>
        <h3>{title(o)}{o.from ? ` from ${unitName(o.from)}` : ""}</h3>
        <span className={`tag ${a.authority}`}>{AUTH[a.authority]}</span>
      </div>
      <ul>{a.why.map((w) => <li key={w}>{w}</li>)}</ul>
      {a.insteadOf && <p className="mute">{a.insteadOf}</p>}
      <p className="mute">{a.authorityWhy}.{a.authority === "auto" && " In this demo you still press Approve."}</p>
      <button className="primary approve" disabled={!ready} onClick={() => onApprove().then((v) => setRefused(v.ok ? "" : v.reason))}>Approve</button>
      {refused && <div className="msg bad">{refused}</div>}
    </div>
  );
}

function Options({ unit, ready, unitName, onChoose }: { unit: UnitPlan; ready: boolean; unitName: (id: UnitId) => string; onChoose: (o: Option, reason: string) => Promise<Verdict> }) {
  const [reason, setReason] = useState("");
  const [result, setResult] = useState<{ option: Option; verdict: Verdict }>();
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
      <div className="answer">
        <input id="reason" aria-label="Reason for overriding" placeholder="Reason for overriding (required)" value={reason} maxLength={300} onChange={(e) => { setReason(e.target.value); setResult(undefined); }} />
        {result && !result.verdict.ok && (
          <div id="verdict" role="alert" className="msg bad"><b>{title(result.option)}: not accepted.</b> {result.verdict.reason} {result.verdict.rules.map((r) => `${r.text}.`).join(" ")}</div>
        )}
      </div>
      <div className="scroll">
        <table className="options">
          <thead><tr><th>Option</th><th>Extra cost</th><th>Arrives</th><th>Why not</th><th></th></tr></thead>
          <tbody>
            {shown.map((o) => (
              <tr key={o.id} data-option={o.id}>
                <td>{title(o)}{o.from ? <span className="mute"> from {unitName(o.from)}</span> : null}</td>
                <td data-label="Extra cost: ">{money(o.extraCost)}</td>
                <td data-label="Arrives: ">{o.arrivesInMin} min</td>
                <td>
                  {o.blocks.length
                    ? o.blocks.map((b) => <div key={b.rule}><span className={`tag ${b.level}`}>{b.level === "hard" ? "safety rule" : "policy"}</span> {b.text}</div>)
                    : <span className="mute">Allowed, ranked lower: {o.penalties.map((p) => `${p.label} ${p.points}`).join(", ")}</span>}
                </td>
                <td><button disabled={!ready} onClick={() => onChoose(o, reason).then((verdict) => setResult({ option: o, verdict }))}>Choose</button></td>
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
  const [open, setOpen] = useState(false);
  const [failed, setFailed] = useState(false);
  const load = () => {
    setFailed(false);
    api<ReturnType<typeof evaluate>>("/api/eval").then(setR).catch(() => setFailed(true));
  };
  useEffect(load, []);
  return (
    <>
      <h2>4. Can it be trusted?</h2>
      {failed && <div className="msg bad">The checks could not be loaded. <button onClick={load}>Try again</button></div>}
      {r && (
        <div className="card" id="eval">
          <p><span className={r.safety.violations ? "fail" : "pass"}>{r.safety.violations} safety rule violations</span> in {r.safety.actions.toLocaleString("en-US")} recommended actions across {r.safety.shifts} randomly generated shifts and {r.safety.presets} priority settings.</p>
          <p><span className={r.passed ? "pass" : "fail"}>{[...r.cases, ...r.notes].filter((c) => c.pass).length} of {r.cases.length + r.notes.length}</span> hand-written cases give the expected answer.</p>
          <button id="checks" onClick={() => setOpen(!open)}>{open ? "Hide the cases" : "Show every case"}</button>
          {open && <div className="scroll"><table><tbody>
            {r.cases.map((c) => <tr key={c.name}><td>Decision: {c.name}</td><td className={c.pass ? "pass" : "fail"}>{c.pass ? "pass" : "fail"}</td></tr>)}
            {r.notes.map((c) => <tr key={c.note}><td>Note reader: "{c.note}"</td><td className={c.pass ? "pass" : "fail"}>{c.pass ? "pass" : "fail"}</td></tr>)}
          </tbody></table></div>}
          <p className="mute">This server runs them once after it starts, with fixed seeds, so the numbers repeat. They test the built-in rules, not the live model.</p>
        </div>
      )}
    </>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
