import { useCallback, useEffect, useRef, useState } from "react";
import { getSample, postDraft, postPack, postReplay, type Work } from "./api";
import { Grid, Proof } from "./Grid";
import type { DraftResult, FileName, Files, Pack, Question, Result, Row } from "./types";
import { cap, nextStep, problems, sameDay } from "./view";

const STORE = "nav-check-rehearsal";
const FILE_LABELS: Record<FileName, string> = {
  nav: "NAV file", benchmark: "Benchmark file", distributions: "Distribution file", errors: "Error log",
};
const VERDICTS = {
  "not ready": "Do not switch this check on yet",
  ready: "Ready to switch on",
  "ready with known gaps": "Ready to switch on, with gaps the client accepted",
};

interface Saved { work: Work; draft: DraftResult; draftedFrom: string }

function restore(): Saved | null {
  try {
    const saved = JSON.parse(sessionStorage.getItem(STORE) ?? "null") as Saved | null;
    return saved?.work?.files?.nav !== undefined && saved.draft?.origins ? saved : null;
  } catch {
    return null;
  }
}

export default function App() {
  const [work, setWork] = useState<Work | null>(null);
  const [draft, setDraft] = useState<DraftResult | null>(null);
  const [draftedFrom, setDraftedFrom] = useState("");
  const [result, setResult] = useState<Result | null>(null);
  const [replayed, setReplayed] = useState("");
  const [picked, setPicked] = useState<{ fund: string; nav_date: string } | null>(null);
  const [looked, setLooked] = useState(false);
  const [pack, setPack] = useState<Pack | null>(null);
  const [openFile, setOpenFile] = useState("");
  const [tab, setTab] = useState<FileName>("nav");
  const [files, setFiles] = useState<Files | null>(null);
  const [budgetText, setBudgetText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [said, setSaid] = useState("");
  const running = useRef(false);
  const lastStep = useRef(0);
  const proofRef = useRef<HTMLElement>(null);
  const packRef = useRef<HTMLElement>(null);
  const topRef = useRef<HTMLElement>(null);

  const run = useCallback(async (job: () => Promise<void>) => {
    if (running.current) return;
    running.current = true;
    setBusy(true);
    setError("");
    setSaid("");
    try {
      await job();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Something went wrong. Try again.");
    } finally {
      running.current = false;
      setBusy(false);
    }
  }, []);

  const replay = useCallback(async (w: Work, d: DraftResult, from: string, keep = false) => {
    const r = await postReplay(w);
    setWork(w);
    setFiles((f) => (keep ? f : w.files));
    setDraft(d);
    setDraftedFrom(from);
    setBudgetText(String(w.budget));
    setResult(r);
    setReplayed(w.check);
    setPack(null);
    try {
      sessionStorage.setItem(STORE, JSON.stringify({ work: w, draft: d, draftedFrom: from }));
    } catch { /* a full or blocked store only costs the reload */ }
  }, []);

  const loadSample = useCallback(async () => {
    const s = await getSample();
    const d = await postDraft(s.requirement, s.files);
    await replay({ ...s, check: d.check, baseline: d.check, answers: {} }, d, s.requirement);
    setPicked(null);
    setLooked(false);
  }, [replay]);

  useEffect(() => {
    void run(async () => {
      const saved = restore();
      if (saved) {
        try {
          return await replay(saved.work, saved.draft, saved.draftedFrom);
        } catch {
          sessionStorage.removeItem(STORE);
        }
      }
      await loadSample();
    });
  }, [run, replay, loadSample]);

  useEffect(() => {
    if (!said) return;
    const timer = setTimeout(() => setSaid(""), 5000);
    return () => clearTimeout(timer);
  }, [said]);

  const show = (ref: React.RefObject<HTMLElement | null>) =>
    requestAnimationFrame(() => ref.current?.scrollIntoView({ behavior: "smooth", block: "start" }));

  if (!work || !draft || !result || !files) {
    return (
      <main>
        <h1>NAV check rehearsal</h1>
        {error ? <><p role="alert" className="error">{error}</p>
          <button type="button" onClick={() => void run(loadSample)}>Try again</button></>
          : <p>Replaying the sample history. The first visit of the day can take a few seconds.</p>}
      </main>
    );
  }

  const { counts, gate, plan } = result;
  const bad = problems(result.rows);
  const row = picked && result.rows.find((r) => sameDay(picked, r));
  const next = nextStep(result, looked);
  const asks = gate.questions.filter((q) => q.status === "ask");
  const edited = work.check !== replayed;
  const filesEdited = JSON.stringify(files) !== JSON.stringify(work.files);
  const redraft = work.requirement !== draftedFrom;
  const change = (w: Partial<Work>, done: string) =>
    run(async () => { await replay({ ...work, ...w }, draft, draftedFrom, true); setSaid(done); });
  const makeDraft = (done: string) => run(async () => {
    const d = await postDraft(work.requirement, files);
    await replay({ ...work, files, check: d.check, baseline: d.check, answers: {} }, d, work.requirement);
    setPicked(null);
    setLooked(false);
    setSaid(done);
    show(topRef);
  });

  const pick = (r: Row) => { setPicked(r); setLooked(true); };
  const lookNext = () => {
    if (!bad.length) return;
    pick(bad[(bad.findIndex((r) => sameDay(picked, r)) + 1) % bad.length]);
    show(proofRef);
  };
  const applyAll = async () => { await change({ check: plan.check }, "The changes are in the check, and the history was replayed."); show(topRef); };
  const agree = (qs: Question[]) => change(
    { answers: { ...work.answers, ...Object.fromEntries(qs.map((q) => [q.path, { value: q.value, answer: "agreed" as const }])) } },
    "The client's answer is recorded.");
  const decline = (q: Question) => change(
    { check: q.check_without ?? work.check, answers: { ...work.answers, [q.path]: { value: q.value, answer: "declined" } } },
    "The change is out of the check, and the gap is on record.");
  const forget = (q: Question) => {
    const answers = { ...work.answers };
    delete answers[q.path];
    return change({ answers }, "The answer is removed.");
  };
  const openPack = (file: string) => run(async () => {
    const p = await postPack({ ...work, requirement: draftedFrom, check: replayed });
    setPack(p);
    setOpenFile(file in p.files ? file : "client-note.md");
    show(packRef);
  });
  const setBudget = () => {
    const n = Number(budgetText);
    if (!/^\d+$/.test(budgetText.trim()) || n > 1000) {
      setError("The false alarm limit must be a whole number from 0 to 1000.");
      setBudgetText(String(work.budget));
    } else if (n !== work.budget) void run(async () => {
      await replay({ ...work, budget: n, check: replayed }, draft, draftedFrom, true);
      setWork({ ...work, budget: n });
      setSaid(`The limit is now ${n} a month.`);
    });
  };
  const download = (name: string, text: string) => {
    const link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([text], { type: "text/plain" }));
    link.download = name;
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  };
  const loadFile = (name: FileName, file: File | undefined) => {
    if (!file) return;
    if (file.size > 600_000) return setError(`${file.name} is too large. The limit is 600 KB.`);
    void file.text().then((t) => setFiles((f) => f && { ...f, [name]: t }));
  };

  // The same button carries the next step, so the second half of a double click must not take that step too.
  const step = (job: () => unknown) => {
    if (Date.now() - lastStep.current < 800) return;
    lastStep.current = Date.now();
    void job();
  };
  const nextButton = <>
    {next === "look" && <button type="button" disabled={busy} onClick={() => step(lookNext)}>See the first day it let through</button>}
    {next === "apply" && <button type="button" disabled={busy || edited} onClick={() => step(applyAll)}>
      Try all changes this history supports</button>}
    {next === "agree" && <button type="button" disabled={busy || edited} onClick={() => step(() => agree(asks))}>
      Record the client's yes to all</button>}
    {next === "files" && <button type="button" disabled={busy || edited} onClick={() => step(() => openPack("check.yaml"))}>Open the switch-on files</button>}
    {next === "stuck" && <p>No setting of this check solves what is left. See the notes under the grid.</p>}
  </>;

  return (
    <main ref={topRef} aria-busy={busy}>
      <header>
        <div>
          <h1>NAV check rehearsal</h1>
          <p>
            For the engineer who sets up a fund client's checks. The client wrote down the check it wants. Before you switch it on, replay it on the client's own history: which known
            NAV errors it stops, which it lets through, and what the client still has to decide.
          </p>
        </div>
        <button type="button" className="quiet" disabled={busy} onClick={() => void run(async () => { await loadSample(); setSaid("The sample is back."); })}>
          Reset sample data
        </button>
      </header>

      <div className="two">
        <section className="panel asked">
          <h2><label htmlFor="requirement">What the client asked for</label></h2>
          <textarea id="requirement" rows={6} maxLength={4000} readOnly={busy} value={work.requirement} onChange={(e) => setWork({ ...work, requirement: e.target.value })} />
          <button type="button" className={redraft ? "" : "quiet"} disabled={busy} onClick={() => void makeDraft("The text was read again, and the new check was replayed.")}>
            Draft the check from this text
          </button>
          {redraft && <p className="warn">You changed the text. The results are for the text before.</p>}
          <p className="source"><b>{draft.source === "rules" ? "Drafted by rules, no model" : `Drafted by ${draft.source}`}.</b> {draft.note}</p>
          {draft.differs.map((d) => <p key={d} className="warn">{d}</p>)}
        </section>

        <section className={`panel verdict ${gate.verdict === "not ready" ? "no" : "yes"}`} aria-live="polite">
          <h2>{VERDICTS[gate.verdict]}</h2>
          <div className="counts">
            <div><strong>{counts.missed}</strong>of {counts.errors} known errors missed</div>
            <div><strong>{counts.passed_untested}</strong>fund-days passed without a test</div>
            <div><strong>{counts.false_alarms}</strong>false alarms in {counts.days} days</div>
          </div>
          <ul className="lines">
            {gate.lines.map((l) => <li key={l.text} className={l.ok ? "ok" : "bad"}><span aria-hidden="true">{l.ok ? "✓" : "✕"}</span>{l.text}</li>)}
          </ul>
          <div className="actions">
            {nextButton}
            <label className="limit">False alarms the client can take a month
              <input inputMode="numeric" value={budgetText} onChange={(e) => setBudgetText(e.target.value)} onBlur={setBudget}
                onKeyDown={(e) => e.key === "Enter" && e.currentTarget.blur()} />
            </label>
          </div>
        </section>
      </div>
      {error && <p role="alert" className="error">{error} <button type="button" className="quiet" onClick={() => setError("")}>Close</button></p>}
      {said && !error && <p role="status" className="said">{said}</p>}
      {result.warnings.map((w) => <p key={w} className="warn">{w}</p>)}

      <section className="panel">
        <h2>Every fund, every day: the check against the client's error log</h2>
        <Grid rows={result.rows} picked={picked} onPick={(r) => { pick(r); show(proofRef); }} />
        <p className="hint">Press a day to see the sum behind it. On a phone, swipe the grid sideways. A day that is not in the log counts as normal.</p>
      </section>
      {row && (
        <section className="panel" ref={proofRef}>
          <Proof row={row} addsBack={/^distributions: *add_back/m.test(result.check)} />
          <div className="actions">
            {next !== "stuck" && nextButton}
            {bad.length > 0 && <button type="button" className="quiet" onClick={lookNext}>Next problem day ({bad.length} in all)</button>}
          </div>
        </section>
      )}

      <section className="panel">
        <h2>Changes this history supports</h2>
        {plan.steps.length ? (
          <>
            <p>Measured in this order. Each line includes the ones above it.</p>
            <div className="scroll">
              <table className="list changes">
                <thead><tr><th>Change</th><th>Why</th><th>Errors missed</th><th>False alarms</th><th /></tr></thead>
                <tbody>
                  {plan.steps.map((s) => (
                    <tr key={s.path}>
                      <td><b>{s.text}</b></td><td>{s.why}</td>
                      <td className="num" data-label="Errors missed">{s.before.missed} → {s.after.missed}</td>
                      <td className="num" data-label="False alarms">{s.before.false_alarms} → {s.after.false_alarms}</td>
                      <td><button type="button" className="quiet" disabled={busy || edited} onClick={() => void change({ check: s.check }, `In the check now: ${s.text}.`)}>Try only this</button></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        ) : <p>None left.</p>}
        {plan.notes.length > 0 && <><h3>What no setting solves here</h3><ul>{plan.notes.map((n) => <li key={n}>{n}</li>)}</ul></>}
      </section>

      <section className="panel">
        <h2>What the client has to agree to</h2>
        {gate.questions.length ? (
          <ul className="questions">
            {gate.questions.map((q) => (
              <li key={q.path}>
                <div>
                  <p><b>{q.text}.</b> <span className={`tag ${q.status.replace(" ", "-")}`}>{q.status === "ask" ? "Not answered" : cap(q.status)}</span></p>
                  <p>The client's text leads to: {q.asked.charAt(0).toLowerCase() + q.asked.slice(1)}. {q.effect}</p>
                </div>
                <div className="actions">
                  {q.status === "ask" && <>
                    <button type="button" className="quiet" disabled={busy || edited} onClick={() => void agree([q])}>Client agrees</button>
                    <button type="button" className="quiet" disabled={busy || edited} onClick={() => void decline(q)}>Client declines</button></>}
                  {q.status !== "ask" && <button type="button" className="quiet" disabled={busy || edited} onClick={() => void forget(q)}>Remove the answer</button>}
                </div>
              </li>
            ))}
          </ul>
        ) : <p>Nothing yet. A setting that is not in the client's text shows up here with what it does.</p>}
        <button type="button" className="quiet" disabled={busy || edited} onClick={() => void openPack("client-note.md")}>Read the note to the client</button>
      </section>

      {pack && (
        <section className="panel" ref={packRef}>
          <h2>{pack.verdict === "not ready" ? "Note to the client" : "Switch-on files"}</h2>
          <p>{pack.verdict === "not ready"
            ? "The other files come when the check is ready."
            : "The job file is a Databricks bundle. It has no schedule and has not been run on a workspace from here."}</p>
          <div className="tabs">
            {Object.keys(pack.files).map((f) => (
              <button type="button" key={f} className={f === openFile ? "" : "quiet"} aria-pressed={f === openFile} onClick={() => setOpenFile(f)}>{f}</button>
            ))}
          </div>
          <pre tabIndex={0}>{pack.files[openFile]}</pre>
          <button type="button" className="quiet" onClick={() => download(openFile, pack.files[openFile])}>Download {openFile}</button>
        </section>
      )}

      <div className="two">
        <section className="panel">
          <h2><label htmlFor="check">The check</label></h2>
          <textarea id="check" className="code" rows={10} spellCheck={false} readOnly={busy} value={work.check} onChange={(e) => setWork({ ...work, check: e.target.value })} />
          <button type="button" className={edited ? "" : "quiet"} disabled={busy} onClick={() => void change({}, "The history was replayed with this check.")}>Replay this check</button>
          {edited && <p className="warn">You changed the check. The results above are for the version before.</p>}
          <details><summary>The SQL this check runs</summary><pre tabIndex={0}>{result.sql}</pre></details>
        </section>
        <section className="panel">
          <h2>Where the first draft came from</h2>
          <ul className="origins">
            {draft.origins.map((o) => (
              <li key={o.path}><b>{o.text}</b>
                <span className={o.sentence ? "" : "silent"}>{o.sentence ? `“${o.sentence}”` : "The text does not say. The draft adds nothing the client did not write."}</span></li>
            ))}
          </ul>
          {draft.unread.length > 0 && <><h3>In the text, not in this check</h3><ul>{draft.unread.map((u) => <li key={u}>{u}</li>)}</ul></>}
        </section>
      </div>

      <section className="panel">
        <h2>The client's files</h2>
        <p>Replace the sample with your own CSV text or edit a line. Files are used for the replay and not kept on the server.</p>
        <div className="tabs">
          {(Object.keys(FILE_LABELS) as FileName[]).map((f) => (
            <button type="button" key={f} className={f === tab ? "" : "quiet"} aria-pressed={f === tab} onClick={() => setTab(f)}>{FILE_LABELS[f]}</button>
          ))}
        </div>
        <textarea className="code" rows={9} spellCheck={false} readOnly={busy} aria-label={FILE_LABELS[tab]} value={files[tab]}
          onChange={(e) => setFiles({ ...files, [tab]: e.target.value })} />
        {filesEdited && <p className="warn">You changed the files. The results above are for the files before.</p>}
        <div className="actions">
          <label className="upload">Load {FILE_LABELS[tab]} from a CSV file
            <input key={tab} type="file" accept=".csv,text/csv" onChange={(e) => { loadFile(tab, e.target.files?.[0]); e.target.value = ""; }} /></label>
          <button type="button" disabled={busy} onClick={() => void makeDraft("The check was drafted again and replayed on these files.")}>Draft and replay with these files</button>
        </div>
      </section>
      <footer>All funds, prices and errors here are invented.</footer>
    </main>
  );
}
