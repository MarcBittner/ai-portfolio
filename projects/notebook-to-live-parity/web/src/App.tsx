import { useCallback, useEffect, useRef, useState } from "react";
import { CaseView } from "./CaseView";
import { Curve } from "./Curve";
import { ask } from "./engine";
import { OwnData } from "./OwnData";
import { RestartDrill } from "./RestartDrill";
import type { Case, Files, Report, Settings } from "./types";
import { alarm, CAUSES, count, DEFAULTS, plural, signed, stamp, verdict } from "./view";

const NONE = [false, false, false, false, false];
const FIELDS: { key: keyof Settings; name: string; unit: string; step: string; whole?: boolean }[] = [
  { key: "threshold", name: "Entry threshold", unit: "scaled score", step: "0.1" },
  { key: "cost_bps", name: "Cost per trade", unit: "basis points", step: "1" },
  { key: "delay", name: "Extra feed delay", unit: "min", step: "1", whole: true },
  { key: "margin", name: "Delay it must survive", unit: "min", step: "1", whole: true },
];
// A stop on 7 March while the engine is short: a good first drill on the sample.
const SAMPLE_STOP = Date.UTC(2026, 2, 7, 5, 15) / 60_000;

async function sample(): Promise<Files> {
  const get = async (name: string) => {
    const r = await fetch(`/sample/${name}`);
    if (!r.ok) throw new Error("The sample files did not load");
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
  const caseBox = useRef<HTMLDivElement>(null);

  const clear = () => {
    setFixed(NONE);
    setSnapshots(false);
    setSettings(DEFAULTS);
    setTyped({});
    setOpen(null);
    setError("");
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
    ask<Report>({ op: "report", fixed, snapshots, settings })
      .then((r) => { if (!stale) { setReport(r); setError(""); } })
      .catch((e: Error) => { if (!stale) setError(e.message); });
    return () => { stale = true; };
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

  const show = (cause: number) => {
    setOpen({ cause, index: 0 });
    setTimeout(() => caseBox.current?.scrollIntoView({ behavior: "smooth", block: "nearest" }), 150);
  };
  const fix = (cause: number | "all") => {
    setFixed((f) => f.map((v, i) => (cause === "all" ? true : i === cause ? !v : v)));
    setOpen(null);
  };
  const type = (key: keyof Settings, text: string, whole?: boolean) => {
    setTyped((t) => ({ ...t, [key]: text }));
    const n = Number(text);
    if (text.trim() === "" || !Number.isFinite(n)) return setError("Each setting needs a number");
    if (whole && !Number.isInteger(n)) return setError("Delays are whole minutes");
    setOpen(null);
    setSettings((s) => ({ ...s, [key]: n }));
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
        {error ? <p className="error" role="alert">{error}. <button onClick={() => void reset()}>Try again</button></p> : <p>Replaying the sample signal in your browser.</p>}
      </main>
    );

  const d = verdict(report, settings);
  const left = report.causes.filter((c) => c.open).length;
  const checks: [boolean, string, string][] = [
    [report.checks.same_decisions, "Same decisions", report.differ ? `${count(report.differ)} of ${count(report.bars)} bars differ` : `All ${count(report.bars)} bars agree`],
    [report.checks.same_money, "Same money", `Gap of ${signed(report.notebook - report.port)}`],
    [report.checks.restarts, "Survives a restart", `${report.restarts_ok} of ${report.restarts} trial stops leave later decisions and holdings right`],
    [report.checks.pays, "Pays after costs", `${signed(report.honest)} once everything is corrected`],
    [report.checks.margin, "Survives a slower feed", report.delay_limit === null ? "Loses money already today" : `Pays up to ${report.delay_limit} min later than today, ${settings.margin} asked`],
  ];
  const stop = report.times.indexOf(SAMPLE_STOP);

  return (
    <main>
      <header>
        <div>
          <h1>Notebook to live parity</h1>
          <p>A research signal trades on headlines. Before it goes live, find every place where the backtest knew something production will not.</p>
        </div>
        <button onClick={() => void reset()}>Reset sample data</button>
      </header>

      {error && <p className="error" role="alert">{error}. The numbers below are from the last valid settings.</p>}

      <section className={`verdict ${d.tone}`} aria-live="polite">
        <div>
          <h2>{d.title}</h2>
          <p>{d.text}</p>
        </div>
        <dl className="sums">
          <div><dt><i className="key nb" /> Notebook says</dt><dd>{signed(report.notebook)}</dd></div>
          <div><dt><i className="key pt" /> Live port earns</dt><dd>{signed(report.port)}</dd></div>
        </dl>
      </section>

      <section>
        <h2>Where the gap comes from</h2>
        <p className="lead">Press "Show a case" to see one decision from both sides. "Correct" removes the cause and replays everything.</p>
        <div className="split">
          <Curve report={report} />
          <p className="soft note">
            {own ? "Your data" : "Invented sample"}: {report.symbols.join(", ")}, {stamp(report.from)} to {stamp(report.to)} UTC, {count(report.headlines)} headline rows. One position is $100,000. The live port is a Rust engine that replays every event in the order it arrived.
          </p>
        </div>
        <div className="scroll">
          <table>
            <thead><tr><th>Cause</th><th>Correct it in</th><th className="num">Share of the gap</th><th className="num">Bars it settles alone</th><th /></tr></thead>
            <tbody>
              {CAUSES.map((k, i) => {
                const c = report.causes[i];
                return (
                  <tr key={k.name} className={c.open ? "" : "done"}>
                    <td data-label="Cause"><b>{k.name}</b><small>{k.before.file}, line {k.before.line}</small></td>
                    <td data-label="Correct it in">{k.side === "notebook" ? "Notebook" : "Port"}</td>
                    <td data-label="Share of the gap" className="num">{c.open ? signed(c.share) : "Closed"}</td>
                    <td data-label="Bars it settles alone" className="num">{!c.open ? "" : i === 3 ? "Money only" : count(c.settles)}</td>
                    <td className="act">
                      {c.open && c.cases.length > 0 && <button onClick={() => show(i)}>Show a case</button>}
                      <button className={c.open ? "main" : "quiet"} onClick={() => fix(i)}>{c.open ? "Correct" : "Put back"}</button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        <div className="row">
          {left > 0 && <button className="main" onClick={() => fix("all")}>Correct all {left}</button>}
          <p className="soft">
            {left > 0
              ? `Shares are averaged over every order of correcting, so they sum to the gap of ${signed(report.notebook - report.port)}.`
              : "Nothing is open: the corrected notebook and the port are the same signal now."}
          </p>
        </div>
      </section>

      <div ref={caseBox}>
        {open && shown && (
          <CaseView c={shown} cause={open.cause} index={open.index} of={report.causes[open.cause].cases.length} settings={settings} sameBarOpen={!fixed[3]}
            onStep={(by) => setOpen({ ...open, index: open.index + by })} onClose={() => setOpen(null)} />
        )}
      </div>

      <RestartDrill key={version} report={report} fixed={fixed} settings={settings} snapshots={snapshots} start={stop >= 0 ? stop : Math.floor(report.times.length / 2)} onPolicy={setSnapshots} />

      <section>
        <h2>Release check</h2>
        <ul className="checks">
          {checks.map(([good, name, text]) => (
            <li key={name} className={good ? "good" : "bad"}><span aria-hidden>{good ? "✓" : "✕"}</span><b>{name}</b><span>{text}</span></li>
          ))}
        </ul>
        <p><b>Alert to set:</b> {alarm(report)} Half of the headlines arrive within {report.lag_median} min of being published, 95 of 100 within {report.lag_p95} min.</p>
        <div className="settings">
          {FIELDS.map((f) => (
            <label key={f.key}>{f.name}
              <span><input type="number" inputMode="decimal" step={f.step} value={typed[f.key] ?? String(settings[f.key])} onChange={(e) => type(f.key, e.target.value, f.whole)} /> {f.unit}</span>
            </label>
          ))}
        </div>
        <button onClick={() => void save()}>Save expected decisions</button>
        <p className="soft">A CSV of the right decision for each of the {plural(report.bars, "bar")}, for the port's own regression test.</p>
      </section>

      <OwnData key={`files${version}`} files={files} own={own} onLoad={load} />
    </main>
  );
}
