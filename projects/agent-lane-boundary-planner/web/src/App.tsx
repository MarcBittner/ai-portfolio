import { useEffect, useMemo, useRef, useState } from "react";
import { Check } from "./Check";
import { CopyBlock } from "./Copy";
import { build, judge } from "./core/graph";
import { agentsFile, exportsBlock, fileMoves, rewrites } from "./core/handover";
import { candidates, freed, type Plan } from "./core/plan";
import { DEFAULT_POLICY, sample } from "./core/sample";
import type { Fix, Policy, Verdict } from "./core/types";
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

const fresh = () => ({ ...sample(), name: "" });

export function App() {
  const [source, setSource] = useState(fresh);
  const [policy, setPolicy] = useState<Policy>(DEFAULT_POLICY);
  const [budget, setBudget] = useState(5);
  const [volume, setVolume] = useState(60);
  const [capacity, setCapacity] = useState(30);
  const [days, setDays] = useState<Record<string, number>>({});
  const [chosen, setChosen] = useState<string[]>([]);
  const [plans, setPlans] = useState<{ best: Plan; usual: Plan; tried: number } | null>(null);
  const [failed, setFailed] = useState(false);
  const [open, setOpen] = useState("");
  const [show, setShow] = useState("person");
  const [pkg, setPkg] = useState("documents");
  const top = useRef<HTMLHeadingElement>(null);
  const { repo, changes } = source;

  const fixes = useMemo(() => candidates(repo).map((f) => (f.id in days ? { ...f, days: days[f.id] } : f)), [repo, days]);
  useEffect(() => {
    setPlans(null); setFailed(false);
    const w = new Worker(new URL("./core/worker.ts", import.meta.url), { type: "module" });
    const wait = setTimeout(() => w.postMessage({ repo, changes, fixes, policy, budget }), 150);
    w.onmessage = (e) => { setPlans(e.data); setChosen(e.data.best.fixes.map((f: Fix) => f.id)); };
    w.onerror = () => setFailed(true);
    return () => { clearTimeout(wait); w.terminate(); };
  }, [repo, changes, fixes, policy, budget]);

  const set = useMemo(() => fixes.filter((f) => chosen.includes(f.id)), [fixes, chosen]);
  const graph = useMemo(() => build(repo, []), [repo]);
  const later = useMemo(() => build(repo, set), [repo, set]);
  const today = useMemo(() => changes.map((c) => judge(graph, c, policy)), [graph, changes, policy]);
  const after = useMemo(() => changes.map((c) => judge(later, c, policy)), [later, changes, policy]);
  const alone = useMemo(() => new Map(fixes.map((f) => [f.id, freed(repo, changes, [f], policy).net])), [repo, changes, fixes, policy]);
  const people = today.filter((v) => v.reasons.length).length, still = after.filter((v) => v.reasons.length).length;
  const spent = set.reduce((n, f) => n + f.days, 0);
  const perWeek = (n: number) => Math.round((n / changes.length) * volume);
  const best = plans && plans.best.fixes.length === set.length && plans.best.fixes.every((f) => chosen.includes(f.id));

  const number = (id: string, label: string, value: number, change: (n: number) => void, max: number, hint: string) => (
    <div>
      <label htmlFor={id}>{label}</label>
      <input id={id} type="number" min={0} max={max} value={value} aria-describedby={`${id}-h`} onChange={(e) => change(Math.min(max, Math.max(0, Number(e.target.value) || 0)))} />
      <span id={`${id}-h`} className="small">{hint}</span>
    </div>
  );
  const reset = () => {
    setSource(fresh()); setPolicy(DEFAULT_POLICY); setBudget(5); setVolume(60); setCapacity(30); setDays({}); setOpen(""); setShow("person"); setPkg("documents");
  };
  const rows = changes.map((c, i) => ({ c, a: today[i], b: after[i] })).filter(({ a, b }) =>
    show === "all" || (show === "person" ? a.reasons.length : show === "freed" ? a.reasons.length && !b.reasons.length : b.reasons.length));
  const picked = repo.packages.some((p) => p.name === pkg) ? pkg : repo.packages[0].name;
  const moved = fileMoves(repo, set), moves = rewrites(repo, set), block = exportsBlock(repo, set);

  return (
    <>
      <header>
        <div>
          <h1 ref={top} tabIndex={-1}>Which boundary should we fix first?</h1>
          <p>For the platform lead whose coding agents open more changes than people can review. {source.name ? `The last ${changes.length} changes of ${source.name}` : `Last month's ${changes.length} changes`} are replayed over each possible refactor of the monorepo.</p>
        </div>
        <button className="quiet" onClick={reset}>Reset sample data</button>
      </header>
      <main>

        <section className="plan" aria-labelledby="h-plan">
          <h2 id="h-plan">1. {best === false ? "Your own selection" : "The plan"}</h2>
          <div aria-live="polite">
            {failed && <p className="error" role="alert">The search stopped. Lower the days or press Reset sample data.</p>}
            <p className="big">
              {people} of {changes.length} changes needed a person. {set.length ? <>{plural(spent, "day")} of work on {plural(set.length, "refactor")} brings that to <em>{still}</em>.</> : plans ? "No refactor within these days lowers that." : "Searching…"}
            </p>
            <p className="small">An agent's change may merge without a person when it has one owner, has tests, stays inside your limits and touches no protected path.</p>
            <p>
              At {volume} changes a week that is {perWeek(people)} reviews today and {perWeek(still)} after. Your people can do {capacity}.{" "}
              {perWeek(still) > capacity ? <b className="bad">Still too many: raise the days, or review fewer paths by rule.</b>
                : still ? <b>You reach the limit again at {Math.floor((capacity * changes.length) / still)} changes a week.</b> : null}
            </p>
          </div>
          <div className="two">
            <div className="card main">
              <h3>{best === false ? "You selected" : `Best use of ${plural(budget, "day")}`}</h3>
              <p className="score"><b>{people - still}</b> fewer reviews for {plural(spent, "day")}</p>
              <ol>{set.map((f) => <li key={f.id}>{title(f)} <span className="small">({plural(f.days, "day")})</span></li>)}</ol>
              {best === false && plans && <button onClick={() => setChosen(plans.best.fixes.map((f) => f.id))}>Back to the best plan</button>}
            </div>
            <div className="card">
              <h3>For comparison: most crossing imports first</h3>
              {plans ? <>
                <p className="score"><b>{plans.usual.net}</b> fewer reviews for {plural(plans.usual.days, "day")}</p>
                <ol>{plans.usual.fixes.map((f) => <li key={f.id}>{title(f)} <span className="small">({plural(f.imports, "import")}, {plural(f.days, "day")})</span></li>)}</ol>
              </> : <p>Searching…</p>}
            </div>
          </div>
          {plans && !plans.tried && <p className="small">None of the refactors eases a blocked change. Try lower limits, or a longer git log.</p>}
          {plans && plans.tried > 0 && <p className="small">Found by trying every combination of the {plural(plans.tried, "refactor")} that ease a blocked change.{fixes.length > plans.tried ? ` The other ${fixes.length - plans.tried} ease none${plans.tried >= 5 && repo.files.length > 200 ? ", or rank below what the search covers in a repository of this size" : ""}.` : ""}</p>}
        </section>

        <section className="inputs" aria-labelledby="h-limits">
          <h2 id="h-limits">2. Your limits</h2>
          {number("days", "Days you can spend", budget, setBudget, 100, "Engineer days for refactoring")}
          {number("lines", "Lines an agent may need to read", policy.contextLines, (n) => setPolicy({ ...policy, contextLines: n }), 1_000_000, "More than this needs a person")}
          {number("minutes", "Test minutes per change", policy.verifyMinutes, (n) => setPolicy({ ...policy, verifyMinutes: n }), 10_000, "More than this needs a person")}
          <div>
            <label htmlFor="paths">Paths a person always reviews</label>
            <textarea id="paths" className="mono" rows={3} value={policy.protectedPaths.join("\n")} onChange={(e) => setPolicy({ ...policy, protectedPaths: e.target.value.split("\n") })} onBlur={() => setPolicy({ ...policy, protectedPaths: policy.protectedPaths.map((p) => p.trim()).filter(Boolean) })} />
          </div>
          {number("volume", "Changes a week you expect", volume, setVolume, 100_000, "When volume doubles, enter it here")}
          {number("capacity", "Reviews your people can do a week", capacity, setCapacity, 100_000, "")}
        </section>

        <section className="fixes" aria-labelledby="h-fixes">
          <h2 id="h-fixes">3. Every refactor the import graph suggests</h2>
          <p>Tick or untick to test your own plan. Days are a first guess from the number of imports. Type your own.</p>
          <div className="scroll" tabIndex={0} role="region" aria-label="Refactors">
            <table>
              <thead><tr><th>Use</th><th>Refactor</th><th>Why it shows up</th><th>Days</th><th>Alone</th><th>In this selection</th></tr></thead>
              <tbody>{fixes.map((f) => {
                const on = chosen.includes(f.id);
                const other = freed(repo, changes, on ? set.filter((x) => x.id !== f.id) : [...set, f], policy).net;
                const part = on ? people - still - other : other - (people - still);
                const net = alone.get(f.id)!;
                return (
                  <tr key={f.id} className={on ? "on" : ""}>
                    <td><input type="checkbox" checked={on} aria-label={title(f)} onChange={() => setChosen(on ? chosen.filter((x) => x !== f.id) : [...chosen, f.id])} /></td>
                    <th scope="row">{title(f)}</th><td>{why(f)}</td>
                    <td><input type="number" className="tiny" min={0} max={200} step={0.5} value={f.days} aria-label={`Days for: ${title(f)}`} onChange={(e) => setDays({ ...days, [f.id]: Math.min(200, Math.max(0, Number(e.target.value) || 0)) })} /></td>
                    <td>{effect(net)}</td>
                    <td>{effect(part)}{part > net && <span className="small"> more than alone</span>}</td>
                  </tr>
                );
              })}</tbody>
            </table>
          </div>
        </section>

        <section className="wide" aria-labelledby="h-changes">
          <h2 id="h-changes">4. The changes, replayed</h2>
          <div className="fields"><div>
            <label htmlFor="show">Show</label>
            <select id="show" value={show} onChange={(e) => setShow(e.target.value)}>
              <option value="person">Needed a person ({people})</option>
              <option value="freed">Free after the refactors ({today.filter((v, i) => v.reasons.length && !after[i].reasons.length).length})</option>
              <option value="still">Need a person after them ({still})</option>
              <option value="all">All changes ({changes.length})</option>
            </select>
          </div></div>
          <div className="scroll tall" tabIndex={0} role="region" aria-label="Changes">
            <table>
              <thead><tr><th>Change</th><th>Why a person today</th><th>After the refactors</th></tr></thead>
              <tbody>{rows.map(({ c, a, b }) => [
                <tr key={c.id}>
                  <th scope="row"><button className="link" aria-expanded={open === c.id} onClick={() => setOpen(open === c.id ? "" : c.id)}>{c.id} {c.title}</button></th>
                  <td>{a.reasons.length ? a.reasons.map((r) => <div key={r.kind}>{r.text}</div>) : <b className="tag">Merge on green</b>}</td>
                  <td>{b.reasons.length ? b.reasons.map((r) => <div key={r.kind}>{r.text}</div>) : <b className="tag">Merge on green</b>}</td>
                </tr>,
                open === c.id && <tr key={`${c.id}-d`}><td colSpan={3}><div className="two"><Reach title="Today" v={a} size={(f) => graph.files.get(f)?.lines ?? 0} /><Reach title="After the refactors" v={b} size={(f) => later.files.get(f)?.lines ?? 0} /></div></td></tr>,
              ])}</tbody>
            </table>
          </div>
          {!rows.length && <p>No change fits this view.</p>}
        </section>

        <section className="wide" aria-labelledby="h-hand">
          <h2 id="h-hand">5. Hand the selection to an agent</h2>
          <details>
            <summary>File moves ({moved.length}) and import rewrites ({moves.length})</summary>
            {moves.length + moved.length ? <CopyBlock name="moves and rewrites" text={[...moved.map((m) => `git mv ${m.from} ${m.to}`), ...moves.map((m) => `${m.file}: { ${m.names?.join(", ") ?? "*"} } from ${m.from} to ${m.to}`)].join("\n")} /> : <p>This selection rewrites no import.</p>}
          </details>
          {block && <details><summary>Package exports for the split</summary><p className="small">{block.path}</p><CopyBlock name="package exports" text={block.text} /></details>}
          <details>
            <summary>AGENTS.md for one package</summary>
            <label htmlFor="pkg">Package</label>
            <select id="pkg" value={picked} onChange={(e) => setPkg(e.target.value)}>{repo.packages.map((p) => <option key={p.name}>{p.name}</option>)}</select>
            <CopyBlock name="AGENTS.md" text={agentsFile(repo, set, picked, policy)} />
          </details>
        </section>

        <Check graph={graph} after={later} policy={policy} />
        <OwnRepo onLoad={(r, c, name) => { setSource({ repo: r, changes: c, name }); setDays({}); setOpen(""); setShow("person"); top.current?.focus(); window.scrollTo({ top: 0 }); }} />
      </main>
      <footer>The sample monorepo and its changes are invented. Line counts and test minutes in it are part of the sample.</footer>
    </>
  );
}

const effect = (n: number) => (n > 0 ? `${n} fewer` : n < 0 ? <span className="bad">{-n} more</span> : "no change");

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
