"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { BrowserEngine, type EngineState } from "../lib/browser-engine";
import { CSV_HEADER, ownCases } from "../lib/csv";
import { clientNote, NAMES, reviewComment, reviewRecord } from "../lib/explain";
import { keptTest } from "../lib/keep";
import { plantedVersions } from "../lib/planted";
import { RULES } from "../lib/rules";
import { check, checkCases, whatMatters, type CheckResult, type Matter } from "../lib/search";
import { SITUATIONS, tallyTests } from "../lib/situations";
import { ChangeStopped, type Names, type RuleId, type Settings, type Stopped, type TestRun } from "../lib/types";
import { Editor } from "./Editor";
import { FindingView } from "./FindingView";

export interface Attempt { id: string; label: string; note: string; code: string; tests: string; before: string | null }

interface Checked {
  code: string; settings: Settings; seed: number | null; names: Names;
  result: CheckResult; matters: Partial<Record<RuleId, Matter[]>>;
}
interface Tested { code: string; tests: string; run: TestRun | null; stopped: Stopped | null }
interface ExamRow { name: string; expected: RuleId | null; found: RuleId[]; orders: number | null; right: boolean; code: string }

const SHOPS = 300;
const EXAM_SHOPS = 120;
const FIRST_SEED = 7;
const AGREED: Settings = { rounding: "line", maxStatements: 4 };
const ASKING = "Asking the model for a repair";
const TRYING = "Trying your orders";
const MY_ORDERS = `${CSV_HEADER}
5107,Harbor Supply,2026-11-30 02:00:00,4,18.75,12.5,INV-880
5106,Harbor Supply,2026-11-30 02:00:00,1,249.00,12.5,INV-879
5105,Quarry Tools,2026-11-30 02:00:00,10,3.20,5,INV-878
5104,Harbor Supply,2026-11-30 02:00:00,2,64.10,12.5,
5103,Harbor Supply,2026-11-27 15:42:08,6,7.35,12.5,INV-871
5103,Harbor Supply,2026-11-27 15:42:08,1,31.99,12.5,INV-871
5102,Quarry Tools,2026-11-27 11:05:51,3,88.00,5,`;

const title = (rule: RuleId) => RULES.find((r) => r.id === rule)!.title;
const stoppedFrom = (e: unknown): Stopped =>
  e instanceof ChangeStopped ? e.stopped : { message: e instanceof Error ? e.message : String(e), file: null, line: null };

/** Names the line only in a file the reader can open here, not in the harness around it. */
const place = (s: Stopped) => (s.line !== null && s.file?.startsWith("OrderHistory") ? ` (${s.file}, line ${s.line})` : "");

export function Desk({ attempts: recorded }: { attempts: Attempt[] }) {
  const [attempts, setAttempts] = useState(recorded);
  const [currentId, setCurrentId] = useState(recorded[0]!.id);
  const [file, setFile] = useState<"code" | "tests">("code");
  const [settings, setSettings] = useState(AGREED);
  const [php, setPhp] = useState<EngineState>({ is: "loading", percent: 0 });
  const [tested, setTested] = useState<Record<string, Tested>>({});
  const [checked, setChecked] = useState<Record<string, Checked>>({});
  const [stopped, setStopped] = useState<Stopped | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [openRule, setOpenRule] = useState<RuleId | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [myOrders, setMyOrders] = useState(MY_ORDERS);
  const [myBuyer, setMyBuyer] = useState("Harbor Supply");
  const [myErrors, setMyErrors] = useState<string[]>([]);
  const [exam, setExam] = useState<ExamRow[]>([]);
  const [version, setVersion] = useState(0);
  const engine = useRef<BrowserEngine | null>(null);
  const verdict = useRef<HTMLElement>(null);
  /** Goes up with every job and with a reset, so that a job cut off by a reset leaves nothing behind. */
  const turn = useRef(0);
  const said = useRef<HTMLParagraphElement>(null);

  const current = attempts.find((a) => a.id === currentId) ?? attempts[0]!;
  const step = recorded.findIndex((a) => a.id === current.id);

  const runTests = useCallback(async (a: Attempt) => {
    const mine = turn.current;
    try {
      const run = await engine.current!.runTests(a.code, a.tests);
      if (mine !== turn.current) return null;
      setTested((t) => ({ ...t, [a.id]: { code: a.code, tests: a.tests, run, stopped: null } }));
      return run;
    } catch (e) {
      if (mine === turn.current) setTested((t) => ({ ...t, [a.id]: { code: a.code, tests: a.tests, run: null, stopped: stoppedFrom(e) } }));
      return null;
    }
  }, []);

  useEffect(() => {
    engine.current = new BrowserEngine(setPhp);
    const first = recorded.find((a) => `#${a.id}` === window.location.hash) ?? recorded[0]!;
    setCurrentId(first.id);
    void runTests(first);
    return () => engine.current?.close();
  }, [recorded, runTests]);

  // The buttons that lead to a message can be far below it, on a phone more than a screen.
  useEffect(() => { if (message) said.current?.scrollIntoView({ block: "center", behavior: "smooth" }); }, [message]);

  /** One job at a time. `what` is shown while it runs. */
  const during = async (what: string, job: () => Promise<void>) => {
    const mine = ++turn.current;
    setBusy(what); setStopped(null); setMessage(null);
    try { await job(); } catch (e) { if (mine === turn.current) { setStopped(stoppedFrom(e)); toVerdict(); } } finally { if (mine === turn.current) setBusy(null); }
  };

  const keep = async (a: Attempt, result: CheckResult, seed: number | null, names: Names) => {
    const matters: Checked["matters"] = {};
    for (const f of result.findings) matters[f.rule] = await whatMatters(engine.current!, a.code, f.smallest, f.rule, settings);
    setChecked((c) => ({ ...c, [a.id]: { code: a.code, settings, seed, names, result, matters } }));
    setOpenRule(result.findings[0]?.rule ?? null);
    return result;
  };

  const checkAttempt = async (a: Attempt, seed: number) => {
    setBusy(`Trying order list 0 of ${SHOPS}`);
    const result = await check(engine.current!, a.code, settings, {
      seed, cases: SHOPS,
      onProgress: (n) => setBusy(n < SHOPS ? `Trying order list ${n} of ${SHOPS}` : "Looking for the smallest case"),
    });
    return keep(a, result, seed, NAMES);
  };
  const toVerdict = () => verdict.current?.scrollIntoView({ block: "start", behavior: "smooth" });

  const open = (a: Attempt) => {
    const hash = `#${encodeURIComponent(a.id)}`;
    if (window.location.hash !== hash) window.history.pushState(null, "", hash);
    show(a);
  };
  const show = (a: Attempt) => {
    setCurrentId(a.id); setFile("code"); setStopped(null); setMessage(null);
    setOpenRule(checked[a.id]?.result.findings[0]?.rule ?? null);
    if (tested[a.id]?.code !== a.code || tested[a.id]?.tests !== a.tests) void during("Running the agent's tests", async () => { await runTests(a); });
  };
  const back = useRef(() => {});
  back.current = () => {
    const id = decodeURIComponent(window.location.hash.slice(1));
    const a = attempts.find((x) => x.id === id) ?? attempts[0]!;
    if (a.id === current.id) return;
    if (busy !== null) { turn.current++; setBusy(null); engine.current!.restart(); }
    show(a);
  };
  useEffect(() => {
    const go = () => back.current();
    window.addEventListener("popstate", go);
    return () => window.removeEventListener("popstate", go);
  }, []);
  const edit = (text: string) => setAttempts((all) => all.map((a) => (a.id === current.id ? { ...a, [file]: text } : a)));

  const seen = checked[current.id];
  const fresh = seen !== undefined && seen.code === current.code && seen.settings === settings;
  const result = fresh ? seen.result : null;
  const finding = result?.findings.find((f) => f.rule === openRule) ?? result?.findings[0];
  const tests = tested[current.id];
  const testsFresh = tests !== undefined && tests.code === current.code && tests.tests === current.tests;
  const passed = tests?.run?.tests.filter((t) => t.pass).length ?? 0;
  const total = tests?.run?.tests.length ?? 0;
  const triedByTests = useMemo(() => (tests?.run ? tallyTests(tests.run.tried) : {}), [tests]);
  const comment = finding && seen ? reviewComment(finding, seen.matters[finding.rule] ?? [], settings, seen.names) : "";
  const allPass = testsFresh && total > 0 && passed === total;
  const own = seen?.seed === null;
  const note = result ? clientNote(result, { own, testsPass: allPass }) : "";
  const canRun = php.is === "ready" && busy === null;
  const errorLine = (stopped?.file === "OrderHistory.php" || !stopped ? (stopped ?? (testsFresh ? tests.stopped : null))?.line : null) ?? null;

  const askModel = () => during(ASKING, async () => {
    const a = current;
    const mine = turn.current;
    let answer: { source: "model"; label: string; code: string } | { source: "none"; reason: string };
    try {
      const response = await fetch("/api/repair", {
        method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ code: a.code, comment }),
      });
      answer = response.ok ? await response.json() : { source: "none", reason: response.status === 422 ? "The file is too long for the model." : "The server did not answer." };
    } catch {
      answer = { source: "none", reason: "The server could not be reached." };
    }
    if (mine !== turn.current) return;
    if (answer.source === "none") {
      setMessage(`${answer.reason} The rule-based answer stands instead: the comment for the agent below, written from the failing case without a model.`);
      return;
    }
    const repair: Attempt = {
      id: `model-${Date.now()}`, label: `Model ${attempts.filter((x) => x.id.startsWith("model-")).length + 1}`,
      note: `Written by ${answer.label} just now, from the comment for the agent. The new lines are marked.`,
      code: answer.code, tests: a.tests, before: a.code,
    };
    setAttempts((all) => [...all, repair]);
    setCurrentId(repair.id); setFile("code");
    window.history.pushState(null, "", `#${repair.id}`);
    setBusy("Checking the model's repair");
    const run = await runTests(repair);
    if (mine !== turn.current) return;
    if (!run) {
      setMessage(`${answer.label} wrote this repair, and it was refused: the tests cannot run on it.`);
      return;
    }
    const again = await checkAttempt(repair, FIRST_SEED);
    const own = `${run.tests.filter((t) => t.pass).length} of ${run.tests.length} tests pass`;
    setMessage(again.findings.length === 0
      ? `${answer.label} wrote this repair. It counts because the check ran it: ${own} and no agreed rule is broken in ${SHOPS} order lists.`
      : `${answer.label} wrote this repair and the check refused it: ${own}, but it breaks "${again.findings.map((f) => title(f.rule)).join('", "')}".`);
  });

  const keepCase = () => during("Running the tests with the new case", async () => {
    if (!finding) return;
    const text = keptTest(finding, settings);
    const next = { ...current, tests: current.tests.includes(text) ? current.tests : `${current.tests.trimEnd()}\n\n${text}` };
    setAttempts((all) => all.map((a) => (a.id === next.id ? next : a)));
    setFile("tests");
    const run = await runTests(next);
    if (run) setMessage(`The case is now a test in OrderHistoryTest.php. ${run.tests.filter((t) => t.pass).length} of ${run.tests.length} tests pass on this version${run.tests.every((t) => t.pass) ? "" : ". The new one fails here until the code is repaired"}.`);
  });

  const tryMine = () => {
    const { cases, names, errors } = ownCases(myOrders, myBuyer);
    setMyErrors(errors);
    if (errors.length === 0) void during(TRYING, async () => {
      await keep(current, await checkCases(engine.current!, current.code, settings, cases, { keepValues: true }), null, names);
      toVerdict();
    });
  };

  const takeExam = () => during("Testing the checker", async () => {
    setExam([]);
    const versions = plantedVersions(recorded[2]!.code);
    for (const [i, v] of versions.entries()) {
      setBusy(`Testing the checker: version ${i + 1} of ${versions.length}`);
      const { findings } = await check(engine.current!, v.code, AGREED, { seed: FIRST_SEED, cases: EXAM_SHOPS });
      const found = findings.map((f) => f.rule);
      setExam((rows) => [...rows, {
        name: v.name, expected: v.breaks, found, code: v.code,
        orders: findings.find((f) => f.rule === v.breaks)?.smallest.orders.length ?? null,
        right: v.breaks === null ? found.length === 0 : found.includes(v.breaks),
      }]);
    }
  });

  const openPlanted = (row: ExamRow) => {
    const a: Attempt = { id: `planted-${row.name}`, label: row.name, note: "A version from the checker's own exam. The changed lines are marked.", code: row.code, tests: recorded[0]!.tests, before: recorded[2]!.code };
    setAttempts((all) => [...all.filter((x) => x.id !== a.id && !x.id.startsWith("planted-")), a]);
    open(a);
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  const download = async () => {
    if (!seen || !result) return;
    const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(current.code));
    const hash = [...new Uint8Array(digest)].map((b) => b.toString(16).padStart(2, "0")).join("");
    const text = reviewRecord({
      change: `order history, ${current.label.toLowerCase()}`, hash, settings, seed: seen.seed, result,
      tests: testsFresh && tests.run ? `${passed} of ${total} pass` : "not run on this text",
      testsPass: allPass,
      comments: result.findings.map((f) => reviewComment(f, seen.matters[f.rule] ?? [], settings, seen.names)),
    });
    const link = Object.assign(document.createElement("a"), { href: URL.createObjectURL(new Blob([text], { type: "text/markdown" })), download: "review-record.md" });
    link.click();
    URL.revokeObjectURL(link.href);
  };

  const reset = () => {
    turn.current++;
    setAttempts(recorded); setCurrentId(recorded[0]!.id); setFile("code"); setSettings(AGREED); setChecked({}); setTested({});
    setStopped(null); setMessage(null); setMyOrders(MY_ORDERS); setMyBuyer("Harbor Supply"); setMyErrors([]); setExam([]); setBusy(null);
    setVersion((v) => v + 1);
    engine.current!.restart();
    window.history.replaceState(null, "", window.location.pathname);
    void runTests(recorded[0]!);
    window.scrollTo({ top: 0 });
  };

  const breaks = result?.findings.length ?? 0;
  return (
    <main>
      <header>
        <p className="name">Counterexample desk</p>
        <p className="engine" role="status">
          {php.is === "ready" ? "PHP 8.3 is running in your browser" : php.is === "loading" ? `Starting PHP in your browser: ${php.percent}%`
            : <>PHP did not start: {php.why}. <button className="link" onClick={() => { engine.current!.restart(); void runTests(current); }}>Try again</button></>}
        </p>
        <button onClick={reset}>Reset sample data</button>
      </header>

      <section className="lead">
        <h1>The agent&rsquo;s tests pass. Would you merge it?</h1>
        <p>A coding agent wrote the order history for a client&rsquo;s buyer portal: one PHP file behind a GraphQL API. Before your name goes on it, check it against what you agreed with the client.</p>
      </section>

      <div className="tabs" role="tablist" aria-label="Versions of the change">
        {attempts.map((a) => (
          <button key={a.id} role="tab" aria-selected={a.id === current.id} disabled={busy !== null} onClick={() => open(a)}>{a.label}</button>
        ))}
        <span>{current.note}</span>
      </div>

      <section className="verdict" ref={verdict} aria-live="polite">
        <div>
          <h2>The agent&rsquo;s own tests</h2>
          {tests?.stopped && testsFresh ? <p className="big red">They cannot run</p>
            : tests?.run && testsFresh ? <p className={`big ${passed === total ? "green" : "red"}`}>{passed} of {total} pass</p>
              : <p className="big quiet">{php.is === "failed" ? "PHP did not start" : tests && !busy ? "Not run on this text" : "Running"}</p>}
          {tests?.stopped && testsFresh ? <p>{tests.stopped.message}{place(tests.stopped)}</p>
            : testsFresh && tests.run ? <ul>{tests.run.tests.map((t, i) => <li key={i} className={t.pass ? "ok" : "no"}>{t.name}{t.message && <>: <b>{t.message}</b></>}</li>)}</ul> : null}
          {tests && !testsFresh && <button disabled={!canRun} onClick={() => during("Running the agent's tests", async () => { await runTests(current); })}>Run the tests again</button>}
        </div>
        <div>
          <h2>What was agreed with the client</h2>
          {stopped ? <p className="big red">The check stopped</p>
            : !result ? <p className="big quiet">{seen ? "Changed since the last check" : "Not checked yet"}</p>
              : <p className={`big ${breaks ? "red" : "green"}`}>{breaks ? "Do not merge" : "No rule broken"}</p>}
          {stopped ? <p>{stopped.message}{place(stopped)}</p>
            : result ? <p>{breaks
              ? result.findings.map((f) => f.violations[0]!.text).join(" ")
              : <>Tried on {own ? `your orders, at ${result.tried} page ${result.tried === 1 ? "size" : "sizes"}` : `${result.tried} order lists`}. That is evidence, not proof: the table below shows what was tried.
                {testsFresh && !allPass && <b className="red"> The agent&rsquo;s own tests do not all pass, so it is not ready to merge.</b>}</>}</p>
              : <p>The check runs this PHP file on {SHOPS} small, awkward order lists and shows the smallest one that breaks a rule.</p>}
          <div className="row">
            <button className="main" disabled={!canRun} onClick={() => during("Starting", async () => {
              await checkAttempt(current, FIRST_SEED);
              if (!testsFresh) await runTests(current);
            })}>
              {busy ?? "Check against the client's rules"}
            </button>
            {result && breaks === 0 && seen!.seed !== null && <button disabled={!canRun} onClick={() => during("Starting", async () => { await checkAttempt(current, seen!.seed! + 1); })}>Try {SHOPS} others</button>}
            {result && <button onClick={download}>Download review record</button>}
          </div>
        </div>
      </section>

      {message && <p className="message" ref={said} role="status">{message}</p>}

      {finding && seen && (
        <section className="finding">
          <h2>{finding.violations[0]!.text}</h2>
          <p className="quiet">
            {seen.seed === null ? `Broken at ${finding.hits} of ${result!.tried} page sizes. This is the smallest part of your orders that still shows it.`
              : `${finding.hits} of ${result!.tried} order lists break "${title(finding.rule)}". This is the smallest that still does.`}
          </p>
          {breaks > 1 && (
            <div className="row" role="group" aria-label="Broken rules">
              {result!.findings.map((f) => <button key={f.rule} aria-pressed={f.rule === finding.rule} onClick={() => setOpenRule(f.rule)}>{title(f.rule)}</button>)}
            </div>
          )}
          <div className="two">
            <div><FindingView finding={finding} matters={seen.matters[finding.rule] ?? []} settings={settings} names={seen.names} /></div>
            <div>
              <Text title="Comment for the agent" text={comment} />
              <div className="row">
                {step >= 0 && step < 2 && <button className="main" disabled={!canRun} onClick={() => { open(recorded[step + 1]!); toVerdict(); }}>Open attempt {step + 2}, the agent&rsquo;s answer</button>}
                <button disabled={!canRun} onClick={askModel}>{busy === ASKING ? ASKING : "Ask a model to repair it"}</button>
                <button disabled={!canRun} onClick={keepCase}>Keep this case as a test</button>
              </div>
              <Text title="Note for the client" text={note} />
            </div>
          </div>
        </section>
      )}
      {result && breaks === 0 && <section className="finding"><Text title="Note for the client" text={note} /></section>}

      <div className="two work">
        <section>
          <div className="tabs" role="tablist" aria-label="Files">
            <button role="tab" aria-selected={file === "code"} onClick={() => setFile("code")}>OrderHistory.php</button>
            <button role="tab" aria-selected={file === "tests"} onClick={() => setFile("tests")}>OrderHistoryTest.php</button>
            <span>Edit or paste. Your text stays in this browser tab until you reload the page.</span>
          </div>
          <Editor
            name={`${current.id}/${file}/${version}`} label={file === "code" ? "OrderHistory.php" : "OrderHistoryTest.php"}
            value={current[file]} before={file === "code" ? current.before : null} line={file === "code" ? errorLine : null} onChange={edit}
          />
        </section>
        <section>
          <h2>The five agreed rules</h2>
          <ul className="rules">
            {RULES.map((r) => {
              const broken = result?.findings.some((f) => f.rule === r.id);
              return (
                <li key={r.id} className={result ? (broken ? "no" : "ok") : undefined}>
                  <b>{r.title}</b> {result && <em>{broken ? "broken" : "kept"}</em>}
                  <p>{r.text}</p>
                  {r.id === "money" && (
                    <label>Round <select value={settings.rounding} disabled={busy !== null} onChange={(e) => setSettings({ ...settings, rounding: e.target.value as Settings["rounding"] })}>
                      <option value="line">on each line</option><option value="order">once on the order</option>
                    </select></label>
                  )}
                  {r.id === "cost" && (
                    <label>Statements a page, at most <input type="number" min={1} max={20} value={settings.maxStatements} disabled={busy !== null}
                      onChange={(e) => setSettings({ ...settings, maxStatements: Math.min(20, Math.max(1, Math.trunc(Number(e.target.value)) || 1)) })} /></label>
                  )}
                </li>
              );
            })}
          </ul>
        </section>
      </div>

      <section>
        <h2>What the agent&rsquo;s tests tried, and what this check tried</h2>
        <div className="scroll">
          <table className="tried">
            <thead><tr><th>Situation</th><th>In the agent&rsquo;s tests</th><th>In this check</th></tr></thead>
            <tbody>
              {SITUATIONS.map((s) => {
                const byTests = triedByTests[s.id];
                return (
                  <tr key={s.id}>
                    <td>{s.text}</td>
                    <td>{!tests?.run ? "not run" : byTests ? `${byTests} ${byTests === 1 ? "list" : "lists"}` : <b className="red">never</b>}</td>
                    <td>{result ? `${result.situations[s.id]} of ${result.tried} ${own ? "page sizes" : "lists"}` : "not checked yet"}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        <p className="quiet">Why orders share a second: an import can write one time on a whole batch.</p>
      </section>

      <section>
        <h2>Try your own orders</h2>
        <p>One line for each order line, from a spreadsheet or a CSV file. The change runs on them at up to 10 page sizes, starting with one order a page. They stay in this browser tab.</p>
        <textarea aria-label="Your orders" rows={9} value={myOrders} onChange={(e) => setMyOrders(e.target.value)} spellCheck={false} />
        <div className="row">
          <label>Signed in as <input value={myBuyer} onChange={(e) => setMyBuyer(e.target.value)} /></label>
          <label>CSV file <input type="file" accept=".csv,text/csv,text/plain" onChange={async (e) => {
            const chosen = e.target.files?.[0];
            if (!chosen) return;
            if (chosen.size > 200_000) setMyErrors(["The file is larger than 200 KB."]);
            else { setMyOrders(await chosen.text()); setMyErrors([]); }
            e.target.value = "";
          }} /></label>
          <button className="main" disabled={!canRun} onClick={tryMine}>{busy === TRYING ? TRYING : "Try my orders"}</button>
        </div>
        {myErrors.length > 0 && <ul className="errors" role="alert">{myErrors.slice(0, 8).map((e) => <li key={e}>{e}</li>)}{myErrors.length > 8 && <li>and {myErrors.length - 8} more</li>}</ul>}
      </section>

      <section>
        <h2>Who checks the checker?</h2>
        <p>Ten versions of the same file: two correct ones, written differently, and eight with one planted fault each. The check runs {EXAM_SHOPS} order lists on each. It must clear the first two and catch the rest.</p>
        <button disabled={!canRun} onClick={takeExam}>{busy?.startsWith("Testing the checker") ? busy : "Test the checker"}</button>
        {exam.length > 0 && (
          <div className="scroll">
            <table>
              <thead><tr><th>Version</th><th>Should break</th><th>Check says</th><th>Smallest case</th><th>Result</th><th></th></tr></thead>
              <tbody>
                {exam.map((r) => (
                  <tr key={r.name}>
                    <td>{r.name}</td><td>{r.expected ? title(r.expected) : "nothing"}</td>
                    <td>{r.found.length ? r.found.map(title).join(", ") : "nothing broken"}</td>
                    <td>{r.orders === null ? "" : `${r.orders} ${r.orders === 1 ? "order" : "orders"}`}</td>
                    <td className={r.right ? "green" : "red"}>{r.right ? "right" : "wrong"}</td>
                    <td><button className="link" disabled={!canRun} onClick={() => openPlanted(r)}>Open</button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <footer>The client, the companies, the orders and the agent&rsquo;s attempts are invented. The three attempts were written beforehand; the check runs live.</footer>
    </main>
  );
}

function Text({ title: heading, text }: { title: string; text: string }) {
  const [copied, setCopied] = useState(false);
  useEffect(() => setCopied(false), [text]);
  const box = useRef<HTMLTextAreaElement>(null);
  const copy = async () => {
    try { await navigator.clipboard.writeText(text); setCopied(true); } catch { box.current?.select(); }
  };
  return (
    <div className="text">
      <div className="row"><h3>{heading}</h3><button className="link" onClick={copy}>{copied ? "Copied" : "Copy"}</button></div>
      <textarea ref={box} readOnly value={text} aria-label={heading} rows={Math.min(18, text.split("\n").reduce((n, l) => n + 1 + Math.floor(l.length / 45), 0))} />
    </div>
  );
}
