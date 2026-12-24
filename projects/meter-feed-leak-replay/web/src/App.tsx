import { useCallback, useEffect, useRef, useState } from "react";
import { call } from "./api";
import Chart from "./Chart";
import type { Alarm, Device, EvidenceRow, Meter, Planned, Result, Sample, Sweep, SweepRow } from "./types";
import { CAUSE, headline, missedByProduction, number, when } from "./view";

interface Setup {
  readings_csv: string | null;
  meters: Meter[] | null;
  devices: Device[];
  planned: Planned[];
  sustain_minutes: number;
}

const STEPS = ["Rebuild from raw rows", "Register the replaced meter", "Record planned use", "Test the rule"];

export default function App() {
  const [sample, setSample] = useState<Sample>();
  const [setup, setSetup] = useState<Setup>();
  const [result, setResult] = useState<Result>();
  const [rebuilt, setRebuilt] = useState(false);
  const [sweep, setSweep] = useState<Sweep>();
  const [evidence, setEvidence] = useState<{ alarm: Alarm; rows: EvidenceRow[] }>();
  const [planning, setPlanning] = useState<Planned>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const latest = useRef(0);

  const run = useCallback(async (next: Setup) => {
    const mine = ++latest.current;
    setBusy(true);
    setError("");
    try {
      const answer = await call<Result>("/api/evaluate", next);
      if (mine !== latest.current) return false;
      setSetup(next);
      setResult(answer);
      setSweep(undefined);
      setEvidence(undefined);
      setPlanning(undefined);
      return true;
    } catch (e) {
      if (mine === latest.current) setError((e as Error).message);
      return false;
    } finally {
      if (mine === latest.current) setBusy(false);
    }
  }, []);

  const reset = useCallback(async () => {
    try {
      const data = await call<Sample>("/api/sample");
      setSample(data);
      setRebuilt(false);
      await run({ readings_csv: null, meters: null, devices: data.devices, planned: [], sustain_minutes: data.sustain_minutes });
    } catch (e) {
      setError((e as Error).message);
    }
  }, [run]);

  useEffect(() => { void reset(); }, [reset]);

  if (!sample || !setup || !result) return <main><p>{error || "Reading the feed…"}</p></main>;

  const meters = Object.fromEntries(result.meters.map((m) => [m.id, m]));
  const own = setup.readings_csv !== null;
  const q = result.rebuilt.quality;
  const missed = missedByProduction(result);
  const step = !rebuilt ? 0 : result.rebuilt.blind.length ? 1 : !own && setup.planned.length === 0 ? 2 : 3;

  const showRows = async (alarm: Alarm) => {
    try {
      const { rows } = await call<{ rows: EvidenceRow[] }>("/api/evidence",
        { ...setup, meter_id: alarm.meter_id, start: alarm.start, at: alarm.at });
      setEvidence({ alarm, rows });
      requestAnimationFrame(() => document.getElementById("evidence")?.scrollIntoView({ behavior: "smooth" }));
    } catch (e) {
      setError((e as Error).message);
    }
  };

  const testRule = async () => {
    try {
      const { devices, planned, sustain_minutes } = setup;
      setSweep(await call<Sweep>("/api/sweep", { devices, planned, sustain_minutes }));
      requestAnimationFrame(() => document.getElementById("rule")?.scrollIntoView({ behavior: "smooth" }));
    } catch (e) {
      setError((e as Error).message);
    }
  };

  const missedWhy = (id: string) =>
    new Set(setup.devices.filter((d) => d.meter_id === id).map((d) => d.litres_per_pulse)).size > 1
      ? "No valve closed. The current feed still used the old meter's litres per pulse, so this flow read too low."
      : "Water ran and no valve closed.";

  const describe = (a: Alarm) =>
    a.kind === "burst"
      ? `burst: ${number(a.peak_lpm)} L/min`
      : `${setup.sustain_minutes} min of flow above ${meters[a.meter_id].night_lpm} L/min out of hours${a.estimated ? " (estimated across a gap)" : ""}`;

  const row = (a: Alarm, verdict: { tag: string; why: string; tone: string }, key: string) => (
    <li key={key} className={`alarm ${verdict.tone}`}>
      <div>
        <strong>{meters[a.meter_id].name}</strong>
        <span className="muted">{when(a.at, meters[a.meter_id].timezone)} · {describe(a)}</span>
      </div>
      <div className="verdict">
        <span className="tag">{verdict.tag}</span>
        <span>{verdict.why}</span>
      </div>
      {rebuilt && (
        <div className="actions">
          <button className="quiet" onClick={() => void showRows(a)}>Show raw rows</button>
          {a.cause === "water" && (
            <button className="quiet" onClick={() => setPlanning({
              meter_id: a.meter_id, label: a.meter_id === sample.site_note.meter_id && !own ? "Slab curing" : "Planned use",
              start: a.start_local, end: a.end_local, max_lpm: Math.ceil(a.peak_lpm * 1.25),
            })}>Record as planned use</button>
          )}
        </div>
      )}
      {rebuilt && !own && a.cause === "water" && a.meter_id === sample.site_note.meter_id && a.at_local.startsWith("2026-12-18") && (
        <p className="note">{sample.site_note.text}</p>
      )}
      {planning && planning.meter_id === a.meter_id && planning.start === a.start_local && (
        <form className="plan" onSubmit={(e) => {
          e.preventDefault();
          void run({ ...setup, planned: [...setup.planned, planning] });
        }}>
          <label>What<input required maxLength={60} value={planning.label} onChange={(e) => setPlanning({ ...planning, label: e.target.value })} /></label>
          <label>From<input required value={planning.start.slice(0, 16)} type="datetime-local"
            onChange={(e) => setPlanning({ ...planning, start: `${e.target.value}:00${a.start_local.slice(19)}` })} /></label>
          <label>To<input required value={planning.end.slice(0, 16)} type="datetime-local"
            onChange={(e) => setPlanning({ ...planning, end: `${e.target.value}:00${a.end_local.slice(19)}` })} /></label>
          <label>Ceiling, L/min<input required type="number" min="1" step="any" value={planning.max_lpm}
            onChange={(e) => setPlanning({ ...planning, max_lpm: Number(e.target.value) })} /></label>
          <button>Save and replay</button>
          <p className="muted small">Flow above the ceiling still counts, and a burst always closes the valve.</p>
        </form>
      )}
    </li>
  );

  return (
    <main aria-busy={busy}>
      <header>
        <div>
          <p className="kicker">{own ? "Your readings" : "Last week, 14 to 20 December, three sites"}</p>
          <h1>{headline(result, rebuilt)}</h1>
          <p className="muted">
            {number(q.rows)} raw meter messages. Rule: close the valve after {setup.sustain_minutes} minutes of
            out-of-hours flow, or at once on a burst.
          </p>
        </div>
        <button className="quiet" onClick={() => void reset()}>Reset sample data</button>
      </header>

      <ol className="path">
        {STEPS.map((label, i) => <li key={label} className={i === step ? "on" : i < step ? "done" : ""}>{label}</li>)}
      </ol>

      {error && <p className="error" role="alert">{error}</p>}

      {!rebuilt && (
        <section className="go">
          <p>These closures come from the feed as it is commonly read: difference the counter, treat any drop as a rollover, use the first pulse factor.</p>
          <button onClick={() => setRebuilt(true)}>Rebuild from raw rows</button>
        </section>
      )}

      {rebuilt && result.rebuilt.blind.map((b) => (
        <Register key={`${b.meter_id}/${b.serial}`} name={meters[b.meter_id].name} serial={b.serial} rows={b.rows}
          since={when(b.since, meters[b.meter_id].timezone)}
          sheet={!own && b.serial === sample.install_sheet.serial ? sample.install_sheet.litres_per_pulse : undefined}
          onRegister={(litres) => void run({ ...setup, devices: [...setup.devices, { meter_id: b.meter_id, serial: b.serial, litres_per_pulse: litres }] })} />
      ))}

      <section>
        <h2>{rebuilt ? "Each closure, checked against the raw rows" : "Closures sent to site teams"}</h2>
        {result.production.length === 0 && <p className="muted">The current feed raises no closure on these readings.</p>}
        <ul className="alarms">
          {result.production.map((a) => row(
            a,
            rebuilt ? { ...CAUSE[a.cause], tone: a.cause === "water" ? "water" : a.cause === "planned" ? "planned" : "false" }
              : { tag: "Valve closed", why: "Not yet checked.", tone: "" },
            `p${a.meter_id}${a.kind}${a.at}`,
          ))}
          {rebuilt && missed.map((a) => row(a, { tag: "Missed leak", why: missedWhy(a.meter_id), tone: "missed" }, `m${a.meter_id}${a.at}`))}
        </ul>
        {rebuilt && setup.planned.length > 0 && (
          <p className="muted">
            Planned use on file: {setup.planned.map((p) => `${p.label} (${meters[p.meter_id]?.name}, up to ${p.max_lpm} L/min)`).join("; ")}.
          </p>
        )}
      </section>

      {evidence && (
        <section id="evidence">
          <h2>Raw rows: {meters[evidence.alarm.meter_id].name}, {when(evidence.alarm.at, meters[evidence.alarm.meter_id].timezone)}</h2>
          <div className="scroll">
            <table>
              <thead><tr><th>CSV line</th><th>Time</th><th>Serial</th><th>Counter</th><th>Current feed, L</th><th>Rebuilt, L</th><th>What the rebuild did</th></tr></thead>
              <tbody>
                {evidence.rows.map((r) => (
                  <tr key={r.line} className={r.fate === "counted" ? "" : "flag"}>
                    <td>{r.line}</td><td>{when(r.ts, meters[evidence.alarm.meter_id].timezone)}</td><td>{r.serial}</td><td>{r.counter}</td>
                    <td>{r.production_litres === null ? "" : number(r.production_litres)}</td>
                    <td>{r.rebuilt_litres === null ? "" : number(r.rebuilt_litres)}</td><td>{r.fate}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      <section>
        <h2>Flow by site</h2>
        {rebuilt && <p className="muted small">Grey: current feed. Blue: rebuilt. Orange: volume known, timing estimated. Shaded: blind.</p>}
        {result.meters.map((m) => (
          <Chart key={m.id} meter={m} start={result.start} bucket={result.bucket_seconds} series={result.series[m.id]} rebuilt={rebuilt}
            closures={(rebuilt ? result.rebuilt.alarms : result.production).filter((a) => a.meter_id === m.id)}
            blind={result.rebuilt.blind.find((b) => b.meter_id === m.id)} />
        ))}
      </section>

      {rebuilt && (
        <section id="rule">
          <h2>Before the rule changes for a client</h2>
          {own ? (
            <>
              <p className="muted">A scored test needs known outcomes, which only the sample week has. You can still change the duration and replay.</p>
              <DurationForm minutes={setup.sustain_minutes} onApply={(m) => void run({ ...setup, sustain_minutes: m })} />
            </>
          ) : (
            <>
              <p className="muted">Replays the rebuilt week at several durations and scores each against what the site teams found: a stuck toilet valve and a failed pipe joint.</p>
              <button onClick={() => void testRule()}>Test the rule on this week</button>
              <DurationForm minutes={setup.sustain_minutes} onApply={(m) => void run({ ...setup, sustain_minutes: m })} />
            </>
          )}
          {sweep && <SweepTable sweep={sweep} names={meters} onUse={(m) => void run({ ...setup, sustain_minutes: m })} />}
        </section>
      )}

      {rebuilt && (
        <section>
          <h2>What the rebuild found in the feed</h2>
          <dl className="quality">
            {[["resends counted once", q.duplicates], ["conflicting rows quarantined", q.conflicts], ["bad samples dropped", q.spikes],
              ["late rows reordered", q.out_of_order], ["gaps spread", q.gaps], ["reboots", q.resets], ["rollovers", q.rollovers],
              ["rows rejected", q.rejected]].map(([label, n]) => (
              <div key={label}><dt>{label}</dt><dd>{number(n as number)}</dd></div>
            ))}
          </dl>
          {result.rebuilt.rejects.length > 0 && (
            <ul className="small">{result.rebuilt.rejects.map((r) => <li key={r.line}>Line {r.line}: {r.reason}</li>)}</ul>
          )}
        </section>
      )}

      <OwnFeed setup={setup} meters={result.meters} busy={busy}
        onRun={async (csv) => {
          if (await run({ ...setup, readings_csv: csv, meters: null, planned: [] })) {
            setRebuilt(true);
            window.scrollTo({ top: 0, behavior: "smooth" });
          }
        }}
        onSettings={(list) => void run({ ...setup, meters: list })} />
    </main>
  );
}

function Register({ name, serial, rows, since, sheet, onRegister }: {
  name: string; serial: string; rows: number; since: string; sheet?: number; onRegister: (litres: number) => void;
}) {
  const [litres, setLitres] = useState(sheet ? String(sheet) : "");
  return (
    <form className="blindcard" onSubmit={(e) => { e.preventDefault(); onRegister(Number(litres)); }}>
      <h2>{name} has been blind since {since}</h2>
      <p>
        Readings arrive from serial <strong>{serial}</strong>, which has no pulse factor on file. {number(rows)} readings are
        held: nothing is counted and no alarm can fire. The rebuild does not guess a factor.
      </p>
      <label>Litres per pulse{sheet ? " (install sheet says " + sheet + ")" : " (from the install sheet)"}
        <input type="number" min="0.001" max="10000" step="any" required value={litres} onChange={(e) => setLitres(e.target.value)} />
      </label>
      <button>Register {serial} and replay</button>
    </form>
  );
}

function DurationForm({ minutes, onApply }: { minutes: number; onApply: (m: number) => void }) {
  const [value, setValue] = useState(String(minutes));
  useEffect(() => setValue(String(minutes)), [minutes]);
  return (
    <form className="duration" onSubmit={(e) => { e.preventDefault(); onApply(Number(value)); }}>
      <label>Minutes before closing<input type="number" min="5" max="720" required value={value} onChange={(e) => setValue(e.target.value)} /></label>
      <button className="quiet">Replay with this duration</button>
    </form>
  );
}

function SweepTable({ sweep, names, onUse }: { sweep: Sweep; names: Record<string, Meter>; onUse: (m: number) => void }) {
  const best = sweep.rows.find((r) => r.minutes === sweep.recommended)!;
  const current = sweep.rows.find((r) => r.minutes === sweep.current)!;
  const where = (ids: string[]) => [...new Set(ids.map((id) => names[id]?.name ?? id))].join(", ");
  return (
    <>
      <div className="scroll">
        <table>
          <thead><tr><th>Minutes</th><th>Leaks caught</th><th>Closures with no leak</th><th>Litres lost before closing</th></tr></thead>
          <tbody>
            {sweep.rows.map((r) => (
              <tr key={r.minutes} className={r.minutes === sweep.recommended ? "best" : ""}>
                <td>{r.minutes}{r.minutes === sweep.current ? " (now)" : ""}</td>
                <td>{r.caught} of {r.leaks}{r.missed.length ? `, misses ${r.missed.join(", ")}` : ""}</td>
                <td>{r.false_closures}{r.false_closures ? `: ${where(r.false_at)}` : ""}</td>
                <td>{number(r.litres_lost)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="advice">
        {sweep.recommended === sweep.current
          ? `Keep ${sweep.current} minutes: no other duration tested does better on this week.`
          : `Use ${best.minutes} minutes instead of ${current.minutes}: ${changes(current, best)}.`}
        {" "}Order of choice: miss the fewest leaks, then close wrongly least often, then lose the least water.
        {best.false_closures > 0 && " A closure with no leak remains: check whether it was planned use."}
        {sweep.blind.length > 0 && ` ${where(sweep.blind)} is still blind, so no duration can catch a leak there.`}
        {" "}One week is a small test: run more weeks before changing a live site.
      </p>
      {sweep.recommended !== sweep.current && <button onClick={() => onUse(sweep.recommended)}>Use {sweep.recommended} minutes</button>}
    </>
  );
}

/** Only what differs, so the reason for the advice is the first thing read. */
function changes(from: SweepRow, to: SweepRow): string {
  return [
    from.caught !== to.caught && `leaks caught go from ${from.caught} to ${to.caught}`,
    from.false_closures !== to.false_closures && `closures with no leak go from ${from.false_closures} to ${to.false_closures}`,
    from.litres_lost !== to.litres_lost && `water lost goes from ${number(from.litres_lost)} to ${number(to.litres_lost)} litres`,
  ].filter(Boolean).join(", ");
}

function OwnFeed({ setup, meters, busy, onRun, onSettings }: {
  setup: Setup; meters: Meter[]; busy: boolean; onRun: (csv: string) => void; onSettings: (m: Meter[]) => void;
}) {
  const [text, setText] = useState("");
  const [problem, setProblem] = useState("");
  const [draft, setDraft] = useState(meters);
  useEffect(() => setDraft(meters), [meters]);
  const change = (i: number, patch: Partial<Meter>) => setDraft(draft.map((m, n) => (n === i ? { ...m, ...patch } : m)));
  return (
    <details className="own">
      <summary>Use your own readings and site settings</summary>
      <p className="muted">
        CSV with the header <code>meter_id,device_serial,ts,counter</code>. <code>ts</code> is ISO 8601 with an offset,
        <code> counter</code> a 16-bit pulse register. Nothing is stored. <a href="/api/sample.csv" download="sample-week.csv">Download the sample week</a>.
      </p>
      <input type="file" accept=".csv,text/csv" onChange={async (e) => {
        const file = e.target.files?.[0];
        if (!file) return;
        if (file.size > 2_000_000) { setProblem("That file is over 2 MB. Send a shorter period."); return; }
        setProblem("");
        setText(await file.text());
      }} />
      {problem && <p className="error">{problem}</p>}
      <textarea rows={6} value={text} onChange={(e) => setText(e.target.value)} aria-label="Readings CSV"
        placeholder={"meter_id,device_serial,ts,counter\npump-room,X1,2026-12-15T23:00:00-05:00,100"} />
      <button disabled={busy || !text.trim()} onClick={() => onRun(text)}>Run my readings</button>
      <h3>Site settings</h3>
      <form onSubmit={(e) => { e.preventDefault(); onSettings(draft); }}>
        {draft.map((m, i) => (
          <fieldset key={m.id}>
            <legend>{m.name}</legend>
            <label>Work starts<input type="time" required value={m.work_start} onChange={(e) => change(i, { work_start: e.target.value })} /></label>
            <label>Work ends<input type="time" required value={m.work_end} onChange={(e) => change(i, { work_end: e.target.value })} /></label>
            <label>Night limit, L/min<input type="number" required min="0.1" step="any" value={m.night_lpm} onChange={(e) => change(i, { night_lpm: Number(e.target.value) })} /></label>
            <label>Burst, L/min<input type="number" required min="0.1" step="any" value={m.burst_lpm} onChange={(e) => change(i, { burst_lpm: Number(e.target.value) })} /></label>
          </fieldset>
        ))}
        <button className="quiet">Save settings and replay</button>
        {setup.readings_csv !== null && <p className="muted small">Work days are Monday to Friday for new meters.</p>}
      </form>
    </details>
  );
}
