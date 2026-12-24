import { useCallback, useEffect, useRef, useState } from "react";
import { addTest, check, loadSamples } from "./api";
import { Editor } from "./Editor";
import { GapCard, RedCard } from "./GapCard";
import type { Gap, Outcome, Report, Sample, Sources, Version } from "./types";
import { answer, applyVersion, firstGap, headline, MISTAKE, nextGap } from "./view";

const EMPTY: Sources = { ticket: "", before: "", after: "", tests: "" };
type Pinned = { version: Version; test: string; expected: Outcome; matchesOther: boolean };

export function App() {
  const [samples, setSamples] = useState<Sample[]>([]);
  const [tab, setTab] = useState("");
  const [sources, setSources] = useState<Sources>(EMPTY);
  const [report, setReport] = useState<Report | null>(null);
  const [chosen, setChosen] = useState<number | null>(null);
  const [pinned, setPinned] = useState<Pinned | null>(null);
  const [steps, setSteps] = useState<string[]>([]);
  const [editing, setEditing] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const turn = useRef(0);

  const run = useCallback(async (next: Sources, pin: Pinned | null = null) => {
    const mine = ++turn.current;
    setSources(next);
    setBusy(true);
    setError("");
    try {
      const r = await check(next);
      if (mine !== turn.current) return;
      setReport(r);
      setPinned(r.verdict === "red" ? pin : null);
      setChosen(firstGap(r)?.id ?? null);
    } catch (e) {
      if (mine === turn.current) {
        setReport(null);
        setError((e as Error).message);
      }
    } finally {
      if (mine === turn.current) setBusy(false);
    }
  }, []);

  const show = useCallback((s: Sample) => {
    setTab(s.id);
    setReport(null);
    setSteps([]);
    setEditing(false);
    setPinned(null);
    void run({ ticket: s.ticket, before: s.before, after: s.after, tests: s.tests });
  }, [run]);

  const start = useCallback(() => {
    setError("");
    loadSamples().then((all) => {
      setSamples(all);
      show(all[0]);
    }, (e: Error) => setError(e.message));
  }, [show]);
  useEffect(start, [start]);

  function own() {
    turn.current++;
    setTab("own");
    setBusy(false);
    setError("");
    setReport(null);
    setSteps([]);
    setPinned(null);
    setSources(EMPTY);
    setEditing(true);
  }

  async function pin(version: Version, gap: Gap, expected: Outcome) {
    setBusy(true);
    setError("");
    const mine = turn.current;
    try {
      const tests = await addTest(sources.tests, gap, expected);
      if (mine !== turn.current) return;
      const same = (o: Outcome) => o.kind === expected.kind && o.java === expected.java;
      setSteps((s) => [...s, `Test added: ${gap.call} ${answer(expected)}`]);
      await run({ ...sources, tests }, { version, test: gap.call, expected, matchesOther: same(gap.other) });
    } catch (e) {
      setError((e as Error).message);
      setBusy(false);
    }
  }

  function fix(version: Version) {
    setSteps((s) => [...s, `Line ${version.line} is now: ${version.lineAfter}`]);
    void run({ ...sources, after: applyVersion(sources.after, version) });
  }

  const selected = report?.versions.find((v) => v.id === chosen) ?? null;
  const top = report ? headline(report) : null;

  return (
    <>
      <header>
        <h1>Blind spots <span>Would the agent's tests notice if its code were wrong?</span></h1>
        <nav aria-label="Change to check">
          {samples.map((s) => (
            <button key={s.id} className="tab" aria-pressed={tab === s.id} onClick={() => show(s)}>{s.title}</button>
          ))}
          <button className="tab" aria-pressed={tab === "own"} onClick={own}>My own code</button>
          <button className="quiet" onClick={start}>Reset sample data</button>
        </nav>
      </header>
      <main>
        {error && <p className="error" role="alert">{error} {samples.length === 0
          ? <button onClick={start}>Try again</button>
          : !editing && !report && <button onClick={() => void run(sources)}>Check again</button>}</p>}

        {!editing && (
          <section className={`verdict ${busy ? "wait" : top?.tone ?? "wait"}`} aria-live="polite">
            <h2>{busy || !top ? (busy ? "Checking" : "No result yet") : top.title}</h2>
            <p>{busy ? "Running the tests, then running them again on each wrong version of the changed lines." : top?.text}</p>
            {report && report.versions.length > 0 && !busy && (
              <div className="strip" role="group" aria-label="Wrong versions of the changed lines">
                {report.versions.map((v) => (
                  <button key={v.id} className={`cell ${v.result}`} aria-pressed={v.id === chosen} onClick={() => setChosen(v.id)}
                    title={`Line ${v.line}: ${MISTAKE[v.kind]}, ${v.result}`} aria-label={`Line ${v.line}, ${MISTAKE[v.kind]}, ${v.result}`} />
                ))}
                <small>each square is one wrong version: <b className="noticed">a test went red</b>, <b className="missed">all tests stayed green</b></small>
              </div>
            )}
            {report && report.leftOut > 0 && !busy && <p><small>{report.leftOut} more wrong versions were left out because the change is large.</small></p>}
          </section>
        )}

        {editing ? (
          <Editor sources={sources} busy={busy} canClose={report !== null} onClose={() => setEditing(false)}
            onCheck={(s) => { setEditing(false); setSteps([]); void run(s); }} />
        ) : (
          <>
            <div className="columns">
              <Code sources={sources} report={busy ? null : report} selected={selected} onPick={setChosen} onEdit={() => setEditing(true)} />
              <div className="side">
                {!busy && report && pinned && (
                  <RedCard {...pinned} onFix={() => fix(pinned.version)} onEdit={() => setEditing(true)} />
                )}
                {!busy && report && selected && (
                  <GapCard key={`${sources.tests.length}-${selected.id}`} report={report} version={selected} sources={sources}
                    onPin={(gap, expected) => void pin(selected, gap, expected)}
                    onNext={() => setChosen(nextGap(report, selected.id)?.id ?? null)} />
                )}
                {!busy && report && !selected && !pinned && report.versions.length > 0 && (
                  <section className="card"><p>No gap is open. Pick a green square to see which test noticed that mistake.</p></section>
                )}
                {steps.length > 0 && (
                  <section className="card">
                    <h3>What you changed</h3>
                    <ol className="steps">{steps.map((s, i) => <li key={i}><code>{s}</code></li>)}</ol>
                    <CopyButton label="Copy tests" text={sources.tests} /> <CopyButton label="Copy code" text={sources.after} />
                  </section>
                )}
                {sources.ticket && (
                  <section className="card"><h3>Ticket</h3><p className="ticket">{sources.ticket.trim()}</p></section>
                )}
              </div>
            </div>
            <Tests report={busy ? null : report} source={sources.tests} />
          </>
        )}
      </main>
    </>
  );
}

function CopyButton({ label, text }: { label: string; text: string }) {
  const [done, setDone] = useState("");
  return (
    <button onClick={() => navigator.clipboard.writeText(text).then(() => setDone("Copied"), () => setDone("Copy is blocked here"))}>
      {done || label}
    </button>
  );
}

function Code({ sources, report, selected, onPick, onEdit }: {
  sources: Sources; report: Report | null; selected: Version | null; onPick: (id: number) => void; onEdit: () => void;
}) {
  const problemLine = report?.problem?.where === "code" ? report.problem.line : 0;
  return (
    <section className="card code">
      <div className="bar"><h3>New code</h3><small>a dark edge marks changed lines</small><button onClick={onEdit}>Edit code and tests</button></div>
      <div className="scroll">
        <table>
          <tbody>
            {sources.after.replace(/\n$/, "").split("\n").map((text, i) => {
              const line = i + 1;
              const missed = report?.versions.filter((v) => v.line === line && v.result === "missed") ?? [];
              const notRun = report?.codeLines.includes(line) && !report.runLines.includes(line);
              const marks = [report?.changedLines.includes(line) && "changed", missed.length > 0 && "gap",
                (selected?.line === line || problemLine === line) && "here"].filter(Boolean).join(" ");
              return (
                <tr key={line} className={marks}>
                  <th>{line}</th>
                  <td className="mark">
                    {missed.length > 0 && <button onClick={() => onPick(missed[0].id)} aria-label={`${missed.length} gaps on line ${line}`}>{missed.length}</button>}
                    {notRun && missed.length === 0 && <span title="No test runs this line">!</span>}
                  </td>
                  <td><pre>{text || " "}</pre></td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function Tests({ report, source }: { report: Report | null; source: string }) {
  return (
    <section className="card">
      <h3>Tests</h3>
      {report && report.tests.length > 0 && (
        <div className="scroll">
          <table className="tests">
            <thead><tr><th>Test</th><th>On the new code</th><th>On the old code</th></tr></thead>
            <tbody>
              {report.tests.map((t) => (
                <tr key={t.name}>
                  <td><code>{t.name}</code></td>
                  <td className={t.passed ? "green" : "red"}>{t.passed ? "green" : `red: ${t.message}`}</td>
                  <td>{t.passedBefore === null ? "not run" : t.passedBefore ? "green too, so it does not prove the change" : "red, so it proves the change"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {report?.oldCodeNote && <p><small>{report.oldCodeNote}</small></p>}
      <details><summary>Show the test source</summary><div className="scroll"><pre>{source}</pre></div></details>
    </section>
  );
}
