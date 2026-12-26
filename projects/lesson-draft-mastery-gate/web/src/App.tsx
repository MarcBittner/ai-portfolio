import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { type Action, actionsFor, effect, inOrder } from "./actions";
import { judgePassage, judgeQuestion } from "./core/ask";
import { buildCartridge, type ReadBack, readBack } from "./core/cartridge";
import { check, DEFAULTS, type Finding, fmt, MAX_CHARS, percent, type Report, RISK, type Settings } from "./core/check";
import { addPassage, addSource, cutKey, replaceQuestion } from "./core/fixes";
import { lessonText, objectiveOf, parse, type Question, writeQuestion } from "./core/parse";
import { SAMPLE } from "./core/sample";
import type { ShortcutId } from "./core/shortcuts";
import { Editor, LessonPage, ObjectiveMap, QuestionList } from "./Views";

interface State { text: string; settings: Settings }
export interface Proposal { n: number; question: Question | null; text: string | null; by: string; notes: string[] }
type Tab = "check" | "map" | "lesson" | "edit";
const TABS: [Tab, string][] = [["check", "Mastery check"], ["map", "Objective map"], ["lesson", "Lesson page"], ["edit", "Edit or paste a draft"]];
const STORE = "lesson-draft-mastery-gate.1";
const SAMPLE_TITLE = parse(SAMPLE).title;
const HELD_PICTURES = ["next-word.svg", "robot-head.svg"];

function load(): State {
  try {
    const s = JSON.parse(localStorage.getItem(STORE) ?? "");
    const ok = (v: unknown, lo: number, hi: number) => Number.isInteger(v) && (v as number) >= lo && (v as number) <= hi;
    const g = s?.settings;
    if (typeof s?.text === "string" && ok(g?.cut, 1, 100) && ok(g?.tries, 1, 10) && ok(g?.perObjective, 1, 10) && typeof g?.showAnswers === "boolean")
      return { text: s.text, settings: g };
  } catch { /* A blocked or damaged store means a fresh start. */ }
  return { text: SAMPLE, settings: DEFAULTS };
}

async function askModel(task: "question" | "passage", r: Report, q: Question): Promise<{ text: string | null; source: string | null; reason: string | null }> {
  const lesson = lessonText(r.doc).slice(0, 40_000);
  try {
    const res = await fetch("/api/rewrite", {
      method: "POST", headers: { "content-type": "application/json" }, signal: AbortSignal.timeout(60_000),
      body: JSON.stringify({ task, lesson, objective: (objectiveOf(r.doc, q)?.text ?? "").slice(0, 600), question: writeQuestion(q).slice(0, 4000) }),
    });
    return res.ok ? await res.json() : { text: null, source: null, reason: "the server refused the request" };
  } catch {
    return { text: null, source: null, reason: "the server could not be reached" };
  }
}

export function App() {
  const [state, setState] = useState(load);
  const [past, setPast] = useState<State[]>([]);
  const [tab, setTab] = useState<Tab>("check");
  const [way, setWay] = useState<ShortcutId | null>(null);
  const [open, setOpen] = useState<string | null>(null);
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState("");
  const [proposal, setProposal] = useState<Proposal | null>(null);
  const [built, setBuilt] = useState<{ back: ReadBack } | null>(null);
  const [jump, setJump] = useState<{ line: number } | null>(null);
  const [connected, setConnected] = useState<boolean | null>(null);
  const typing = useRef(false);
  const live = useRef(state);
  live.current = state;
  const work = useRef<HTMLElement>(null);

  const report = useMemo(() => check(state.text, state.settings), [state]);
  const stops = useMemo(() => inOrder(report.stops), [report]);
  const looks = report.findings.filter((f) => f.level === "look");
  const current = stops.some((f) => f.id === open) ? open : open === "" ? "" : stops[0]?.id ?? "";

  useEffect(() => {
    try { localStorage.setItem(STORE, JSON.stringify(state)); } catch { /* Private windows may refuse; the draft then lives as long as the tab. */ }
  }, [state]);
  useEffect(() => { fetch("/api/model").then((r) => r.json()).then((d) => setConnected(!!d.connected)).catch(() => setConnected(false)); }, []);

  const commit = useCallback((next: State, said: string, fromTyping = false) => {
    if (!(fromTyping && typing.current)) { const was = live.current; setPast((p) => [...p.slice(-49), was]); }
    typing.current = fromTyping;
    live.current = next;
    setState(next);
    setNotice(said);
    setProposal(null);
    setBuilt(null);
    if (!fromTyping) setOpen(null);
  }, []);

  const undo = () => {
    const was = past.at(-1);
    if (!was) return;
    setPast(past.slice(0, -1));
    typing.current = false;
    live.current = was;
    setState(was);
    setProposal(null);
    setBuilt(null);
    setOpen(null);
    setNotice("Undone.");
  };

  const reset = () => {
    commit({ text: SAMPLE, settings: DEFAULTS }, "The sample draft is back.");
    setWay(null);
    setTab("check");
  };

  const goEdit = (line: number) => { setTab("edit"); setJump({ line }); };

  const draftPassage = async (n: number) => {
    const from = live.current;
    const r = check(from.text, from.settings);
    const q = r.doc.questions.find((x) => x.n === n)!;
    setBusy("passage");
    const reply = await askModel("passage", r, q);
    setBusy("");
    if (live.current !== from) { setNotice("The draft changed while the model was writing, so its passage was dropped."); return; }
    const judged = reply.text ? judgePassage(from.text, n, reply.text, from.settings) : null;
    if (judged?.text) commit({ ...from, text: judged.text }, `Passage written by a model (${reply.source}). Code checked: ${judged.passed.join(", ")}. Whether it is true is for you to say.`);
    else commit({ ...from, text: addPassage(from.text, n) },
      `Passage put together by a fixed rule from the question and its key: ${judged ? `the model's passage was refused (${judged.faults.join("; ")})` : reply.reason}. Read it before you accept it.`);
  };

  const rewrite = async (n: number) => {
    const from = live.current;
    const r = check(from.text, from.settings);
    const q = r.doc.questions.find((x) => x.n === n)!;
    setBusy(`q${n}`);
    setProposal(null);
    const reply = await askModel("question", r, q);
    setBusy("");
    if (live.current !== from) { setNotice("The draft changed while the model was writing, so its question was dropped."); return; }
    const judged = reply.text ? judgeQuestion(from.text, n, reply.text, from.settings) : null;
    if (judged?.text) {
      setProposal({ n, text: judged.text, question: parse(judged.text).questions.find((x) => x.n === n)!, by: `Written by a model (${reply.source}).`, notes: [`Code checked: ${judged.passed.join(", ")}.`] });
      return;
    }
    const why = judged ? `The model's question was refused: ${judged.faults.join("; ")}.` : `Fixed rule, because ${reply.reason}.`;
    const cut = cutKey(q);
    if (!cut) { setProposal({ n, text: null, question: null, by: why, notes: ["The fixed rule finds no safe place to cut this key. Edit the question by hand."] }); return; }
    const next = { ...q, options: q.options.map((o, i) => (i === q.answer ? cut.key : o)), why: [q.why, cut.why].filter(Boolean).join(" ") };
    setProposal({ n, text: replaceQuestion(from.text, next), question: next, by: why, notes: ["The rule moved the explanation from the key to the feedback. It did not write anything new."] });
  };

  const run = (a: Action) => {
    if (a.kind === "text") commit({ ...live.current, text: a.apply(live.current.text) }, a.said);
    else if (a.kind === "settings") commit({ ...live.current, settings: { ...live.current.settings, ...a.change } }, a.said);
    else if (a.kind === "passage") void draftPassage(a.question);
    else if (a.kind === "edit") goEdit(a.line);
  };

  const build = async () => {
    if (stops.length) { setOpen(null); setNotice(`Not built. First: ${stops[0].title}.`); setTimeout(() => document.querySelector(".notice")?.scrollIntoView({ block: "nearest" })); return; }
    setBusy("build");
    const from = live.current;
    const files = new Map<string, Uint8Array>();
    for (const f of HELD_PICTURES.filter((x) => report.doc.pictures.some((p) => p.path === `media/${x}`))) {
      try { const res = await fetch(`/media/${f}`); if (res.ok) files.set(f, new Uint8Array(await res.arrayBuffer())); } catch { /* Named as missing below. */ }
    }
    setBusy("");
    if (live.current !== from) { setNotice("The draft changed during the build. Build it again."); return; }
    const zip = buildCartridge(report, files);
    const url = URL.createObjectURL(new Blob([zip as BlobPart], { type: "application/zip" }));
    const a = Object.assign(document.createElement("a"), { href: url, download: "lesson-package.imscc" });
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 10_000);
    setBuilt({ back: readBack(zip, report) });
    setNotice("Saved lesson-package.imscc to your downloads.");
  };

  const chosen = report.shortcuts.find((s) => s.id === way) ?? report.shortcuts.reduce((a, b) => (b.chance > a.chance || (b.chance === a.chance && b.expected > a.expected) ? b : a));
  const total = report.doc.questions.length;
  const pick = (id: ShortcutId) => { setWay(id); setTab("check"); };
  const set = (change: Partial<Settings>, said: string) => commit({ ...live.current, settings: { ...live.current.settings, ...change } }, said);

  return (
    <>
      <header className="top">
        <div className="wrap bar">
          <strong>Lesson draft mastery gate</strong>
          <span className="for">Checks a lesson drafted with AI before it goes into the LMS. For course designers.</span>
          <button onClick={reset} disabled={!!busy}>Reset sample data</button>
        </div>
      </header>
      <main className="wrap">
        <p className="lesson-name">{report.doc.title === SAMPLE_TITLE ? "Invented sample" : "Your draft"}: {report.doc.title}</p>
        <h1>Can a student pass this lesson without learning it? <Answer r={report} /></h1>

        {total > 0 && (
          <section className="students" aria-label="Two students take the mastery check">
            <Student tone={chosen.chance > RISK ? "bad" : "good"} who="Never opened the lesson" how={chosen.name} score={fmt(chosen.expected)} of={total} need={report.need} chance={chosen.chance} average={chosen.expected % 1 > 1e-9} />
            <Student tone={report.learner.chance < 1 ? "bad" : "good"} who="Learned the whole lesson" how="Answers from what the lesson says" score={String(report.learner.sure)} of={total} need={report.need} chance={report.learner.chance} />
            <Rules s={state.settings} set={set} need={report.need} total={total} />
          </section>
        )}

        <div className="cols">
          <aside aria-label="What to fix">
            <Status notice={notice} undo={past.length ? undo : null} />
            <h2>{stops.length ? `${stops.length} thing${stops.length > 1 ? "s" : ""} to fix before the LMS` : "Ready to build"}</h2>
            <ol className="stops">
              {stops.map((f, i) => (
                <Stop key={f.id} f={f} r={report} first={i === 0} open={current === f.id} toggle={() => setOpen(current === f.id ? "" : f.id)} run={run} busy={busy}
                  source={(quote, src) => { const t = addSource(live.current.text, quote, src); if (t) commit({ ...live.current, text: t }, "Added the source to the sentence. This app does not open the link, so read it yourself."); return !!t; }} />
              ))}
            </ol>
            <button className={stops.length ? "build" : "build ready"} onClick={() => void build()} disabled={!!busy}>{busy === "build" ? "Building…" : "Build the LMS package"}</button>
            {!stops.length && !built && <p className="small">A Common Cartridge file with the lesson page, its pictures and the mastery check.</p>}
            {built && <Built b={built} r={report} />}
            {looks.length > 0 && (
              <details>
                <summary>{looks.length} more to look at</summary>
                <ul className="looks">{looks.map((f) => <li key={f.id}><b>{f.title}.</b> {f.detail} <button className="link" onClick={() => goEdit(f.line)}>Edit the draft here</button></li>)}</ul>
              </details>
            )}
            <p className="small">{connected === null ? "" : connected ? "A model is connected. Code checks what it writes, and the page says when it was used." : "No model is connected. Drafts and rewrites come from fixed rules."}</p>
          </aside>

          <section className="work" ref={work}>
            <div className="tabs" role="tablist" aria-label="The draft">
              {TABS.map(([id, name], i) => (
                <button key={id} role="tab" id={`tab-${id}`} aria-selected={tab === id} aria-controls="panel" tabIndex={tab === id ? 0 : -1} onClick={() => setTab(id)}
                  onKeyDown={(e) => { const d = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0; if (d) { const to = TABS[(i + d + TABS.length) % TABS.length][0]; setTab(to); document.getElementById(`tab-${to}`)?.focus(); } }}>{name}</button>
              ))}
            </div>
            <div id="panel" role="tabpanel" aria-labelledby={`tab-${tab}`}>
              {tab === "check" && <QuestionList r={report} way={chosen} pick={pick} rewrite={(n) => void rewrite(n)} busy={busy} proposal={proposal} edit={goEdit}
                use={(p) => commit({ ...live.current, text: p.text! }, `Question ${p.n} replaced. ${p.by}`)} drop={() => setProposal(null)} />}
              {tab === "map" && <ObjectiveMap r={report} />}
              {tab === "lesson" && <LessonPage r={report} />}
              {tab === "edit" && <Editor text={state.text} jump={jump} change={(t) => commit({ ...live.current, text: t }, "", true)} say={setNotice}
                load={(t, name) => commit({ ...live.current, text: t }, `Opened ${name}. It stays in this browser.`)} max={MAX_CHARS} />}
            </div>
          </section>
        </div>
      </main>
    </>
  );
}

function Answer({ r }: { r: Report }) {
  if (!r.doc.questions.length) return <span className="muted">There is no mastery check to test yet.</span>;
  const skips = r.shortcuts.some((s) => s.chance > RISK);
  const learns = r.learner.chance;
  if (!skips && learns === 1) return <span className="good">Not by the {r.shortcuts.length} shortcuts tested. A student who learns it passes.</span>;
  return <span className="bad">{skips ? "Yes." : `Not by the ${r.shortcuts.length} shortcuts tested.`} {learns < 1 ? `${skips ? "And" : "But"} one who learns it passes ${percent(learns)} of the time.` : ""}</span>;
}

function Student(p: { tone: "good" | "bad"; who: string; how: string; score: string; of: number; need: number; chance: number; average?: boolean }) {
  return (
    <div className={`student ${p.tone}`}>
      <h2>{p.who}</h2>
      <p>{p.how}</p>
      <p className="score"><b>{p.score}</b> of {p.of} right{p.average ? " on average" : ""}, {p.need} needed</p>
      <p className="chance">{p.chance === 1 ? "Passes" : p.chance === 0 ? "Fails" : `Passes ${percent(p.chance)} of the time`}</p>
    </div>
  );
}

function Rules({ s, set, need, total }: { s: Settings; set: (c: Partial<Settings>, said: string) => void; need: number; total: number }) {
  // On a phone the first fix should be on the first screen, so the rules start closed.
  const [open, setOpen] = useState(() => !window.matchMedia("(max-width: 600px)").matches);
  const list = (base: number[], v: number) => [...new Set([...base, v])].sort((a, b) => a - b);
  return (
    <details className="rules" open={open} onToggle={(e) => setOpen(e.currentTarget.open)}>
      <summary><b>Your mastery rules</b>{open ? "" : `: ${s.cut}% to pass, ${s.tries} ${s.tries > 1 ? "tries" : "try"}`}</summary>
      <div>
      <label>Pass mark <select value={s.cut} onChange={(e) => set({ cut: Number(e.target.value) }, "Changed the pass mark.")}>{list([60, 70, 75, 80, 85, 90, 100], s.cut).map((n) => <option key={n} value={n}>{n}%</option>)}</select></label>
      <label>Tries <select value={s.tries} onChange={(e) => set({ tries: Number(e.target.value) }, "Changed the number of tries.")}>{list([1, 2, 3, 5, 10], s.tries).map((n) => <option key={n}>{n}</option>)}</select></label>
      <label>Questions per objective, at least <select value={s.perObjective} onChange={(e) => set({ perObjective: Number(e.target.value) }, "Changed the minimum per objective.")}>{list([1, 2, 3, 4, 5], s.perObjective).map((n) => <option key={n}>{n}</option>)}</select></label>
      <label><input type="checkbox" checked={s.showAnswers} onChange={(e) => set({ showAnswers: e.target.checked }, "Changed what students see between tries.")} /> Show the right answers between tries</label>
      <p className="small">{need} of {total} right is a pass.</p>
      </div>
    </details>
  );
}

function Status({ notice, undo }: { notice: string; undo: (() => void) | null }) {
  return (
    <div className={notice || undo ? "notice" : "notice empty"}>
      <p role="status">{notice}</p>
      {undo && <button className="link" onClick={undo}>Undo</button>}
    </div>
  );
}

function Stop({ f, r, first, open, toggle, run, busy, source }: { f: Finding; r: Report; first: boolean; open: boolean; toggle: () => void; run: (a: Action) => void; busy: string; source: (quote: string, src: string) => boolean }) {
  const [src, setSrc] = useState<string | null>(null);
  const [bad, setBad] = useState(false);
  const actions = open ? actionsFor(f, r) : [];
  return (
    <li className={open ? "open" : ""}>
      <button className="stop" aria-expanded={open} onClick={toggle}>{first && <span className="start">Start here</span>}{f.title}</button>
      {open && (
        <div className="fix">
          <p>{f.detail}</p>
          {actions.map((a) => {
            const says = effect(r, a);
            return (
              <div key={a.label} className="act">
                <button className={"main" in a && a.main ? "main" : ""} disabled={!!busy} aria-expanded={a.kind === "source" ? src !== null : undefined}
                  // The next fix opens in the same place, so the second half of a double click must not press it.
                  onClick={(e) => { if (e.detail > 1) return; if (a.kind === "source") setSrc(src === null ? "" : null); else run(a); }}>{a.kind === "passage" && busy === "passage" ? "Writing…" : a.label}</button>
                {says && <span className={says.includes("but adds") ? "warn" : ""}>{says}</span>}
                {a.kind === "passage" && <span>Adds a passage to the lesson for you to read and accept.</span>}
                {a.kind === "source" && src !== null && (
                  <form onSubmit={(e) => { e.preventDefault(); setBad(!source(a.quote, src)); }}>
                    <label>Link, or author, title and year <input value={src} maxLength={300} onChange={(e) => { setSrc(e.target.value); setBad(false); }} aria-invalid={bad} /></label>
                    <button>Save the source</button>
                    {bad && <p className="warn" role="alert">Give a full link that starts with https://, or an author and title with the year.</p>}
                  </form>
                )}
              </div>
            );
          })}
        </div>
      )}
    </li>
  );
}

function Built({ b, r }: { b: { back: ReadBack }; r: Report }) {
  const { back } = b;
  const s = r.settings;
  return (
    <div className="built" role="status">
      <p><b>{back.faults.length ? "Built, with a gap." : "Built and read back."}</b> The app opened its own file again: {back.questions} questions, {back.keys} keys match the draft, {back.files} files listed.</p>
      {back.faults.map((f) => <p key={f} className="warn">{f}</p>)}
      <p>Set by hand in the LMS, because the file cannot carry it: pass mark {s.cut}%, right answers {s.showAnswers ? "shown" : "hidden"} between tries.</p>
    </div>
  );
}
