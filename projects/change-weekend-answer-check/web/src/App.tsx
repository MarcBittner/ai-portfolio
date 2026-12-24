import { useCallback, useEffect, useRef, useState } from "react";
import { AnswerView } from "./AnswerView";
import { BriefView } from "./BriefView";
import { post } from "./api";
import type { Answer, Edit, Grade, Quote, Sample, Scenario, Verdict } from "./types";
import { moved, steps } from "./view";

let next = 1;
const answersOf = (s: Sample): Answer[] => s.answers.map((a) => ({ ...a, id: next++, disputes: {}, quotes: [] }));
const body = (sc: Scenario, a: Answer) => ({ scenario: sc, answer: a.text, disputes: a.disputes, quotes: a.quotes });
type Tab = "answers" | "brief";
const tabInUrl = (): Tab => (location.hash === "#brief" ? "brief" : "answers");
const wait = (ms: number) => new Promise((r) => setTimeout(r, ms));

export function App() {
  const [data, setData] = useState<{ samples: Sample[]; rules: Record<string, string> } | null>(null);
  const [pick, setPick] = useState(0);
  const [sc, setSc] = useState<Scenario | null>(null);
  const [answers, setAnswers] = useState<Answer[]>([]);
  const [open, setOpen] = useState(0);
  const [grades, setGrades] = useState<Record<number, Grade>>({});
  const [tab, setTab] = useState<Tab>(tabInUrl);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [news, setNews] = useState<string[]>([]);
  const graded = useRef<Record<number, Grade>>({});
  const brief = useRef<Scenario | null>(null);
  const runs = useRef<Record<number, number>>({});
  const count = useRef(0);

  /** Each view is a step in the browser history, so Back returns to the other view and does not leave the page. */
  const show = useCallback((to: Tab) => {
    if (to !== tabInUrl()) history.pushState(null, "", to === "brief" ? "#brief" : "#answers");
    setTab(to);
  }, []);
  useEffect(() => {
    const back = () => setTab(tabInUrl());
    window.addEventListener("popstate", back);
    return () => window.removeEventListener("popstate", back);
  }, []);

  const fail = useCallback((m: string) => setError(m), []);

  /** Grades answers against a brief. For each answer only the newest run counts, however slow an older one is. */
  const gradeAll = useCallback(async (against: Scenario, list: Answer[], replace: boolean) => {
    const mine = ++count.current;
    for (const a of list) runs.current[a.id] = mine;
    const results = await Promise.all(list.map(async (a) => [a.id, await post<Grade>("/api/check", body(against, a))] as const));
    const got = results.filter(([id]) => runs.current[id] === mine);
    if (!got.length) return false;
    if (replace) brief.current = against;
    const all = { ...(replace ? {} : graded.current), ...Object.fromEntries(got) };
    if (replace) {
      const verdicts = (g: Record<number, Grade>) => Object.fromEntries(Object.entries(g).map(([k, v]) => [k, v.verdict])) as Record<number, Verdict>;
      const before = verdicts(graded.current);
      const changed = moved(before, verdicts(all), Object.fromEntries(list.filter((a) => a.text.trim()).map((a) => [a.id, a.name])));
      setNews(changed.length || !Object.keys(before).length ? changed : ["Every answer was graded again and no verdict moved"]);
    }
    graded.current = all;
    setGrades(all);
    return true;
  }, []);

  const load = useCallback((s: Sample, n: number) => {
    const list = answersOf(s);
    graded.current = {};
    runs.current = {};
    brief.current = s.scenario;
    setPick(n); setSc(s.scenario); setAnswers(list); setOpen(list[0].id); setGrades({}); setNews([]); setError("");
    gradeAll(s.scenario, list, true).catch((e) => setError(e.message));
  }, [gradeAll]);

  useEffect(() => {
    (async () => {
      for (let i = 0; ; i++) {
        try {
          const r = await fetch("/api/samples");
          if (!r.ok) throw new Error();
          const d = await r.json();
          setData(d); load(d.samples[0], 0);
          return;
        } catch {
          if (i > 8) return setError("The server did not answer. Reload the page to try again.");
          await wait(1000);
        }
      }
    })();
  }, [load]);

  if (!data || !sc) return <main><p className="loading">{error || "Loading the sample brief"}</p></main>;
  const a = answers.find((x) => x.id === open) ?? answers[0];
  const g = a && grades[a.id];

  const attempt = async (name: string, job: () => Promise<void>) => {
    setBusy(name); setError("");
    try { await job(); } catch (e) { setError((e as Error).message); } finally { setBusy(""); }
  };
  const add = async (x: Omit<Answer, "id" | "disputes" | "quotes">) => {
    const same = answers.find((y) => y.name === x.name && y.text === x.text);
    if (same) { setOpen(same.id); show("answers"); return; }
    const fresh = { ...x, id: next++, disputes: {}, quotes: [] };
    const against = brief.current ?? sc;
    setAnswers((l) => [...l, fresh]); setOpen(fresh.id); show("answers");
    await gradeAll(against, [fresh], false);
  };
  const change = (patch: Partial<Answer>) => {
    const newer = { ...a, ...patch };
    if (patch.text !== undefined) newer.disputes = {};
    setAnswers((l) => l.map((x) => (x.id === a.id ? newer : x)));
    attempt("check", async () => { await gradeAll(sc, [newer], false); });
  };
  const useBrief = async (edited: Scenario) => {
    setError("");
    try {
      if (!(await gradeAll(edited, answers, true))) return false;
      setSc(edited);
      return true;
    } catch (e) { setError((e as Error).message); return false; }
  };

  return (
    <main>
      <header>
        <div>
          <h1>Change weekend answer check</h1>
          <p>For IT managers who judge change plans written by an AI. A plan can read well and still leave no way back. Here each answer is put on the clock and held against the rules of its brief. Click a finding to see the sentence behind it.</p>
        </div>
        <div className="tools">
          <label>Brief <select value={pick} disabled={!!busy} onChange={(e) => { load(data.samples[+e.target.value], +e.target.value); show("answers"); }}>
            {data.samples.map((s, i) => <option key={i} value={i}>{i === pick ? sc.title : s.scenario.title}</option>)}
          </select></label>
          <button disabled={!!busy} onClick={() => { load(data.samples[pick], pick); show("answers"); }}>Reset sample data</button>
        </div>
      </header>

      <nav aria-label="Views">
        <button aria-pressed={tab === "answers"} onClick={() => show("answers")}>Grade the answers</button>
        <button aria-pressed={tab === "brief"} onClick={() => show("brief")}>Test the brief</button>
      </nav>

      {error && <p className="error" role="alert">{error} <button className="link" onClick={() => setError("")}>Close</button></p>}
      {news.length > 0 && <p className="news" role="status"><b>The brief changed.</b> {news.join(". ")}.
        {tab === "brief" && <button className="link" onClick={() => show("answers")}>See the answers</button>}
        <button className="link" onClick={() => setNews([])}>Close</button></p>}

      {tab === "brief" ? <BriefView sc={sc} rules={data.rules} onBrief={useBrief} fail={fail} /> : <>
        <details className="ask">
          <summary>What the AI was asked: {sc.title}</summary>
          <p>{sc.brief}</p>
          <button className="link" onClick={() => show("brief")}>See the times, people and rules of this brief</button>
        </details>
        <div className="tabs" role="group" aria-label="Answers to this brief">
          {answers.map((x) => (
            <button key={x.id} aria-pressed={x.id === a.id} onClick={() => setOpen(x.id)}>
              <b>{x.name}</b>
              {x.text.trim() ? <span className={`pill ${grades[x.id]?.verdict.split(" ")[0].toLowerCase() ?? ""}`}>{grades[x.id]?.verdict ?? "Checking"}</span>
                : <span className="pill">Empty</span>}
              <small>{x.about}</small>
            </button>
          ))}
          <div className="more">
            <button disabled={!!busy} onClick={() => attempt("new", async () => {
              const r = await post<{ text: string; by_model: boolean; source: string }>("/api/new-answer", { scenario: sc });
              await add({ name: r.by_model ? "Model answer" : "Rule-based answer", about: r.by_model ? r.source : "Written without a model", text: r.text,
                note: r.by_model ? `Written by ${r.source} from the brief alone.` : r.source });
            })}>{busy === "new" ? "Waiting for the answer" : "Ask for a new answer"}</button>
            <button disabled={!!busy} onClick={() => attempt("paste", () => add({ name: "Your answer", about: "Pasted text", text: "" }))}>Paste an answer</button>
          </div>
        </div>
        {g ? <AnswerView key={a.id} a={a} g={g} sc={sc} busy={busy} onChange={change}
          onCorrect={() => attempt("correct", async () => {
            const r = await post<{ text: string; edits: Edit[]; stated: string[]; proven: boolean }>("/api/correct", body(sc, a));
            await add({ name: `${a.name.replace(/, corrected$/, "")}, corrected`, about: `${steps(r.edits.length)} changed`, text: r.text, edits: r.edits, stated: r.stated,
              asideKept: g.findings.some((f) => f.disputed), proven: r.proven });
          })}
          onSheet={() => attempt("sheet", async () => {
            const r = await post<{ markdown: string }>("/api/sheet", body(sc, a));
            const link = document.createElement("a");
            link.href = URL.createObjectURL(new Blob([r.markdown], { type: "text/markdown" }));
            link.download = "evaluation.md";
            link.click();
            setTimeout(() => URL.revokeObjectURL(link.href), 1000);
          })}
          onReadRest={() => attempt("read", async () => {
            const r = await post<{ quotes: Quote[]; note: string }>("/api/read-rest", body(sc, a));
            const newer = { ...a, quotes: [...a.quotes, ...r.quotes], note: r.note };
            setAnswers((l) => l.map((x) => (x.id === a.id ? newer : x)));
            await gradeAll(sc, [newer], false);
          })} /> : <p className="loading">Checking the answer</p>}
      </>}
      <footer>The company, the systems and the answers are invented. The server keeps nothing you type, and a reload brings the sample back.</footer>
    </main>
  );
}
