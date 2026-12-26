import { useEffect, useRef, useState } from "react";
import { Board } from "./Board.tsx";
import { Evidence } from "./Evidence.tsx";
import { OwnLog } from "./OwnLog.tsx";
import { call, type Ask, type CheckKey, type Checks, type Note, type Result, type Sample, type Settings } from "./api.ts";
import { CHECKS, euro, gap, nextStep, signed, under } from "./words.ts";

const OFF: Checks = { dropped: false, copies: false, groups: false, price: false };
const KEY = "real-gain-or-noise";
const FIELDS: { key: keyof Omit<Settings, "upkeep">; label: string; unit: string; min: number; max: number }[] = [
  { key: "min_right", label: "Lowest score allowed", unit: "% right", min: 0, max: 100 },
  { key: "max_critical", label: "Critical mistakes allowed", unit: "% of cases", min: 0, max: 100 },
  { key: "max_seconds", label: "Slowest 5% may take", unit: "seconds", min: 0.1, max: 1e6 },
  { key: "wrong_cost", label: "A wrong answer costs", unit: "euro", min: 0, max: 1e6 },
  { key: "volume", label: "Cases a month", unit: "", min: 1, max: 1e9 },
];

function stored(): Ask | null {
  try { return JSON.parse(sessionStorage.getItem(KEY) ?? "null"); } catch { return null; }
}

/** A number box that lets the reader empty it while typing and only passes on what is usable. */
function Num({ value, min, max, whole, label, unit, onChange }: {
  value: number; min: number; max: number; whole?: boolean; label: string; unit: string; onChange: (x: number) => void }) {
  const [text, setText] = useState(String(value));
  useEffect(() => { setText((t) => (Number(t) === value && t.trim() ? t : String(value))); }, [value]);
  const read = (t: string) => { const x = Number(t.replace(",", ".")); return t.trim() && Number.isFinite(x) && x >= min && x <= max && (!whole || Number.isInteger(x)) ? x : null; };
  const bad = read(text) === null;
  return <label className="field">{label}
    <span><input inputMode="decimal" value={text} aria-invalid={bad} onChange={(e) => {
      setText(e.target.value); const x = read(e.target.value); if (x !== null) onChange(x); }} /> {unit}</span>
    {bad && <em>Use a {whole ? "whole " : ""}number from {min} to {max.toLocaleString("en-GB")}. The advice still uses {value}.</em>}</label>;
}

export function App() {
  const [ask, setAsk] = useState<Ask | null>(stored);
  const [r, setR] = useState<Result | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [open, setOpen] = useState<CheckKey | null>(null);
  const [failing, setFailing] = useState("");
  const [note, setNote] = useState<Note | null>(null);
  const [writing, setWriting] = useState(false);
  const [tries, setTries] = useState(0);
  const [fresh, setFresh] = useState(0);
  const top = useRef<HTMLDivElement>(null);
  const current = useRef(ask);
  current.current = ask;

  const start = async () => {
    try {
      const s = await call<Sample>("/api/sample");
      setError(""); setOpen(null); setFailing(""); setFresh((n) => n + 1);
      setAsk({ runs: null, cases: "", settings: s.settings, checks: OFF, fix: null });
    } catch (e) { setError((e as Error).message); }
  };
  useEffect(() => { if (!ask) void start(); }, [tries]);

  useEffect(() => {
    if (!ask) return;
    const stop = new AbortController();
    setNote(null); setBusy(true);
    const wait = setTimeout(async () => {
      try {
        const got = await call<Result>("/api/judge", ask, stop.signal);
        setR(got); setError("");
        try { sessionStorage.setItem(KEY, JSON.stringify(ask)); } catch { sessionStorage.removeItem(KEY); }
      } catch (e) { if (!stop.signal.aborted) setError((e as Error).message); }
      if (!stop.signal.aborted) setBusy(false);
    }, r ? 150 : 0);
    return () => { clearTimeout(wait); stop.abort(); };
  }, [ask, tries]);

  if (!ask || !r) {
    return <main><h1>Real gain or noise?</h1>{error
      ? <p className="error" role="alert">{error} <button onClick={() => setTries(tries + 1)}>Try again</button></p>
      : <p>Reading the run log…</p>}</main>;
  }

  const on = CHECKS.filter((c) => ask.checks[c.key]).length;
  const next = CHECKS.find((c) => !ask.checks[c.key]);
  const a = r.advice;
  const priced = ask.checks.price && a.status !== "score";
  const change = (part: Partial<Settings>) => setAsk({ ...ask, settings: { ...ask.settings, ...part } });
  const toggle = (key: CheckKey, value: boolean) => {
    setAsk({ ...ask, checks: { ...ask.checks, [key]: value }, fix: null });
    setOpen(value ? key : open === key ? null : open);
  };
  const looked = r.approaches.find((x) => x.name === failing) ?? r.approaches.find((x) => x.name === r.raw_best?.name) ?? r.approaches[0];
  const useOwn = async (runs: string, cases: string) => {
    const names = Object.keys(ask.settings.upkeep);
    const body: Ask = { runs, cases, settings: { ...ask.settings, upkeep: {} }, checks: OFF, fix: null };
    setBusy(true);
    try {
      const got = await call<Result>("/api/judge", body);
      const upkeep = Object.fromEntries(got.approaches.map((x) => [x.name, names.includes(x.name) ? ask.settings.upkeep[x.name] : 0]));
      setOpen(null); setFailing(""); setError("");
      setAsk({ ...body, settings: { ...body.settings, upkeep } });
      top.current?.scrollIntoView({ behavior: "smooth" });
    } catch (e) { setError((e as Error).message); setBusy(false); }
  };
  const write = async () => {
    const asked = ask;
    setWriting(true);
    try { const n = await call<Note>("/api/note", asked); if (current.current === asked) setNote(n); } catch (e) { setError((e as Error).message); }
    setWriting(false);
  };

  return <main ref={top}>
    <header>
      <div><h1>Real gain or noise?</h1>
        <p>Your team tested {r.approaches.length} {r.approaches.length === 1 ? "way" : "ways"} to do one client's task. Check the test, then decide which one to build.</p></div>
      <button onClick={start}>Reset sample data</button>
    </header>
    {ask.runs === null && <p className="brief"><b>The task:</b> read supplier messages and decide: pay, query or hold. Paying what should be held is a critical mistake. All data is invented.</p>}
    {error && <p className="error" role="alert">{error}</p>}

    <div className="desk">
      <section className={`verdict ${a.status}`} aria-live="polite" aria-busy={busy}>
        <h2>{r.headline}</h2>
        <p>{under(r, on)}</p>
        {priced && nextStep(r).map((t) => <p key={t} className="step">{t}</p>)}
        {ask.fix && <p className="step">Best case: this counts every "{ask.fix[1]}" run of {ask.fix[0]} as right.{" "}
          <button className="link" onClick={() => setAsk({ ...ask, fix: null })}>Back to the real log</button></p>}
      </section>

      <div className="wide">
        {open && ask.checks[open] && <section className="found"><h3>{CHECKS.find((c) => c.key === open)!.name}</h3><Evidence show={open} r={r} settings={ask.settings} own={ask.runs !== null} /></section>}
        <Board r={r} settings={ask.settings} priced={priced} />
      </div>
      <section className="rail">
        <h2>Four checks on the test</h2>
        <ol>{CHECKS.map((c) => <li key={c.key} className={ask.checks[c.key] ? "on" : ""}>
          <label><input type="checkbox" checked={ask.checks[c.key]} onChange={(e) => toggle(c.key, e.target.checked)} /><b>{c.name}</b></label>
          {ask.checks[c.key] ? <button className="link" aria-expanded={open === c.key} onClick={() => setOpen(open === c.key ? null : c.key)}>{open === c.key ? "Hide" : "What it found"}</button>
            : <small>{c.asks}</small>}
        </li>)}</ol>
        {next && <button className="main" onClick={() => toggle(next.key, true)}>{next.press}</button>}
        {!next && <p className="small">All four checks are on. Untick one to see what it changes.</p>}
      </section>
    </div>

    {priced && a.others.length > 0 && a.pick && <section>
      <h2>Why not the others?</h2>
      <p>Each one against {a.pick}, on the same cases. A gap counts as proven when its whole range ({a.level}%) lies on one side of zero.</p>
      <div className="scroll"><table>
        <thead><tr><th>Approach</th><th>Cost against the pick, per case</th><th>Per month</th><th>Score against the pick</th><th>Verdict</th></tr></thead>
        <tbody>{a.others.map((o) => <tr key={o.name}>
          <td><b>{o.name}</b></td><td className="money">{signed(o.diff!)}<small>{gap(o.diff!, o.half)}</small></td><td className="money">{signed(o.month!, 0)}</td>
          <td className="money">{o.points! > 0 ? "+" : ""}{o.points} points{o.points_half != null && <small>give or take {o.points_half}</small>}</td>
          <td>{o.why}{o.more_groups != null && <> If the gap stays this size, about {o.more_groups.toLocaleString("en-GB")} more suppliers or groups in the test would prove it.</>}</td>
        </tr>)}</tbody></table></div>
    </section>}

    <div className="two">
      <section>
        <h2>What goes wrong, from the traces</h2>
        <label className="field">Approach
          <select value={looked.name} onChange={(e) => setFailing(e.target.value)}>{r.approaches.map((x) => <option key={x.name}>{x.name}</option>)}</select></label>
        {looked.causes.length === 0 ? <p>No failed runs are counted for this approach.</p> : <div className="scroll"><table>
          <thead><tr><th>First step that failed</th><th>Runs</th><th>Mistakes cost a month</th><th /></tr></thead>
          <tbody>{looked.causes.slice(0, 8).map((c) => {
            const mine = ask.fix?.[0] === looked.name && ask.fix[1] === c.cause;
            return <tr key={c.cause}><td>{c.cause}</td><td>{c.runs}</td><td>{mine ? "€0 if fixed" : euro(c.month, 0)}</td>
              <td><button aria-pressed={mine} onClick={() => setAsk({ ...ask, fix: mine ? null : [looked.name, c.cause] })}>{mine ? "Undo" : "Try as fixed"}</button></td></tr>;
          })}</tbody></table></div>}
        <p className="small">"Try as fixed" counts those runs as right. It is the best a fix could do. If the advice does not move, do not spend weeks on it.</p>
      </section>
      <section>
        <h2>Limits and prices agreed with the client</h2>
        <div className="fields" key={fresh}>
          {FIELDS.map(({ key, ...f }) => <Num key={key} {...f} whole={key === "volume"} value={ask.settings[key]} onChange={(x) => change({ [key]: x })} />)}
        </div>
        <h3>Upkeep, euro a month</h3>
        <div className="fields" key={`u${fresh}`}>
          {r.approaches.map((x) => <Num key={x.name} label={x.name} unit="" min={0} max={1e9} value={ask.settings.upkeep[x.name] ?? 0}
            onChange={(v) => change({ upkeep: { ...ask.settings.upkeep, [x.name]: v } })} />)}
        </div>
        <p className="small">Costs move the advice once check 4 is on. A critical mistake is priced like any wrong answer. Its own limit deals with the risk.</p>
      </section>
    </div>

    <section>
      <h2>Tell the client</h2>
      {!priced ? <p>Run check 4 first. Then a note can explain the decision.</p> : ask.fix ? <p>You are trying a best case. Go back to the real log to write a note.</p> : <>
        <button className="main" disabled={writing || busy} onClick={write}>{writing ? "Writing…" : "Write the note"}</button>
        {note && <div className="note"><p className={`by ${note.by}`}>{note.why}</p>
          <div className="letter"><b>{note.decision}</b>{note.text}</div>
          <ul>{note.checks.map((c) => <li key={c.rule}>{c.ok ? "✓" : "✕"} {c.rule}</li>)}</ul>
          <p className="small">These checks read numbers and words. They do not prove that each sentence is right, so read it before you send it.</p></div>}
      </>}
    </section>

    <OwnLog key={`o${fresh}`} own={ask.runs !== null} busy={busy} onUse={useOwn} />
  </main>;
}
