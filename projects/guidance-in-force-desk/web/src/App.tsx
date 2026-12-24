import { useEffect, useRef, useState } from "react";
import { AnswerView, Copy } from "./AnswerView";
import { call, Refused } from "./api";
import { add, correction, day, forCheck, inOrder, load, outOfDate, said, type Saved } from "./desk";
import type { Answer, Case, Check, Doc, Given, Release, Sample } from "./types";

const KEY = "guidance-in-force-desk";
const read = () => { try { return load(localStorage.getItem(KEY)); } catch { return null; } };
const write = (s: Saved | null) => {
  try { if (s) localStorage.setItem(KEY, JSON.stringify(s)); else localStorage.removeItem(KEY); } catch { /* private mode: the page still works */ }
};
const asCase = (c: Case): Case => ({ question: c.question, program: c.program, action_date: c.action_date, application_date: c.application_date || null });

export function App() {
  const [sample, setSample] = useState<Sample | null>(null);
  const [notices, setNotices] = useState<string[]>([]);
  const [docs, setDocs] = useState<Doc[]>([]);
  const [given, setGiven] = useState<Given[]>([]);
  const [checks, setChecks] = useState<Check[]>([]);
  const [form, setForm] = useState<Case>({ question: "", program: "Vouchers", action_date: "", application_date: null });
  const [shown, setShown] = useState<Answer | null>(null);
  const [changed, setChanged] = useState(false);
  const [draft, setDraft] = useState("");
  const [published, setPublished] = useState("");
  const [release, setRelease] = useState<Release | null>(null);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState<{ at: string; text: string } | null>(null);
  const [loadFailed, setLoadFailed] = useState("");
  const answerRef = useRef<HTMLElement>(null);
  const applied = useRef<HTMLInputElement>(null);

  const start = async (saved: Saved | null) => {
    setLoadFailed("");
    try {
      const s = await call<Sample>("/api/sample");
      let list = saved?.answers ?? s.answers, held = saved?.notices ?? [], library = s.documents, state: Check[];
      try {
        state = await call<Check[]>("/api/recheck", { notices: held, answers: forCheck(list) });
        if (held.length) library = (await call<{ documents: Doc[] }>("/api/notices", { notices: held.slice(0, -1), text: held.at(-1) })).documents;
      } catch (e) {
        // Saved work is dropped only when the server read it and refused it, not when the server is away.
        if (!saved || !(e instanceof Refused)) throw e;
        write(null);
        list = s.answers; held = []; library = s.documents;
        state = await call<Check[]>("/api/recheck", { notices: held, answers: forCheck(list) });
      }
      setSample(s); setGiven(list); setNotices(held); setDocs(library); setChecks(state);
      setForm(asCase(s.cases[0])); setShown(s.first); setChanged(held.length > 0);
      setDraft(held.length ? "" : s.next_notice); setPublished(""); setRelease(null); setError(null);
    } catch (e) {
      setLoadFailed((e as Error).message);
    }
  };
  useEffect(() => { void start(read()); }, []);

  const run = async (at: string, work: () => Promise<void>) => {
    if (busy) return;
    setBusy(at); setError(null);
    try { await work(); } catch (e) { setError({ at, text: (e as Error).message }); } finally { setBusy(""); }
  };
  const keep = async (list: Given[], held: string[]) => {
    setChecks(await call<Check[]>("/api/recheck", { notices: held, answers: forCheck(list) }));
    setGiven(list); setNotices(held); write({ notices: held, answers: list });
  };
  const show = (a: Answer, c: Case, scroll: boolean) => {
    setForm(c); setShown(a); setChanged(false);
    requestAnimationFrame(() => {
      if (scroll) answerRef.current?.scrollIntoView({ block: window.innerWidth <= 860 ? "start" : "nearest" });
      // On a phone the question stands below the form, so the page stays where the reader can see it.
      if (a.outcome === "needs application date" && window.innerWidth > 860) applied.current?.focus();
    });
  };
  const ask = (c: Case, at = "ask", corrects?: number) => run(at, async () => {
    if (!c.question.trim()) throw new Error("Write a question first.");
    if (!c.action_date) throw new Error("Give the date the action takes effect.");
    const a = await call<Answer>("/api/ask", { ...asCase(c), notices });
    show(a, corrects ? { ...c, question: a.question } : c, !corrects);
    // A request for the missing date is not an answer anybody relied on.
    if (a.outcome !== "needs application date") await keep(add(given, a, corrects), notices);
  });
  const publish = () => run("publish", async () => {
    if (!draft.trim()) throw new Error("Paste a notice first.");
    const p = await call<{ source: string; documents: Doc[]; items: { section: string }[] }>("/api/notices", { notices, text: draft });
    const held = [...notices, draft];
    const before = outOfDate(given, checks).length;
    const state = await call<Check[]>("/api/recheck", { notices: held, answers: forCheck(given) });
    setChecks(state); setNotices(held); setDocs(p.documents); setDraft(""); setRelease(null); setChanged(true);
    write({ notices: held, answers: given });
    const now = outOfDate(given, state).length;
    setPublished(`${p.source} is published. It changes section${p.items.length > 1 ? "s" : ""} ${p.items.map((i) => i.section).join(", ")}. ` +
      `${now} of ${given.length} answers given ${now === 1 ? "is" : "are"} out of date${before ? `, ${before} of them from earlier notices` : ""}.`);
  });

  if (!sample) {
    return (
      <main className="wait">
        <h1>Guidance in force desk</h1>
        {loadFailed ? <><p role="alert">{loadFailed}</p><button onClick={() => void start(read())}>Try again</button></> : <p role="status">Loading the handbook…</p>}
      </main>
    );
  }
  const stale = outOfDate(given, checks);
  const set = (p: Partial<Case>) => { setForm({ ...form, ...p }); setChanged(true); };
  const fault = (at: string) => error?.at === at && <p className="error" role="alert">{error.text}</p>;

  return (
    <>
      <a className="skip" href="#answer">Skip to the answer</a>
      <header>
        <div>
          <h1>Guidance in force desk</h1>
          <p>For housing agency staff who ask an AI assistant about the rules. The rules change by notice, and the old wording stays in the library.
            This desk picks the wording in force on the case's dates before a model reads it. If no rule fits, it gives no answer.</p>
        </div>
      </header>
      <main>
        <section className="ask" aria-labelledby="h-ask">
          <h2 id="h-ask">1. The case</h2>
          <form onSubmit={(e) => { e.preventDefault(); void ask(form); }}>
            <label htmlFor="q">Question <span className="small">(use invented data only)</span></label>
            <textarea id="q" rows={4} maxLength={2000} value={form.question} onChange={(e) => set({ question: e.target.value })} />
            <div className="fields">
              <div><label htmlFor="p">Program</label>
                <select id="p" value={form.program} onChange={(e) => set({ program: e.target.value })}>{sample.programs.map((p) => <option key={p}>{p}</option>)}</select></div>
              <div><label htmlFor="d">Action takes effect</label>
                <input id="d" type="date" value={form.action_date} onChange={(e) => set({ action_date: e.target.value })} /></div>
              <div><label htmlFor="r">Application received</label>
                <input id="r" ref={applied} type="date" value={form.application_date ?? ""} onChange={(e) => set({ application_date: e.target.value || null })} /></div>
            </div>
            <button type="submit" className="main" disabled={!!busy}>{busy === "ask" ? "Reading the rule…" : "Find the rule in force"}</button>
            {fault("ask")}
          </form>
          <h3>Sample cases</h3>
          <div className="chips">
            {sample.cases.map((c) => <button key={c.label} className="quiet" disabled={!!busy} onClick={() => void ask(asCase(c))}>{c.label}</button>)}
          </div>
          <p className="small"><b>Try this:</b> set Action takes effect to June 30, 2026, one day before a notice starts, and press Find the rule in force.</p>
          <details>
            <summary>Read the library ({docs.length} documents)</summary>
            {docs.map((d) => <details key={d.source}><summary>{d.source}, issued {day(d.issued)}</summary><pre>{d.text}</pre></details>)}
          </details>
        </section>

        <section id="answer" ref={answerRef} tabIndex={-1} aria-labelledby="h-answer" className="answer">
          <h2 id="h-answer">2. The rule in force</h2>
          <div aria-live="polite">
            {changed && <p className="notice">The case or the library changed after this answer. Press Find the rule in force to update it.</p>}
            {shown && <div className={changed ? "old" : ""}><AnswerView a={shown} model={sample.model} /></div>}
          </div>
        </section>

        <section aria-labelledby="h-new">
          <h2 id="h-new">3. A new notice arrives</h2>
          <p>Publish it, and each answer already given is checked again on its own dates. You can edit this notice or paste your own in the same form.</p>
          <label htmlFor="n">Notice text</label>
          <textarea id="n" rows={13} className="mono" value={draft} onChange={(e) => setDraft(e.target.value)} />
          <button className="main" disabled={!!busy} onClick={() => void publish()}>{busy === "publish" ? "Checking the answers…" : "Publish notice"}</button>
          {fault("publish")}
          <p role="status">{published}</p>
        </section>

        <section aria-labelledby="h-given">
          <h2 id="h-given">4. Answers already given</h2>
          <p>{stale.length ? <strong className="bad">{stale.length} of {given.length} out of date. Staff may have acted on {stale.length === 1 ? "it" : "them"}.</strong>
            : given.some((a) => a.correctedBy) ? "None is out of date. Send the corrections to the people who got the old answers."
            : `All ${given.length} match the rule in force on their own dates.`}</p>
          {fault("again")}
          <ul className="given" tabIndex={0} aria-label="Answers already given">
            {inOrder(given, stale).map((a) => {
              const c = checks[given.indexOf(a)];
              const next = given.find((x) => x.id === a.correctedBy);
              const bad = stale.includes(a.id);
              return (
                <li key={a.id} className={bad ? "bad" : ""}>
                  <p><b>{a.id}. {a.question}</b></p>
                  <p className="small">{a.program}, action {day(a.action_date)}{a.application_date && `, applied ${day(a.application_date)}`}</p>
                  <p>{said(a)} {a.source && <span className="small">({a.source})</span>}</p>
                  {a.correctedBy ? <p><b className="tag">Corrected by answer {a.correctedBy}</b> {next && <Copy text={correction(a, next)} label="Copy correction" />}</p>
                    : bad ? <><p><b className="tag red">Out of date</b> Now: {c.now_text} {c.now_source && <span className="small">({c.now_source})</span>}</p>
                        <button disabled={!!busy} onClick={() => void ask(asCase(a), "again", a.id)}>Answer again</button></>
                    : <p><b className="tag">Still right</b></p>}
                </li>
              );
            })}
          </ul>
          <button className="quiet" disabled={!!busy} onClick={() => { write(null); void start(null); }}>Reset sample data</button>
          <span className="small after">Removes your notices and answers from this browser.</span>
        </section>

        <section className="wide" aria-labelledby="h-release">
          <h2 id="h-release">5. Before you release it</h2>
          <p>A fixed set of questions with the expected section and source, written down by reading the handbook. It tests the search and the date rule. It does not test the model.</p>
          <button className="main" disabled={!!busy} onClick={() => void run("release", async () => setRelease(await call<Release>("/api/release-check", { notices })))}>
            {busy === "release" ? "Running…" : "Run release check"}
          </button>
          {fault("release")}
          <div role="status">
            {release && <p className="score"><b>{release.right} of {release.total}</b> right with the date rule. <b>{release.plain_right} of {release.total}</b> right for the same search without dates, and <b>{release.newest_right} of {release.total}</b> if that search always takes the newest wording.
              {release.stale > 0 && <> {release.stale} expected {release.stale === 1 ? "answer is" : "answers are"} stale, because a notice you published changed the rule. A person must update {release.stale === 1 ? "it" : "them"}.</>}</p>}
          </div>
          {release && (
            <div className="scroll cards" tabIndex={0} role="region" aria-label="Release check results">
              <table>
                <thead><tr><th>Question</th><th>Case</th><th>Expected</th><th>This desk</th><th>Without dates</th><th>Result</th></tr></thead>
                <tbody>{release.rows.map((r, i) => (
                  <tr key={i}><td>{r.question}</td><td data-label="Case">{r.program}, {day(r.action_date)}{r.application_date && `, applied ${day(r.application_date)}`}</td>
                    <td data-label="Expected">{r.want}</td><td data-label="This desk">{r.got}</td><td data-label="Without dates" className={r.plain_right ? "" : "red"}>{r.plain}{!r.plain_right && " (wrong)"}</td><td data-label="Result"><b>{r.result}</b></td></tr>
                ))}</tbody>
              </table>
            </div>
          )}
        </section>
      </main>
      <footer>The agency, handbook, notices and people are invented. Nothing here is a real housing rule. Your notices and answers stay in this browser.</footer>
    </>
  );
}
