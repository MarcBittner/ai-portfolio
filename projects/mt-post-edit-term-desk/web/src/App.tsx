import { useEffect, useRef, useState } from "react";
import { confirmClean, load, LOCALES, minutes, nextLine, nextStep, progress, questions, sampleDesk, save, waits, findingsOf, type Desk, type Saved } from "./desk";
import { LANGUAGE } from "./engine/text";
import { writeXliff } from "./engine/files";
import type { Locale } from "./engine/types";
import { LineRow } from "./LineRow";
import { OwnText } from "./OwnText";
import { QuestionCard } from "./QuestionCard";

const REGION: Record<Locale, string> = { "de-DE": "Germany", "es-ES": "Spain", "fr-FR": "France", "it-IT": "Italy", "ja-JP": "Japan", "ko-KR": "South Korea" };
const count = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;

function download(name: string, text: string) {
  const url = URL.createObjectURL(new Blob([text], { type: "application/xliff+xml" }));
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 10_000);
}

export function App() {
  const [saved, setSaved] = useState<Saved>(() => load(localStorageOrNone()));
  const desk = saved.desks[saved.locale] ?? sampleDesk(saved.locale);
  const [active, setActive] = useState<number | null>(() => nextLine(desk, 0));
  const [notice, setNotice] = useState("");
  const [undo, setUndo] = useState<Saved | null>(null);
  const [own, setOwn] = useState(false);
  const [model, setModel] = useState(false);
  const list = useRef<HTMLOListElement>(null);

  useEffect(() => {
    fetch("/api/status").then((r) => r.json()).then((s) => setModel(!!s.model)).catch(() => setModel(false));
  }, []);
  useEffect(() => {
    if (!save(localStorageOrNone(), saved)) setNotice("This browser does not let the page store your work. It is lost when you close the tab.");
  }, [saved]);

  /** Says what a large step did and keeps the state before it, so one wrong press loses no work. */
  const tell = (text: string) => { setNotice(text); setUndo(saved); };
  // The functional form keeps two quick clicks from overwriting each other.
  const change = (next: (d: Desk) => Desk, told = "") => {
    if (told) tell(told);
    else { setNotice(""); setUndo(null); }
    setSaved((s) => ({ ...s, desks: { ...s.desks, [s.locale]: next(s.desks[s.locale] ?? sampleDesk(s.locale)) } }));
  };
  const go = (id: number | null) => {
    setActive(id);
    if (id !== null) requestAnimationFrame(() => list.current?.querySelector(`[data-line="${id}"]`)?.scrollIntoView({ block: "center", behavior: "smooth" }));
  };
  const pick = (locale: Locale) => {
    setSaved((s) => ({ ...s, locale }));
    setActive(nextLine(saved.desks[locale] ?? sampleDesk(locale), 0));
    setNotice("");
    setUndo(null);
  };

  const p = progress(desk);
  const asked = questions(desk);
  const waiting = waits(desk);
  const finished = p.confirmed === p.lines && p.questions === 0;
  const clean = desk.lines.filter((l) => !l.confirmed && !findingsOf(desk, l.id).length).length;
  const next = nextLine(desk, 0);
  const step = nextStep(desk);
  const show = (at: NonNullable<typeof step>["at"]) => {
    if (typeof at === "number") return go(at);
    document.getElementById(at)?.scrollIntoView({ block: "start", behavior: "smooth" });
  };

  return (
    <>
      <header>
        <p className="kicker">For linguists who post-edit machine-translated AI and security texts</p>
        <h1>Correct the machine’s {LANGUAGE[desk.locale]}, and keep the terms right when the glossary changes late</h1>
        <p className="lead">
          Each glossary term is checked by its meaning in the source line. When the project team answers a term question late,
          only the confirmed lines that need the new word come back.
        </p>
        <nav aria-label="Target language">
          {LOCALES.map((l) => (
            <button key={l} className="tab" aria-pressed={l === desk.locale} onClick={() => pick(l)}>
              {LANGUAGE[l]} <small>{REGION[l]}</small>
            </button>
          ))}
        </nav>
      </header>

      <section className="bar" id="bar" aria-label="Progress">
        <p><b>{p.confirmedWords} of {p.words}</b> source words confirmed <span className="dim">({p.confirmed} of {p.lines} lines{p.provisional > 0 && `, ${p.provisional} provisional`})</span></p>
        <p><b>{p.withFindings}</b> {p.withFindings === 1 ? "line" : "lines"} with findings</p>
        <p><b>{p.questions}</b> open {p.questions === 1 ? "question" : "questions"} <button className="link" onClick={() => show("questions")}>Show questions</button></p>
        <label>Words per day <input type="number" min={100} max={20000} step={100} value={saved.pace || ""} onChange={(e) => setSaved((s) => ({ ...s, pace: Math.min(20000, Math.max(0, Number(e.target.value) || 0)) }))} /></label>
        <div className="actions">
          <button disabled={!clean} onClick={() => {
            const after = progress(confirmClean(desk));
            change(confirmClean, `${count(clean, "line")} confirmed.${after.provisional ? ` ${count(after.provisional, "confirmed line")} can still change: a term question is open.` : ""}`);
          }}>Confirm all clean lines{clean > 0 && ` (${clean})`}</button>
          <button className="quiet" onClick={() => {
            download(`post-edited-${desk.locale}.xlf`, writeXliff(desk.lines, desk.locale, waiting, desk.xliff));
            setNotice(`XLIFF saved: ${count(p.confirmed - p.provisional, "line")} marked final, ${count(p.lines - p.confirmed + p.provisional, "line")} marked as still needing work.`);
          }}>Download XLIFF</button>
          <button className="quiet" onClick={() => setOwn(!own)} aria-expanded={own}>Use your own text</button>
          <button className="quiet" disabled={!Object.keys(saved.desks).length} onClick={() => {
            tell("Sample data is back for all six languages.");
            setSaved((s) => ({ ...s, desks: {} }));
            setActive(nextLine(sampleDesk(desk.locale), 0));
            setOwn(false);
          }}>{Object.values(saved.desks).some((d) => d.own) ? "Back to sample data" : "Reset sample data"}</button>
        </div>
      </section>

      <div className="notice">
        {notice && <p role="status">{notice}</p>}
        {undo && <button className="link" onClick={() => { setSaved(undo); setActive(nextLine(undo.desks[undo.locale] ?? sampleDesk(undo.locale), 0)); setUndo(null); setNotice("Undone."); }}>Undo</button>}
        {step && <p className="step">{step.text} <button className="link" onClick={() => show(step.at)}>Show me</button></p>}
      </div>
      {own && <OwnText desk={desk} model={model} close={() => setOwn(false)} use={(d) => {
        tell(`${count(d.lines.length, "line")} loaded for ${LANGUAGE[d.locale]}.`);
        setSaved((s) => ({ ...s, locale: d.locale, desks: { ...s.desks, [d.locale]: d } }));
        setActive(nextLine(d, 0));
        setOwn(false);
      }} />}

      <main>
        <section aria-labelledby="lines">
          <div className="heading">
            <h2 id="lines">{desk.own ? "Your text" : "Today’s batch: a research post and a threat report"}</h2>
            {next !== null && next !== active && <button className="quiet" onClick={() => go(next)}>Go to line {next}</button>}
          </div>
          {finished && <p className="done"><b>Batch finished.</b> All {p.lines} lines are confirmed and no question is open. Press <b>Download XLIFF</b> to hand it over.</p>}
          <ol ref={list} className="lines">
            {desk.lines.map((l) => (
              <LineRow key={`${desk.locale}:${l.id}`} desk={desk} line={l} active={l.id === active} waiting={waiting(l)} model={model}
                open={() => setActive(l.id === active ? null : l.id)} change={change}
                confirmed={(d) => go(nextLine(d, l.id))} />
            ))}
          </ol>
        </section>
        <aside id="questions" aria-labelledby="qhead">
          <h2 id="qhead">Questions for the project team</h2>
          {asked.length === 0 && <p className="dim">No question. Every term in this text has its own approved word.</p>}
          {asked.map((q) => (
            <QuestionCard key={`${desk.locale}:${q.id}`} desk={desk} q={q} change={change} go={go}
              cost={(n) => count(n, "word") + (saved.pace > 0 ? `, about ${count(Math.max(1, minutes(n, saved.pace)), "minute")} at ${saved.pace.toLocaleString("en-US")} words in an 8-hour day` : "")} />
          ))}
        </aside>
      </main>
      <footer>
        <p>All sample texts are invented. Your work stays in this browser. {model
          ? "A language model is connected: a line is sent to it only when you press Suggest an edit."
          : "No language model is connected: suggested edits are made by rules."}</p>
      </footer>
    </>
  );
}

function localStorageOrNone(): Pick<Storage, "getItem" | "setItem"> {
  try {
    return window.localStorage;
  } catch {
    return { getItem: () => null, setItem: () => { throw new Error("no storage"); } };
  }
}
