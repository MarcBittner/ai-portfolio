import { useEffect, useMemo, useRef, useState } from "react";
import { Detail } from "./Detail";
import { parseProposals, type Proposal } from "./engine/input";
import { kustomization } from "./engine/patch";
import { evaluate, prepare, searchBest, type Best, type Evaluation, type Inputs } from "./engine/plan";
import { messageOf, usd } from "./engine/quantity";
import { HOURS } from "./engine/cost";
import { ClusterMap } from "./Map";
import { OwnCluster } from "./OwnCluster";
import { sample, sampleTicked } from "./sample";

type Checked = { e: Evaluation | null; error: string | null };
const cache = new WeakMap<object, WeakMap<Proposal, Checked>>();

function checkAlone(p: ReturnType<typeof prepare>, c: Proposal): Checked {
  let row = cache.get(p);
  if (!row) cache.set(p, (row = new WeakMap()));
  let r = row.get(c);
  if (!r) {
    try { r = { e: evaluate(p, [c]), error: null }; } catch (x) { r = { e: null, error: messageOf(x) }; }
    row.set(c, r);
  }
  return r;
}

const LABEL = { ship: "✓ Passes", hold: "✕ Hold", nothing: "– Saves nothing" } as const;
const tone = { ship: "good", hold: "bad", nothing: "quiet" } as const;
const days = (n: number) => `${n} ${n === 1 ? "day" : "days"}`;

export function App() {
  const [inputs, setInputs] = useState<Inputs>(sample);
  const [changes, setChanges] = useState<Proposal[]>(() => parseProposals(sample.proposals));
  const [ticked, setTicked] = useState<string[]>(sampleTicked);
  const [open, setOpen] = useState("eligibility-cpu");
  const [team, setTeam] = useState(sample.days);
  const [notes, setNotes] = useState<Record<string, string>>({});
  const [best, setBest] = useState<Best | null>(null);
  const [progress, setProgress] = useState<{ done: number; total: number } | null>(null);
  const [own, setOwn] = useState(false);
  const run = useRef(0);

  const p = useMemo(() => prepare(inputs), [inputs]);
  const alone = useMemo(() => new Map(changes.map((c) => [c.id, checkAlone(p, c)])), [p, changes]);
  const set = changes.filter((c) => ticked.includes(c.id) && !alone.get(c.id)!.error);
  const now = useMemo(() => {
    try { return { e: evaluate(p, set), error: null }; } catch (x) { return { e: evaluate(p, []), error: messageOf(x) }; }
  }, [p, changes, ticked]);
  const e = now.e;
  const used = set.reduce((n, c) => n + c.days, 0);
  const over = used > team;
  const holds = e.findings.filter((f) => f.level === "hold");
  const verdict = now.error || holds.length || over ? "hold" : e.verdict;
  const everyOnePasses = set.length > 1 && set.every((c) => alone.get(c.id)!.e?.verdict !== "hold");
  const selected = changes.find((c) => c.id === open) ?? changes[0];

  const forget = () => { run.current++; setBest(null); setProgress(null); };
  useEffect(() => () => { run.current++; }, []);

  function load(i: Inputs, tick?: string[]) {
    forget();
    const list = parseProposals(i.proposals);
    setInputs(i); setChanges(list); setNotes({}); setOwn(false);
    setTicked(tick ?? list.map((c) => c.id)); setOpen(tick ? "eligibility-cpu" : list[0]?.id ?? "");
  }

  function find() {
    forget();
    const mine = run.current;
    const search = searchBest(p, changes, team);
    const work = () => {
      if (run.current !== mine) return;
      for (const until = performance.now() + 40; performance.now() < until;) {
        const step = search.next();
        if (!step.done) { setProgress(step.value); continue; }
        setProgress(null); setBest(step.value); setTicked(step.value.chosen);
        return;
      }
      setTimeout(work);
    };
    work();
  }

  function download() {
    const url = URL.createObjectURL(new Blob([kustomization(p.docs, set.flatMap((c) => c.patches))], { type: "text/yaml" }));
    Object.assign(document.createElement("a"), { href: url, download: "kustomization.yaml" }).click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  return (
    <main>
      <header className="row between">
        <div>
          <h1>PHI cluster savings gate</h1>
          <p>Which cost cuts may go to production this week without losing a zone's failover room, breaking a HIPAA safeguard, or saving nothing at all?</p>
        </div>
        <div className="row">
          <button onClick={() => { setTeam(sample.days); load(sample, sampleTicked); }}>Reset sample data</button>
          <button onClick={() => { forget(); setOwn(!own); }}>Use your own cluster</button>
        </div>
      </header>

      {own ? <OwnCluster inputs={inputs} onUse={(i) => load(i)} onClose={() => setOwn(false)} /> : (
        <>
          {p.warnings.length > 0 && <ul className="warnings">{p.warnings.map((w) => <li key={w}>{w}</li>)}</ul>}
          {p.todayFindings.length > 0 && <div className="warnings"><b>Already true today, not caused by any change:</b><ul>{p.todayFindings.map((f) => <li key={f.code + f.workload}>{f.text}</li>)}</ul></div>}

          <section className={`verdict ${tone[verdict]}`} aria-live="polite">
            <div className="call">
              <strong>{verdict === "ship" ? "SHIP" : verdict === "hold" ? "HOLD" : "NOTHING TO SHIP"}</strong>
              <div>
                <p className="lead">
                  {set.length === 0 ? "No change is ticked." : verdict === "ship" ? `These ${set.length === 1 ? "" : `${set.length} `}changes pass together.`.replace("These changes pass together", "This change passes")
                    : verdict === "nothing" ? "What is ticked is safe, but the bill does not drop."
                    : holds.length && everyOnePasses ? `None of these ${set.length} changes fails alone. Together they do.` : "The ticked changes must not go out like this."}
                </p>
                {now.error && <p>{now.error}</p>}
                {holds.slice(0, 3).map((f) => <p key={f.code + f.workload}>{f.text}</p>)}
                {holds.length > 3 && <p>And {holds.length - 3} more.</p>}
                {over && <p>They need {days(used)} and the team has {days(team)}.</p>}
                {verdict !== "hold" && set.length > 0 && <p>{e.why}</p>}
              </div>
            </div>
            <dl>
              <div><dt>Compute bill today</dt><dd>{usd(p.billNow)}<small> a month</small></dd></div>
              <div><dt>Cost tool says</dt><dd>{usd(set.reduce((n, c) => n + c.claimed, 0))}</dd></div>
              <div><dt>{verdict === "ship" ? "Bill really drops" : "Bill would drop"}</dt><dd>{usd(e.saving)}</dd></div>
              <div><dt>Most a cut can reach</dt><dd>{usd(p.reachable)}</dd><small>{usd(p.commitment * HOURS)} is committed</small></div>
            </dl>
            <div className="row">
              <label className="inline">Engineer-days this week <input type="number" min="0" max="99" value={Number.isNaN(team) ? "" : team} onChange={(x) => { forget(); setTeam(Math.max(0, x.target.valueAsNumber)); }} /></label>
              {progress
                ? <button onClick={forget}>Stop ({progress.done} of {progress.total} combinations)</button>
                : <button className="primary" disabled={!changes.length || !(team >= 0)} onClick={find}>Find the best safe set</button>}
              <button disabled={verdict !== "ship"} title={verdict === "ship" ? "" : "Only a set that passes can be downloaded"} onClick={download}>Download kustomization.yaml</button>
              {best && <span className="note">{best.chosen.length ? `Best of ${best.tried} combinations that fit ${days(team)}. It uses ${days(best.days)}.` : `None of the ${best.tried} combinations that fit ${days(team)} is safe and saves money.`}</span>}
            </div>
          </section>

          <div className="columns">
            <div>
              <section className="card">
                <h2>Proposed this week</h2>
                <div className="scroll">
                  <table className="changes">
                    <thead><tr><th>Ship</th><th>Change</th><th className="num">Cost tool says</th><th className="num">Bill really drops</th><th className="num">Days</th></tr></thead>
                    <tbody>
                      {changes.map((c) => {
                        const { e: a, error } = alone.get(c.id)!;
                        const left = best?.left.find((x) => x.id === c.id)?.reason;
                        const hold = a?.findings.find((f) => f.level === "hold");
                        const role = best?.role.find((x) => x.id === c.id)?.reason;
                        return (
                          <tr key={c.id} className={c.id === selected?.id ? "on" : ""}>
                            <td><input type="checkbox" aria-label={`Ship: ${c.title}`} disabled={!!error} checked={ticked.includes(c.id) && !error}
                              onChange={() => { forget(); setTicked(ticked.includes(c.id) ? ticked.filter((x) => x !== c.id) : [...ticked, c.id]); }} /></td>
                            <td>
                              <button className="link" onClick={() => setOpen(c.id)}>{c.title}</button>
                              <p className="why"><b className={a ? tone[a.verdict] : "bad"}>{a ? LABEL[a.verdict] : "✕ Error"} alone.</b> {error ?? hold?.text ?? a!.why}</p>
                              {role && <p className="why left in"><b>In the best set.</b> {role}</p>}
                              {left && left !== hold?.text && <p className="why left"><b>Left out of the best set.</b> {left}</p>}
                            </td>
                            <td className="num">{usd(c.claimed)}</td>
                            <td className="num"><b>{a ? usd(a.saving) : "–"}</b></td>
                            <td className="num">{c.days}</td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
                {!changes.length && <p>There is no change to check. Open Use your own cluster and press Draft changes from usage.</p>}
              </section>
            </div>
            <div>
              <ClusterMap key={ticked.join() + changes.length} e={e} />
              {selected && <Detail p={p} change={selected} alone={alone.get(selected.id)!.e} error={alone.get(selected.id)!.error} repaired={notes[selected.id]}
                onChange={(c, note) => {
                  forget();
                  setChanges(changes.map((x) => (x.id === c.id ? c : x)));
                  setNotes({ ...notes, [c.id]: note ?? "" });
                }} />}
            </div>
          </div>
          <footer>Invented cluster and prices. Everything is worked out in this tab, so other visitors do not see your changes.</footer>
        </>
      )}
    </main>
  );
}
