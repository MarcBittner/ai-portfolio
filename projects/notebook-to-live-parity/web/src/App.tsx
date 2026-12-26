import { useCallback, useEffect, useRef, useState } from "react";
import { CaseView } from "./CaseView";
import { Curve } from "./Curve";
import { ask } from "./engine";
import { OwnData } from "./OwnData";
import { RestartDrill } from "./RestartDrill";
import type { Case, Files, Report, Settings } from "./types";
import { alarm, CAUSES, count, DEFAULTS, type Field, FIELDS, plural, problem, signed, stamp, verdict } from "./view";

const NONE = [false, false, false, false, false];
// A stop on 7 March while the engine is short: a good first drill on the sample.
const SAMPLE_STOP = Date.UTC(2026, 2, 7, 5, 15) / 60_000;

async function sample(): Promise<Files> {
  const get = async (name: string) => {
    const r = await fetch(`/sample/${name}`).catch(() => null);
    if (!r?.ok) throw new Error("The sample files did not load");
    return r.text();
  };
  const [headlines, bars, model] = await Promise.all(["headlines", "bars", "model"].map(get));
  return { headlines, bars, model };
}

export function App() {
  const [files, setFiles] = useState<Files | null>(null);
  const [own, setOwn] = useState(false);
  const [version, setVersion] = useState(0);
  const [fixed, setFixed] = useState<boolean[]>(NONE);
  const [snapshots, setSnapshots] = useState(false);
  const [settings, setSettings] = useState<Settings>(DEFAULTS);
  const [typed, setTyped] = useState<Partial<Record<keyof Settings, string>>>({});
  const [report, setReport] = useState<Report | null>(null);
  const [error, setError] = useState("");
  const [open, setOpen] = useState<{ cause: number; index: number } | null>(null);
  const [shown, setShown] = useState<Case | null>(null);
  const [busy, setBusy] = useState(false);
  const caseBox = useRef<HTMLDivElement>(null);
  const drillBox = useRef<HTMLDivElement>(null);
  const jump = useRef(false);

  const clear = () => {
    setFixed(NONE);
    setSnapshots(false);
    setSettings(DEFAULTS);
    setTyped({});
    setOpen(null);
    setError("");
    // Numbers of the old data must not stand under the name of the new.
    setReport(null);
    setVersion((v) => v + 1);
  };
  const reset = useCallback(async () => {
    try {
      const f = await sample();
      await ask({ op: "load", ...f });
      setFiles(f);
      setOwn(false);
      clear();
    } catch (e) {
      setError((e as Error).message);
    }
  }, []);
  useEffect(() => void reset(), [reset]);

  useEffect(() => {
    if (!version) return;
    let stale = false;
    setBusy(true);
    // A short wait, so that typing 12 does not replay everything for 1 first.
    const wait = setTimeout(() => {
      ask<Report>({ op: "report", fixed, snapshots, settings })
        .then((r) => { if (!stale) { setReport(r); setError(""); } })
        .catch((e: Error) => { if (!stale) setError(e.message); })
        .finally(() => { if (!stale) setBusy(false); });
    }, 120);
    return () => { stale = true; clearTimeout(wait); };
  }, [version, fixed, snapshots, settings]);

  const bar = open && report ? report.causes[open.cause].cases[open.index] : undefined;
  useEffect(() => {
    if (bar === undefined) return setShown(null);
    let stale = false;
    ask<Case>({ op: "case", fixed, bar, settings })
      .then((c) => { if (!stale) setShown(c); })
      .catch((e: Error) => { if (!stale) setError(e.message); });
    return () => { stale = true; };
  }, [bar, fixed, settings, version]);

  useEffect(() => {
    if (!shown || !jump.current) return;
    jump.current = false;
    caseBox.current?.scrollIntoView({ behavior: "smooth", block: "start" });
  }, [shown]);

  const show = (cause: number) => {
    jump.current = true;
    // A new object, so that pressing again leads to the case again.
    setShown((c) => c && { ...c });
    setOpen({ cause, index: 0 });
  };
  const fix = (cause: number | "all", corrected: boolean) => {
    setFixed((f) => f.map((v, i) => (cause === "all" || i === cause ? corrected : v)));
    setOpen(null);
  };
  const type = (f: Field, text: string) => {
    setTyped((t) => ({ ...t, [f.key]: text }));
    if (problem(f, text)) return;
    setOpen(null);
    setSettings((s) => ({ ...s, [f.key]: Number(text) }));
  };
  const load = async (f: Files): Promise<string | null> => {
    try {
      await ask({ op: "load", ...f });
    } catch (e) {
      return (e as Error).message;
    }
    setFiles(f);
    setOwn(true);
    clear();
    window.scrollTo({ top: 0, behavior: "smooth" });
    return null;
  };
  const save = async () => {
    try {
      const text = await ask<string>({ op: "expected", settings });
      const a = document.createElement("a");
      a.href = URL.createObjectURL(new Blob([text], { type: "text/csv" }));
      a.download = "expected-decisions.csv";
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    } catch (e) {
      setError((e as Error).message);
    }
  };

  if (!report || !files)
    return (
      <main>
        <h1>Notebook to live parity</h1>
        {error ? <p className="error" role="alert">{error}. <button onClick={() => void reset()}>Try again</button></p> : <p role="status">Replaying the headlines and prices in your browser. Large files take some seconds.</p>}
      </main>
    );

  const d = verdict(report, settings);
  const left = report.causes.filter((c) => c.open).length;
  const checks: [boolean, string, string][] = [
    [report.checks.same_decisions, "Same decisions", report.differ ? `${count(report.differ)} of ${count(report.bars)} bars differ` : `All ${count(report.bars)} bars agree`],
    [report.checks.same_money, "Same money", `Gap of ${signed(report.notebook - report.port)}`],
    [report.checks.restarts, "Survives a restart", `${report.restarts_ok} of ${report.restarts} trial stops leave later decisions and holdings right`],
    [report.checks.pays, "Pays after costs", `${signed(report.honest)} once everything is corrected`],
    [report.checks.margin, "Survives a slower feed", report.delay_limit === null ? "Loses money at today's delay" : `Pays up to ${report.delay_limit} min later than today, ${settings.margin} asked`],
  ];
  const changed = own || snapshots || fixed.some(Boolean) || Object.keys(typed).length > 0;
  const wrong = FIELDS.map((f) => typed[f.key] !== undefined && problem(f, typed[f.key]!)).find(Boolean);
  const largest = report.causes.reduce((best, c, i) => (c.open && c.cases.length && (best < 0 || Math.abs(c.share) > Math.abs(report.causes[best].share)) ? i : best), -1);
  const stop = report.times.indexOf(SAMPLE_STOP);

  return (
    <main>
      <header>
        <div>
          <h1>Notebook to live parity</h1>
          <p>
            For the engineer who takes a research signal live. The notebook and its Rust port replay the same headlines and prices. The page shows which mistakes set them apart, and whether the port may be released. The sample is invented.
          </p>
        </div>
        {changed && <button onClick={() => void reset()}>Reset sample data</button>}
      </header>

      {error && <p className="error" role="alert">{error}. The numbers below have not changed.</p>}

      <section className={`verdict ${d.tone}`} aria-live="polite" aria-busy={busy}>
        <div>
          <h2>{d.title}</h2>
          <p>{d.text}</p>
          {report.verdict === "differs" && largest >= 0 && <button onClick={() => show(largest)}>Show the largest cause</button>}
          {report.verdict === "loses_state_on_restart" && <button onClick={() => drillBox.current?.scrollIntoView({ behavior: "smooth" })}>Go to the restart drill</button>}
        </div>
        <dl className="sums">
          <div><dt><i className="key nb" /> Notebook says</dt><dd>{signed(report.notebook)}</dd></div>
          <div><dt><i className="key pt" /> Live port earns</dt><dd>{signed(report.port)}</dd></div>
        </dl>
      </section>

      <section>
        <h2>Where the gap comes from</h2>
        <p className="lead">
          {left > 0
            ? 'Press "Show a case" to see one decision from both sides. "Correct" removes that mistake and replays both sides.'
            : 'All five mistakes are corrected. "Put back" brings one back and replays both sides.'}
        </p>
        <div className="split">
          <Curve report={report} />
          <p className="soft note">
            {own ? "Your data" : "Invented sample"}: {report.symbols.join(", ")}, {stamp(report.from)} to {stamp(report.to)} UTC, {count(report.headlines)} headline rows. {own ? "" : "One bar is 15 minutes. "}One position is $100,000. The live port is replayed event by event, in order of arrival.
          </p>
        </div>
        <div className="scroll">
          <table>
            <thead><tr><th>Cause</th><th>Correct it in</th><th className="num">Share of the gap</th><th className="num">Decisions it fixes alone</th><th /></tr></thead>
            <tbody>
              {CAUSES.map((k, i) => {
                const c = report.causes[i];
                return (
                  <tr key={k.name} className={c.open ? "" : "done"}>
                    <td data-label="Cause"><b>{k.name}</b><small>{k.before.file}, line {k.before.line}</small></td>
                    <td data-label="Correct it in">{k.side === "notebook" ? "Notebook" : "Port"}</td>
                    <td data-label="Share of the gap" className="num">{c.open ? signed(c.share) : "Closed"}</td>
                    <td data-label="Decisions it fixes alone" className="num">{!c.open ? "" : i === 3 ? "Money only" : count(c.settles)}</td>
                    <td className="act">
                      {c.open && c.cases.length > 0 && <button onClick={() => show(i)}>Show a case</button>}
                      <button className={c.open ? "main" : "quiet"} onClick={() => fix(i, c.open)}>{c.open ? "Correct" : "Put back"}</button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        <div className="row">
          {left > 0 && <button className="main" onClick={() => fix("all", true)}>Correct all {left}</button>}
          <p className="soft">
            {left > 0
              ? `Shares are averaged over every order of correcting, so they sum to the gap of ${signed(report.notebook - report.port)}.`
              : "Nothing is open: the corrected notebook and the port are the same signal now."}
          </p>
        </div>
      </section>

      <div ref={caseBox}>
        {open && shown && (
          <CaseView c={shown} cause={open.cause} index={open.index} of={report.causes[open.cause].cases.length} settles={report.causes[open.cause].settles} settings={settings} sameBarOpen={!fixed[3]}
            onStep={(by) => setOpen({ ...open, index: open.index + by })} onClose={() => setOpen(null)} />
        )}
      </div>

      <div ref={drillBox}><RestartDrill key={version} report={report} fixed={fixed} settings={settings} snapshots={snapshots} start={stop >= 0 ? stop : Math.floor(report.times.length / 2)} onPolicy={setSnapshots} /></div>

      <section>
        <h2>Release check</h2>
        <p className={`said ${d.tone}`}><b>{d.title}.</b> {d.text}</p>
        <ul className="checks">
          {checks.map(([good, name, text]) => (
            <li key={name} className={good ? "good" : "bad"}><span aria-hidden>{good ? "✓" : "✕"}</span><b>{name}</b><span>{text}</span></li>
          ))}
        </ul>
        <p><b>Alert to set:</b> {alarm(report)} Half of the headlines arrive within {report.lag_median} min of being published, 95 of 100 within {report.lag_p95} min.</p>
        <div className="settings">
          {FIELDS.map((f) => (
            <label key={f.key}>{f.name}
              <span><input type="number" inputMode="decimal" step={f.step} value={typed[f.key] ?? String(settings[f.key])} onChange={(e) => type(f, e.target.value)} aria-invalid={typed[f.key] !== undefined && !!problem(f, typed[f.key]!)} /> {f.unit}</span>
            </label>
          ))}
        </div>
        {wrong && <p className="error" role="alert">{wrong}. The numbers are from the last valid settings.</p>}
        <button onClick={() => void save()}>Save expected decisions</button>
        <p className="soft">A CSV with the corrected decision at each of the {plural(report.bars, "bar")}, for a regression test of the port.</p>
      </section>

      <OwnData key={`files${version}`} files={files} own={own} onLoad={load} />
    </main>
  );
}
