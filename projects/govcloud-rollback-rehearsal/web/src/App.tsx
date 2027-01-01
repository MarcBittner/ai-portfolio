import { useCallback, useEffect, useRef, useState } from "react";
import { applyEdits } from "./core/manifests.ts";
import { changeRecord, fingerprints, type Applied, type Rewrite } from "./core/record.ts";
import type { Report } from "./core/rehearse.ts";
import { cleanUpName } from "./core/rewrite.ts";
import { parseMigrations } from "./core/sql.ts";
import type { Bundle, FileKey, Finding } from "./core/types.ts";
import { engine, type Problem } from "./engine.ts";
import { Files } from "./Files.tsx";
import { Findings } from "./Findings.tsx";
import { askModel } from "./model.ts";
import { RewritePanel, type Draft } from "./RewritePanel.tsx";
import { SAMPLES } from "./sample/index.ts";
import { Steps } from "./Steps.tsx";

interface State {
  bundle: Bundle;
  report: Report;
  applied: Applied[];
  rewrite: Rewrite | null;
}

const show = (id: string) => requestAnimationFrame(() => document.getElementById(id)?.scrollIntoView({ behavior: "smooth", block: "start" }));

export function App() {
  const [sample, setSample] = useState<string>(SAMPLES[0].id);
  const [text, setText] = useState<Bundle>(SAMPLES[0].bundle);
  const [state, setState] = useState<State | null>(null);
  const [past, setPast] = useState<State[]>([]);
  const [busy, setBusy] = useState("Starting PostgreSQL inside this page and rehearsing the sample release. The first time this downloads about 5 MB.");
  const [problem, setProblem] = useState<Problem | null>(null);
  const [draft, setDraft] = useState<Draft | null>(null);
  const [tab, setTab] = useState<FileKey>("candidate");
  const [selected, setSelected] = useState(0);
  const turn = useRef(0);

  const rehearse = useCallback(async (bundle: Bundle, applied: Applied[], rewrite: Rewrite | null, keep: State | null, why: string) => {
    const mine = ++turn.current;
    setBusy(why);
    setProblem(null);
    setDraft(null);
    try {
      const report = await engine.rehearse(bundle);
      if (mine !== turn.current) return;
      if (keep) setPast((p) => [...p, keep]);
      setState({ bundle, report, applied, rewrite });
      setText(bundle);
      const open = report.stop ?? report.steps.findIndex((s) => !s.back.ok || !s.back.proven);
      setSelected(open < 0 ? report.steps.length - 1 : open);
    } catch (e) {
      if (mine !== turn.current) return;
      const p = e as Problem;
      setProblem(p);
      if (p.file) {
        setTab(p.file);
        show("files");
      }
    }
    if (mine === turn.current) setBusy("");
  }, []);

  const load = useCallback((id: string) => {
    const s = SAMPLES.find((x) => x.id === id) ?? SAMPLES[0];
    setSample(s.id);
    setText(s.bundle);
    setPast([]);
    engine.cancel();
    void rehearse(s.bundle, [], null, null, `Rehearsing ${s.id}.`);
  }, [rehearse]);

  useEffect(() => load(SAMPLES[0].id), [load]);

  const fix = (findings: Finding[]) => {
    if (!state) return;
    const edits = findings.flatMap((f) => f.fix?.edits ?? []);
    const applied = findings.filter((f) => f.fix).map((f) => ({ object: f.object, title: f.title, found: f.found, label: f.fix!.label }));
    void rehearse({ ...state.bundle, candidate: applyEdits(state.bundle.candidate, edits) }, [...state.applied, ...applied], state.rewrite, state, "Rehearsing with the corrected values.");
    show("top");
  };

  const write = async () => {
    if (!state) return;
    const mine = ++turn.current;
    const { bundle, report } = state;
    setProblem(null);
    setBusy("Rewriting the migration by fixed rules, then testing it.");
    try {
      const made = await engine.rules(bundle);
      const verdict = "refused" in made ? null : await engine.check(bundle, made, [report.from, report.to]);
      if (mine !== turn.current) return;
      const source = "Written by fixed rules, not by a model";
      setDraft("refused" in made ? { refused: made.refused, source } : { proposal: made, ...verdict!, source });
      show("rewrite");
    } catch (e) {
      if (mine === turn.current) setProblem(e as Problem);
    }
    if (mine === turn.current) setBusy("");
  };

  const ask = async () => {
    if (!state || !draft) return;
    const mine = ++turn.current;
    const { bundle, report } = state;
    setProblem(null);
    setBusy("Asking a model. This can take up to 50 seconds.");
    const answer = await askModel(bundle);
    let note = "reason" in answer ? `No answer from a model: ${answer.reason}.` : "";
    let next: Draft | null = null;
    if ("proposal" in answer) {
      try {
        if (mine === turn.current) setBusy("Testing what the model wrote.");
        const verdict = await engine.check(bundle, answer.proposal, [report.from, report.to]);
        const bad = verdict.checks.find((c) => !c.ok);
        if (bad) note = `The draft of the model (${answer.label}) was refused. "${bad.label}" failed${bad.detail ? `: ${bad.detail}` : ""}.`;
        else next = { proposal: answer.proposal, ...verdict, source: `Written by a model (${answer.label}), tested by this page` };
      } catch (e) {
        note = `The draft of the model (${answer.label}) was refused: ${(e as Problem).message}`;
      }
    }
    if (mine !== turn.current) return;
    setDraft(next ?? { ...draft, note: `${note} ${"refused" in draft ? "" : "You still see the version above."}`.trim() });
    setBusy("");
    show("rewrite");
  };

  const use = () => {
    if (!state || !draft || "refused" in draft) return;
    const rewrite: Rewrite = { proposal: draft.proposal, checks: draft.checks, blockers: draft.blockers, source: draft.source, cleanUp: cleanUpName(parseMigrations(state.bundle.migrations)) };
    void rehearse({ ...state.bundle, migrations: draft.proposal.expand }, state.applied, rewrite, state, "Rehearsing with the rewritten migration.");
    show("top");
  };

  const undo = () => {
    const last = past.at(-1);
    if (!last) return;
    setPast(past.slice(0, -1));
    setState(last);
    setText(last.bundle);
    setDraft(null);
    setProblem(null);
    setSelected(last.report.stop ?? 0);
  };

  const download = async () => {
    if (!state) return;
    const md = changeRecord(state.report, await fingerprints(state.bundle), state.applied, state.rewrite, new Date().toISOString());
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([md], { type: "text/markdown" }));
    a.download = `change-record-${state.report.to.replace(/[^\w.-]+/g, "-")}.md`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 10_000);
  };

  const r = state?.report;
  const fixable = r?.findings.filter((f) => f.fix) ?? [];
  const sqlTrouble = r?.steps.some((s) => s.back.failures.length || s.back.lost.length) && !r.db.migrationError;
  const edited = state && (Object.keys(text) as FileKey[]).some((k) => text[k] !== state.bundle[k]);

  return (
    <div className="page" id="top">
      <header>
        <div>
          <p className="name">GovCloud rollback rehearsal</p>
          <h1>Before you promote: where would the sync stop, and can the old release still come back?</h1>
          <p className="small">For the engineer who promotes a Helm release into GovCloud with Argo CD and Flyway. The release shown is invented. <a href="#files">Use your own files</a> further down.</p>
        </div>
        <div className="tools">
          <label>
            Release
            <select value={sample} onChange={(e) => load(e.target.value)}>
              {SAMPLES.map((s) => <option key={s.id} value={s.id}>{s.label}</option>)}
            </select>
          </label>
          {past.length > 0 && <button type="button" onClick={undo} disabled={!!busy}>Undo last change</button>}
          <button type="button" onClick={() => load(sample)}>Reset sample data</button>
        </div>
      </header>

      {problem && (
        <p className="problem" role="alert">
          <strong>Not rehearsed.</strong> {problem.file && <>Look at the tab marked below{problem.line ? `, line ${problem.line}` : ""}: </>}{problem.message}
          {!state && <> <button type="button" onClick={() => load(sample)}>Try again</button></>}
        </p>
      )}

      <section className={`verdict ${!r ? "wait" : r.verdict.go ? "go" : "hold"}`} aria-live="polite" aria-busy={!!busy}>
        {r ? (
          <>
            <p className="word">{r.verdict.go ? "GO" : "HOLD"}</p>
            <div>
              <h2>{r.verdict.headline}</h2>
              <p>{r.verdict.reason}</p>
              <div className="actions">
                {fixable.length > 0 && (
                  <button type="button" className="main" disabled={!!busy} onClick={() => fix(fixable)}>
                    Correct {fixable.length === 1 ? "1 wrong value" : `${fixable.length} wrong values`}
                  </button>
                )}
                {sqlTrouble && !draft && (
                  <button type="button" className={fixable.length ? "" : "main"} disabled={!!busy} onClick={() => void write()}>Write a migration with a way back</button>
                )}
                <button type="button" className={r.verdict.go ? "main" : ""} disabled={!!busy} onClick={() => void download()}>Download change record</button>
              </div>
              {edited && <p className="small">The files below were edited. Press <b>Rehearse these files</b> to bring this answer up to date.</p>}
            </div>
          </>
        ) : (
          <p>{busy || "No result yet."}</p>
        )}
      </section>
      {r && busy && <p className="busy" role="status">{busy}</p>}

      {draft && state && <RewritePanel draft={draft} report={state.report} busy={!!busy} onUse={use} onAsk={() => void ask()} onClose={() => setDraft(null)} />}

      {r && <Steps report={r} selected={selected} onSelect={setSelected} />}

      {state?.rewrite && (
        <section>
          <h2>Left for later</h2>
          <p>
            The release now carries the rewritten migration. {state.rewrite.proposal.contract ? <>The clean-up <code>{state.rewrite.cleanUp}</code> waits until {r!.from} is no longer your way back.</> : "No clean-up is needed."}
            {[...new Set(state.rewrite.blockers.map((b) => b.workload))].map((w) => <span key={w}> Before that, move <b>{w}</b> to the new columns: it is not part of this release and would fail.</span>)}
          </p>
          {r!.destination.migrationsAppliedIn.length > 0 && (
            <p>
              The original files already ran in {r!.destination.migrationsAppliedIn.join(" and ")}. Keep the rewritten ones in a Flyway location that only {r!.destination.name} reads, or Flyway stops there with a checksum mismatch. After the clean-up the tables are the same in all of them.
            </p>
          )}
          {state.rewrite.proposal.contract && <pre>{state.rewrite.proposal.contract}</pre>}
        </section>
      )}

      {r && <Findings report={r} busy={!!busy} onFix={(f) => fix([f])} />}

      <Files
        text={text} tab={tab} problem={problem} busy={!!busy}
        onTab={setTab}
        onText={(k, v) => setText((t) => ({ ...t, [k]: v }))}
        onRun={() => void rehearse(text, text.candidate === state?.bundle.candidate ? state.applied : [], text.migrations === state?.bundle.migrations ? state.rewrite : null, state, "Rehearsing your files.")}
      />

      <footer>The product, release, accounts, models and data are invented. Nothing here is connected to a cloud account or a cluster.</footer>
    </div>
  );
}
