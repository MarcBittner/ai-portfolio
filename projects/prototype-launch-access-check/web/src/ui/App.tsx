import { useCallback, useEffect, useRef, useState } from "react";
import { compare, decide, launchNote, tally } from "../engine/decide";
import { quickFix, writeRepair, type Repair } from "../engine/repair";
import type { RunResult } from "../engine/run";
import type { Agreement } from "../engine/types";
import bundled from "../sample-result.json";
import { AccessGrid } from "./AccessGrid";
import { runInWorker, type Problem } from "./client";
import { Findings } from "./Findings";
import { CopyButton, download } from "./parts";
import { keep, restore, SAMPLE, untouched, type RepairSource, type Run, type Saved } from "./state";

const FIRST = bundled as unknown as RunResult;
type Stage = "built" | "repaired";

export function App() {
  const [saved, setSaved] = useState<Saved>(restore);
  const [run, setRun] = useState<Run>(() => ({ base: untouched(saved) ? FIRST : null, after: null, ms: 0, bundled: true }));
  const [busy, setBusy] = useState("Starting PostgreSQL in your browser");
  const [problem, setProblem] = useState<Problem | null>(null);
  const [stage, setStage] = useState<Stage>("built");
  const [written, setWritten] = useState<Repair | null>(null);
  const [draft, setDraft] = useState(saved.repair);
  const [ownOpen, setOwnOpen] = useState(false);
  const [ownSql, setOwnSql] = useState(untouched(saved) ? "" : saved.sql);
  const [ownGrant, setOwnGrant] = useState(saved.autoGrant);
  const [openFinding, setOpenFinding] = useState("");
  const turn = useRef(0);
  const top = useRef<HTMLDivElement>(null);
  const findingsAt = useRef<HTMLElement>(null);
  const repairAt = useRef<HTMLElement>(null);
  const ownAt = useRef<HTMLElement>(null);

  /** Runs the prototype, and the repaired copy when there is a repair. Only the newest request may change the page. */
  const check = useCallback(async (next: Saved, words: string, reuse: RunResult | null = null) => {
    const mine = ++turn.current;
    setSaved(next);
    keep(next);
    setBusy(words);
    setProblem(null);
    const input = { sql: next.sql, agreement: next.agreement, autoGrant: next.autoGrant };
    let ms = 0;
    let base = reuse;
    if (!base) {
      const o = await runInWorker(input);
      if (mine !== turn.current) return null;
      if ("problem" in o) {
        setRun({ base: null, after: null, ms: 0, bundled: false });
        setProblem(o.problem);
        setBusy("");
        return null;
      }
      base = o.result;
      ms += o.ms;
      if (!next.agreement) {
        next = { ...next, agreement: base.agreement };
        setSaved(next);
        keep(next);
      }
    }
    let after: RunResult | null = null;
    if (next.repair.trim()) {
      const o = await runInWorker({ ...input, agreement: base.agreement, repair: next.repair });
      if (mine !== turn.current) return null;
      if ("problem" in o) setProblem(o.problem);
      else { after = o.result; ms += o.ms; }
    }
    setRun({ base, after, ms, bundled: false });
    setStage(after ? "repaired" : "built");
    setBusy("");
    return base;
  }, []);

  useEffect(() => { void check(restore(), "Starting PostgreSQL in your browser"); }, [check]);

  const shown = stage === "repaired" && run.after ? run.after : run.base;
  const agreement = saved.agreement ?? shown?.agreement ?? null;
  const decision = shown && agreement ? decide(shown.report, { ...shown.agreement, confirmed: agreement.confirmed }, saved.live, saved.answered, stage === "repaired" ? run.base?.report : null) : null;
  const count = shown && tally(shown.report);
  const moved = run.base && run.after && compare(run.base.report, run.after.report);
  const broke = run.base && run.after ? run.after.report.findings.filter((f) => !run.base!.report.findings.some((b) => b.id === f.id)) : [];
  const scroll = (to: React.RefObject<HTMLElement | null>) => requestAnimationFrame(() => to.current?.scrollIntoView({ behavior: "smooth", block: "start" }));

  const tryRepair = async (sql: string, source: RepairSource, detail: Repair | null) => {
    setDraft(sql);
    setWritten(detail);
    await check({ ...saved, repair: sql, repairSource: source, repairFor: JSON.stringify(run.base?.agreement) }, "Trying the repair on a copy", run.bundled ? null : run.base);
    scroll(top);
  };
  const useQuick = () => run.base && void tryRepair(quickFix(run.base.schema), "quick", null);
  const useWritten = () => {
    if (!run.base) return;
    const r = writeRepair(run.base.schema, run.base.agreement, run.base.report);
    void tryRepair(r.sql, "written", r);
  };
  const dropRepair = () => {
    setDraft("");
    setWritten(null);
    void check({ ...saved, repair: "", repairSource: "none" }, "Going back to the prototype as built", run.bundled ? null : run.base);
  };
  const changeAgreement = (a: Agreement) => void check({ ...saved, agreement: a }, "Trying the changed agreement");
  const reset = () => {
    setDraft(""); setWritten(null); setOwnOpen(false); setOwnSql(""); setOwnGrant(true); setOpenFinding("");
    setRun({ base: FIRST, after: null, ms: 0, bundled: true });
    setStage("built");
    void check(SAMPLE, "Running the sample again");
    window.scrollTo({ top: 0 });
  };
  const checkOwn = () => {
    setDraft(""); setWritten(null); setOpenFinding("");
    void check({ ...SAMPLE, name: "Your prototype", sql: ownSql, agreement: null, autoGrant: ownGrant, live: saved.live }, "Building your database")
      .then((ok) => { if (ok) scroll(top); });
  };
  const openOwn = () => { setOwnOpen(true); scroll(ownAt); };
  const isSample = saved.name === SAMPLE.name;
  const unkept = stage === "repaired" && saved.repairSource === "written" && !!run.after && run.after.report.findings.length > 0;
  const stale = unkept && saved.repairFor !== JSON.stringify(run.base?.agreement);
  const note = shown && decision && agreement ? launchNote(saved.name, decision, shown.report, agreement, stage === "repaired" ? written : null) : "";

  return (
    <main>
      <header>
        <h1>Can this prototype go live?</h1>
        <p>
          A colleague built it with an AI coding tool on Supabase. Before educators use it, this page builds its database in your
          browser, tries to get in as a visitor, an educator and your own staff, and compares what they reach with what you agreed.
        </p>
        <div className="bar">
          <span className="what"><b>{saved.name}</b>{isSample ? " (sample, all invented)" : " (your SQL, kept in this tab)"}</span>
          <fieldset className="seg" aria-label="Where is it now?">
            <button aria-pressed={!saved.live} onClick={() => { const n = { ...saved, live: false }; setSaved(n); keep(n); }}>Not live yet</button>
            <button aria-pressed={saved.live} onClick={() => { const n = { ...saved, live: true }; setSaved(n); keep(n); }}>Real people use it</button>
          </fieldset>
          <button className="plain" onClick={openOwn}>Check your own SQL</button>
          <button className="plain" onClick={reset}>Reset sample data</button>
        </div>
      </header>

      <div ref={top} className="anchor" />
      {run.after && (
        <div className="stages" role="group" aria-label="Which version">
          <button aria-pressed={stage === "built"} onClick={() => setStage("built")}>As built</button>
          <button aria-pressed={stage === "repaired"} onClick={() => setStage("repaired")}>
            {{ quick: "After the quick fix", written: "After the written repair", edited: "After your repair", none: "After" }[saved.repairSource]}
          </button>
        </div>
      )}

      {problem && problem.where !== "repair" && <Trouble p={problem} onFix={problem.where === "prototype" && !isSample ? openOwn : undefined} />}

      {decision && count && shown && (
        <section className={`verdict ${decision.verdict}`} aria-live="polite">
          <h2>{decision.headline}</h2>
          <p className="because">{decision.because}</p>
          {stage === "repaired" && moved && (
            <p className="moved">
              Against the prototype as built: <b>{moved.closed} faults closed</b>, {moved.open} still open, <b className={moved.broken ? "bad" : ""}>{moved.broken} newly broken</b>.
            </p>
          )}
          {stage === "repaired" && broke.map((f) => <p className="worst" key={f.id}>New: {f.title}.</p>)}
          {!(stage === "repaired" && broke.length) && shown.report.findings[0] && <p className="worst">{shown.report.findings[0].title}</p>}
          {stale && <p className="moved">The repair was written for the earlier agreement. Press "Write the repair" again.</p>}
          {unkept && !stale && <p className="moved">The repair follows the agreement, but no set of rules can keep this part of it. "Show the proof" says why. Change the agreement below.</p>}
          <div className="acts">
            {shown.report.findings[0] && (
              <button className="main" onClick={() => { setOpenFinding(shown.report.findings[0].id); scroll(findingsAt); }}>Show the proof</button>
            )}
            {run.base && run.base.report.findings.length > 0 && <>
              <button onClick={useQuick} disabled={!!busy}>Try the quick fix</button>
              <button onClick={useWritten} disabled={!!busy}>Write the repair</button>
            </>}
            {run.after && <button onClick={() => scroll(repairAt)}>See the repair SQL</button>}
          </div>
          {run.base && run.base.report.findings.length > 0 && (
            <p className="fine">Quick fix: switch row level security on and nothing else, as the dashboard's warning asks. Repair: new rules, written from the agreement below.</p>
          )}
          <details open={saved.live || stage === "repaired"} key={`${decision.verdict}${stage}`}>
            <summary>What to do next</summary>
            <ol>{decision.next.map((n) => <li key={n}>{n}</li>)}</ol>
          </details>
        </section>
      )}
      <p className="status" role="status">
        {busy ? <><span className="spin" aria-hidden="true" /> {busy}…{run.bundled && run.base ? " Until it is done you see the result of the run made when this page was built." : ""}</>
          : shown ? `Checked just now in your browser in ${(run.ms / 1000).toFixed(1)} s: ${shown.report.requests} requests as ${shown.report.people.length} people, each undone again.` : ""}
      </p>

      {shown && agreement && <>
        {!agreement.confirmed && (
          <section className="guess">
            <h2>First: is this what you agreed?</h2>
            <p>
              The list under "Who may do what" is a guess from your column names: strangers get nothing, people get their own rows, staff read.
              Correct it there. The answer above is only as good as this list.
            </p>
            <button className="main" disabled={!!busy} onClick={() => changeAgreement({ ...agreement, confirmed: true })}>The agreement is right</button>
          </section>
        )}
        <section ref={findingsAt} className="anchor">
          <h2>What is wrong, worst first</h2>
          <Findings report={shown.report} open={openFinding} onOpen={setOpenFinding}
            answered={saved.answered} onAnswer={(id, yes) => {
              const n = { ...saved, answered: yes ? [...saved.answered, id] : saved.answered.filter((x) => x !== id) };
              setSaved(n); keep(n);
            }} />
        </section>
        <section>
          <h2>Who may do what</h2>
          <AccessGrid result={shown} agreement={agreement} onChange={changeAgreement} busy={!!busy} />
        </section>
      </>}

      {(run.base || draft) && (
        <section ref={repairAt} className="anchor">
          <h2>The repair</h2>
          <p>
            A repair is tried on a fresh copy, and every promise is tried again, so a fix that locks people out shows up here and not on launch day.
            Use one of the buttons, or write your own SQL.
          </p>
          <div className="acts">
            <button onClick={useQuick} disabled={!!busy || !run.base}>Try the quick fix</button>
            <button onClick={useWritten} disabled={!!busy || !run.base}>Write the repair</button>
            {run.after && <button onClick={dropRepair} disabled={!!busy}>Remove the repair</button>}
          </div>
          {written && run.after && saved.repairSource === "written" && (
            <ul className="changes">
              {written.changed.map((c) => <li key={c.table}><b>{c.table}</b>: {c.what}</li>)}
              {written.left.length > 0 && <li><b>{written.left.join(", ")}</b>: left alone, every promise there was kept.</li>}
            </ul>
          )}
          {problem?.where === "repair" && <Trouble p={problem} />}
          <label htmlFor="repair">Repair SQL</label>
          <textarea id="repair" spellCheck={false} rows={draft ? 16 : 4} value={draft} onChange={(e) => setDraft(e.target.value)} placeholder="alter table ..." />
          <div className="acts">
            <button disabled={!!busy || !draft.trim() || draft === saved.repair} onClick={() => void tryRepair(draft, "edited", null)}>Try my edited SQL</button>
            <CopyButton text={draft} label="Copy the SQL" />
            <button disabled={!draft.trim()} onClick={() => download("access_repair.sql", draft)}>Save as file</button>
          </div>
        </section>
      )}

      {note && (
        <section>
          <h2>Launch note</h2>
          <p>For the product manager and the file: the decision, the reasons and the agreement, for the version shown above.</p>
          <pre className="note" tabIndex={0}>{note}</pre>
          <div className="acts">
            <CopyButton text={note} label="Copy the note" />
            <button onClick={() => download("launch_note.md", note)}>Save as file</button>
          </div>
        </section>
      )}

      <section ref={ownAt} className="anchor">
        <h2>Check your own SQL</h2>
        {!ownOpen ? <button onClick={() => setOwnOpen(true)}>Open the SQL box</button> : <>
          <p>
            Paste the migrations, or the output of <code>supabase db dump</code>. It runs in PostgreSQL inside this browser tab. This site has no address that
            would take it. Sample rows are made for empty tables, so leave real people's data out.
          </p>
          <label htmlFor="own">Migration SQL</label>
          <textarea id="own" spellCheck={false} rows={12} value={ownSql} onChange={(e) => setOwnSql(e.target.value)} placeholder="create table ..." />
          <label className="tick">
            <input type="checkbox" checked={ownGrant} onChange={(e) => setOwnGrant(e.target.checked)} />
            <span>The project gives new tables to the public key by itself (the default for projects made before 30 May 2026)</span>
          </label>
          <div className="acts">
            <button className="main" disabled={!!busy || !ownSql.trim()} onClick={checkOwn}>Check this SQL</button>
            <button onClick={() => setOwnSql(SAMPLE.sql)}>Start from the sample's SQL</button>
            <label className="file">Open a .sql file
              <input type="file" accept=".sql,.txt,text/plain" onChange={(e) => {
                const f = e.target.files?.[0];
                e.target.value = "";
                if (f) void f.slice(0, 1_000_000).text().then(setOwnSql);
              }} />
            </label>
          </div>
          {shown && shown.report.skipped.length > 0 && !isSample && (
            <p className="fine">Left out, because access does not depend on it: {shown.report.skipped.join("; ")}</p>
          )}
        </>}
      </section>

      <footer>
        <p>
          This checks tables and views in the schema "public". It does not look at files, Edge Functions, sign-up settings, keys in the page or hosting. Writes are tried on up to
          6 rows a person may touch and 6 they may not, per table.
        </p>
      </footer>
    </main>
  );
}

function Trouble({ p, onFix }: { p: Problem; onFix?: () => void }) {
  const where = { prototype: "the prototype's SQL", repair: "the repair", check: "" }[p.where];
  return (
    <div className="trouble" role="alert">
      <b>{p.line ? `Stopped at line ${p.line} of ${where}.` : "The check did not finish."}</b> {p.message}
      {p.statement && <pre>{p.statement}</pre>}
      {p.where === "repair" && <p>The repair was not applied. The result above is the prototype as built.</p>}
      {onFix && <button onClick={onFix}>Go to the SQL</button>}
    </div>
  );
}
