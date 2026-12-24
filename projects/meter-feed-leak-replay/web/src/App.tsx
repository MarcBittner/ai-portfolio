import { useCallback, useEffect, useRef, useState } from "react";
import { call } from "./api";
import Chart from "./Chart";
import type { Alarm, Device, EvidenceRow, Meter, Planned, Result, Sample, Sweep, SweepRow } from "./types";
import { CAUSE, headline, missedByProduction, number, registerLabel, useLabel, when } from "./view";

interface Setup {
  readings_csv: string | null;
  meters: Meter[] | null;
  devices: Device[];
  planned: Planned[];
  sustain_minutes: number;
}

const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
const STEPS = ["Rebuild from raw rows", "Register the replaced meter", "Record planned use", "Test the rule"];

export default function App() {
  const [sample, setSample] = useState<Sample>();
  const [setup, setSetup] = useState<Setup>();
  const [result, setResult] = useState<Result>();
  const [rebuilt, setRebuilt] = useState(false);
  const [sweep, setSweep] = useState<Sweep>();
  const [evidence, setEvidence] = useState<{ alarm: Alarm; rows: EvidenceRow[]; left_out: number }>();
  const [planning, setPlanning] = useState<{ row: string; plan: Planned }>();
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
    setError("");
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

  if (!sample || !setup || !result) {
    return (
      <main>
        <h1>Which valve closures were really water?</h1>
        <p role="status">{error || "Reading the sample week…"}</p>
        {error && <button onClick={() => void reset()}>Try again</button>}
      </main>
    );
  }

  const meters = Object.fromEntries(result.meters.map((m) => [m.id, m]));
  const own = setup.readings_csv !== null;
  const q = result.rebuilt.quality;
  const missed = missedByProduction(result);
  const listed = [...result.production.map((alarm) => ({ alarm, missed: false })),
    ...(rebuilt ? missed.map((alarm) => ({ alarm, missed: true })) : [])].sort((a, b) => a.alarm.at - b.alarm.at);
  const step = !rebuilt ? 0 : result.rebuilt.blind.length ? 1 : !own && setup.planned.length === 0 ? 2 : 3;

  // An answer that arrives after a newer replay describes settings that are no longer on the screen.
  const showRows = async (alarm: Alarm) => {
    const mine = latest.current;
    setError("");
    try {
      const answer = await call<{ rows: EvidenceRow[]; left_out: number }>("/api/evidence",
        { ...setup, meter_id: alarm.meter_id, start: alarm.start, at: alarm.at });
      if (mine !== latest.current) return;
      setEvidence({ alarm, ...answer });
      requestAnimationFrame(() => document.getElementById("evidence")?.scrollIntoView({ behavior: "smooth" }));
    } catch (e) {
      setError((e as Error).message);
    }
  };

  const testRule = async () => {
    const mine = latest.current;
    setError("");
    try {
      const { meters, devices, planned, sustain_minutes } = setup;
      const answer = await call<Sweep>("/api/sweep", { meters, devices, planned, sustain_minutes });
      if (mine !== latest.current) return;
      setSweep(answer);
      requestAnimationFrame(() => document.getElementById("rule")?.scrollIntoView({ behavior: "smooth" }));
    } catch (e) {
      setError((e as Error).message);
    }
  };

  const missedWhy = (id: string) =>
    new Set(setup.devices.filter((d) => d.meter_id === id).map((d) => d.litres_per_pulse)).size > 1
      ? "No valve closed. The current feed still used the old meter's litres per pulse, so this flow read too low."
      : "Water ran and no valve closed.";

  const edit = (patch: Partial<Planned>) => planning && setPlanning({ ...planning, plan: { ...planning.plan, ...patch } });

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
          {a.cause === "water" && a.kind === "sustained" && (
            <button className="quiet" onClick={() => setPlanning(planning?.row === key ? undefined : { row: key, plan: {
              meter_id: a.meter_id, label: a.meter_id === sample.site_note.meter_id && !own ? "Slab curing" : "Planned use",
              start: a.start_local, end: a.end_local, max_lpm: Math.ceil(a.peak_lpm * 1.25),
            } })}>Record as planned use</button>
          )}
        </div>
      )}
      {rebuilt && !own && a.cause === "water" && a.meter_id === sample.site_note.meter_id && a.at_local.startsWith("2026-12-18") && (
        <p className="note">{sample.site_note.text}</p>
      )}
      {planning?.row === key && (
        <form className="plan" onSubmit={(e) => {
          e.preventDefault();
          void run({ ...setup, planned: [...setup.planned, planning.plan] });
        }}>
          <label>What<input required maxLength={60} value={planning.plan.label} onChange={(e) => edit({ label: e.target.value })} /></label>
          <label>From<input required value={planning.plan.start.slice(0, 16)} type="datetime-local"
            onChange={(e) => edit({ start: `${e.target.value}:00${a.start_local.slice(19)}` })} /></label>
          <label>To<input required value={planning.plan.end.slice(0, 16)} type="datetime-local"
            onChange={(e) => edit({ end: `${e.target.value}:00${a.end_local.slice(19)}` })} /></label>
          <label>Ceiling, L/min<input required type="number" min="1" step="any" value={planning.plan.max_lpm || ""}
            onChange={(e) => edit({ max_lpm: Number(e.target.value) })} /></label>
          <button>Save and replay</button>
          <p className="muted small">Flow above the ceiling still counts, and a burst always closes the valve.</p>
        </form>
      )}
    </li>
  );

  return (
    <main aria-busy={busy}>
      {busy && <p className="working" role="status">Replaying the readings…</p>}
      <header>
        <div>
          <p className="kicker">{own ? "Your readings" : "Water leak detection · invented sample week, 14 to 20 December 2026"}</p>
          <h1>{headline(result, rebuilt)}</h1>
          {!own && !rebuilt && (
            <p>
              For teams that run leak detection on client sites. A leak closes the site's valve, but so does bad meter
              data. Rebuild the week from its raw meter messages to see which is which.
            </p>
          )}
          <p className="muted">
            {number(q.rows)} raw meter messages. Rule: close the valve after {setup.sustain_minutes} minutes of
            out-of-hours flow, or at once on a burst.
          </p>
        </div>
        <button className="quiet" onClick={() => void reset()}>Reset sample data</button>
      </header>

      {!own && (
        <ol className="path">
          {STEPS.map((label, i) => <li key={label} className={i === step ? "on" : i < step ? "done" : ""}>{label}</li>)}
        </ol>
      )}

      {error && (
        <div className="error toast" role="alert">
          <span>{error}</span><button className="quiet" onClick={() => setError("")}>Close message</button>
        </div>
      )}

      {!rebuilt && (
        <section className="go">
          <p>These closures come from a common shortcut: subtract each counter value from the next, treat every drop as a rollover, and keep the old litres per pulse after a meter swap. Below, this reading is called the current feed.</p>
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
        <h2>{rebuilt ? "Each closure, checked against the raw rows" : "Closures the current feed raised"}</h2>
        {result.production.length === 0 && <p className="muted">The current feed raises no closure on these readings.</p>}
        <ul className="alarms">
          {listed.map(({ alarm: a, missed: unseen }) => row(
            a,
            unseen ? { tag: "Missed leak", why: missedWhy(a.meter_id), tone: "missed" }
              : rebuilt ? { ...CAUSE[a.cause], tone: a.cause === "water" ? "water" : a.cause === "planned" ? "planned" : "false" }
              : { tag: "Valve closed", why: "Not yet checked.", tone: "" },
            `${unseen ? "m" : "p"}${a.meter_id}${a.kind}${a.at}`,
          ))}
        </ul>
        {rebuilt && setup.planned.length > 0 && (
          <ul className="onfile">
            {setup.planned.map((p, i) => (
              <li key={i}>
                <span>Planned use on file: {p.label}, {meters[p.meter_id]?.name}, up to {p.max_lpm} L/min</span>
                <button className="quiet" onClick={() => void run({ ...setup, planned: setup.planned.filter((_, n) => n !== i) })}>Remove planned use</button>
              </li>
            ))}
          </ul>
        )}
      </section>

      {evidence && (
        <section id="evidence">
          <h2>Raw rows: {meters[evidence.alarm.meter_id].name}, {when(evidence.alarm.at, meters[evidence.alarm.meter_id].timezone)}</h2>
          <p className="muted small">
            In order of arrival. Marked rows are the ones the rebuild did not take as plain counts.
            {evidence.left_out > 0 && ` ${number(evidence.left_out)} rows in the middle are left out.`}
          </p>
          <p className="muted small narrow">Slide the table sideways to see every column.</p>
          <div className="scroll">
            <table>
              <thead><tr><th>Time</th><th>Counter</th><th>What the rebuild did</th><th>Current feed, L</th><th>Rebuilt, L</th><th>Serial</th><th>CSV line</th></tr></thead>
              <tbody>
                {evidence.rows.map((r) => (
                  <tr key={r.line} className={r.fate === "counted" ? "" : "flag"}>
                    <td>{when(r.ts, meters[evidence.alarm.meter_id].timezone)}</td><td>{r.counter}</td><td className="wrap">{r.fate}</td>
                    <td>{r.production_litres === null ? "" : number(r.production_litres)}</td>
                    <td>{r.rebuilt_litres === null ? "" : number(r.rebuilt_litres)}</td>
                    <td>{r.serial}</td><td>{r.line}</td>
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
          <h2>Test a rule change before a client gets it</h2>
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
            <p className="muted small">First {result.rebuilt.rejects.length} of {number(q.rejected)} rejected rows:</p>
          )}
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
        onSettings={(list) => void run({ ...setup, meters: list })}
        onRemove={(device) => void run({ ...setup, devices: setup.devices.filter((d) => d !== device) })} />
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
        Readings arrive from serial <strong>{serial}</strong>, which nobody has registered. {number(rows)} readings are
        held. Until you enter its litres per pulse, no leak can be seen here. The rebuild does not guess it.
      </p>
      <label>Litres per pulse{sheet ? " (install sheet says " + sheet + ")" : " (from the install sheet)"}
        <input type="number" min="0.001" max="10000" step="any" required value={litres} onChange={(e) => setLitres(e.target.value)} />
      </label>
      <button>{registerLabel(serial)}</button>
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
      <div className="scroll scores">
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
      {sweep.recommended !== sweep.current && <button onClick={() => onUse(sweep.recommended)}>{useLabel(sweep.recommended)}</button>}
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

function OwnFeed({ setup, meters, busy, onRun, onSettings, onRemove }: {
  setup: Setup; meters: Meter[]; busy: boolean; onRun: (csv: string) => void; onSettings: (m: Meter[]) => void;
  onRemove: (d: Device) => void;
}) {
  const [text, setText] = useState("");
  const [problem, setProblem] = useState("");
  const [draft, setDraft] = useState(meters);
  useEffect(() => setDraft(meters), [meters]);
  const here = setup.devices.filter((d) => meters.some((m) => m.id === d.meter_id));
  const change = (i: number, patch: Partial<Meter>) => setDraft(draft.map((m, n) => (n === i ? { ...m, ...patch } : m)));
  return (
    <details className="own">
      <summary>Use your own readings and site settings</summary>
      <p className="muted">
        CSV with the header <code>meter_id,device_serial,ts,counter</code>. <code>ts</code> is ISO 8601 with an offset,
        <code> counter</code> a 16-bit pulse register. Nothing is stored. <a href="/api/sample.csv" download="sample-week.csv">Download the sample week</a>.
      </p>
      <input type="file" aria-label="Readings CSV file" accept=".csv,text/csv" onChange={async (e) => {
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
            <label>Time zone<input required maxLength={40} value={m.timezone} onChange={(e) => change(i, { timezone: e.target.value })} /></label>
            <label>Burst, L/min<input type="number" required min="0.1" step="any" value={m.burst_lpm} onChange={(e) => change(i, { burst_lpm: Number(e.target.value) })} /></label>
            <div className="daypick" role="group" aria-label={`Work days, ${m.name}`}>
              {DAYS.map((day, n) => (
                <label key={day}><input type="checkbox" checked={m.work_days.includes(n)} onChange={(e) => change(i, {
                  work_days: e.target.checked ? [...m.work_days, n].sort() : m.work_days.filter((d) => d !== n),
                })} />{day}</label>
              ))}
            </div>
          </fieldset>
        ))}
        <button className="quiet">Save settings and replay</button>
        {setup.readings_csv !== null && (
          <p className="muted small">New meters start with 07:00 to 18:00, Monday to Friday, New York time. Change this to match the site.</p>
        )}
      </form>
      {here.length > 0 && <h3>Registered meters</h3>}
      <ul className="onfile">
        {here.map((d) => (
          <li key={`${d.meter_id}/${d.serial}`}>
            <span>{meters.find((m) => m.id === d.meter_id)?.name}, serial {d.serial}: {d.litres_per_pulse} litres per pulse</span>
            <button className="quiet" onClick={() => onRemove(d)}>Remove {d.serial}</button>
          </li>
        ))}
      </ul>
    </details>
  );
}
