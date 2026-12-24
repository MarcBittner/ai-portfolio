import { useEffect, useMemo, useRef, useState } from "react";
import { parseDesign, toYaml, type Call, type Design, type Problem } from "./design";
import type { Mode } from "./engine";
import { ownReviews, review as runReview, secs, type DrillResult } from "./rules";
import { headline, PlanPanel, worstResult } from "./PlanPanel";
import { SAMPLE } from "./sample";
import { JourneyFields, Settings } from "./Settings";
import { drillName, type Advice } from "./solve";
import type { Ask, Told } from "./solve.worker";
import { Waterfall } from "./Waterfall";

const STORE = "cross-team-failure-drill";
interface Saved { design: Design; frozen: string[] }

function sample(): Saved {
  const p = parseDesign(SAMPLE);
  if (!p.ok) throw new Error("the sample does not parse");
  return { design: p.design, frozen: [] };
}
function load(): Saved {
  try {
    const raw = JSON.parse(localStorage.getItem(STORE) ?? "null") as { yaml: string; frozen: string[] } | null;
    const p = raw && parseDesign(raw.yaml);
    if (p && p.ok) return { design: p.design, frozen: Array.isArray(raw.frozen) ? raw.frozen.map(String) : [] };
  } catch { /* unreadable or blocked storage: start from the sample */ }
  return sample();
}

const MODES: [Mode, string][] = [["blip", "Fails once"], ["error", "Refuses every call"], ["hang", "Stops answering"]];
const same = (a: { leaf: string; mode: Mode }, b: { leaf: string; mode: Mode }) => a.leaf === b.leaf && a.mode === b.mode;

function Cell({ result, on, pick }: { result: DrillResult; on: boolean; pick: () => void }) {
  const bad = result.findings.length > 0;
  return (
    <button className={`cell ${bad ? "bad" : "good"}`} aria-pressed={on} aria-label={`${drillName(result.drill.leaf, result.drill.mode)}: ${bad ? "fails" : "passes"}`} onClick={pick}>
      <b>{bad ? "✕" : "✓"} {["Full answer", "Fallback", "Error"][result.out.st]}</b><small>{secs(result.out.dur)}{bad && `, ${result.findings.length} ${result.findings.length === 1 ? "rule" : "rules"} broken`}</small>
    </button>
  );
}

function Editor({ design, onUse }: { design: Design; onUse: (d: Design) => void }) {
  const [text, setText] = useState(() => toYaml(design)), [problems, setProblems] = useState<Problem[]>([]), [said, setSaid] = useState("");
  useEffect(() => { setText(toYaml(design)); setProblems([]); }, [design]);
  function use(source: string) {
    const p = parseDesign(source);
    setProblems(p.ok ? [] : p.problems);
    setSaid(p.ok ? "Design loaded. The drills above ran again." : "");
    if (p.ok) onUse(p.design);
  }
  async function open(f: File | undefined) {
    if (!f) return;
    if (f.size > 100_000) { setProblems([{ line: null, text: "The file is over 40 KB. Use one journey at a time." }]); return; }
    const t = await f.text();
    setText(t);
    use(t);
  }
  function download() {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([toYaml(design)], { type: "text/yaml" }));
    a.download = "journey.yaml";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }
  return (
    <section className="panel">
      <h2>Your own design</h2>
      <p>Describe one journey in this format. It is read in your browser and is not uploaded. Only the note sends the plan to the server.</p>
      <textarea aria-label="Design as YAML" spellCheck={false} value={text} onChange={(e) => setText(e.target.value)} rows={18} />
      {problems.length > 0 && <ul className="problems" role="alert">{problems.map((p, i) => <li key={i}>{p.line && <b>Line {p.line}: </b>}{p.text}</li>)}</ul>}
      <div className="buttons">
        <button className="main" onClick={() => use(text)}>Run the drills on this design</button>
        <label className="button">Open a YAML file<input type="file" accept=".yaml,.yml,.txt" onChange={(e) => { void open(e.target.files?.[0]); e.target.value = ""; }} /></label>
        <button onClick={download}>Download as YAML</button>
        <span aria-live="polite">{said}</span>
      </div>
    </section>
  );
}

export function App() {
  const [{ design, frozen }, setSaved] = useState<Saved>(load);
  const [past, setPast] = useState<Saved[]>([]);
  const [picked, setPicked] = useState<{ leaf: string; mode: Mode } | null>(null);
  const [withPlan, setWithPlan] = useState(false);
  const [advice, setAdvice] = useState<Advice | null>(null);
  const [without, setWithout] = useState(new Map<string, number | null | "unknown">());
  const worker = useRef<Worker | null>(null);

  useEffect(() => {
    try { localStorage.setItem(STORE, JSON.stringify({ yaml: toYaml(design), frozen })); } catch { /* private window: works without saving */ }
    setAdvice(null);
    setWithout(new Map());
    const timer = setTimeout(() => {
      const w = new Worker(new URL("./solve.worker.ts", import.meta.url), { type: "module" });
      worker.current = w;
      w.onmessage = (e: MessageEvent<Told>) => {
        const t = e.data;
        if ("advice" in t) setAdvice(t.advice); else setWithout((m) => new Map(m).set(t.team, t.without));
      };
      w.postMessage({ design, frozen, teams: [...new Set(design.services.filter((s) => s.calls.length).map((s) => s.team))] } satisfies Ask);
    }, 150);
    return () => { clearTimeout(timer); worker.current?.terminate(); };
  }, [design, frozen]);

  const now = useMemo(() => runReview(design), [design]);
  const planned = (advice?.plan ?? advice?.nearest)?.design, canCompare = !!planned && planned !== design && (advice?.plan ?? advice?.nearest)!.changes.length > 0;
  const showPlan = withPlan && canCompare;
  const shownDesign = showPlan ? planned! : design;
  const shown = useMemo(() => (shownDesign === design ? now : runReview(shownDesign)), [shownDesign, design, now]);

  const change = (next: Partial<Saved>) => { setPast((p) => [...p.slice(-29), { design, frozen }]); setSaved({ design, frozen, ...next }); };
  const replace = (d: Design) => { change({ design: d, frozen: [] }); setPicked(null); setWithPlan(false); };
  const reset = () => { setSaved(sample()); setPast([]); setPicked(null); setWithPlan(false); };

  const worst = worstResult(now);
  const target = picked && shown.results.some((r) => same(r.drill, picked)) ? picked : worst.drill;
  const result = shown.results.find((r) => same(r.drill, target))!;
  const teams = ownReviews(design).filter((t) => t.calls.length), passed = teams.filter((t) => !t.problems.length).length;

  return (
    <main>
      <header>
        <div><p className="kicker">Cross-team failure drill</p><h1>{design.journey.name}</h1></div>
        <div className="buttons">
          <button disabled={!past.length} onClick={() => { setSaved(past[past.length - 1]); setPast(past.slice(0, -1)); }}>Undo</button>
          <button onClick={reset}>Reset sample data</button>
        </div>
      </header>
      <section className={`verdict ${now.failed ? "bad" : "good"}`}>
        <h2>{passed === teams.length ? (teams.length === 1 ? "The team passes its own review." : `All ${teams.length} teams pass their own review.`) : `${passed} of ${teams.length} teams pass their own review.`} {now.failed ? `Together, ${now.failed} of ${now.results.length} failure drills fail.` : `Together, all ${now.results.length} failure drills pass.`}</h2>
        {now.failed > 0 && <p>Worst case: {worst.drill.mode === "healthy" ? "a slow normal day" : drillName(worst.drill.leaf, worst.drill.mode)}. {headline(now, 3)}</p>}
      </section>
      <JourneyFields journey={design.journey} onChange={(journey) => change({ design: { ...design, journey } })} />

      <div className="columns">
        <section className="panel drills">
          <div className="bar-head">
            <h2>What if a dependency fails?</h2>
            <div className="toggle" role="group" aria-label="Which settings to drill">
              <button aria-pressed={!showPlan} onClick={() => setWithPlan(false)}>Today</button>
              <button aria-pressed={showPlan} disabled={!canCompare} onClick={() => setWithPlan(true)}>With the plan</button>
            </div>
          </div>
          <div className="scroll">
            <table className="matrix">
              <thead><tr><th>Dependency</th>{MODES.map(([m, label]) => <th key={m}>{label}</th>)}</tr></thead>
              <tbody>
                {shown.model.leaves.map((l) => (
                  <tr key={l.name}><th scope="row">{l.name}<small>{l.does}</small></th>
                    {MODES.map(([mode]) => <td key={mode}><Cell result={shown.results.find((r) => same(r.drill, { leaf: l.name, mode }))!} on={same(target, { leaf: l.name, mode })} pick={() => setPicked({ leaf: l.name, mode })} /></td>)}
                  </tr>
                ))}
                <tr><th scope="row">A slow normal day<small>Everything at its p99</small></th><td><Cell result={shown.results[0]} on={target.mode === "healthy"} pick={() => setPicked({ leaf: "", mode: "healthy" })} /></td><td colSpan={2} /></tr>
              </tbody>
            </table>
          </div>
          <h3>{drillName(target.leaf, target.mode)}: one request, {showPlan ? "with the plan" : "as designed today"}</h3>
          {result.findings.length ? <ul className="findings">{result.findings.map((f, i) => <li key={i}>✕ {f.text}</li>)}</ul> : <p className="yes">✓ No rule is broken. Vendor cost ${result.cost.toFixed(2)}.</p>}
          <Waterfall design={shownDesign} result={result} />
        </section>
        <PlanPanel design={design} review={now} advice={advice} frozen={frozen} onKeep={(d) => { change({ design: d }); setWithPlan(false); setPicked(target); }} />
      </div>

      <section className="panel">
        <h2>What each team has set</h2>
        <p>Change a value and the drills and the plan run again. Mark a team that cannot change and the plan goes around it.</p>
        <Settings design={design} frozen={frozen} without={without}
          onCall={(service, to, c: Partial<Call>) => change({ design: { ...design, services: design.services.map((s) => (s.name === service ? { ...s, calls: s.calls.map((x) => (x.to === to ? { ...x, ...c } : x)) } : s)) } })}
          onFreeze={(team, on) => change({ frozen: on ? [...frozen, team] : frozen.filter((t) => t !== team) })} />
      </section>
      <Editor design={design} onUse={replace} />
      <footer>All services, teams, prices and timings are invented.</footer>
    </main>
  );
}
