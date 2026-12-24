import { useEffect, useMemo, useRef, useState } from "react";
import { ApiError, call } from "./api";
import { Chart } from "./Chart";
import { NumberField } from "./NumberField";
import type { Costs, DrillId, Facts, Files, FixId, Plan, Problem, ReviewReply, Start, State } from "./types";
import { dollars, full, holds, price, sameSet, withoutFirmware } from "./view";

type Work = { files: Files; facts: Facts; costs: Costs; fixes: FixId[] };
type Saved = { program: string; work: Record<string, Work> };

const STORE = "field-outage-design-review/1";
const DRILLS: Record<DrillId, string> = { NORMAL_DAY: "Normal day", CLOUD_UNREACHABLE: "Cloud unreachable", DATABASE_DOWN: "Database down" };
const STATE_TEXT: Record<State, string> = { OK: "✓ Holds", WATCH: "! Strained", FAILS: "✕ Breaks" };
const TEAM = { FIRMWARE: "Firmware", CLOUD: "Cloud", BACKEND: "Backend" };
const FILES: { key: keyof Files; name: string }[] = [
  { key: "firmware", name: "device.h" }, { key: "terraform", name: "ingest.tf" }, { key: "sql", name: "readings.sql" },
];

function fresh(start: Start): Saved {
  return {
    program: start.samples[0].id,
    work: Object.fromEntries(start.samples.map((s) => [s.id, { files: s.files, facts: s.facts, costs: start.costs, fixes: [] }])),
  };
}

function restore(start: Start): Saved {
  const clean = fresh(start);
  try {
    const old = JSON.parse(localStorage.getItem(STORE) ?? "null") as Saved | null;
    if (!old || !clean.work[old.program]) return clean;
    for (const id of Object.keys(clean.work)) {
      const w = old.work[id];
      if (!w?.files || !w.facts || !w.costs?.fixes || !Array.isArray(w.fixes)) return clean;
      if (start.fixes.some((f) => !w.costs.fixes[f.id])) return clean;
    }
    return old;
  } catch {
    return clean;
  }
}

export function App() {
  const [start, setStart] = useState<Start | null>(null);
  const [saved, setSaved] = useState<Saved | null>(null);
  const [problem, setProblem] = useState<Problem | null>(null);
  const [resets, setResets] = useState(0);
  const load = () => call<Start>("/api/start").then((s) => { setStart(s); setSaved(restore(s)); setProblem(null); })
    .catch((e) => setProblem(e instanceof ApiError ? e.problem : { error: String(e) }));
  useEffect(() => { void load(); }, []);
  useEffect(() => {
    try {
      if (saved) localStorage.setItem(STORE, JSON.stringify(saved));
    } catch { /* A browser without storage still gets the whole review, only not after a reload. */ }
  }, [saved]);

  if (!start || !saved) {
    return <main>{problem ? <p className="error" role="alert">{problem.error} <button onClick={load}>Try again</button></p> : <p>Loading the review…</p>}</main>;
  }
  const work = saved.work[saved.program];
  return (
    <main>
      <header>
        <h1>Field outage design review</h1>
        <button onClick={() => { setSaved(fresh(start)); setResets(resets + 1); }}>Reset sample data</button>
        <p>For the lead who signs off a connected product before launch. The pilot worked. This replays an outage at launch size
          on the device settings, Terraform and SQL, and shows what loses readings and the cheapest fixes.</p>
      </header>
      <nav aria-label="Client programs">
        {start.samples.map((s) => (
          <button key={s.id} aria-pressed={s.id === saved.program} onClick={() => setSaved({ ...saved, program: s.id })}>
            <b>{s.name}</b><small>{s.product}</small>
          </button>
        ))}
      </nav>
      <Desk key={`${saved.program} ${resets}`} start={start} name={start.samples.find((s) => s.id === saved.program)!.name} work={work}
        change={(w) => setSaved((old) => old && { ...old, work: { ...old.work, [old.program]: { ...old.work[old.program], ...w } } })} />
      <footer>Programs, fleets and costs are invented. Your files are read for each review and not stored on the server.</footer>
    </main>
  );
}

function Desk({ start, name, work, change }: { start: Start; name: string; work: Work; change: (w: Partial<Work>) => void }) {
  const { files, facts, costs, fixes } = work;
  const [reply, setReply] = useState<ReviewReply | null>(null);
  const [problem, setProblem] = useState<ApiError | null>(null);
  const [again, setAgain] = useState(0);
  const [trouble, setTrouble] = useState<string | null>(null);
  const [busy, setBusy] = useState(true);
  const [plan, setPlan] = useState<Plan | null>(null);
  const [planning, setPlanning] = useState(false);
  const [drill, setDrill] = useState<DrillId>("CLOUD_UNREACHABLE");
  const [tab, setTab] = useState<keyof Files | "patch">("firmware");
  const [noRecord, setNoRecord] = useState<string | null>(null);
  const planCall = useRef<AbortController | null>(null);

  const text = (e: unknown) => e instanceof ApiError ? e.problem.error : String(e);

  useEffect(() => {
    const abort = new AbortController();
    setBusy(true);
    const wait = setTimeout(() => {
      call<ReviewReply>("/api/review", { files, facts, fixes }, abort.signal)
        .then((r) => { setReply(r); setProblem(null); setBusy(false); })
        .catch((e) => { if (!abort.signal.aborted) { setProblem(e instanceof ApiError ? e : new ApiError({ error: String(e) })); setBusy(false); } });
    }, reply ? 350 : 0);
    return () => { clearTimeout(wait); abort.abort(); };
  }, [files, facts, fixes, again]);

  // Advice for other inputs is no advice.
  useEffect(() => {
    setPlan(null);
    setTrouble(null);
    return () => planCall.current?.abort();
  }, [files, facts, costs]);

  const find = async () => {
    planCall.current?.abort();
    const abort = (planCall.current = new AbortController());
    setPlanning(true);
    setTrouble(null);
    try {
      const p = await call<Plan>("/api/plan", { files, facts, costs }, abort.signal);
      if (abort.signal.aborted) return;
      setPlan(p);
      if (p.status === "FOUND") change({ fixes: p.steps.map((s) => s.fix) });
      if (p.status === "ALREADY_READY") change({ fixes: [] });
    } catch (e) {
      if (!abort.signal.aborted) setTrouble(text(e));
    } finally {
      if (planCall.current === abort) setPlanning(false);
    }
  };

  const download = async () => {
    setNoRecord(null);
    try {
      const { markdown } = await call<{ markdown: string }>("/api/record", { program: name, files, facts, costs, fixes });
      const url = URL.createObjectURL(new Blob([markdown], { type: "text/markdown" }));
      Object.assign(document.createElement("a"), { href: url, download: "launch-design.md" }).click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (e) {
      setNoRecord(text(e));
    }
  };

  const fact = (key: keyof Facts) => ({
    whole: true,
    value: facts[key] as number,
    onChange: (v: number) => change({ facts: { ...facts, [key]: v } }),
  });
  const freeze = (firmwareFrozen: boolean) =>
    change({ facts: { ...facts, firmwareFrozen }, fixes: firmwareFrozen ? withoutFirmware(fixes, start.fixes) : fixes });

  const total = useMemo(() => price(fixes, costs), [fixes, costs]);
  const planned = plan?.status === "FOUND" && sameSet(fixes, plan.steps.map((s) => s.fix)) ? plan : null;
  const title = (id: FixId) => start.fixes.find((f) => f.id === id)!.title;
  const review = reply?.review;
  const chosen = <>{fixes.length} {fixes.length === 1 ? "fix" : "fixes"} chosen: <b>{full(total.days)} {total.days === 1 ? "day" : "days"}</b>, {dollars(total.monthly)} a month, <b>{dollars(total.firstYear)}</b> in the first year</>;
  const planNote = (
        <div aria-live="polite">
          {trouble && <p className="note bad">{trouble}</p>}
          {plan?.status === "FOUND" && <p className="note">Tried {full(plan.tried)} sets in order of cost. This is the first that passes.</p>}
          {plan?.status === "ALREADY_READY" && <p className="note">The design passes as it is. Nothing to buy.</p>}
          {plan?.status === "OUT_OF_TIME" && <p className="note">Stopped after {full(plan.tried)} sets without an answer. Choose fixes by hand, or make the outage or the fleet smaller.</p>}
          {plan?.status === "NONE" && (
            <div className="note bad">
              <p><b>No set of the allowed fixes keeps this promise.</b> With all of them: {plan.stillFails}.</p>
              {plan.promise ? <>
                <p>The longest cloud outage this product can promise to survive is <b>{plan.promise.unreachableMin} minutes</b>,
                  for {dollars(plan.promise.firstYear)} in the first year: {plan.promise.fixes.map(title).join(", ").toLowerCase() || "no fix needed"}.</p>
                <button onClick={() => { const p = plan.promise!; change({ facts: { ...facts, unreachableMin: p.unreachableMin }, fixes: p.fixes }); }}>
                  Promise {plan.promise.unreachableMin} minutes instead</button>
              </> : <p>{plan.promiseCutShort ? "The search for a shorter outage ran out of time. Try a smaller fleet or a shorter outage."
                : "A shorter cloud outage does not help either. Look at the database outage, the catch-up time or the fleet."}</p>}
            </div>
          )}
        </div>
  );
  const outcome = review?.drills.find((d) => d.result.drill === drill);

  return (
    <>
      <p className="lead">What the launch must survive</p>
      <section className="promise" aria-label="What the launch must survive">
        <NumberField label="Launch fleet" unit="devices" {...fact("launchFleet")} />
        <NumberField label="Cloud unreachable" unit="min" {...fact("unreachableMin")} />
        <NumberField label="Database down" unit="min" {...fact("databaseDownMin")} />
        <NumberField label="Caught up within" unit="min" {...fact("catchUpMin")} />
        <label className="check"><input type="checkbox" checked={facts.firmwareFrozen} onChange={(e) => freeze(e.target.checked)} />
          Firmware is frozen</label>
      </section>

      {problem && (
        <p className="error" role="alert">
          {problem.problem.file && <b>{problem.problem.file}, line {problem.problem.line}: </b>}{problem.problem.error}
          {review && " Below is the last review that worked."}
          {problem.status !== 422 && <> <button onClick={() => setAgain(again + 1)}>Try again</button></>}
        </p>
      )}

      {!review && !problem && <p>Running the drills…</p>}
      {review && (
        <div className={busy || problem ? "stale" : ""} aria-busy={busy}>
          <section className={`verdict ${review.ready ? "good" : "bad"}`} aria-live="polite">
            <h2>{review.ready ? "✓" : "✕"} {review.headline}</h2>
            <p>{review.summary}</p>
            <div className="row">
              <button className="primary" onClick={find} disabled={planning || !!problem}>{planning ? "Trying sets of fixes…" : "Find the cheapest fixes that pass"}</button>
              {fixes.length > 0 && <span>{chosen}. <a href="#fixes">See the fixes</a></span>}
            </div>
            {planNote}
          </section>

          <h2>The path of a reading, from device to table</h2>
          <ol className="path">
            {review.path.map((s) => (
              <li key={s.id} className={s.state.toLowerCase()}>
                <h3>{s.title}</h3>
                <strong>{STATE_TEXT[s.state]}</strong>
                <p><small>Design</small>{s.has}</p>
                <p className="needs"><small>Has to handle</small>{s.needs}</p>
                <code>{s.where}</code>
              </li>
            ))}
          </ol>
        </div>
      )}

      <section id="fixes">
        <h2>What to change</h2>
        <div className="row">
          <span>{fixes.length === 0 ? "No fix chosen. Tick one to see what it moves." : <>{chosen}.</>}</span>
          <NumberField label="Day rate, $" value={costs.dayRate} onChange={(dayRate) => change({ costs: { ...costs, dayRate } })} />
        </div>
        <div className="scroll">
          <table className="fixes">
            <thead><tr><th>Fix</th><th>Team</th><th>Days</th><th>$/month</th><th>What it does here</th></tr></thead>
            <tbody>
              {start.fixes.map((f) => {
                const step = planned?.steps.find((s) => s.fix === f.id);
                const done = reply?.applied.find((a) => a.fix === f.id);
                const frozen = facts.firmwareFrozen && f.team === "FIRMWARE";
                const offer = frozen ? undefined : reply?.available.find((a) => a.fix === f.id);
                const on = fixes.includes(f.id);
                const cost = (key: "days" | "monthly") => (v: number) =>
                  change({ costs: { ...costs, fixes: { ...costs.fixes, [f.id]: { ...costs.fixes[f.id], [key]: v } } } });
                return (
                  <tr key={f.id} className={on ? "on" : ""}>
                    <td><label className="check"><input type="checkbox" checked={on} disabled={!on && !offer}
                      onChange={() => change({ fixes: on ? fixes.filter((x) => x !== f.id) : [...fixes, f.id] })} />{f.title}</label></td>
                    <td className="team">{TEAM[f.team]}</td>
                    <td data-label="Days"><NumberField hideLabel label={`Days: ${f.title}`} value={costs.fixes[f.id].days} onChange={cost("days")} /></td>
                    <td data-label="$/month"><NumberField hideLabel label={`Monthly cost: ${f.title}`} value={costs.fixes[f.id].monthly} onChange={cost("monthly")} /></td>
                    <td className="does">{on && done ? <>{done.change}.{step && <small>Without it: {step.without}</small>}</>
                      : <span className="quiet">{frozen ? "Not possible: the firmware is frozen" : on ? "Changes nothing here" : offer ? `${offer.change}.` : "Already in the design, or not possible in these files"}</span>}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>

      {review && (
        <section className={busy || problem ? "stale" : ""}>
          <h2>Three drills at launch size</h2>
          <div className="tabs" role="tablist" aria-label="Drills">
            {review.drills.map((d) => (
              <button key={d.result.drill} role="tab" aria-selected={d.result.drill === drill} onClick={() => setDrill(d.result.drill)}>
                {d.passes ? "✓" : "✕"} {DRILLS[d.result.drill]}
              </button>
            ))}
          </div>
          {outcome && (
            <div className="panel">
              <p><b>{outcome.text}</b> <span className="quiet">{holds(outcome.holdsUpTo)}.</span></p>
              <Chart outcome={outcome} />
            </div>
          )}
        </section>
      )}

      {review && review.findings.length > 0 && (
        <section>
          <h2>{review.ready ? "Open points" : "What breaks, and where"}</h2>
          <ul className="findings">
            {review.findings.map((x) => (
              <li key={x.title} className={x.blocks ? "blocks" : ""}>
                <b>{x.blocks ? "✕ Blocks the launch" : "! Worth a look"}: {x.title}</b> <code>{x.where}</code>
                <p>{x.detail}</p>
              </li>
            ))}
          </ul>
        </section>
      )}

      <section>
        <h2>The files under review</h2>
        <p className="quiet">Edit them or paste your own. The review follows. Fixes are not written into these files: they are in the patch.</p>
        <div className="tabs" role="tablist" aria-label="Files">
          {FILES.map((f) => <button key={f.key} role="tab" aria-selected={tab === f.key} onClick={() => setTab(f.key)}>{f.name}</button>)}
          <button role="tab" aria-selected={tab === "patch"} onClick={() => setTab("patch")}>Patch{reply?.applied.length ? ` (${reply.applied.length} ${reply.applied.length === 1 ? "fix" : "fixes"})` : ""}</button>
        </div>
        {tab === "patch"
          ? <pre className="diff" tabIndex={0}>{reply?.diff
            ? reply.diff.split("\n").map((l, i) => <span key={i} className={l.startsWith("+") ? "add" : l.startsWith("-") ? "del" : ""}>{l + "\n"}</span>)
            : "Choose a fix to see the change to the files."}</pre>
          : <textarea spellCheck={false} aria-label={FILES.find((f) => f.key === tab)!.name} value={files[tab]} rows={18}
            onChange={(e) => change({ files: { ...files, [tab]: e.target.value } })} />}
        <div className="row">
          <button onClick={download} disabled={!review || !!problem}>Download decision record</button>
          <span className="quiet">Markdown with the promise, the changes, the cost, the drills, the open points and the patch.</span>
        </div>
        {noRecord && <p className="error" role="alert">{noRecord}</p>}
        <details>
          <summary>Pilot and load test numbers</summary>
          <div className="promise">
            <NumberField label="Pilot fleet" unit="devices" {...fact("pilotFleet")} />
            <NumberField label="Connections used by others" {...fact("otherConnections")} />
            <NumberField label="Fixed time per batch" unit="ms" {...fact("batchFixedMs")} />
            <NumberField label="Time per row, one by one" unit="ms" {...fact("rowMs")} whole={false} />
            <NumberField label="Time per row, bulk" unit="ms" {...fact("bulkRowMs")} whole={false} />
            <NumberField label="Rows per second, one by one" {...fact("rowsPerSec")} />
            <NumberField label="Rows per second, bulk" {...fact("bulkRowsPerSec")} />
            <label className="field"><span>Load test ran on</span>
              <input value={facts.loadTestClass} onChange={(e) => change({ facts: { ...facts, loadTestClass: e.target.value } })} /></label>
          </div>
        </details>
        {review && review.defaults.length > 0 && (
          <details>
            <summary>AWS defaults used where the files are silent ({review.defaults.length})</summary>
            <ul>{review.defaults.map((d) => <li key={d}>{d}</li>)}</ul>
          </details>
        )}
      </section>
    </>
  );
}
