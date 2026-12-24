import { useCallback, useEffect, useRef, useState } from "react";
import { Answer } from "./Answer";
import * as api from "./api";
import { forget, load, save, saveFile } from "./keep";
import { LabelForm } from "./LabelForm";
import { Ledger } from "./Ledger";
import { Proof } from "./Proof";
import { Sources } from "./Sources";
import type { Block, Case, Check, Choice, Exported, Label, ModelClaim, Overview, Pair, Recheck, Ruling, Sample, Scores, Side } from "./types";
import { dayOptions, firstItem, sayDay, startScores } from "./view";

const EVEN: Scores = { A: { accuracy: 3, usefulness: 3 }, B: { accuracy: 3, usefulness: 3 } };
const EMPTY: Case = { id: "own", title: "Your own pair", asked_on: "", question: "", a: "", b: "" };
const RULES_ONLY = "These claims were found by rules. No model was asked.";

export function App() {
  const [sample, setSample] = useState<Sample | null>(null);
  const [error, setError] = useState("");
  const [current, setCurrent] = useState<Case>(EMPTY);
  const [own, setOwn] = useState<Case | null>(null);
  const [asOf, setAsOf] = useState("");
  const [rulings, setRulings] = useState<Ruling[]>([]);
  const [claims, setClaims] = useState<ModelClaim[]>([]);
  const [readBy, setReadBy] = useState(RULES_ONLY);
  const [refusedByCode, setRefusedByCode] = useState<{ quote: string; why: string }[]>([]);
  const [check, setCheck] = useState<Check | null>(null);
  const [open, setOpen] = useState<string | null>(null);
  const [sources, setSources] = useState<string | null>(null);
  const [overview, setOverview] = useState<Overview | null>(null);
  const [labels, setLabels] = useState<Label[]>([]);
  const [results, setResults] = useState<Record<string, Recheck>>({});
  const [exported, setExported] = useState<Exported | null>(null);
  const [choice, setChoice] = useState<Choice | null>(null);
  const [scores, setScores] = useState<Scores>(EVEN);
  const [touched, setTouched] = useState(false);
  const [note, setNote] = useState("");
  const [blocks, setBlocks] = useState<Block[]>([]);
  const [saved, setSaved] = useState("");
  const [busy, setBusy] = useState("");
  const turn = useRef(0);
  const proof = useRef<HTMLDivElement>(null);

  const fail = (e: unknown) => setError(e instanceof Error ? e.message : String(e));

  const clearLabel = () => { setBlocks([]); setSaved(""); };
  const show = (c: Case, day: string) => {
    setCurrent(c); setAsOf(day); setRulings([]); setClaims([]); setReadBy(RULES_ONLY); setRefusedByCode([]);
    setChoice(null); setTouched(false); setNote(""); setOpen(null); setCheck(null); clearLabel(); setError("");
  };

  const start = useCallback(async (fresh: boolean) => {
    try {
      const s = await api.getSample();
      const kept = fresh ? null : load();
      let text = kept?.sources ?? null;
      let o = s.sources;
      if (text !== null) o = await api.readSources(text).catch(() => { text = null; return s.sources; });
      setSample(s); setSources(text); setOverview(o); setLabels(kept?.labels ?? s.labels); setOwn(kept?.own ?? null);
      setExported(null);
      show(s.cases[0], o.newest);
    } catch (e) { fail(e); }
  }, []);
  useEffect(() => { void start(false); }, [start]);

  useEffect(() => { if (sample) save({ labels, own, sources }); }, [sample, labels, own, sources]);

  const pair: Pair = { question: current.question, a: current.a, b: current.b, as_of: asOf, rulings, model_claims: claims };
  const ready = Boolean(sample && asOf && current.question.trim() && (current.a.trim() || current.b.trim()));

  useEffect(() => {
    const mine = ++turn.current;
    if (!ready) { setCheck(null); return; }
    const wait = setTimeout(async () => {
      try {
        const c = await api.check(pair, sources);
        if (mine !== turn.current) return;
        setError("");
        setCheck(c);
        if (!touched) setScores(startScores(c));
        const ids = (["A", "B"] as Side[]).flatMap((s) => [...c.answers[s].findings, ...c.answers[s].unread].map((i) => i.id));
        setOpen((o) => (o && ids.includes(o) ? o : firstItem(c)));
        if (c.dropped_rulings.length) setRulings((r) => r.filter((x) => !c.dropped_rulings.includes(x.id)));
      } catch (e) { if (mine === turn.current) { setCheck(null); fail(e); } }
    }, current.id === "own" ? 350 : 0);
    return () => clearTimeout(wait);
  }, [current, asOf, rulings, claims, sources, ready]);

  useEffect(() => {
    if (!sample) return;
    let live = true;
    api.recheck(labels, sources).then((r) => { if (live) setResults(Object.fromEntries(r.map((x) => [x.id, x]))); }, (e) => { if (live) fail(e); });
    return () => { live = false; };
  }, [sample, labels, sources]);

  if (!sample || !overview) return <main><h1>Threat answer label gate</h1><p role="status">{error || "Loading the sample."}</p>
    {error && <button type="button" className="main" onClick={() => { setError(""); void start(false); }}>Try again</button>}</main>;

  const edit = (change: Partial<Case>) => {
    const next = { ...current, ...change, id: "own", title: "Your own pair" };
    setCurrent(next); setOwn(next); setRulings([]); setClaims([]); setReadBy(RULES_ONLY); setRefusedByCode([]); clearLabel();
  };
  const goOwn = (from: Case) => {
    const c = { ...from, id: "own", title: "Your own pair" };
    setOwn(c); show(c, asOf || overview.newest);
  };
  const openItem = (id: string) => {
    setOpen(id);
    if (window.matchMedia("(max-width: 1100px)").matches) proof.current?.scrollIntoView({ behavior: "smooth", block: "start" });
  };
  const rule = (r: Ruling | string) => {
    clearLabel();
    setRulings((all) => (typeof r === "string" ? all.filter((x) => x.id !== r) : [...all.filter((x) => x.id !== r.id), r]));
  };
  const askModel = async () => {
    const mine = turn.current;
    setBusy("model");
    try {
      const m = await api.modelRead(pair, sources);
      if (mine === turn.current) { setReadBy(m.note); setRefusedByCode(m.refused); if (m.claims.length) setClaims(m.claims); }
    } catch (e) { fail(e); }
    setBusy("");
  };
  const saveLabel = async () => {
    if (!choice) return;
    setBusy("save"); clearLabel();
    try {
      const r = await api.saveLabel({ ...pair, choice, scores, note, pinned: false }, sources);
      if (r.ok && r.label) {
        const l = r.label;
        setLabels((all) => [l, ...all.filter((x) => x.id !== l.id)].slice(0, 60));
        setExported(null);
        setSaved(`${l.reason}${r.holds_now ? "" : "\nNewer sources no longer support this label. See Saved labels."}`);
      } else setBlocks(r.blocks);
    } catch (e) { fail(e); }
    setBusy("");
  };
  const useSources = async (text: string | null) => {
    try {
      const o = text === null ? sample.sources : await api.readSources(text);
      setSources(text); setOverview(o); setAsOf(o.newest); setRulings([]); setExported(null); clearLabel(); setError("");
    } catch (e) { fail(e); }
  };
  const download = async () => {
    try {
      const r = await api.exportLabels(labels, sources);
      setExported(r);
      if (r.rows.length) saveFile("preference-labels.jsonl", r.rows.map((x) => `${JSON.stringify(x)}\n`).join(""));
    } catch (e) { fail(e); }
  };

  const stale = labels.filter((l) => results[l.id] && !results[l.id].holds).length;
  const days = dayOptions(overview, [...(current.asked_on ? [current.asked_on] : []), asOf].filter(Boolean));
  const isOwn = current.id === "own";
  const both = current.a.trim() && current.b.trim();

  return (
    <main>
      <header>
        <div>
          <h1>Which answer may the model learn from?</h1>
          <p>For threat intelligence reviewers who grade AI answers. Claims are checked against advisories, the exploited list, actor data and ATT&amp;CK before your preference becomes training data.</p>
          <p className="how">Click a marked passage to see the proof. Then <a href="#label">give your label</a>.</p>
        </div>
        <div className="row">
          <button type="button" onClick={() => (own ? show(own, asOf) : goOwn(EMPTY))}>Check your own answers</button>
          <button type="button" onClick={() => { forget(); void start(true); }}>Reset sample data</button>
        </div>
      </header>
      {error && <p className="error" role="alert">{error}</p>}

      <nav aria-label="Pairs to label">
        <div className="tabs">{[...sample.cases, ...(own ? [own] : [])].map((c) => (
          <button key={c.id} type="button" aria-pressed={c.id === current.id} onClick={() => show(c, overview.newest)}>{c.title}</button>
        ))}</div>
        {stale > 0 && <a className="stale" href="#saved">{stale} saved {stale === 1 ? "label no longer holds" : "labels no longer hold"}</a>}
      </nav>

      <section className="question" aria-label="Question">
        {isOwn ? (
          <div className="own">
            <label>Question<textarea rows={2} maxLength={4000} value={current.question} onChange={(e) => edit({ question: e.target.value })}
              placeholder="We run 7.4.2. Are we done with CVE-2026-990014?" /></label>
            <label>Answer A<textarea rows={6} maxLength={12000} value={current.a} onChange={(e) => edit({ a: e.target.value })} /></label>
            <label>Answer B<textarea rows={6} maxLength={12000} value={current.b} onChange={(e) => edit({ b: e.target.value })} /></label>
          </div>
        ) : <p className="ask">{current.question}</p>}
        <div className="row">
          <label className="inline">Judge with sources as of
            <select value={asOf} onChange={(e) => { setAsOf(e.target.value); clearLabel(); }}>
              {days.map((d) => <option key={d.day} value={d.day}>{d.text}</option>)}
            </select>
          </label>
          {!isOwn && <small>Asked on {sayDay(current.asked_on)}.</small>}
          {!isOwn && <button type="button" className="quiet" onClick={() => goOwn(current)}>Edit this pair</button>}
        </div>
      </section>

      {check && (
        <>
          <section className={`advice ${check.advice.choice === null ? "open" : ""}`} aria-live="polite">
            <strong>{check.advice.headline}</strong> <span>{check.advice.why}</span>
          </section>
          <div className="desk">
            <Answer side="A" text={current.a} check={check.answers.A} open={open} onOpen={openItem} />
            <Answer side="B" text={current.b} check={check.answers.B} open={open} onOpen={openItem} />
            <div ref={proof} className="proof-box">
              <Proof check={check} open={open} onRule={rule} />
              <button type="button" className="back" onClick={() => document.querySelector(".mark.open")?.scrollIntoView({ behavior: "smooth", block: "center" })}>Back to the answer</button>
            </div>
          </div>
          <div className="row reader">
            <p>{readBy} Dotted passages hold no claim the rules can check.</p>
            <button type="button" disabled={busy === "model"} onClick={askModel}>{busy === "model" ? "Asking the model" : "Ask a model about the dotted passages"}</button>
          </div>
          {refusedByCode.length > 0 && (
            <ul className="turned-down">{refusedByCode.map((r, n) => <li key={n}>Refused "{r.quote}": {r.why}.</li>)}</ul>
          )}
          {both && <LabelForm choice={choice} scores={scores} note={note} blocks={blocks} saved={saved} busy={busy === "save"}
            onChoice={(c) => { setChoice(c); clearLabel(); }} onScores={(s) => { setScores(s); setTouched(true); clearLabel(); }}
            onNote={setNote} onSave={saveLabel} />}
        </>
      )}
      {!check && !ready && <p className="empty">Write a question and at least one answer. The check starts by itself.</p>}

      <Ledger labels={labels} results={results} exported={exported} onDownload={download}
        onPin={(l) => { setExported(null); setLabels((all) => all.map((x) => (x.id === l.id ? { ...x, pinned: !x.pinned } : x))); }}
        onDelete={(l) => { setExported(null); setLabels((all) => all.filter((x) => x.id !== l.id)); }}
        onOpen={(l) => {
          const known = sample.cases.find((c) => c.question === l.question && c.a === l.a && c.b === l.b);
          if (known) show(known, overview.newest);
          else goOwn({ ...EMPTY, question: l.question, a: l.a, b: l.b });
          window.scrollTo({ top: 0, behavior: "smooth" });
        }} />
      <Sources overview={overview} text={sources ?? sample.sources_text} own={sources !== null} onUse={useSources} onSample={() => useSources(null)} />
      <footer><small>Products, flaws, actors, questions and answers are invented. {sample.attack_notice}</small></footer>
    </main>
  );
}
