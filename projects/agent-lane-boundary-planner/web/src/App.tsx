import { useEffect, useMemo, useRef, useState } from "react";
import { Check, SAMPLE_DIFF } from "./Check";
import { CopyBlock } from "./Copy";
import { build, judge } from "./core/graph";
import { agentsFile, entryEdits, exportsBlock, fileMoves, rewrites } from "./core/handover";
import { candidates, shortlist, type Plan } from "./core/plan";
import { DEFAULT_POLICY, sample } from "./core/sample";
import type { Fix, Policy, Verdict } from "./core/types";
import type { Job } from "./core/worker";
import { Num } from "./Num";
import { OwnRepo } from "./OwnRepo";

const plural = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;
const base = (path: string) => path.split("/").at(-1);

export function title(f: Fix): string {
  if (f.kind === "close") return `Make ${f.consumer} import ${f.provider} through its entry`;
  if (f.kind === "split") return `Split the entry of ${f.provider} into subpaths`;
  if (f.kind === "move") return `Move ${base(f.file)} from ${f.from} to ${f.to}`;
  return `Write tests for ${f.provider}`;
}
const why = (f: Fix) =>
  f.kind === "close" ? `${plural(f.imports, "import")} reach past the entry into internals`
    : f.kind === "split" ? `${plural(f.imports, "file")} load everything the entry offers`
      : f.kind === "move" ? `${f.to} is the only package that uses it` : "No test would catch a mistake";

/** Runs one job in a worker, so that the page stays usable. Returns the function that stops it. */
function run<T>(job: Job, delay: number, done: (answer: T) => void, fail: () => void) {
  const w = new Worker(new URL("./core/worker.ts", import.meta.url), { type: "module" });
  const wait = setTimeout(() => w.postMessage(job), delay);
  w.onmessage = (e) => { done(e.data); w.terminate(); };
  w.onerror = fail;
  return () => { clearTimeout(wait); w.terminate(); };
}

type Search = { best: Plan; usual: Plan; tried: number; useful: number };
type Effect = { alone: number; here: number };
const fresh = () => ({ ...sample(), name: "", id: Math.random() });

export function App() {
  const [source, setSource] = useState(fresh);
  const [policy, setPolicy] = useState<Policy>(DEFAULT_POLICY);
  const [budget, setBudget] = useState(5);
  const [volume, setVolume] = useState(60);
  const [capacity, setCapacity] = useState(30);
  const [days, setDays] = useState<Record<string, number>>({});
  const [chosen, setChosen] = useState<string[]>([]);
  const [found, setFound] = useState<Search & { job: Job } | null>(null);
  const [effects, setEffects] = useState<{ rows: Effect[]; job: Job } | null>(null);
  const [failed, setFailed] = useState(false);
  const [open, setOpen] = useState("");
  const [show, setShow] = useState("person");
  const [pkg, setPkg] = useState("documents");
  const top = useRef<HTMLHeadingElement>(null), replay = useRef<HTMLHeadingElement>(null);
  const own = useRef(false); // true once the visitor has ticked refactors of their own
  const { repo, changes } = source;

  const all = useMemo(() => candidates(repo).map((f) => (f.id in days ? { ...f, days: days[f.id] } : f)), [repo, days]);
  const fixes = useMemo(() => shortlist(repo, changes, all, policy), [repo, changes, all, policy]);
  // An answer counts only for the question it was asked for, so an old plan is never shown beside new input.
  const search = useMemo<Job>(() => ({ repo, changes, fixes, all, policy, budget }), [repo, changes, fixes, all, policy, budget]);
  const question = useMemo<Job>(() => ({ repo, changes, fixes, policy, chosen }), [repo, changes, fixes, policy, chosen]);
  const plans = found?.job === search ? found : null, effect = effects?.job === question ? effects.rows : null;
  useEffect(() => {
    setFailed(false);
    return run<Search>(search, 150, (r) => {
      setFound({ ...r, job: search }); if (!own.current) setChosen(r.best.fixes.map((f) => f.id));
    }, () => setFailed(true));
  }, [search]);
  useEffect(() => run<Effect[]>(question, 0, (rows) => setEffects({ rows, job: question }), () => setFailed(true)), [question]);

  const set = useMemo(() => fixes.filter((f) => chosen.includes(f.id)), [fixes, chosen]);
  const graph = useMemo(() => build(repo, []), [repo]);
  const later = useMemo(() => build(repo, set), [repo, set]);
  const today = useMemo(() => changes.map((c) => judge(graph, c, policy)), [graph, changes, policy]);
  const after = useMemo(() => changes.map((c) => judge(later, c, policy)), [later, changes, policy]);
  const people = today.filter((v) => v.reasons.length).length, still = after.filter((v) => v.reasons.length).length;
  const spent = set.reduce((n, f) => n + f.days, 0);
  const perWeek = (n: number) => Math.round((n / changes.length) * volume);
  const best = plans && plans.best.fixes.length === set.length && plans.best.fixes.every((f) => chosen.includes(f.id));

  const number = (id: string, label: string, value: number, change: (n: number) => void, max: number, hint: string) => (
    <div>
      <label htmlFor={id}>{label}</label>
      <Num id={id} max={max} value={value} aria-describedby={hint ? `${id}-h` : undefined} onChange={change} />
      {hint && <span id={`${id}-h`} className="small">{hint}</span>}
    </div>
  );
  const toBest = () => { own.current = false; if (plans) setChosen(plans.best.fixes.map((f) => f.id)); };
  const setDaysToSpend = (n: number) => { own.current = false; setBudget(n); };
  const tick = (id: string) => { own.current = true; setChosen(chosen.includes(id) ? chosen.filter((x) => x !== id) : [...chosen, id]); };
  const go = (view: string) => { setShow(view); setOpen(""); replay.current?.scrollIntoView(); replay.current?.focus({ preventScroll: true }); };
  const reset = () => {
    own.current = false;
    setSource(fresh()); setPolicy(DEFAULT_POLICY); setBudget(5); setVolume(60); setCapacity(30); setDays({}); setOpen(""); setShow("person"); setPkg("documents");
  };
  const rows = changes.map((c, i) => ({ c, a: today[i], b: after[i] })).filter(({ a, b }) =>
    show === "all" || (show === "person" ? a.reasons.length : show === "freed" ? a.reasons.length && !b.reasons.length : b.reasons.length));
  const picked = repo.packages.some((p) => p.name === pkg) ? pkg : repo.packages[0].name;
  const { moved, moves, block, entries } = useMemo(() => ({ moved: fileMoves(repo, set), moves: rewrites(repo, set), block: exportsBlock(repo, set), entries: entryEdits(repo, set) }), [repo, set]);
  const agents = useMemo(() => agentsFile(repo, set, picked, policy), [repo, set, picked, policy]);
  const untested = set.flatMap((f) => (f.kind === "tests" ? [f.provider] : []));
  const gone = today.filter((v, i) => v.reasons.length && !after[i].reasons.length).length;
  const steps = [...moved.map((m) => `git mv ${m.from} ${m.to}`), ...entries, ...moves.map((m) => `${m.file}: import { ${m.names?.join(", ") ?? "*"} } from ${m.to}, not from ${m.from}`), ...untested.map((p) => `${p}: write tests`)];

  return (
    <>
      <header>
        <div>
          <h1 ref={top} tabIndex={-1}>Which package boundary should we fix first?</h1>
          <p>For the platform lead whose coding agents open more changes than people can review. This page replays {source.name ? `the last ${changes.length} changes of ${source.name}` : `last month's ${changes.length} changes of an invented monorepo`} over possible refactors and picks those that save the most reviews.</p>
        </div>
        <button className="quiet" onClick={reset}>Reset sample data</button>
      </header>
      <main>

        <section className="plan" aria-labelledby="h-plan">
          <h2 id="h-plan">{best === false ? "Your own selection" : "The plan"}</h2>
          <div aria-live="polite">
            {failed && <p className="error" role="alert">The search stopped. Press Reset sample data to start again.</p>}
            <p className="big">
              {people} of {changes.length} changes needed a person. {set.length ? <>{plural(set.length, "refactor")} ({plural(spent, "day")} of work) {still === people ? (set.length === 1 ? "leaves" : "leave") : set.length === 1 ? "brings" : "bring"} that {still === people ? "at" : "to"} <em>{still}</em>.</> : plans ? (best === false ? "No refactor is selected." : "No refactor within these days lowers that.") : "Searching…"}
            </p>
            <p className="small">An agent's change may merge without a person when it has one owner, has tests, stays inside your limits and touches no protected path.</p>
            <p>
              At {volume.toLocaleString("en-US")} changes a week that is {perWeek(people).toLocaleString("en-US")} reviews today and {perWeek(still).toLocaleString("en-US")} after. Your people can do {capacity.toLocaleString("en-US")}.{" "}
              {perWeek(still) > capacity ? <b className="bad">That is still too many.</b>
                : still ? <b>You reach the limit again at {Math.floor((capacity * changes.length) / still).toLocaleString("en-US")} changes a week.</b> : null}
            </p>
          </div>
          <div className="two">
            <div className="card main">
              <h3>{best === false ? "You selected" : plans ? `Best use of ${plural(budget, "day")}` : `Working out the best plan…${repo.files.length > 200 ? " This can take a minute." : ""}`}</h3>
              <p className="score"><b>{Math.abs(people - still)}</b> {people < still ? "more" : "fewer"} {Math.abs(people - still) === 1 ? "review" : "reviews"} for {plural(spent, "day")}</p>
              <ol>{set.map((f) => <li key={f.id}>{title(f)} <span className="small">({plural(f.days, "day")})</span></li>)}</ol>
              {gone > people - still && <p className="small">It frees {gone} and sends {gone - (people - still)} back to a person.</p>}
              {best === false && plans && <><p>The best plan for {plural(budget, "day")} saves {plans.best.net}.</p><button onClick={toBest}>Back to the best plan</button></>}
              {best !== false && gone > 0 && <button onClick={() => go("freed")}>See the {plural(gone, "change")} it frees</button>}
            </div>
            <div className="card">
              <h3>For comparison: most crossing imports first</h3>
              {plans ? <>
                <p className="score"><b>{Math.abs(plans.usual.net)}</b> {plans.usual.net < 0 ? "more" : "fewer"} {Math.abs(plans.usual.net) === 1 ? "review" : "reviews"} for {plural(plans.usual.days, "day")}</p>
                <ol>{plans.usual.fixes.map((f) => <li key={f.id}>{title(f)} <span className="small">({plural(f.imports, f.kind === "split" ? "importing file" : "import")}, {plural(f.days, "day")})</span></li>)}</ol>
              </> : <p>Searching…</p>}
            </div>
          </div>
          {plans && !plans.tried && <p className="small">None of the refactors eases a blocked change. Try lower limits, or a longer git log.</p>}
          {plans && plans.tried > 0 && <p className="small">Found by trying each combination of {plural(plans.tried, "refactor")} that fits your days.{plans.useful > plans.tried ? ` Another ${plans.useful - plans.tried} ease a blocked change too, but the search stops at ${plans.tried} for a repository of this size.` : ""}{fixes.length > plans.useful ? ` The other ${fixes.length - plans.useful} ease no blocked change, neither alone nor on top of all the others.` : ""}</p>}
        </section>

        <section className="inputs" aria-labelledby="h-limits">
          <h2 id="h-limits">Your limits</h2>
          {number("days", "Days you can spend", budget, setDaysToSpend, 100, "Engineer days for refactoring")}
          {number("lines", "Lines an agent may need to read", policy.contextLines, (n) => setPolicy({ ...policy, contextLines: n }), 1_000_000, "More than this needs a person")}
          {number("minutes", "Test minutes per change", policy.verifyMinutes, (n) => setPolicy({ ...policy, verifyMinutes: n }), 10_000, "More than this needs a person")}
          <div>
            <label htmlFor="paths">Paths a person always reviews</label>
            <textarea id="paths" className="mono" rows={3} value={policy.protectedPaths.join("\n")} onChange={(e) => setPolicy({ ...policy, protectedPaths: e.target.value.split("\n") })} onBlur={() => setPolicy({ ...policy, protectedPaths: policy.protectedPaths.map((p) => p.trim()).filter(Boolean) })} />
          </div>
          {number("volume", "Changes a week you expect", volume, setVolume, 100_000, "Try double your volume of today")}
          {number("capacity", "Reviews your people can do a week", capacity, setCapacity, 100_000, "")}
        </section>

        <section className="fixes" aria-labelledby="h-fixes">
          <h2 id="h-fixes">Refactors the import graph suggests</h2>
          <p>Tick or untick refactors to test a plan of your own. The days are a first guess from the number of imports. Type over them.</p>
          <div className="scroll">
            <table className="cards">
              <thead><tr><th>Use</th><th>Refactor</th><th>Why it shows up</th><th>Days</th><th>Reviews, alone</th><th>Reviews, in this selection</th></tr></thead>
              <tbody>{fixes.map((f, i) => {
                const on = chosen.includes(f.id);
                const e = effect?.[i];
                return (
                  <tr key={f.id} className={on ? "on" : ""}>
                    <td><input type="checkbox" checked={on} aria-label={title(f)} onChange={() => tick(f.id)} /></td>
                    <th scope="row">{title(f)}</th><td data-label="Why">{why(f)}</td>
                    <td data-label="Days"><Num className="tiny" max={200} step={0.5} value={f.days} aria-label={`Days for: ${title(f)}`} onChange={(n) => setDays({ ...days, [f.id]: n })} /></td>
                    <td data-label="Reviews, alone">{e ? saves(e.alone) : "…"}</td>
                    <td data-label="Reviews, in this selection">{e ? saves(e.here) : "…"}{e && e.here > e.alone && <span className="small"> more than alone</span>}</td>
                  </tr>
                );
              })}</tbody>
            </table>
          </div>
          {all.length > fixes.length && <p className="small">The graph suggests {plural(all.length, "refactor")}. These {fixes.length} touch the most blocked changes. The others are not tried.</p>}
        </section>

        <section className="wide" aria-labelledby="h-changes">
          <h2 id="h-changes" ref={replay} tabIndex={-1}>The changes, replayed</h2>
          <p>Press a change to see what an agent has to read, the tests it sets off and who owns it.</p>
          <div className="fields"><div>
            <label htmlFor="show">Show</label>
            <select id="show" value={show} onChange={(e) => setShow(e.target.value)}>
              <option value="person">Needed a person ({people})</option>
              <option value="freed">Free after the refactors ({gone})</option>
              <option value="still">Need a person after them ({still})</option>
              <option value="all">All changes ({changes.length})</option>
            </select>
          </div></div>
          <div className="scroll tall" tabIndex={0} role="region" aria-label="Changes">
            <table className="cards">
              <thead><tr><th>Change</th><th>Why a person today</th><th>After the refactors</th></tr></thead>
              <tbody>{rows.map(({ c, a, b }) => [
                <tr key={c.id}>
                  <th scope="row"><button className="link" aria-expanded={open === c.id} onClick={() => setOpen(open === c.id ? "" : c.id)}>{c.id} {c.title}</button></th>
                  <td data-label="Today">{a.reasons.length ? a.reasons.map((r) => <div key={r.kind}>{r.text}</div>) : <b className="tag">Merge on green</b>}</td>
                  <td data-label="After">{b.reasons.length ? b.reasons.map((r) => <div key={r.kind}>{r.text}</div>) : <b className="tag">Merge on green</b>}</td>
                </tr>,
                open === c.id && <tr key={`${c.id}-d`}><td colSpan={3}><div className="two"><Reach title="Today" v={a} size={(f) => graph.files.get(f)?.lines ?? 0} /><Reach title="After the refactors" v={b} size={(f) => later.files.get(f)?.lines ?? 0} /></div></td></tr>,
              ])}</tbody>
            </table>
          </div>
          {!rows.length && <p>No change fits this view.</p>}
        </section>

        <section className="wide" aria-labelledby="h-hand">
          <h2 id="h-hand">Hand the selection to an agent</h2>
          <details>
            <summary>Work list: {plural(moved.length, "file move")}, {plural(entries.length, "entry edit")}, {plural(moves.length, "import rewrite")}{untested.length > 0 && `, tests for ${plural(untested.length, "package")}`}</summary>
            {steps.length ? <CopyBlock name="work list" text={steps.join("\n")} /> : <p>No refactor is selected.</p>}
          </details>
          {block && <details><summary>Package exports for the split</summary><p className="small">Add these to {block.path}. Keep the subpaths that are already there.</p><CopyBlock name="package exports" text={block.text} /></details>}
          <details>
            <summary>AGENTS.md for one package</summary>
            <p className="small">As it should read once the selected refactors are done.</p>
            <label htmlFor="pkg">Package</label>
            <select id="pkg" value={picked} onChange={(e) => setPkg(e.target.value)}>{repo.packages.map((p) => <option key={p.name}>{p.name}</option>)}</select>
            <CopyBlock name="AGENTS.md" text={agents} />
          </details>
        </section>

        <Check key={source.id} start={source.name ? "" : SAMPLE_DIFF} graph={graph} after={later} policy={policy} />
        <OwnRepo onLoad={(r, c, name) => { own.current = false; setSource({ repo: r, changes: c, name, id: Math.random() }); setPkg(""); setDays({}); setOpen(""); setShow("person"); top.current?.focus(); window.scrollTo({ top: 0 }); }} />
      </main>
      <footer>The sample monorepo and its changes are invented. Line counts and test minutes in it are part of the sample.</footer>
    </>
  );
}

const saves = (n: number) => (n > 0 ? `${n} fewer` : n < 0 ? <span className="bad">{-n} more</span> : "no change");

function Reach({ title, v, size }: { title: string; v: Verdict; size: (f: string) => number }) {
  return (
    <div>
      <h3>{title}</h3>
      <p><b>{v.lines.toLocaleString("en-US")} lines to read</b></p>
      <ul className="small">{v.context.slice(0, 30).map((f) => <li key={f}>{f} ({size(f)})</li>)}{v.context.length > 30 && <li>and {v.context.length - 30} more</li>}</ul>
      <p><b>{v.minutes} test minutes</b> in {v.affected.join(", ") || "no package"}</p>
      <p><b>Owners:</b> {v.owners.join(", ") || "none"}</p>
    </div>
  );
}
