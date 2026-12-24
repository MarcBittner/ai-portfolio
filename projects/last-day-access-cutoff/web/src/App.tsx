import { useMemo, useState } from "react";
import { changesWorthMaking } from "./engine/changes";
import { cell } from "./engine/csv";
import { checklistFinishes, closesAt } from "./engine/model";
import { makePlan } from "./engine/planner";
import { checkLog, readLog, STATE, type LogRow } from "./engine/proof";
import { complete, fail, reopen, start } from "./engine/run";
import { runbook, validAccount } from "./engine/runbook";
import { SAMPLES } from "./engine/sample";
import { headline, lossText, message, openLate, why } from "./engine/text";
import { clock, nextFriday, parseLocal, span } from "./engine/time";
import type { Run, Way } from "./engine/types";
import { Editor } from "./Editor";
import { download } from "./files";
import { OwnList } from "./OwnList";
import { Proof } from "./Proof";
import { Steps } from "./Steps";
import { Ways } from "./Ways";

const NOTICE: [number, string][] = [[0, "None: access stops now"], [30, "30 minutes"], [120, "2 hours"], [2880, "2 days or more"]];
const TARGET = [15, 30, 60, 240, 1440];
type View = "checklist" | "plan";

const initial = () => ({
  sample: SAMPLES[0].id, ways: SAMPLES[0].ways, notice: SAMPLES[0].notice, target: 60, leavesAt: nextFriday(new Date()),
  view: "checklist" as View, runs: [] as Run[], editing: null as string | null, log: "", account: "leaver@example.com", copied: false,
});

export function App() {
  const [s, setS] = useState(initial);
  const [resets, setResets] = useState(0);
  const put = (p: Partial<typeof s>) => setS((old) => ({ ...old, copied: false, ...p }));

  const leaves = parseLocal(s.leavesAt) ?? parseLocal(initial().leavesAt)!;
  const run = s.runs[s.runs.length - 1] ?? null;
  const plan = useMemo(() => makePlan(s.ways, s.target, s.notice, run ?? undefined), [s.ways, s.target, s.notice, run]);
  const changes = useMemo(() => changesWorthMaking(s.ways, s.target, s.notice), [s.ways, s.target, s.notice]);
  const ticked = useMemo(() => checklistFinishes(s.ways), [s.ways]);

  const onPlan = s.view === "plan";
  const finishes = onPlan ? plan.finishes : ticked;
  const forced = onPlan ? (run?.forced ?? []) : [];
  const late = openLate(s.ways, ticked, [], s.target);
  const endless = late.filter((w) => closesAt(w, s.ways, ticked) === Infinity);
  const biggest = [...late].sort((a, b) => b.records - a.records)[0];
  const checked = useMemo(() => {
    const rows = run && s.log.trim() ? readLog(s.log, leaves).rows : [];
    return rows.length ? checkLog(s.ways, run!.done, run!.forced, rows) : null;
  }, [s.ways, s.log, run, leaves]);
  const contradicted = [
    ...(checked?.verdicts.filter((v) => v.state === "used-after").map((v) => s.ways.find((w) => w.id === v.wayId)!.name) ?? []),
    ...(checked?.unlisted.map((r) => `${r.way} (not on the list)`) ?? []),
  ];
  const head = contradicted.length
    ? { good: false, title: "The log disagrees: someone still got in after the cut-off.", detail: `Still in use: ${contradicted.join(", ")}. Go to the log check below.` }
    : headline(plan, s.target, leaves, !!run && plan.steps.length === 0 && plan.lastClose <= run.now);
  const checklistEnd = Math.max(0, ...Object.values(ticked));
  const broken = s.ways.filter((w) => w.id in ticked && w.handover?.by === "it");
  const editing = s.ways.find((w) => w.id === s.editing);
  const push = (r: Run) => put({ runs: [...s.runs, r] });
  const note = message(s.ways, plan, run, s.target, leaves, contradicted);

  const rest = () => {
    let r = run!;
    for (let i = 0; i < 100; i++) {
      const p = makePlan(s.ways, s.target, s.notice, r);
      if (!p.steps.length) break;
      r = complete(r, p.steps[0], p);
    }
    push(r);
  };
  const addWay = (row: LogRow, end: number) => {
    const way: Way = {
      id: `added-${s.ways.length}-${row.way}`, name: row.way, kind: "app", records: 1, signIn: "password", removal: "none", removalMinutes: 0,
      sessionMinutes: null, handsOn: 10, closesWith: null, onlineIn: null, handover: null, tool: "manual",
      step: `Find who runs ${row.way}, remove the user and count the members it shows`, later: "", onChecklist: false,
    };
    put({ ways: [...s.ways, way], runs: [...s.runs, { ...run!, now: Math.max(run!.now, Math.ceil(end)) }] });
  };
  const record = (log = new Map(checked?.verdicts.map((v) => [v.wayId, STATE[v.state]]))) => [
    ["way", "members", "open_until", "how", "planned_or_done", "log_says"].join(","),
    ...s.ways.map((w) => {
      const at = closesAt(w, s.ways, plan.finishes, forced);
      return [w.name, w.records, at === Infinity ? "not known" : clock(leaves, at), why(w, s.ways, plan.finishes, forced, leaves),
        run && closesAt(w, s.ways, run.done, forced) <= run.now ? "done" : "planned", log.get(w.id) ?? "not checked"].map(cell).join(",");
    }),
    "", cell(note),
  ].join("\n");

  return (
    <main>
      <header>
        <div>
          <h1>Last day access cut-off</h1>
          <p>Someone leaves. The account is blocked and the checklist is ticked. Which ways into member records are still open?</p>
        </div>
        <button className="plain" onClick={() => { setS(initial()); setResets(resets + 1); }}>Reset sample data</button>
      </header>

      <div className="inputs">
        <label>Who leaves
          <select value={s.sample} onChange={(e) => {
            const x = SAMPLES.find((y) => y.id === e.target.value)!;
            put({ sample: x.id, ways: x.ways, notice: x.notice, runs: [], log: "", editing: null });
          }}>
            {SAMPLES.map((x) => <option key={x.id} value={x.id}>{x.label}</option>)}
            {s.sample === "own" && <option value="own">Your own list</option>}
          </select>
        </label>
        <label>Leaves at
          <input type="datetime-local" value={s.leavesAt} onChange={(e) => { if (parseLocal(e.target.value) !== null) put({ leavesAt: e.target.value, log: "" }); }} />
        </label>
        <label>Time to hand over before that
          <select value={s.notice} onChange={(e) => put({ notice: +e.target.value, runs: [], log: "" })}>
            {NOTICE.map(([m, label]) => <option key={m} value={m}>{label}</option>)}
          </select>
        </label>
        <label>Member records closed within
          <select value={s.target} onChange={(e) => put({ target: +e.target.value })}>
            {TARGET.map((m) => <option key={m} value={m}>{span(m)}</option>)}
          </select>
        </label>
      </div>

      <div className="tabs" role="group" aria-label="View">
        <button aria-pressed={!onPlan} onClick={() => put({ view: "checklist" })}>Today's checklist</button>
        <button aria-pressed={onPlan} onClick={() => put({ view: "plan" })}>Cut-off plan</button>
      </div>

      {onPlan ? (
        <section className={`answer ${head.good ? "good" : "bad"}`} aria-live="polite">
          <h2>{head.title}</h2>
          <p>{head.detail} {plan.handsOnMinutes > 0 ? `${span(plan.handsOnMinutes)} of work for one person${run ? " left" : ""}.` : "Every step is done."}
            {plan.unknown.length > 0 && ` ${plan.unknown.map((id) => s.ways.find((w) => w.id === id)!.name).join(", ")}: nobody can say when. Treat it as lost until it reports back.`}</p>
        </section>
      ) : (
        <section className={`answer ${late.length ? "bad" : "good"}`} aria-live="polite">
          <h2>The checklist is done at {clock(leaves, checklistEnd)}. {late.length ? `${late.length} ${late.length === 1 ? "way" : "ways"} into member records ${late.length === 1 ? "stays" : "stay"} open.` : "Every way into member records closes in time."}</h2>
          {biggest && (
            <p>{endless.length} of them {endless.length === 1 ? "has" : "have"} no end date. The largest is {biggest.name}, with {biggest.records.toLocaleString("en-US")} members.</p>
          )}
        </section>
      )}

      <div className="split">
        <section className="panel wide">
          <Ways ways={s.ways} finishes={finishes} forced={forced} target={s.target} leaves={leaves}
            editing={s.editing} onEdit={(id) => put({ editing: s.editing === id ? null : id })} />
          <p className="legend"><i className="limit-key" /> your limit, {clock(leaves, s.target)}. Worst case: the last session was opened just before the block.</p>
          {editing && (
            <Editor key={editing.id} way={editing} ways={s.ways} onClose={() => put({ editing: null })}
              onSave={(w) => put({ ways: s.ways.map((x) => (x.id === w.id ? w : x)), editing: null, runs: [], log: "" })}
              onRemove={() => put({ ways: s.ways.filter((x) => x.id !== editing.id).map((x) => (x.closesWith === editing.id ? { ...x, closesWith: null } : x)),
                editing: null, runs: [], log: "" })} />
          )}
        </section>

        <section className="panel">
          {onPlan ? (
            <Steps ways={s.ways} plan={plan} run={run} target={s.target} leaves={leaves}
              onStart={() => push(start(plan))} onDone={(x) => push(complete(run!, x, plan))} onFail={(x) => push(fail(run!, x))}
              onRest={rest} onUndo={() => put({ runs: s.runs.slice(0, -1) })} canUndo={s.runs.length > 0} />
          ) : (
            <>
              <h3>On the checklist today</h3>
              <ol className="steps">
                {s.ways.filter((w) => w.id in ticked).sort((a, b) => ticked[a.id] - ticked[b.id]).map((w) => (
                  <li key={w.id}><time>{clock(leaves, ticked[w.id] - w.handsOn!)}</time><div><b>{w.step}</b><small>{w.name}</small></div></li>
                ))}
              </ol>
              {broken.length > 0 && <ul className="losses">{broken.map((w) => <li key={w.id}>{lossText({ text: w.handover!.ifMissed, from: null, to: null }, leaves)}</li>)}</ul>}
              <h3>Not on it, and still open at {clock(leaves, s.target)}</h3>
              {late.length ? <ul className="missing">{late.map((w) => <li key={w.id}>{w.name}</li>)}</ul> : <p>Nothing.</p>}
              <button onClick={() => put({ view: "plan" })}>Build the cut-off plan</button>
            </>
          )}
        </section>
      </div>

      {onPlan && run && (
        <Proof ways={s.ways} run={run} leaves={leaves} finished={plan.steps.length === 0} log={s.log} setLog={(log) => put({ log })}
          onReopen={(w, at, end) => put({ runs: [...s.runs, reopen(run, w, at, end)], log: "" })}
          onAdd={(r, end) => { addWay(r, end); put({ log: "" }); }} />
      )}

      {onPlan && (
        <section className="panel">
          <h2>Tell the security lead</h2>
          <textarea aria-label="Message for the security lead" readOnly rows={Math.min(14, note.split("\n").length + 1)} value={note} />
          <div className="row">
            <button className="plain" onClick={() => navigator.clipboard.writeText(note).then(() => put({ copied: true }), () => undefined)}>{s.copied ? "Copied" : "Copy the message"}</button>
            <button className="plain" onClick={() => download("access-cut-off-record.csv", record())}>Download the record (CSV)</button>
          </div>
          <div className="row">
            <label>Account to close
              <input value={s.account} onChange={(e) => put({ account: e.target.value })} />
            </label>
            <button className="plain" disabled={!validAccount(s.account) || !plan.steps.length} onClick={() => download("cut-off.ps1", runbook(s.ways, plan, leaves, s.account))}>Download the PowerShell runbook</button>
          </div>
          {!validAccount(s.account) && <p role="alert">Write the account as an address, like name@example.com.</p>}
        </section>
      )}

      {changes.length > 0 && (
        <section className="panel">
          <h2>What to change before the next one leaves</h2>
          <p>Each setting is tried on this list and the plan is made again. Less work is not always less risk: automatic removal can be slower than your own hands.</p>
          <div className="scroll">
            <table className="changes">
              <thead><tr><th scope="col">Change</th><th scope="col" className="num">Work saved per leaver</th><th scope="col" className="num">Members × hours open</th></tr></thead>
              <tbody>
                {changes.map((c) => {
                  const d = Math.round(c.recordHours);
                  return (
                    <tr key={c.wayId}>
                      <td>{c.text}</td><td className="num">{span(c.minutesSaved)}</td>
                      <td className={`num ${d > 0 ? "worse" : ""}`}>{d === 0 ? "same" : `${Math.abs(d).toLocaleString("en-US")} ${d > 0 ? "more" : "fewer"}`}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </section>
      )}

      <OwnList key={resets} ways={s.ways} onUse={(ways) => put({ sample: "own", ways, runs: [], log: "", editing: null })} />
      <footer>All people, apps and numbers are invented. Times for real products differ: check yours and edit the rows.</footer>
    </main>
  );
}
