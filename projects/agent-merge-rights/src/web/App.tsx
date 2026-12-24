import { useEffect, useMemo, useRef, useState } from "react";
import type { Decision } from "../core/gate.ts";
import { buildPolicy, defaultPolicy, type Policy } from "../core/policy.ts";
import { headline, type MergeRequest, nextChange, outlook, type PartReport, partReports } from "../core/rights.ts";
import { fixFlaky, isFlaky, makeFlaky } from "../core/sample-tests.ts";
import type { MeasuredChange, Measurement } from "../engine/measure.ts";
import type { Files } from "../engine/types.ts";
import { ChangeView } from "./ChangeView.tsx";
import { measureHere } from "./engine.ts";
import { GateView } from "./GateView.tsx";
import { OwnView } from "./OwnView.tsx";
import { RightsView } from "./RightsView.tsx";
import { agentShare, sampleFiles, sampleHistory } from "./sample.ts";
import { TakeView } from "./TakeView.tsx";

type View = "rights" | "change" | "gate" | "take" | "own";
type Taken = { measured: Measurement; at: Date; where: "build" | "tab" | "report" };

const VIEWS: [View, string][] = [["rights", "Rights"], ["change", "Wrong change"], ["gate", "Merge requests"], ["take", "Take it with you"], ["own", "Your repository"]];

const TOUR: { view: View; title: string; text: string }[] = [
  { view: "change", title: "Show me the wrong change that got through", text: "One line differs. Press Run all tests on it. Every test passes, and every line of the file is covered." },
  { view: "change", title: "Write the missing test", text: "Press Ask the model for a test, type one, or press Use the stored test. Both runs are shown." },
  { view: "change", title: "Measure again", text: "Press Measure again. The bar of call-transfer moves, its right changes, and so does the sentence at the top." },
  { view: "gate", title: "Open the agent's merge requests", text: "Press Run the gate on each of the five." },
  { view: "take", title: "Take it with you", text: "The rights file, the code owner section, the CI job and the next five tests." },
];

const count = (n: number) => n.toLocaleString("en-US");

export function App() {
  const [files, setFiles] = useState<Files>(sampleFiles);
  const [rules, setRules] = useState<Policy>(defaultPolicy);
  const [taken, setTaken] = useState<Taken | null>(null);
  const [own, setOwn] = useState<{ taken: Taken; requests: MergeRequest[]; rules: Policy } | null>(null);
  const [view, setView] = useState<View>("rights");
  const [tour, setTour] = useState<number | null>(null);
  const [selected, setSelected] = useState<MeasuredChange | null>(null);
  const [progress, setProgress] = useState<string | null>(null);
  const [trouble, setTrouble] = useState("");
  const [waiting, setWaiting] = useState<string | null>(null);
  const [outcome, setOutcome] = useState<string | null>(null);
  const [decisions, setDecisions] = useState<Record<string, Decision>>({});
  const [round, setRound] = useState(0);
  const running = useRef(0);

  const loadStored = () => fetch("/measured.json").then(async (response) => {
    if (!response.ok) throw new Error("missing");
    const { measured, measuredAt } = (await response.json()) as { measured: Measurement; measuredAt: string };
    setTaken((known) => known ?? { measured, at: new Date(measuredAt), where: "build" });
  }).catch(() => measureNow(sampleFiles));
  useEffect(() => { void loadStored(); }, []);
  useEffect(() => { if (tour !== null) (document.getElementById(`step-${tour}`) ?? document.querySelector("nav"))?.scrollIntoView(); }, [tour]);

  const shown = own?.taken ?? taken;
  const policy = own?.rules ?? rules;
  const requests = own?.requests ?? sampleHistory;
  const parts = useMemo(() => (shown ? partReports(shown.measured, policy, requests) : []), [shown, policy, requests]);
  const ahead = useMemo(() => outlook(parts, requests, policy), [parts, requests, policy]);

  async function measureNow(tree: Files): Promise<{ measured: Measurement; parts: PartReport[] } | null> {
    const mine = ++running.current;
    setProgress("Compiling in this tab ...");
    setTrouble("");
    try {
      const measured = await measureHere(tree, undefined, (done, total) => { if (mine === running.current && (done % 20 === 0 || done === total)) setProgress(`Measuring in this tab: ${done} of ${total} wrong changes ...`); });
      if (mine !== running.current) return null;
      setTaken({ measured, at: new Date(), where: "tab" });
      setWaiting(null);
      return { measured, parts: partReports(measured, rules, sampleHistory) };
    } catch (error) {
      if (mine === running.current) setTrouble(error instanceof Error ? error.message : String(error));
      return null;
    } finally {
      if (mine === running.current) setProgress(null);
    }
  }

  function showChange(change: MeasuredChange | null) {
    setSelected(change);
    setOutcome(null);
    setView("change");
    if (taken?.where !== "tab") void measureNow(files);
  }

  async function measureAgain() {
    const change = selected!;
    const name = change.file.split("/")[1]!;
    const before = parts.find((part) => part.name === name)!;
    const done = await measureNow(files);
    const after = done?.parts.find((part) => part.name === name);
    if (after) setOutcome(`${name}: ${before.caught} of ${before.tried} caught before, ${after.caught} of ${after.tried} now. ${after.right === "agents" ? "Agents may merge here." : `A person must still approve. ${after.why}`} Measured in this tab in ${done!.measured.seconds.toFixed(1)} s.`);
  }

  async function currentPolicy(): Promise<Policy> {
    const now = taken?.where === "tab" && !waiting ? partReports(taken.measured, rules, sampleHistory) : (await measureNow(files))?.parts;
    if (!now) throw new Error("The rights could not be measured, so the gate did not run.");
    return buildPolicy(rules, now, "in this tab");
  }

  function reset() {
    running.current += 1;
    setFiles(sampleFiles); setRules(defaultPolicy()); setOwn(null); setView("rights"); setTour(null); setSelected(null); setProgress(null); setTrouble("");
    setWaiting(null); setOutcome(null); setDecisions({}); setTaken(null); setRound((known) => known + 1);
    void loadStored();
  }

  function goTo(step: number) {
    setTour(step);
    const next = TOUR[step]!;
    if (own) setOwn(null);
    if (next.view === "change" && !selected) showChange(nextChange(ahead, parts));
    else setView(next.view);
  }

  function changeFlaky(tree: Files) {
    setFiles(tree);
    setDecisions({});
    void measureNow(tree);
  }

  if (!shown) return <main><h1>Where may a coding agent merge without a person?</h1><p role="status">{trouble || progress || "Loading ..."}</p></main>;

  const { measured } = shown;
  const caught = parts.reduce((sum, part) => sum + part.caught, 0);
  const tried = parts.reduce((sum, part) => sum + part.tried, 0);
  const label = { build: `measured at build, ${shown.at.toLocaleString("en-GB", { dateStyle: "medium", timeStyle: "short" })}`, tab: `measured in this tab at ${shown.at.toLocaleTimeString("en-GB")}`, report: "from a Stryker report, read in this tab" }[shown.where];
  const flaky = isFlaky(files);

  return (
    <main className={tour === null ? undefined : "touring"}>
      <header>
        <h1>Where may a coding agent merge without a person?</h1>
        <p className="headline" aria-live="polite">{headline(parts, ahead)}</p>
        <p className="how">
          Small wrong changes are made to the code, one at a time, and the tests run on each. A wrong change that no test notices is one an agent could merge by mistake.
          {!own && " The sample is an invented platform that answers phone calls."}
        </p>
        <p className="numbers">
          {count(tried)} wrong changes tried, {count(caught)} caught.
          {measured.runs.done > 0 && ` ${count(measured.runs.done)} test runs in place of ${count(measured.runs.withoutPlan)}, and ${count(measured.runs.unchanged)} on the unchanged code. ${measured.seconds.toFixed(1)} s.`}{" "}
          <span className={`label ${shown.where}`}>{label}</span>{waiting && <span className="label build">before your new test</span>}
        </p>
        <div className="actions">
          {!own && <button className="main" onClick={() => showChange(nextChange(ahead, parts))}>Show me the wrong change that got through</button>}
          {own ? <button className="main" onClick={() => { setOwn(null); setView("rights"); }}>Back to the sample</button> : <button onClick={() => setView("own")}>Use your own repository</button>}
          <button onClick={() => goTo(0)}>3-minute tour</button>
          <button onClick={reset}>Reset sample data</button>
        </div>
      </header>

      {tour !== null && (
        <aside className="tour" aria-label="Tour">
          <p><strong>{tour + 1} of 5. {TOUR[tour]!.title}.</strong> {TOUR[tour]!.text}</p>
          <div className="actions">
            {tour > 0 && <button onClick={() => goTo(tour - 1)}>Back</button>}
            {tour < 4 ? <button className="main" onClick={() => goTo(tour + 1)}>Next</button> : <button className="main" onClick={() => setTour(null)}>End the tour</button>}
            {tour < 4 && <button onClick={() => setTour(null)}>Leave</button>}
          </div>
        </aside>
      )}

      <nav aria-label="Views">
        {VIEWS.filter(([name]) => !own || name === "rights" || name === "take" || name === "own").map(([name, title]) => (
          <button key={name} aria-current={view === name ? "page" : undefined} onClick={() => (name === "change" && !selected ? showChange(nextChange(ahead, parts)) : setView(name))}>{title}</button>
        ))}
      </nav>

      <div className="state" role="status">{progress}</div>
      {trouble && <p className="trouble" role="alert">{trouble}</p>}

      {view === "rights" && (
        <>
          <RightsView key={`${round} ${own ? "own" : "sample"}`} parts={parts} requests={requests.length} policy={policy} {...(own ? {} : { show: showChange })} setPolicy={(next) => (own ? setOwn({ ...own, rules: next }) : setRules(next))} />
          {!own && (
            <section>
              <h2>When a test cannot be trusted</h2>
              <p>The unchanged code runs three times first, each time with the clock at another time. A test that gives different results is named, and its part gets no right.</p>
              {flaky
                ? <button disabled={progress !== null} onClick={() => changeFlaky(fixFlaky(files))}>Fix it with the stored patch</button>
                : <button disabled={progress !== null} onClick={() => changeFlaky(makeFlaky(files))}>Make one test flaky</button>}
            </section>
          )}
        </>
      )}
      {view === "change" && (selected
        ? <ChangeView key={`${round} ${selected.key}`} files={files} change={selected} lines={measured.lines} busy={progress !== null} waiting={waiting} outcome={outcome} measureAgain={measureAgain}
            accept={(testFile, text, by) => { setFiles((known) => ({ ...known, [testFile]: text })); setWaiting(by); setOutcome(null); setDecisions({}); }} />
        : <p>No wrong change got through.</p>)}
      {view === "gate" && <GateView key={round} files={files} currentPolicy={currentPolicy} decisions={decisions} setDecision={(id, decision) => setDecisions((known) => ({ ...known, [id]: decision }))} busy={progress !== null} />}
      {view === "take" && <TakeView policy={buildPolicy(policy, parts, `${shown.at.toISOString().slice(0, 10)}, ${shown.where === "report" ? "from a Stryker report" : "in the demo"}`)} view={ahead} engine={own ? "stryker" : "builtin"} />}
      {view === "own" && <OwnView use={(report, log) => { setOwn({ taken: { measured: report, at: new Date(), where: "report" }, requests: log, rules: defaultPolicy() }); setTour(null); setView("rights"); }} />}

      <footer>
        <p>The sample repository, its {sampleHistory.length} merge requests ({agentShare} by an agent) and their authors are invented. The history comes from a script with a fixed seed.</p>
        <p>This does not say that code is correct. It says which mistakes the tests would notice. All code of the sample and all tests you write run in your own browser, never on the server.</p>
      </footer>
    </main>
  );
}
