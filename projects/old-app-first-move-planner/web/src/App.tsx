import { useMemo, useRef, useState } from "react";
import TableMap from "./TableMap";
import Steps from "./Steps";
import { cuts, keyOf, knots, safeFollowers, tablesOf } from "./knots";
import { readLog, type Endpoint } from "./log";
import { TEAM, order, type Team } from "./plan";
import { GUARDED, PROPOSAL, TICKETS, sampleLog } from "./sample";
import { listed, nextMove, plural, verdict, workOrder } from "./work";

interface State { endpoints: Endpoint[]; follows: string[]; decided: string[]; chosen: string[]; guard: string[]; tickets: Record<string, number>; team: Team; source: string }
const KEPT = "first-move";
const MAX_FILE = 60_000_000;

function sample(): State {
  return { endpoints: readLog(sampleLog()).endpoints, follows: [], decided: [], chosen: PROPOSAL, guard: GUARDED, tickets: TICKETS, team: TEAM, source: "One invented day of a telehealth app" };
}
function start(): State {
  try {
    const s = JSON.parse(sessionStorage.getItem(KEPT) ?? "null") as State | null;
    if (s && Array.isArray(s.endpoints) && Array.isArray(s.follows) && Array.isArray(s.decided) && Array.isArray(s.chosen) && Array.isArray(s.guard) && s.tickets && s.team
      && Object.keys(TEAM).every((k) => Number.isFinite(s.team[k as keyof Team]))) { order(s.endpoints, new Set(s.follows), knots(s.endpoints, new Set(s.follows)), new Map(), new Set(), s.team); return s; }
  } catch { /* damaged or from another version: open the sample */ }
  return sample();
}

export default function App() {
  const [s, setS] = useState<State>(start);
  const [past, setPast] = useState<State[]>([]);
  const [own, setOwn] = useState(false);
  const [text, setText] = useState("");
  const [problem, setProblem] = useState("");
  const [note, setNote] = useState("");
  const [stepAt, setStepAt] = useState<number | null>(null);
  const [copied, setCopied] = useState("");
  const ties = useRef<HTMLElement>(null), orders = useRef<HTMLElement>(null), plan = useRef<HTMLElement>(null);

  const keep = (next: State) => { setS(next); setCopied(""); try { sessionStorage.setItem(KEPT, JSON.stringify(next)); } catch { /* the page works without it */ } };
  const update = (part: Partial<State>, say = "") => { setPast((p) => [...p.slice(-29), s]); keep({ ...s, ...part }); setNote(say); };
  const go = (r: React.RefObject<HTMLElement>) => setTimeout(() => r.current?.scrollIntoView({ behavior: "smooth", block: "start" }), 40);

  const follows = useMemo(() => new Set([...s.follows, ...s.decided]), [s.follows, s.decided]);
  const guard = useMemo(() => new Set(s.guard), [s.guard]);
  const safe = useMemo(() => safeFollowers(s.endpoints), [s.endpoints]);
  const groups = useMemo(() => knots(s.endpoints, follows), [s.endpoints, follows]);
  const best = useMemo(() => order(s.endpoints, follows, groups, new Map(Object.entries(s.tickets)), guard, s.team), [s.endpoints, follows, groups, s.tickets, guard, s.team]);
  const options = useMemo(() => cuts(s.endpoints, follows), [s.endpoints, follows]);
  const v = useMemo(() => verdict(s.endpoints, follows, new Set(s.chosen)), [s.endpoints, follows, s.chosen]);
  const waiting = safe.filter((f) => !follows.has(keyOf(f.endpoint, f.table)));
  const deadline = s.team.contractEnd;
  const all = s.endpoints.filter((e) => e.txs.length).reduce((n, e) => n + (s.tickets[e.id] ?? 0), 0);
  const out = Math.round(best.steps.filter((x) => x.done <= deadline).reduce((n, x) => n + x.tickets, 0));
  const step = stepAt === null ? null : best.steps[stepAt];
  const order1 = step ? workOrder(s.endpoints, follows, guard, step, stepAt! + 1, new Set(s.decided)) : "";

  const untie = () => { update({ follows: [...new Set([...s.follows, ...safe.map((f) => keyOf(f.endpoint, f.table))])] }, `${plural(waiting.length, "write")} may now arrive a moment later. The groups and the plan are worked out again.`); };
  const reset = () => { setPast([]); setStepAt(null); setOwn(false); setText(""); setNote(""); setProblem(""); keep(sample()); window.scrollTo({ top: 0 }); };
  const load = (log: string, name: string) => {
    const read = readLog(log);
    if (!read.endpoints.some((e) => e.txs.length)) {
      setProblem(read.lines === 0 ? "There is no text in it."
        : `No request with a database change was found in ${plural(read.lines, "line")}. The log needs the SQL lines: set config.log_level to :debug for a while.${read.unplaced ? ` ${plural(read.unplaced, "statement")} had no request around ${read.unplaced === 1 ? "it" : "them"}.` : ""}`);
      return;
    }
    setProblem(""); setOwn(false); setText(""); setStepAt(null);
    update({ endpoints: read.endpoints, follows: [], decided: [], chosen: [], guard: [], tickets: Object.fromEntries(read.endpoints.filter((e) => e.txs.length).map((e) => [e.id, 1])), source: name },
      `${plural(read.requests, "request")} and ${plural(read.statements, "statement")} read. Each endpoint counts as one open ticket until you change it. Mark guarded tables below.`);
    window.scrollTo({ top: 0 });
  };

  // The harmless writes make a dull example: show one that stays torn without them, if there is one.
  const hard = verdict(s.endpoints, new Set([...follows, ...safe.map((f) => keyOf(f.endpoint, f.table))]), new Set(s.chosen)).split[0];
  const worst = v.split.length ? hard ?? v.split[0] : undefined;
  const next = nextMove(v, waiting.length, options, groups, best.steps, s.chosen);
  const headline = v.empty ? (s.chosen.length ? "These endpoints only read. Pick one that changes something." : "Pick the endpoints you would move first.")
    : v.torn ? `Not as proposed. It would tear ${plural(v.torn, "transaction")} apart in this log.`
      : v.second ? `Almost. ${listed(v.secondList.map((x) => x.endpoint))} would still change the same tables from the old app.`
        : `Yes. ${s.chosen.length === 1 ? "This endpoint" : `These ${s.chosen.length} endpoints`} can leave first.`;
  const chosenWriters = s.chosen.filter((id) => s.endpoints.find((e) => e.id === id)?.txs.length);

  return (
    <main>
      <header className="bar">
        <strong className="brand">First move out of the old app</strong>
        <div className="btns">
          {past.length > 0 && <button onClick={() => { keep(past[past.length - 1]); setPast(past.slice(0, -1)); setNote("The last change is undone."); }}>Undo</button>}
          <button onClick={() => setOwn(!own)}>{own ? "Close" : "Use your own Rails log"}</button>
          <button onClick={reset}>Reset sample data</button>
        </div>
      </header>
      <h1>Which part of the old Rails app can leave first?</h1>
      <p className="lead">
        For an engineering lead who replaces a Rails app piece by piece, with contractors who leave after week {deadline}. This page reads a Rails log, finds the tables
        that change in the same transaction, and plans moves that do not tear one apart.
      </p>

      {own && (
        <section>
          <h2>Use your own Rails log</h2>
          <p>A production log with SQL lines, or a development log. It is read in this browser and not sent anywhere. Only endpoint names, table names and counts are kept, until you close the tab.</p>
          <label>Choose a log file<input type="file" onChange={async (e) => {
            const f = e.target.files?.[0];
            e.target.value = "";
            if (!f) return;
            if (f.size > MAX_FILE) return setProblem("The file is over 60 MB. Take one busy day, or cut it.");
            try { load(await f.text(), f.name); } catch { setProblem("The file could not be read. Choose it again."); }
          }} /></label>
          <label>Or paste lines<textarea rows={6} spellCheck={false} value={text} onChange={(e) => setText(e.target.value)} placeholder={'Started POST "/visits" for 10.0.0.4 at ...'} /></label>
          <div className="btns"><button className="main" disabled={!text.trim()} onClick={() => load(text, "Pasted log")}>Read these lines</button>
            <button onClick={() => { setText(sampleLog().split("\n").slice(0, 400).join("\n")); }}>Show me what a log looks like</button></div>
          {problem && <p className="error" role="alert">{problem}</p>}
        </section>
      )}

      <section className="answer">
        <div>
          <p className="kicker">The move on the table: {chosenWriters.length ? listed(chosenWriters) : "nothing yet"}</p>
          <h2>{headline}</h2>
          {worst && <p>{worst.endpoint} changes {listed([...worst.move, ...worst.stay])} together. After the move, one half can be saved and the other lost.</p>}
          {next.kind === "order" && <p>{next.step === 0 ? "The plan below starts with this group." : `The plan below moves ${best.steps[0].knot.tables.join(" + ")} first, because that frees more tickets over the whole plan.`}</p>}
          {next.kind === "unplanned" && <p>But the plan below does not start it: with these hours and dates it would not be finished.</p>}
          {!v.torn && v.second > 0 && <p>Two apps that write the same row overwrite each other.</p>}
          <div className="btns">
            {next.kind === "untie" && <button className="main" onClick={untie}>Untie the harmless writes ({waiting.length})</button>}
            {next.kind === "decide" && <button className="main" onClick={() => go(ties)}>See the decision that is left</button>}
            {next.kind === "take" && <button className="main" onClick={() => update({ chosen: [...s.chosen, ...next.endpoints] }, "Taken along. All endpoints that change these tables now move at the same time.")}>{next.endpoints.length === 1 ? "Take it along" : `Take ${next.endpoints.length} more endpoints along`}</button>}
            {next.kind === "order" && <button className="main" onClick={() => { setStepAt(next.step); go(orders); }}>Write the work order for step {next.step + 1}</button>}
          </div>
          {next.kind === "untie" && <p className="small">Such as {listed([...new Set(waiting.map((f) => f.cols.length ? `${f.table}.${f.cols[0]}` : `new rows in ${f.table}`))].slice(0, 2))}. They may arrive a moment later, so they need not hold tables together.</p>}
        </div>
        <dl>
          <div><dt>Groups of tables that must move as one</dt><dd>{groups.length}</dd></div>
          <div><dt>Largest group</dt><dd>{plural(groups[0]?.tables.length ?? 0, "table")}</dd></div>
          <div><dt>Open tickets out of the old app before the contractors leave</dt><dd>{out} <small>of {all}</small></dd></div>
        </dl>
      </section>
      {note && <p className="note" role="status">{note}</p>}

      <section>
        <h2>What changes together</h2>
        <p className="small">{s.source}: {plural(s.endpoints.reduce((n, e) => n + e.calls, 0), "request")}. Each colour is a group of tables that one transaction or another changes together, so it needs one owner.</p>
        <TableMap endpoints={s.endpoints} follows={follows} groups={groups} chosen={s.chosen} choose={(id) => update({ chosen: s.chosen.includes(id) ? s.chosen.filter((x) => x !== id) : [...s.chosen, id] })} />
      </section>

      <section ref={ties} className="anchor">
        <h2>What ties the groups together</h2>
        <div className="two">
          <div>
            <h3>Harmless: may arrive a moment later</h3>
            {safe.length === 0 && <p>None found in this log.</p>}
            <ul className="ties">{group(safe).map((g) => {
              const on = g.keys.every((k) => follows.has(k));
              return (
                <li key={g.name}><b>{g.table}</b> {g.why === "history" ? `from ${plural(g.keys.length, "endpoint")}: ${plural(g.count, "new row")}, never changed and never read back in the same request.`
                  : `from ${g.endpoint}: sets only ${listed(g.cols)}, ${g.cols.every((c) => /^(last|latest)_/.test(c)) ? "a time that the next event puts right" : "which can be worked out again"}.`}
                  <button onClick={() => update({ follows: on ? s.follows.filter((k) => !g.keys.includes(k)) : [...new Set([...s.follows, ...g.keys])] })}>{on ? "Tie it again" : "Untie"}</button></li>
              );
            })}</ul>
          </div>
          <div>
            <h3>Yours to decide: a single write that holds a group together</h3>
            {(waiting.length > 0 || (!options.length && !s.decided.length)) && <p>{waiting.length ? "Untie the harmless writes first. The real ties show up after that." : "No single write would split a group."}</p>}
            <ul className="ties">
              {s.decided.map((k) => { const [e, t] = k.split(" > "); return (
                <li key={k}><b>You decided:</b> {t} may lag behind {e}. The work order asks for a daily check.<button onClick={() => update({ decided: s.decided.filter((x) => x !== k) }, "The tie is back.")}>Take it back</button></li>); })}
              {(waiting.length ? [] : options).map((c) => (
                <li key={keyOf(c.endpoint, c.table)}>
                  <b>{c.endpoint}</b> changes {listed(c.with)} and sets {c.cols.length ? `${listed(c.cols)} in ${c.table}` : c.table} at once, {plural(c.count, "time")} in this log.
                  <span> If the second half may lag, the group splits into {c.parts.map((p) => p.join(" + ")).join(" and ")}. If it fails, {c.table} is out of date until somebody repairs it.</span>
                  <button className="main" onClick={() => { update({ decided: [...s.decided, keyOf(c.endpoint, c.table)] }, `Decided: ${c.table} may lag behind ${c.endpoint}. The plan is worked out again.`); go(plan); }}>Let {c.table} lag here</button>
                </li>))}
            </ul>
          </div>
        </div>
      </section>

      <section ref={plan} className="anchor">
        <h2>The order that frees most tickets</h2>
        <Steps best={best} team={s.team} groups={groups} open={(i) => { setStepAt(i); go(orders); }} />
      </section>

      <section ref={orders} className="anchor">
        <h2>The work order</h2>
        {!step ? <p>Press "Work order" on a step above. You get the endpoints, the transaction each one must keep, the events, and which of them a coding agent may draft.</p> : <>
          <div className="btns"><button className="main" onClick={() => navigator.clipboard ? navigator.clipboard.writeText(order1).then(() => setCopied("Copied"), () => setCopied("Select the text to copy it")) : setCopied("Select the text to copy it")}>{copied || "Copy the work order"}</button>
            <button onClick={() => setStepAt(null)}>Close it</button></div>
          <pre>{order1}</pre></>}
      </section>

      <section>
        <h2>What the plan counts on</h2>
        <div className="rules">
          <Num label="Contractor hours a week" k="contractor" team={s.team} save={(team) => update({ team })} max={2000} />
          <Num label="In-house hours a week" k="inHouse" team={s.team} save={(team) => update({ team })} max={2000} />
          <Num label="Contract ends after week" k="contractEnd" team={s.team} save={(team) => update({ team })} max={104} />
          <Num label="Weeks for the hand-over" k="handover" team={s.team} save={(team) => update({ team })} max={26} />
          <Num label="In-house share, guarded tables (%)" k="guardShare" team={s.team} save={(team) => update({ team })} max={100} percent />
          <Num label="In-house share, other tables (%)" k="ownShare" team={s.team} save={(team) => update({ team })} max={100} percent />
          <Num label="Weeks to plan ahead" k="horizon" team={s.team} save={(team) => update({ team })} max={156} />
          <Num label="Weeks to watch after a switch" k="watch" team={s.team} save={(team) => update({ team })} max={12} />
        </div>
        <details><summary>Hours for each piece of work</summary>
          <div className="rules">
            <Num label="An endpoint" k="base" team={s.team} save={(team) => update({ team })} max={400} />
            <Num label="Each table it changes" k="perWrite" team={s.team} save={(team) => update({ team })} max={400} />
            <Num label="Each table it only reads" k="perRead" team={s.team} save={(team) => update({ team })} max={400} />
            <Num label="A copy of a table for the other app" k="feed" team={s.team} save={(team) => update({ team })} max={400} />
            <Num label="A call to the other app" k="call" team={s.team} save={(team) => update({ team })} max={400} />
            <Num label="An event for the other app" k="event" team={s.team} save={(team) => update({ team })} max={400} />
          </div></details>
        <h3>Guarded tables</h3>
        <p className="small">Patient data, for example. A step that moves one takes the larger in-house share. A coding agent gets no endpoint that reads or changes one.</p>
        <div className="checks">{[...new Set([...tablesOf(s.endpoints), ...s.endpoints.flatMap((e) => e.reads.map((r) => r.table))])].sort().map((t) => (
          <label key={t}><input type="checkbox" checked={guard.has(t)} onChange={() => update({ guard: guard.has(t) ? s.guard.filter((x) => x !== t) : [...s.guard, t] })} />{t}</label>))}</div>
        <details><summary>Open tickets for each endpoint</summary>
          <div className="tickets">{s.endpoints.filter((e) => e.txs.length).map((e) => (
            <label key={e.id}><span>{e.id}<small>{e.failed} of {e.calls} failed</small></span>
              <input type="number" min={0} max={999} value={s.tickets[e.id] ?? 0} onChange={(x) => update({ tickets: { ...s.tickets, [e.id]: Math.min(999, Math.max(0, Math.round(Number(x.target.value) || 0))) } })} /></label>))}</div>
        </details>
      </section>
      <footer className="small">The sample log is invented. The page is worked out in your browser, and rules decide, no AI model. A log shows only what happened while it ran: endpoints nobody called that day are missing.</footer>
    </main>
  );
}

function group(safe: ReturnType<typeof safeFollowers>) {
  const out = new Map<string, { name: string; table: string; why: string; endpoint: string; cols: string[]; count: number; keys: string[] }>();
  for (const f of safe) {
    const name = f.why === "history" ? f.table : keyOf(f.endpoint, f.table);
    const g = out.get(name) ?? { name, table: f.table, why: f.why, endpoint: f.endpoint, cols: f.cols, count: 0, keys: [] };
    g.count += f.count;
    g.keys.push(keyOf(f.endpoint, f.table));
    out.set(name, g);
  }
  return [...out.values()];
}

function Num({ label, k, team, save, max, percent }: { label: string; k: keyof Team; team: Team; save: (t: Team) => void; max: number; percent?: boolean }) {
  const shown = percent ? Math.round(team[k] * 100) : team[k];
  const [text, setText] = useState(String(shown));
  const [last, setLast] = useState(shown);
  if (last !== shown) { setLast(shown); setText(String(shown)); }
  const n = Number(text), good = text.trim() !== "" && Number.isFinite(n) && n >= 0 && n <= max;
  return (
    <label>{label}
      <input inputMode="decimal" value={text} onChange={(e) => {
        setText(e.target.value);
        const x = Number(e.target.value);
        if (e.target.value.trim() !== "" && Number.isFinite(x) && x >= 0 && x <= max) { const y = percent ? Math.round(x) : x; setLast(y); save({ ...team, [k]: percent ? y / 100 : y }); }
      }} />
      {!good && <small className="error">A number from 0 to {max}</small>}
    </label>
  );
}
