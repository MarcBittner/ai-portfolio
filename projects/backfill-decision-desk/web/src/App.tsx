import { useCallback, useEffect, useRef, useState } from "react";
import { day, firstInputs, pickSource, setDeadline, slim, sourceName, when, withRunTimes, clock } from "./lib";
import Run from "./Run";
import type { Drill, Inputs, Manifest, Plan, Product, Result } from "./types";

async function call<T>(path: string, body?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(path, { signal: AbortSignal.timeout(90_000),
      ...(body ? { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) } : {}) });
  } catch (e) {
    if ((e as Error).name === "TimeoutError") throw new Error("No answer after 90 seconds, so this was stopped. Try again.");
    throw new Error("The server does not answer. Check your connection and try again.");
  }
  const data = await r.json().catch(() => null);
  if (!r.ok || !data) throw new Error(data?.detail && typeof data.detail === "string" ? data.detail : `The server answered ${r.status}. Try again.`);
  return data as T;
}

function save(name: string, text: string) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([text], { type: "text/plain" }));
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

/** A reload keeps the reader's work. It stays in this browser tab, and Reset clears it. */
const KEPT = "desk";
type Kept = { manifest: Manifest; inputs: Inputs; fileNote: string };
function kept(): Kept | null {
  try { return JSON.parse(sessionStorage.getItem(KEPT) ?? "null"); } catch { return null; }
}
function keep(work: Kept | null) {
  try { if (work) sessionStorage.setItem(KEPT, JSON.stringify(work)); else sessionStorage.removeItem(KEPT); } catch { /* storage full or off: a reload shows the sample */ }
}

const PLAN_NAMES = {
  bad_days: ["Rerun the bad days", "The quick habit: every table downstream, same dates"],
  full_refresh: ["Full refresh", "Rebuild every table downstream from landing"],
  repair: ["This plan", "Each table gets its own days and its own method"],
} as const;

const STATUS: Record<Product["status"], [string, string]> = {
  ship: ["✓", "Ready in time"], clean: ["–", "Not affected"], late: ["!", "Late: hold it"], pause: ["❚❚", "Pause it"],
  correct: ["↻", "Send a correction"], incomplete: ["✕", "Stays wrong"],
};

export default function App() {
  const [sample, setSample] = useState<{ manifest: Manifest; inputs: Inputs } | null>(null);
  const [manifest, setManifest] = useState<Manifest | null>(null);
  const [inputs, setInputs] = useState<Inputs | null>(null);
  const [plan, setPlan] = useState<Plan | null>(null);
  const [error, setError] = useState("");
  const [fileNote, setFileNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [results, setResults] = useState<Result[] | null>(null);
  const [rehearsing, setRehearsing] = useState(false);
  const [rehearsalError, setRehearsalError] = useState("");
  const [stopAt, setStopAt] = useState(3);
  const [drill, setDrill] = useState<Drill | null>(null);
  const [drilling, setDrilling] = useState(false);
  const [drillError, setDrillError] = useState("");
  const version = useRef(0);

  const load = useCallback(async (fresh: boolean) => {
    try {
      const s = await call<{ manifest: Manifest; inputs: Inputs }>("/api/sample");
      setSample(s);
      const work = fresh ? null : kept();
      setManifest(work?.manifest ?? s.manifest);
      setInputs(work?.inputs ?? s.inputs);
      setFileNote(work?.fileNote ?? "");
      setStopAt(3);
    } catch (e) {
      setError((e as Error).message);
    }
  }, []);
  useEffect(() => { void load(false); }, [load]);
  useEffect(() => {
    if (sample && manifest && inputs) keep(manifest === sample.manifest && inputs === sample.inputs ? null : { manifest, inputs, fileNote });
  }, [sample, manifest, inputs, fileNote]);

  useEffect(() => {
    if (!manifest || !inputs) return;
    const mine = ++version.current;
    setResults(null); setDrill(null); setRehearsalError(""); setDrillError(""); setRehearsing(false); setDrilling(false);
    setBusy(true);
    const timer = setTimeout(async () => {
      try {
        const p = await call<Plan>("/api/plan", { manifest, inputs });
        if (mine === version.current) { setPlan(p); setError(""); }
      } catch (e) {
        if (mine === version.current) setError((e as Error).message);
      } finally {
        if (mine === version.current) setBusy(false);
      }
    }, 250);
    return () => clearTimeout(timer);
  }, [manifest, inputs]);

  if (!manifest || !inputs || !sample) {
    return <main className="page"><p className="loading">{error || "Loading the sample project."}</p>
      {error && <button onClick={() => { setError(""); void load(false); }}>Try again</button>}</main>;
  }

  const set = (change: Partial<Inputs>) => setInputs({ ...inputs, ...change });
  const num = (v: string) => (v === "" ? Number.NaN : Number(v));

  async function rehearse() {
    const mine = version.current;
    setRehearsing(true); setRehearsalError("");
    try {
      const r = await call<{ results: Result[] }>("/api/rehearse", { manifest, inputs });
      if (mine === version.current) setResults(r.results);
    } catch (e) {
      if (mine === version.current) setRehearsalError((e as Error).message);
    } finally {
      if (mine === version.current) setRehearsing(false);
    }
  }

  async function runDrill(resume: boolean) {
    const mine = version.current;
    setDrilling(true); setDrillError("");
    try {
      const d = await call<Drill>("/api/drill", { manifest, inputs, stop_at: Math.min(stopAt, jobs.length), resume });
      if (mine === version.current) setDrill(d);
    } catch (e) {
      if (mine === version.current) setDrillError((e as Error).message);
    } finally {
      if (mine === version.current) setDrilling(false);
    }
  }

  async function open(files: FileList | null) {
    if (!files?.length) return;
    try {
      let next = manifest!, note = "", isNew = false;
      const parsed = await Promise.all([...files].map(async (f) => {
        try { return JSON.parse(await f.text()); } catch { throw new Error(`${f.name} is not valid JSON.`); }
      }));
      const project = parsed.find((p) => p && typeof p === "object" && "nodes" in p);
      const runs = parsed.find((p) => p && typeof p === "object" && Array.isArray(p.results));
      if (!project && !runs) throw new Error("Choose a dbt manifest.json, a run_results.json, or both.");
      if (project) {
        next = slim(project); isNew = true;
        note = `${next.metadata?.project_name ?? "Your project"}: ${count(Object.keys(next.nodes).length, "model")}, ${count(Object.keys(next.sources).length, "source")}.`;
      }
      if (runs) {
        const r = withRunTimes(next, runs);
        next = r.manifest;
        note += ` Run times found for ${count(r.matched, "model")}.`;
      }
      const d = new Date();
      const today = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
      const start = isNew ? firstInputs(next, sample!.inputs, today) : inputs!;
      setManifest(next); setInputs(start); setFileNote(note.trim());
    } catch (e) {
      setFileNote((e as Error).message);
    }
  }

  const sources = Object.values(manifest.sources).map(sourceName);
  const source = Object.values(manifest.sources).find((s) => sourceName(s) === inputs.source);
  const columns = Object.keys(source?.columns ?? {});
  const badDays = Math.round((Date.parse(inputs.bad_to) - Date.parse(inputs.bad_from)) / 86_400_000) + 1;
  const isSampleFault = inputs.source === "landing.wear_sessions" && inputs.column === "worn_hours";
  const jobs = plan?.steps.filter((s) => s.sql.length) ?? [];

  return (
    <main className="page">
      <header className="top">
        <strong>Backfill decision desk</strong>
        <div className="actions">
          <label className="button quiet">Open your dbt project
            <input type="file" accept=".json,application/json" multiple onChange={(e) => { void open(e.target.files); e.target.value = ""; }} />
          </label>
          <button className="quiet" onClick={() => void load(true)}>Reset sample data</button>
        </div>
      </header>
      {fileNote && <p className="note" role="status">{fileNote}</p>}

      <section className="incident">
        <h1>Bad data loaded{badDays > 0 && ` for ${count(badDays, "day")}`} and nothing failed</h1>
        <p className="purpose">For the data platform lead: which tables to rebuild, for which days, on what budget, and who to tell.
          {plan && plan.steps.length > 0 && <> Change a number below, or press <a href="#proof">Rehearse all three</a> to test the plan against two usual habits.</>}</p>
        {isSampleFault && <p className="lede">Heart monitors on firmware 4.2 sent wear time in days instead of hours. Long recordings looked short, so
          billing, nurse calls and the AI assistant all used wrong numbers.</p>}
        <div className="sentence">
          <label>Source<select value={inputs.source} onChange={(e) => setInputs(pickSource(manifest, e.target.value, inputs))}>
            {sources.map((s) => <option key={s}>{s}</option>)}</select></label>
          <label>Bad column{columns.length ? (
            <select value={inputs.column} onChange={(e) => set({ column: e.target.value })}>
              {columns.map((c) => <option key={c}>{c}</option>)}
              <option value="*">whole rows, sent twice</option>
            </select>) : <Text value={inputs.column} onSave={(column) => set({ column })} label="Bad column" />}</label>
          <label>First bad day<input type="date" value={inputs.bad_from} onChange={(e) => e.target.value && set({ bad_from: e.target.value })} /></label>
          <label>Last bad day<input type="date" value={inputs.bad_to} onChange={(e) => e.target.value && set({ bad_to: e.target.value })} /></label>
          <label>Landing keeps (days)<Text type="number" value={inputs.keep_days == null ? "" : String(inputs.keep_days)} placeholder="forever"
            label="Landing keeps" onSave={(v) => set({ keep_days: v === "" ? null : num(v) })} /></label>
          {!sourceHasDay(source) && <label>Date column<Text value={inputs.date_column} onSave={(date_column) => set({ date_column })} label="Date column" placeholder="none" /></label>}
        </div>
      </section>

      {error && <p className="error" role="alert">{error}{plan && " The plan below is still the one before this change."}</p>}
      {busy && <p className="working" role="status">Working out the plan.</p>}
      {plan && <div className={busy || error ? "stale" : ""} aria-busy={busy}>
        <section className="decision">
          <div className="advice">
            <p className="headline" aria-live="polite">{plan.headline}</p>
            <ul>{plan.reasons.map((r) => <li key={r}>{r}</li>)}</ul>
            {plan.warnings.map((w) => <p className="note" key={w}>{w}</p>)}
          </div>
          <div className="levers">
            <label>Start of the repair<input type="datetime-local" value={inputs.start} onChange={(e) => e.target.value && set({ start: e.target.value })} /></label>
            <label>Most credits you will sign off<Text type="number" value={String(inputs.credit_cap)} label="Most credits"
              onSave={(v) => set({ credit_cap: num(v) })} /></label>
            <p className="money">{jobs.length === 0 ? "Nothing runs, so nothing is spent." : <>{plan.advice.hours.toLocaleString("en-US")} hours of jobs at {count(plan.advice.rate, "credit")} an hour
              is {plan.advice.credits.toLocaleString("en-US")} credits, about ${plan.advice.dollars.toLocaleString("en-US")}.</>}</p>
            <details>
              <summary>Assumptions</summary>
              <label>Today<input type="date" value={inputs.today} onChange={(e) => e.target.value && set({ today: e.target.value })} /></label>
              <label>Nightly load starts<input type="time" value={inputs.night_from} onChange={(e) => e.target.value && set({ night_from: e.target.value })} /></label>
              <label>Nightly load ends<input type="time" value={inputs.night_to} onChange={(e) => e.target.value && set({ night_to: e.target.value })} /></label>
              <label>Dollars per credit<Text type="number" value={String(inputs.dollars_per_credit)} label="Dollars per credit" onSave={(v) => set({ dollars_per_credit: num(v) })} /></label>
              <label>Each larger size is this many times faster<Text type="number" value={String(inputs.speedup)} label="Speed-up" onSave={(v) => set({ speedup: num(v) })} /></label>
              <label>Days of history in the tables<Text type="number" value={String(inputs.history_days)} label="History" onSave={(v) => set({ history_days: num(v) })} /></label>
            </details>
          </div>
        </section>

        {plan.steps.length > 0 && <>
          <section id="proof">
            <div className="heading"><h2>What each way of repairing it leaves behind</h2>
              <button className="primary" disabled={rehearsing || busy || !!error} onClick={() => void rehearse()}>
                {rehearsing ? "Rehearsing" : results ? "Rehearse again" : "Rehearse all three"}</button></div>
            <p className="sub">The rehearsal runs each plan's SQL on a throwaway DuckDB warehouse filled with invented rows, nightly loads included.
              Then it compares every table with a clean build.</p>
            {rehearsalError && <p className="error" role="alert">{rehearsalError}</p>}
            <Compare plan={plan} results={results} />
          </section>

          <Run plan={plan} inputs={inputs} manifest={manifest} setManifest={setManifest} />

          <section>
            <h2>Who to tell</h2>
            <p className="sub">Change a deadline and the order, the size and the advice are worked out again.</p>
            <Products plan={plan} onDue={(name, due) => setManifest(setDeadline(manifest, name, due))} />
          </section>

          {jobs.length > 0 && <section className="pair">
            <div>
              <h2>If you pay more</h2>
              <div className="scroll"><table className="cards">
                <thead><tr><th>Warehouse</th><th className="n">Credits</th><th>Done</th><th>Late</th></tr></thead>
                <tbody>{plan.options.map((o) => <tr key={o.size} className={o.chosen ? "chosen" : ""}>
                  <td>{o.name}{o.chosen && <em>advised</em>}{o.over_cap && <em className="off">over your cap</em>}</td>
                  <td data-label="Credits" className="n">{o.credits}</td><td data-label="Done">{when(o.end)}</td><td data-label="Late">{o.late.join(", ") || "nothing"}</td></tr>)}</tbody>
              </table></div>
            </div>
            <div>
              <h2>If you wait</h2>
              <div className="scroll"><table className="cards">
                <thead><tr><th>Start</th><th>Size</th><th className="n">Credits</th><th>What it costs you</th><th /></tr></thead>
                <tbody>{plan.starts.map((s) => <tr key={s.start} className={s.chosen ? "chosen" : ""}>
                  <td>{when(s.start)}</td><td data-label="Size">{s.size}</td><td data-label="Credits" className="n">{s.credits}</td>
                  <td data-label="Costs you">{[s.lost_days ? `${count(s.lost_days, "bad day")} gone from landing, ${s.incomplete.length} products stay wrong` : "",
                    s.late.length ? `${s.late.length} late` : ""].filter(Boolean).join(", ") || "nothing"}</td>
                  <td>{s.chosen ? <em>chosen</em> : <button className="small" onClick={() => set({ start: s.start })}>Use this start</button>}</td></tr>)}</tbody>
              </table></div>
            </div>
          </section>}

          {jobs.length > 0 && <section>
            <h2>If a job dies half way</h2>
            <p className="sub">Pick a job. The rehearsal stops it after its delete and before its insert, the worst moment there is.</p>
            <div className="row">
              <label>Job<select value={Math.min(stopAt, jobs.length)} onChange={(e) => { setStopAt(Number(e.target.value)); setDrill(null); }}>
                {jobs.map((s, i) => <option key={s.id} value={i + 1}>{i + 1}. {s.model}</option>)}</select></label>
              <button disabled={drilling || busy || !!error} onClick={() => void runDrill(false)}>Stop it half way</button>
              {drill && !drill.resumed && <button className="primary" disabled={drilling} onClick={() => void runDrill(true)}>Resume from this job</button>}
            </div>
            {drillError && <p className="error" role="alert">{drillError}</p>}
            {drill && <DrillView d={drill} total={jobs.length} />}
          </section>}

          <section className="row end">
            <button onClick={() => save("backfill-runbook.sql", plan.runbook)}>Download the runbook (SQL)</button>
            <button className="quiet" onClick={() => save("manifest.json", JSON.stringify(manifest, null, 1))}>Download this project (manifest.json)</button>
          </section>
        </>}
      </div>}
      <footer>All clinics, patients, payers and numbers are invented. The server keeps nothing. Your project stays in this browser tab.</footer>
    </main>
  );
}

const count = (n: number, word: string) => `${n.toLocaleString("en-US")} ${word}${n === 1 ? "" : "s"}`;

const sourceHasDay = (s: any) => Boolean(s?.loaded_at_field || s?.config?.event_time || s?.config?.meta?.partition_by);

/** Commits on Enter or when the field is left, so a half-typed number is never planned. */
function Text({ value, onSave, label, type = "text", placeholder }: { value: string; onSave: (v: string) => void; label: string; type?: string; placeholder?: string }) {
  const [text, setText] = useState(value);
  useEffect(() => setText(value), [value]);
  const done = () => {
    if (text === value) return;
    if (type === "number" && text === "" && placeholder === undefined) setText(value);
    else onSave(text);
  };
  return <input aria-label={label} type={type} min={type === "number" ? 0 : undefined} step="any" value={text} placeholder={placeholder}
    onChange={(e) => setText(e.target.value)} onBlur={done} onKeyDown={(e) => e.key === "Enter" && done()} />;
}

function Compare({ plan, results }: { plan: Plan; results: Result[] | null }) {
  const rows = [
    ...plan.habits.map((h) => ({ key: h.plan as Result["plan"], credits: h.credits, end: h.end, tables: h.tables })),
    { key: "repair" as const, credits: plan.advice.credits, end: plan.advice.end, tables: plan.steps.filter((s) => s.sql.length).length },
  ];
  const cell = (label: string, n: number | undefined) => (n === undefined ? <td data-label={label} className="n wait">not run</td> : <td data-label={label} className={`n ${n ? "bad" : "ok"}`}>{n.toLocaleString("en-US")}</td>);
  const damage = results?.flatMap((r) => r.tables.filter((t) => t.example || t.history_lost || t.duplicates).map((t) => ({ r, t }))) ?? [];
  const mine = results?.find((r) => r.plan === "repair");
  return <>
    <div className="scroll"><table className="compare cards">
      <thead><tr><th>Plan</th><th className="n">Tables</th><th className="n">Credits</th><th>Done</th><th className="n">Wrong rows left</th>
        <th className="n">Rows doubled</th><th className="n">History rows lost</th><th className="n">Sent rows changed</th></tr></thead>
      <tbody>{rows.map((row) => {
        const r = results?.find((x) => x.plan === row.key);
        return <tr key={row.key} className={row.key === "repair" ? "chosen" : ""}>
          <th scope="row">{PLAN_NAMES[row.key][0]}<small>{PLAN_NAMES[row.key][1]}</small></th>
          <td data-label="Tables" className="n">{row.tables}</td><td data-label="Credits" className="n">{row.credits}</td><td data-label="Done">{row.tables ? when(row.end) : "-"}</td>
          {cell("Wrong rows left", r?.wrong)}{cell("Rows doubled", r?.duplicates)}{cell("History rows lost", r?.history_lost)}{cell("Sent rows changed", r?.sent_changed)}</tr>;
      })}</tbody>
    </table></div>
    {mine && <p className={`verdict ${mine.surprises || mine.sent_changed || mine.correction_matches === false ? "bad" : mine.wrong ? "part" : "ok"}`}>
      {mine.surprises || mine.sent_changed || mine.correction_matches === false
        ? `✕ The plan missed something: ${mine.surprises} rows are wrong that it did not announce. Do not run it as it is.`
        : mine.wrong
          ? `! ${mine.wrong.toLocaleString("en-US")} rows stay wrong, all in tables and days that the list below marks "stays wrong". Nothing else differs from a clean build.`
          : "✓ Every repaired table equals a clean build."}
      {mine.correction_matches ? " The correction file matches it too, and the sent rows were not touched." : ""}</p>}
    {damage.length > 0 && <details><summary>See the damage, table by table</summary>
      <div className="scroll"><table className="damage cards">
        <thead><tr><th>Plan</th><th>Table</th><th className="n">Wrong</th><th className="n">Doubled</th><th className="n">Lost</th><th>One row</th><th>Holds</th><th>Should be</th></tr></thead>
        <tbody>{damage.map(({ r, t }) => <tr key={r.plan + t.model}><td>{PLAN_NAMES[r.plan][0]}</td><td data-label="Table" className="mono">{t.model}</td>
          <td data-label="Wrong" className="n">{t.wrong}</td><td data-label="Doubled" className="n">{t.duplicates}</td><td data-label="Lost" className="n">{t.history_lost.toLocaleString("en-US")}</td>
          <td data-label="One row" className="mono">{t.example?.row ?? "-"}</td><td data-label="Holds">{t.example?.now ?? "-"}</td><td data-label="Should be">{t.example?.should ?? "-"}</td></tr>)}</tbody>
      </table></div></details>}
  </>;
}

function Products({ plan, onDue }: { plan: Plan; onDue: (name: string, due: string) => void }) {
  const [copied, setCopied] = useState("");
  async function copy(p: Product) {
    try { await navigator.clipboard.writeText(p.message); setCopied(p.name); } catch { setCopied(`!${p.name}`); }
  }
  if (!plan.products.length) return <p className="note">This project names no exposures, so there are no deadlines and nobody to tell. Add exposures in dbt to plan by deadline.</p>;
  return <div className="scroll"><table className="products cards">
    <thead><tr><th>Product</th><th>Needed by</th><th>Repaired</th><th>What to do</th><th>Message to the owner</th></tr></thead>
    <tbody>{plan.products.map((p) => <tr key={p.name}>
      <th scope="row">{p.label}<small>{p.owner}</small></th>
      <td data-label="Needed by"><input type="datetime-local" aria-label={`Deadline of ${p.label}`} value={p.due ?? ""} onChange={(e) => onDue(p.name, e.target.value)} /></td>
      <td data-label="Repaired">{p.ready ? when(p.ready) : "-"}</td>
      <td data-label="What to do"><span className={`status ${p.status}`}><i aria-hidden="true">{STATUS[p.status][0]}</i>{STATUS[p.status][1]}</span>
        {p.late && p.status !== "late" && <small>after its deadline</small>}
        {p.stays_wrong && p.status !== "incomplete" && <small>some of it stays wrong</small>}</td>
      <td className="message">{p.message} {p.status !== "clean" && <button className="small" onClick={() => void copy(p)}>
        {copied === p.name ? "Copied" : copied === `!${p.name}` ? "Select the text to copy it" : "Copy message"}</button>}</td>
    </tr>)}</tbody></table></div>;
}

function DrillView({ d, total }: { d: Drill; total: number }) {
  const f = d.failed;
  return <div className="drill" role="status">
    <p><strong>{f.model}</strong> stopped on {day(f.at)} at {clock(f.at)}: {f.reason}.{" "}
      {f.deleted_before_failure > 0
        ? <>It had already deleted {f.deleted_before_failure.toLocaleString("en-US")} of {f.rows_before.toLocaleString("en-US")} rows. The transaction rolled back and
          the table holds {f.rows_after.toLocaleString("en-US")} rows again.</>
        : <>It had not replaced anything yet, and the table still holds {f.rows_after.toLocaleString("en-US")} rows.</>}</p>
    {d.resumed
      ? <p className={`verdict ${d.surprises ? "bad" : d.wrong ? "part" : "ok"}`}>{d.surprises ? `✕ After the resume ${d.surprises} rows are wrong that the plan did not announce.`
        : d.wrong ? `! Resumed. ${d.wrong} rows stay wrong, all in tables and days that the plan marks "stays wrong".`
          : `✓ Resumed from this job, not from the start. All ${total} tables are done and equal a clean build.`}</p>
      : <p>{d.done.length} of {total} tables are repaired. {d.wrong.toLocaleString("en-US")} rows are still wrong, so these products may not go out yet:</p>}
    <ul className="ships">{d.products.map((p) => <li key={p.label} className={p.ship ? "ok" : "bad"}>
      <b>{p.ship ? "✓ May go out" : "✕ Hold"}</b> {p.label}{p.waiting_for.length > 0 && <small> waits for {p.waiting_for.join(", ")}</small>}</li>)}</ul>
  </div>;
}

