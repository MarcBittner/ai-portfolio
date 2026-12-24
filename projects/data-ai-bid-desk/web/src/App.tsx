import { useEffect, useMemo, useRef, useState } from "react";
import { call, Refused } from "./api";
import { Decide } from "./Decide";
import { FileTab } from "./FileTab";
import { NumberField } from "./NumberField";
import { PageTab } from "./PageTab";
import { PlanTab } from "./PlanTab";
import type { Desk, Lang, PlanEdit, Sample } from "./types";
import { say, WORDS } from "./words";

const KEY = "data-ai-bid-desk/1";
type Work = { file: string; from: string; plan: PlanEdit };
type Saved = { work: Work; lang: Lang; own?: Work | null };
type Tab = "decide" | "plan" | "page" | "file";

const fromHash = (): Tab => (["plan", "page", "file"] as Tab[]).find((x) => location.hash === `#${x}`) ?? "decide";

const load = (): Saved | null => {
  try {
    const s = JSON.parse(localStorage.getItem(KEY) ?? "null");
    return s && typeof s.work?.file === "string" && s.work.plan && (s.lang === "en" || s.lang === "fr") ? s : null;
  } catch { return null; }
};

export function App() {
  const saved = useMemo(load, []);
  const [lang, setLang] = useState<Lang>(saved?.lang ?? (navigator.language.toLowerCase().startsWith("fr") ? "fr" : "en"));
  const [work, setWork] = useState<Work | null>(saved?.work ?? null);
  // The visitor's own bid, kept while a sample is open.
  const [own, setOwn] = useState<Work | null>(saved?.work.from === "own" ? saved.work : saved?.own ?? null);
  const [samples, setSamples] = useState<Sample[]>([]);
  const [desk, setDesk] = useState<Desk | null>(null);
  // The plan the shown result was worked out for. The screen moves only when a result arrives, so a second quick
  // press on a button does not land on the button that took its place.
  const [seen, setSeen] = useState<PlanEdit>({});
  const [shown, setShown] = useState<number[] | null>(null);
  const [tab, show] = useState<Tab>(fromHash);
  const [problems, setProblems] = useState<string[]>([]);
  const latest = useRef(0);
  // The screen is in the address, so the back button goes to the screen before.
  const setTab = (to: Tab) => { if (to !== fromHash()) location.hash = to; };
  useEffect(() => {
    const move = () => show(fromHash());
    addEventListener("hashchange", move);
    return () => removeEventListener("hashchange", move);
  }, []);
  const t = WORDS[lang];

  const explain = (e: unknown): string[] => !(e instanceof Refused) ? [String(e)] : e.status === 0 ? [t.down] : e.problems.length ? e.problems : [t.code(e.status)];
  // The old result goes first: its bid does not have the facts and roles of the next one.
  const go = (w: Work) => { setDesk(null); setShown(null); setProblems([]); setWork(w); };
  const open = (s: Sample) => go({ file: s.file, from: s.id, plan: {} });
  const reset = async () => {
    try {
      const all = samples.length ? samples : await call<Sample[]>("/api/samples");
      setSamples(all);
      open(all[0]);
      setTab("decide");
    } catch (e) { setProblems(explain(e)); }
  };

  useEffect(() => {
    call<Sample[]>("/api/samples").then((all) => {
      setSamples(all);
      setWork((w) => w ?? { file: all[0].file, from: all[0].id, plan: {} });
    }).catch((e) => setProblems(explain(e)));
  }, []);
  useEffect(() => { document.documentElement.lang = lang; document.title = t.title; }, [lang]);
  useEffect(() => {
    if (!work) return;
    try { localStorage.setItem(KEY, JSON.stringify({ work, lang, own })); } catch { /* private window: the work lives in this tab only */ }
  }, [work, lang, own]);
  useEffect(() => { if (work?.from === "own") setOwn(work); }, [work]);
  useEffect(() => {
    if (!work) return;
    const mine = ++latest.current;
    call<Desk>("/api/desk", { file: work.file, plan: work.plan, case: shown })
      .then((d) => { if (mine === latest.current) { setDesk(d); setSeen(work.plan); setProblems([]); } })
      .catch((e) => { if (mine === latest.current) setProblems(explain(e)); });
  }, [work, shown]);

  const change = (plan: PlanEdit) => { if (work) setWork({ ...work, plan }); };
  const tabs: [Tab, string][] = [["decide", t.screen.decide.name], ["plan", t.screen.plan.name], ["page", t.screen.page.name], ["file", t.screen.file.name]];

  return (
    <div className="wrap">
      <header>
        <div className="head">
          <h1>{t.title}</h1>
          <span className="tools">
            <button onClick={() => setLang(lang === "en" ? "fr" : "en")} lang={lang === "en" ? "fr" : "en"}>{t.other}</button>
            <button onClick={() => void reset()}>{t.reset}</button>
          </span>
        </div>
        <p className="sub">{t.sub}</p>
      </header>
      {work && (
        <div className="bidline">
          <label className="field grow"><span>{t.bid}</span>
            <select value={work.from} onChange={(e) => { if (e.target.value === "own" && own) { go(own); return; } const s = samples.find((x) => x.id === e.target.value); if (s) open(s); }}>
              {samples.map((s) => <option key={s.id} value={s.id}>{say(s, "title", lang)}</option>)}
              {own && <option value="own">{desk && work.from === "own" ? say(desk.bid, "title", lang) : t.own}</option>}
            </select>
          </label>
          {desk && (
            <>
              <NumberField label={t.price} value={desk.plan.price} min={1000} max={1e9} lang={lang} money onSave={(price) => change({ ...work.plan, price })} />
              <NumberField label={t.deadline} value={desk.plan.deadline_weeks} min={1} max={300} lang={lang} onSave={(deadline_weeks) => change({ ...work.plan, deadline_weeks })} />
            </>
          )}
        </div>
      )}
      <nav aria-label={t.title}>
        {tabs.map(([k, name]) => <button key={k} aria-current={tab === k ? "page" : undefined} onClick={() => setTab(k)}>{name}</button>)}
      </nav>
      <main>
        {problems.length > 0 && <div className="alert" role="alert"><b>{t.notChanged}</b><ul>{problems.map((p) => <li key={p}>{p}</li>)}</ul></div>}
        {!desk || !work ? !problems.length && <p>{t.reading}</p> : (
          <>
            {tab === "decide" && <Decide desk={desk} plan={work.plan} seen={seen} lang={lang} onPlan={change} onCase={(c) => { setShown(c); setTab("plan"); }} />}
            {tab === "plan" && <PlanTab desk={desk} plan={work.plan} lang={lang} onPlan={change} onLikely={() => setShown(null)} />}
            {tab === "page" && <PageTab key={JSON.stringify(work) + lang} body={{ file: work.file, plan: work.plan, lang }} lang={lang} model={desk.model} hopeless={desk.advice.verdict === "decline"} explain={explain} />}
            {tab === "file" && <FileTab key={work.file} file={work.file} lang={lang} explain={explain}
              onRead={(file) => { go({ file, from: "own", plan: {} }); setTab("decide"); }} />}
          </>
        )}
      </main>
      <footer>{t.invented}</footer>
    </div>
  );
}
