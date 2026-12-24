import { useCallback, useEffect, useRef, useState } from "react";
import { headline, judgeFix, writeNote } from "../core/note.ts";
import { defaults } from "../core/job.ts";
import { type Port, supervise, without } from "../supervise.ts";
import type { Files, Finding, Job, Options, Result } from "../core/types.ts";
import { download, fromDrop, fromPicker, openWorker } from "./browser.ts";
import { Grid, type Pick, Queries, Reached, nthInFile } from "./Grid.tsx";
import { Panel, type Verdict } from "./Panel.tsx";
import { CanGo, Note, Questions, Stages, Stopped } from "./Parts.tsx";

interface Samples { sample: Files; hanging: Files }
/** A finding as it was first seen, so that a fix is always compared with the time before it. */
interface Seen { finding: Finding; before: Result }

const ROUTE = "app/api/invoices/[id]/route.ts";
const CUSTOMERS: Pick = { kind: "cell", object: "customers", type: "table", key: "member.read" };
const INVOICE: Pick = { kind: "query", file: ROUTE, nth: 0 };

const get = async <T,>(url: string): Promise<T> => {
  const reply = await fetch(url);
  if (!reply.ok) throw new Error(`${url} answered ${reply.status}`);
  return (await reply.json()) as T;
};

export function App() {
  const [samples, setSamples] = useState<Samples | null>(null);
  const [stored, setStored] = useState<Result | null>(null);
  const [job, setJob] = useState<Job | null>(null);
  const [result, setResult] = useState<Result | null>(null);
  const [running, setRunning] = useState<string | null>(null);
  const [progress, setProgress] = useState<Result | null>(null);
  const [problem, setProblem] = useState("");
  const [picked, setPicked] = useState<Pick | null>(null);
  const [seen, setSeen] = useState<Record<string, Seen>>({});
  const [drafts, setDrafts] = useState<Record<string, string>>({});
  const [verdicts, setVerdicts] = useState<Record<string, Verdict>>({});
  /** Fixes that were run and accepted: finding to its text. */
  const [fixes, setFixes] = useState<Record<string, string>>({});
  const [entry, setEntry] = useState<"none" | "files" | "schema">("none");
  const [schema, setSchema] = useState("");
  const [note, setNote] = useState(false);
  const [copied, setCopied] = useState("");
  const [step, setStep] = useState<number | null>(null);
  const port = useRef<Port | null>(null);
  const turn = useRef(0);

  const sampleJob = (files: Files): Job => ({ app: "grooming-app", files, options: defaults() });
  const remember = (next: Result) => setSeen((old) => ({ ...Object.fromEntries(next.findings.map((finding) => [finding.id.replace(/:\d+$/, ""), { finding, before: next }])), ...old }));

  const reset = useCallback((next: Result | null, all: Samples | null) => {
    turn.current++;
    port.current?.stop();
    setJob(all && sampleJob(all.sample));
    setResult(next);
    setRunning(null); setProgress(null); setProblem(""); setPicked(null); setDrafts({}); setVerdicts({}); setFixes({}); setSeen({}); setNote(false); setEntry("none"); setSchema(""); setCopied("");
    if (next) remember(next);
  }, []);

  useEffect(() => {
    Promise.all([get<Result>("/generated/stored-run.json"), get<Samples>("/generated/samples.json")])
      .then(([run, all]) => { setStored(run); setSamples(all); reset(run, all); }, (error: Error) => setProblem(`The stored run did not load: ${error.message}`));
  }, [reset]);

  /** Runs a job in a fresh worker. Gives null when a newer run or a reset took over. */
  const run = async (next: Job): Promise<Result | null> => {
    const mine = ++turn.current;
    port.current?.stop();
    setProblem(""); setProgress(null); setRunning("Start Postgres");
    try {
      const done = await supervise(() => (port.current = openWorker()), next, (event) => {
        if (mine !== turn.current) return;
        if (event.type === "stage") setRunning(event.label);
        if (event.type === "progress") setProgress(event.result);
      });
      return mine === turn.current ? done : null;
    } catch (error) {
      if (mine === turn.current) setProblem((error as Error).message);
      return null;
    } finally {
      if (mine === turn.current) { setRunning(null); setProgress(null); }
    }
  };

  const start = async (next: Job) => {
    reset(null, samples);
    setJob(next);
    const done = await run(next);
    if (done) { setResult(done); remember(done); }
  };
  const change = async (patch: Partial<Options>) => {
    if (!job) return;
    const next = { ...job, options: { ...job.options, ...patch } };
    const done = await run(next);
    if (done) { setJob(next); setResult(done); remember(done); }
  };
  const goOn = async () => {
    const next = job && result && without(job, result.stopped);
    if (!next) return;
    setJob(next);
    const done = await run(next);
    if (done) { setResult(done); remember(done); }
  };

  const idOf = (pick: Pick | null): string => (!pick ? "" : pick.kind === "cell" ? `${pick.type}:${pick.object}` : `query:${pick.file}`);
  const id = idOf(picked);
  const known = seen[id] ?? null;
  const suggestion = (pick: Pick | null): string => (pick?.kind === "query" ? job?.files[pick.file] : seen[idOf(pick)]?.finding.fix?.text) ?? "";

  /** Only a fix that keeps the other side out and lets the own side in changes the result on the page. */
  const tryFix = async (pick: Pick, text: string) => {
    if (!job || !result) return;
    const key = idOf(pick);
    const from = seen[key];
    setDrafts((old) => ({ ...old, [key]: text }));
    setVerdicts(({ [key]: _, ...rest }) => rest);
    const all = { ...fixes, [key]: text };
    const sql = Object.entries(all).filter(([name]) => !name.startsWith("query:")).map(([, fix]) => fix).join("\n");
    const next: Job = {
      ...job,
      files: pick.kind === "query" ? { ...job.files, [pick.file]: text } : job.files,
      options: { ...job.options, fix: sql },
    };
    const after = await run(next);
    if (!after) return;
    const finding = from?.finding ?? { kind: "query", object: pick.kind === "query" ? pick.file : pick.object, id: key, ways: [] } as unknown as Finding;
    const verdict = judgeFix(finding, from?.before ?? result, after);
    setVerdicts((old) => ({ ...old, [key]: verdict }));
    if (verdict.fixed) { setFixes(all); setJob(next); setResult(after); remember(after); }
  };

  const take = async (read: Promise<Files>, name: string) => {
    try {
      const files = await read;
      if (!Object.keys(files).length) return setProblem("No TypeScript, SQL or package.json was found in there.");
      await start({ app: name, files, options: defaults() });
    } catch (error) {
      setProblem(`These files could not be read: ${(error as Error).message}`);
    }
  };

  const open = (pick: Pick) => {
    setPicked(pick);
    // On a narrow screen the panel is below the tables, so the page has to go there.
    const block = matchMedia("(min-width: 1100px)").matches ? "nearest" : "start";
    requestAnimationFrame(() => document.getElementById("proof")?.scrollIntoView({ block, behavior: "smooth" }));
  };
  useEffect(() => { document.querySelector(".panel .verdict")?.scrollIntoView({ block: "nearest", behavior: "smooth" }); }, [verdicts]);

  const steps: { text: string; button: string; go: () => unknown }[] = [
    { text: "Start with the sample: a booking app for grooming salons with six planted faults. Everything runs in this tab.", button: "Review the sample app", go: () => samples && start(sampleJob(samples.sample)) },
    { text: "The headline counts what really happened. Next, look at one cell: customers, read by a member of another salon.", button: "Open the proof", go: () => open(CUSTOMERS) },
    { text: "The panel shows the statement, the user, the rows of Salon B that came back and the policy that let them through. Next, the suggested policy.", button: "Apply the fix", go: () => tryFix(CUSTOMERS, seen[idOf(CUSTOMERS)]?.finding.fix?.text ?? "") },
    { text: "The cell now says kept apart, and Salon A still sees its own rows. A policy that hides everything would also stop Salon B's rows. See what happens then.", button: "Lock everyone out", go: () => tryFix(CUSTOMERS, (seen[idOf(CUSTOMERS)]?.finding.fix?.text ?? "").replace(/using \(.*\);/, "using (false);")) },
    { text: "Refused, because Salon A lost its own rows. Policies do not protect SQL that the server runs. Open a route that takes an id from the address.", button: "Open the invoice route", go: () => open(INVOICE) },
    { text: "The id comes from the address, and the session is never compared. Add the missing comparison and run the route's query again.", button: "Fix the query and run it", go: () => tryFix(INVOICE, seen[idOf(INVOICE)]?.finding.fix?.text ?? "") },
    { text: "No row comes back any more. Now look at what nothing uses, and write the page for the founder.", button: "Write the note", go: () => { setNote(true); requestAnimationFrame(() => document.getElementById("can-go")?.scrollIntoView({ behavior: "smooth" })); } },
  ];
  const tour = step === null ? null : steps[step];
  const busy = running !== null;
  const shown = progress ?? result;
  const query = picked?.kind === "query" ? result?.queries.find((q) => q.file === picked.file && nthInFile(result.queries, q) === picked.nth) ?? null : null;
  const changed = Object.fromEntries(Object.entries(fixes).filter(([key]) => key.startsWith("query:")).map(([key, code]) => [key.slice(6), code]));
  const fixedList = Object.keys(fixes).map((key) => `${seen[key]?.finding.sees ?? key} With the attached fix this no longer works, and the own rows are still there.`);
  const text = result ? writeNote(result, fixedList) : "";

  return (
    <main className={tour ? "touring" : ""} onDragOver={(e) => e.preventDefault()} onDrop={(e) => { e.preventDefault(); const name = e.dataTransfer.items[0]?.webkitGetAsEntry()?.name ?? "dropped app"; void take(fromDrop(e.dataTransfer), name.replace(/\.zip$/, "")); }}>
      <header>
        <h1>Can one customer of this app see another customer's data?</h1>
        <p>Drop in a TypeScript and Postgres app. It is checked in this browser tab. Nothing is uploaded.</p>
        <div className="row">
          <button className="main" disabled={busy || !samples} onClick={() => samples && start(sampleJob(samples.sample))}>Review the sample app</button>
          <button className="quiet" aria-expanded={entry === "files"} onClick={() => setEntry(entry === "files" ? "none" : "files")}>Choose a folder or zip</button>
          <button className="quiet" aria-expanded={entry === "schema"} onClick={() => setEntry(entry === "schema" ? "none" : "schema")}>Paste a schema</button>
        </div>
        <div className="row small">
          <button className="link" onClick={() => setStep(step === null ? 0 : null)}>3-minute tour</button>
          <button className="link" disabled={busy || !samples} onClick={() => samples && start({ app: "hanging-schema", files: samples.hanging, options: defaults() })}>Try a schema that hangs</button>
          <button className="link" onClick={() => { setStep(null); reset(stored, samples); }}>Reset sample data</button>
        </div>
        {entry === "files" && (
          <div className="entry">
            <label>Folder <input type="file" ref={(el) => { el?.setAttribute("webkitdirectory", ""); }} onChange={(e) => e.target.files?.length && void take(fromPicker(e.target.files), e.target.files[0]!.webkitRelativePath.split("/")[0] || "app")} /></label>
            <label>Zip file <input type="file" accept=".zip" onChange={(e) => e.target.files?.length && void take(fromPicker(e.target.files), e.target.files[0]!.name.replace(/\.zip$/, ""))} /></label>
          </div>
        )}
        {entry === "schema" && (
          <form className="entry" onSubmit={(e) => { e.preventDefault(); void start({ app: "pasted schema", files: { "schema.sql": schema }, options: defaults() }); }}>
            <label>SQL schema <textarea rows={8} spellCheck={false} value={schema} onChange={(e) => setSchema(e.target.value)} placeholder="create table ..." /></label>
            <button disabled={!schema.trim()}>Check this schema</button>
          </form>
        )}
      </header>

      {tour && (
        <aside className="tour" aria-label="Tour">
          <p><b>{step! + 1} of {steps.length}.</b> {tour.text}</p>
          <div className="row">
            <button disabled={busy || !result} onClick={() => { void tour.go(); setStep(step! + 1 < steps.length ? step! + 1 : null); }}>{tour.button}</button>
            <button className="quiet" onClick={() => setStep(null)}>End the tour</button>
          </div>
        </aside>
      )}

      {problem && <p className="verdict bad" role="alert">{problem}</p>}
      {!shown && !busy && !problem && <p>Loading the stored run.</p>}
      {(busy || shown) && <Stages result={shown} running={running} />}
      {shown && (
        <>
          {result && !busy && result.stopped && <Stopped result={result} busy={busy} onContinue={job && without(job, result.stopped) ? () => void goOn() : null} />}
          <p className="headline">{busy && !result ? "Working ..." : headline(shown)}</p>
          <p className="where">{result === stored ? "The sample is an invented booking app for dog grooming salons; each salon is a customer. Stored run, made at build time." : busy ? "this run is not finished" : `${shown.app}: ${shown.files} ${shown.files === 1 ? "file" : "files"}, ${shown.lines} lines, ${shown.statements} SQL statements, run in this tab`}</p>
          {result && !busy && !result.owner && result.failures[0] && <p>{result.failures.length === 1 ? "One statement" : `${result.failures.length} statements`} did not load. The first is line {result.failures[0].line}: {result.failures[0].message}.</p>}
          <div className={picked && result ? "split" : ""}>
            <div>
              {result && !busy && <Reached result={result} onPick={open} />}
              <Grid result={shown} picked={picked} onPick={open} />
              <h2>SQL in the server code</h2>
              <Queries result={shown} picked={picked} onPick={open} />
            </div>
            {picked && result && (
              <Panel result={result} picked={picked} query={query} finding={picked.kind === "query" || known?.finding.ways.includes(picked.key) ? known?.finding ?? null : null} source={suggestion(picked)} draft={drafts[id] ?? suggestion(picked)} verdict={verdicts[id] ?? null} busy={busy}
                onDraft={(value) => setDrafts({ ...drafts, [id]: value })} onTry={(value) => void tryFix(picked, value)} onClose={() => setPicked(null)} />
            )}
          </div>
        </>
      )}
      {result && !busy && (
        <>
          <Questions key={result.options.sessionHelpers.join()} result={result} busy={busy} onChange={(patch) => void change(patch)} />
          <CanGo result={result} />
          <section>
            <h2>For the founder</h2>
            <div className="row">
              {!note && <button onClick={() => setNote(true)}>Write the note</button>}
              {note && <button onClick={() => navigator.clipboard.writeText(text).then(() => setCopied("Copied."), () => setCopied("The browser did not allow copying. Select the text below."))}>Copy the note</button>}
              <button className="quiet" disabled={!result.owner} onClick={() => download(result, fixedList, changed)}>Download fixes and test</button>
              <span role="status">{copied}</span>
            </div>
            {note && <Note text={text} />}
          </section>
        </>
      )}
      <footer>The salons, people and rows are invented. The page may only connect to the server it came from, which its own security policy enforces.</footer>
    </main>
  );
}
