import { useEffect, useRef, useState } from "react";
import { addTest, storedTests } from "../core/sample-tests.ts";
import { tell } from "../core/sentences.ts";
import type { MeasuredChange, Measurement, OneRun } from "../engine/measure.ts";
import type { Files } from "../engine/types.ts";
import { runHere } from "./engine.ts";
import { changeDiff, Diff } from "./ui.tsx";

const ASKING = "Asking the model";

interface Trial { by: string; correct: OneRun; wrong: OneRun; accepted: boolean; problem: string }

interface Props {
  files: Files;
  change: MeasuredChange;
  lines: Measurement["lines"];
  accept: (testFile: string, text: string, by: string) => void;
  measureAgain: () => void;
  busy: boolean;
  /** Who wrote the test that was accepted and is not measured yet. */
  waiting: string | null;
  outcome: string | null;
}

export function ChangeView({ files, change, lines, accept, measureAgain, busy, waiting, outcome }: Props) {
  const testFile = change.file.replace(/\.ts$/, ".test.ts");
  const saved = files[testFile] ?? "";
  const stored = storedTests.find((one) => one.file === change.file && one.place === change.place);
  const [run, setRun] = useState<OneRun | null>(null);
  const [text, setText] = useState(saved);
  const [by, setBy] = useState("you");
  const [trials, setTrials] = useState<Trial[]>([]);
  const [working, setWorking] = useState("");
  const [trouble, setTrouble] = useState("");
  const asking = useRef<AbortController | null>(null);
  const editor = useRef<HTMLTextAreaElement>(null);
  const alive = useRef(true);
  useEffect(() => { alive.current = true; return () => { alive.current = false; asking.current?.abort(); }; }, []);

  const line = lines[change.file];
  const covered = line && line.total > 0 ? Math.round((line.covered / line.total) * 100) : 0;
  const locked = busy || working !== "";
  const waitsForModel = working.startsWith(ASKING);

  async function work<T>(what: string, action: () => Promise<T>): Promise<void> {
    setWorking(what);
    setTrouble("");
    try {
      await action();
    } catch (error) {
      if (!(error instanceof DOMException && error.name === "AbortError")) setTrouble(error instanceof Error ? error.message : String(error));
    } finally {
      setWorking("");
    }
  }

  async function check(candidate: string, author: string): Promise<Trial> {
    const tried = { ...files, [testFile]: candidate };
    const correct = await runHere(tried, null, testFile);
    const wrong = await runHere(tried, change.key, testFile);
    const notices = wrong.failed.length > 0 || wrong.stopped;
    const problem = !passes(correct)
      ? `It does not pass on the correct code: ${correct.stopped ? "it did not end" : (correct.failed[0]?.error ?? "no test was found")}`
      : notices ? "" : "It passes on the wrong change too, so it does not notice the mistake.";
    const trial = { by: author, correct, wrong, accepted: problem === "", problem };
    if (!alive.current) return trial;
    setTrials((known) => [...known, trial]);
    if (trial.accepted) accept(testFile, candidate, author);
    return trial;
  }

  function put(candidate: string, author: string) {
    setText(candidate);
    setBy(author);
    requestAnimationFrame(() => { if (editor.current) editor.current.scrollTop = editor.current.scrollHeight; });
  }

  const useStored = () => work("Running the stored test", async () => {
    const candidate = addTest(saved, stored!.code);
    setTrials([]);
    put(candidate, "stored");
    await check(candidate, "stored");
  });

  const askModel = () => work(ASKING, async () => {
    setTrials([]);
    const stop = asking.current = new AbortController();
    const [before, after] = ["-", "+"].map((sign) => changeDiff(files[change.file]!, change).filter((text) => text.startsWith(sign)).map((text) => text.slice(2)).join("\n").slice(0, 1_000));
    const tries: { code: string; problem: string }[] = [];
    for (let attempt = 1; attempt <= 3; attempt += 1) {
      setWorking(`${ASKING}, try ${attempt} of 3. This can take a minute`);
      const response = await fetch("/api/suggest-test", {
        method: "POST", signal: stop.signal, headers: { "content-type": "application/json" },
        body: JSON.stringify({ part: change.file.split("/")[1], testFile: saved, change: { file: change.file, line: change.line, before, after }, tries }),
      });
      if (stop.signal.aborted) return;
      const answer = (await response.json()) as { code?: string; by?: string; error?: string };
      if (!response.ok || !answer.code) throw new Error(`${answer.error ?? "The model gave no answer."} ${stored ? "Press Use the stored test, or write one." : "Write a test yourself."}`);
      if (stop.signal.aborted) return;
      const candidate = addTest(saved, answer.code);
      put(candidate, `model (${answer.by})`);
      const trial = await check(candidate, `model (${answer.by})`);
      if (trial.accepted || stop.signal.aborted) return;
      tries.push({ code: answer.code, problem: trial.problem.slice(0, 1_000) });
    }
    throw new Error(`The model did not find a test in three tries. ${stored ? "Press Use the stored test, or write one." : "Write a test yourself."}`);
  });

  return (
    <>
      <section id="step-0">
        <h2>The wrong change: {tell(change)}</h2>
        <p><code>{change.file}</code>, line {change.line}. Lines of this file that the tests run: <strong>{covered} %</strong> ({line?.covered ?? 0} of {line?.total ?? 0}).</p>
        <Diff lines={changeDiff(files[change.file]!, change)} />
        <button className="main" disabled={locked} onClick={() => work("Running all tests on the wrong change", async () => setRun(await runHere(files, change.key)))}>Run all tests on it</button>
        {busy && <p className="working">Measuring in this tab first ...</p>}
        {run && <RunResult run={run} />}
      </section>

      <section id="step-1">
        <h2>Write the missing test</h2>
        <p>A test is accepted only if it passes on the correct code and fails on the wrong change. Both runs happen in this tab.</p>
        <div className="actions">
          <button disabled={locked} onClick={askModel}>Ask the model for a test</button>
          <button disabled={locked || !stored} onClick={useStored}>Use the stored test</button>
          {waitsForModel && <button onClick={() => asking.current?.abort()}>Stop asking</button>}
          {!stored && <span className="note">There is no stored test for <code>{change.place}</code>.</span>}
        </div>
        <label className="editor"><code>{testFile}</code>
          <textarea ref={editor} spellCheck={false} rows={18} value={text} onChange={(event) => { setText(event.target.value); setBy("you"); }} />
        </label>
        <button disabled={locked || text === saved} onClick={() => work("Running your test", async () => { setTrials([]); await check(text, by); })}>Try this test</button>
        <div aria-live="polite">
          {(working || busy) && <p className="working">{working || "Measuring in this tab"} ...</p>}
          {trouble && <p className="trouble" role="alert">{trouble}</p>}
          {trials.map((trial, index) => (
            <div key={index} className={`trial ${trial.accepted ? "good" : "bad"}`}>
              <strong>{trial.accepted ? "Accepted." : "Not accepted."}</strong> Written by: {trial.by}.
              <ul className="plain">
                <li>Correct code: {trial.correct.passed.length === 0 && trial.correct.failed.length === 0 && !trial.correct.stopped ? "no test was found" : passes(trial.correct) ? `all ${trial.correct.passed.length} tests pass` : `fails (${trial.correct.failed[0]?.error ?? "did not end"})`}</li>
                <li>Wrong change: {!passes(trial.correct) ? "not judged, the test has to pass on the correct code first" : trial.wrong.failed.length > 0 ? `noticed by "${trial.wrong.failed[0]!.key.split(" > ").at(-1)}"` : trial.wrong.stopped ? "noticed, the test did not end" : "nobody notices"}</li>
              </ul>
              {trial.problem}
            </div>
          ))}
        </div>
      </section>

      <section id="step-2">
        <h2>Measure again</h2>
        <p>{waiting ? `The new test (written by: ${waiting}) is in the test file. The table still shows the numbers from before.` : "After a test is accepted, the part is measured again with it."}</p>
        <button className="main" disabled={locked || !waiting} onClick={measureAgain}>Measure again</button>
        {outcome && <p className="outcome" role="status">{outcome}</p>}
      </section>
    </>
  );
}

const passes = (run: OneRun) => run.failed.length === 0 && !run.stopped && run.passed.length > 0;

function RunResult({ run }: { run: OneRun }) {
  const byFile = new Map<string, number>();
  for (const key of run.passed) byFile.set(key.split(" > ")[0]!, (byFile.get(key.split(" > ")[0]!) ?? 0) + 1);
  return (
    <div role="status" className={`trial ${run.failed.length || run.stopped ? "good" : "bad"}`}>
      {run.failed.length > 0 && <strong>Noticed by "{run.failed[0]!.key}". The run stops at the first failure.</strong>}
      {run.stopped && <strong>The tests did not end and were stopped. That counts as noticed.</strong>}
      {run.failed.length === 0 && !run.stopped && <strong>All {run.passed.length} tests pass. Nobody would have noticed.</strong>}
      {" "}{run.ms.toFixed(0)} ms, in this tab.
      <details><summary>The tests that passed</summary><ul className="plain">{[...byFile].map(([file, count]) => <li key={file}>{count} in <code>{file}</code></li>)}</ul></details>
    </div>
  );
}
