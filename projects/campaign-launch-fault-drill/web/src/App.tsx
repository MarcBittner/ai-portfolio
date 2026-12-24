import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "./api";
import { Path } from "./Path";
import type { Change, Checked, Failure, Sample, Solved, Work } from "./types";
import { byOwner, changedLines, requests, times, verdict } from "./view";

const KEEP = "campaign-launch-fault-drill";
type Kept = { set: string; faults: number; work: Record<string, Work> };
const same = (a: Failure, b: Failure) => a.rule === b.rule && a.step === b.step;

function load(): Kept {
  try {
    const k = JSON.parse(localStorage.getItem(KEEP) ?? "") as Kept;
    if (typeof k.set === "string" && [1, 2, 3].includes(k.faults) && k.work && Object.values(k.work).every((w) => typeof w.text === "string" && typeof w.before === "string" && Array.isArray(w.taken))) return k;
  } catch { /* nothing kept, or kept by an older version */ }
  return { set: "launch", faults: 2, work: {} };
}

const keep = (k: Kept) => { try { localStorage.setItem(KEEP, JSON.stringify(k)); } catch { /* the page works without a memory */ } };

function Changes({ list }: { list: Change[] }) {
  return <ul className="changes">{list.map((c) => <li key={c.ask}><b>{c.owner}</b><span>{c.ask}</span><small>Without it: {c.why}.</small></li>)}</ul>;
}

export function App() {
  const [sample, setSample] = useState<Sample | null>(null);
  const [kept, setKept] = useState<Kept>(load);
  const [checked, setChecked] = useState<Checked | null>(null);
  const [picked, setPicked] = useState<Failure | null>(null);
  const [offer, setOffer] = useState<{ got: Solved; all: boolean } | null>(null);
  const [draft, setDraft] = useState("");
  const [error, setError] = useState("");
  const [atFile, setAtFile] = useState(false); // the error is about the file, so it stands next to it
  const [busy, setBusy] = useState(false);
  const [copied, setCopied] = useState(false);
  const turn = useRef(0);
  const live = useRef<HTMLHeadingElement>(null), path = useRef<HTMLHeadingElement>(null), alert = useRef<HTMLParagraphElement>(null);

  /** Only the answer to the newest question may change the page. */
  const ask = useCallback(async <T,>(work: () => Promise<T>, then: (t: T) => void, file = false) => {
    const mine = ++turn.current;
    setBusy(true); setError(""); setAtFile(false);
    try {
      const got = await work();
      if (mine === turn.current) then(got);
    } catch (e) {
      if (mine === turn.current) { setError((e as Error).message); setAtFile(file); }
    } finally {
      if (mine === turn.current) setBusy(false);
    }
  }, []);

  const show = useCallback((next: Kept, work: Work, keepPick?: Failure | null, file = false) => ask(() => api.check(work.text, next.faults), (c) => {
    const now = { ...next, work: { ...next.work, [next.set]: work } };
    setKept(now); setChecked(c); setDraft(work.draft ?? work.text); setOffer(null); setCopied(false);
    setPicked((keepPick && c.failures.find((f) => same(f, keepPick))) || c.failures[0] || null);
    keep(now);
    if (file) live.current?.scrollIntoView({ block: "center" });
  }, file), [ask]);

  const fresh = (s: Sample, id: string): Work => { const t = (s.sets.find((x) => x.id === id) ?? s.sets[0]).text; return { text: t, before: t, taken: [] }; };

  const begin = useCallback(() => ask(api.sample, (s) => {
    const k = load();
    const set = s.sets.some((x) => x.id === k.set) ? k.set : s.sets[0].id;
    setSample(s);
    void show({ ...k, set }, k.work[set] ?? fresh(s, set));
  }), [ask, show]);
  useEffect(() => { void begin(); }, [begin]);
  useEffect(() => { if (error && !atFile) alert.current?.scrollIntoView({ block: "center" }); }, [error, atFile]);

  if (!sample || !checked) return <main><h1>Campaign launch fault drill</h1>{error
    ? <><p className="error" role="alert">{error}</p><button onClick={() => { if (sample) { localStorage.removeItem(KEEP); } void begin(); }}>Start again</button></>
    : <p>Playing the faults…</p>}</main>;

  const work = kept.work[kept.set], v = verdict(checked), edited = draft !== work.text;
  const reset = () => { void show({ set: "launch", faults: 2, work: {} }, fresh(sample, "launch")); };
  /** The open work with what is typed and not checked yet, so changing the sample does not lose it. */
  const typed = (text: string): Kept => ({ ...kept, work: { ...kept.work, [kept.set]: { ...work, draft: text === work.text ? undefined : text } } });
  const type = (text: string) => { setDraft(text); keep(typed(text)); };
  const check = (faults: number, file = false) => show({ ...kept, faults }, edited ? { text: draft, before: draft, taken: [] } : work, picked, file);
  const pick = (f: Failure) => {
    setPicked(f); if (!offer?.all) setOffer(null);
    if (path.current && path.current.getBoundingClientRect().top < 0) path.current.scrollIntoView({ block: "start" });
  };
  const solve = (f?: Failure) => ask(() => api.solve(work.text, checked.faults, f), (got) => setOffer({ got, all: !f }));
  const take = () => {
    if (!offer) return;
    void show(kept, { ...work, text: offer.got.text, taken: [...work.taken, ...offer.got.changes] }, picked);
    live.current?.scrollIntoView({ block: "center" });
  };
  const upload = async (file?: File) => {
    if (!file) return;
    if (file.size > 80_000) { setAtFile(true); return setError("That file is too large. A workflow file can have up to 20,000 characters."); }
    setError(""); type(await file.text());
  };
  const copy = async (text: string) => { try { await navigator.clipboard.writeText(text); setCopied(true); } catch { setAtFile(false); setError("The browser did not allow copying. Select the text and copy it."); } };
  const lines = offer ? changedLines(work.text, offer.got.text) : [];
  const near = lines.map((_, i) => lines.slice(Math.max(0, i - 1), i + 2).some((l) => l.is !== "same"));

  const offered = offer && (offer.got.changes.length ? (
    <div className="offer">
      <h3>{offer.all ? `${times(offer.got.changes.length, "change")} close everything. None can be left out.` : offer.got.changes.length === 1 ? "One change closes this" : `${offer.got.changes.length} changes together close this. None can be left out.`}</h3>
      <Changes list={offer.got.changes} />
      <details><summary>Show the changed lines</summary>
        <pre tabIndex={0}>{lines.map((l, i) => near[i] && l.line.trim() ? <span key={i} className={l.is}>{l.is === "new" ? "+ " : l.is === "old" ? "- " : "  "}{l.line}{"\n"}</span> : null)}</pre></details>
      <p className="row"><button className="main" onClick={take} disabled={busy || edited}>{offer.got.changes.length === 1 ? "Put it in the workflow" : "Put them in the workflow"}</button><span className="note">Then {offer.got.left ? `${times(offer.got.left, "way")} to break ${offer.got.left === 1 ? "is" : "are"} left` : `no order of up to ${times(checked.faults, "fault")} breaks it`}.</span></p>
    </div>
  ) : <p className="error">No contract change this demo knows closes {offer.all ? "all of them" : "this"}. The order of the steps or the idea of the workflow has to change.</p>);

  return (
    <main aria-busy={busy}>
      <header>
        <div><h1>Campaign launch fault drill</h1>
          <p>For engineers who own a workflow that calls other teams’ services. An ad launch holds budget, creates an offer and goes live. This plays lost replies, slow calls, refusals and restarts in every order, shows what each team is left with, and finds the contract changes that close the gap.</p></div>
        <button onClick={reset} disabled={busy}>Reset sample data</button>
      </header>
      <div className="row bar">
        {sample.sets.map((s) => <button key={s.id} aria-pressed={s.id === kept.set} disabled={busy} onClick={() => show({ ...typed(draft), set: s.id }, kept.work[s.id] ?? fresh(sample, s.id))}>{s.name}</button>)}
        <label>Faults allowed <select value={checked.faults} disabled={busy} onChange={(e) => check(Number(e.target.value))}><option value={1}>up to 1</option><option value={2}>up to 2</option><option value={3}>up to 3</option></select></label>
      </div>
      {error && !atFile && <p className="error" role="alert" ref={alert}>{error}</p>}
      <section className={`verdict ${v.broken ? "broken" : "holds"}`}>
        <h2 ref={live} aria-live="polite">{v.title}</h2><p>{v.detail}</p>
        {v.broken && <button className={picked ? "" : "main"} onClick={() => solve()} disabled={busy || edited}>Find the changes that close all</button>}
        {busy && <span className="note" role="status"> Playing the faults…</span>}
        {offer?.all && offered}
      </section>
      {picked && <div className="columns">
        <section className="list"><h2>What can go wrong</h2>
          <ul>{checked.failures.map((f) => <li key={f.rule + f.step}><button aria-pressed={same(f, picked)} onClick={() => pick(f)}><span>{f.title}</span><small>{times(f.faults, "fault")}</small></button></li>)}</ul>
        </section>
        <section className="shown"><h2 ref={path}>{picked.title}</h2>
          <p className="row"><button className="main" onClick={() => solve(picked)} disabled={busy || edited}>What closes this?</button>{edited && <span className="note">Check your edited workflow first.</span>}</p>
          {offer && !offer.all && offered}
          <p className="note">The shortest way there.<span className="wide"> A number in a circle is what the team holds after the step.</span></p>
          <Path f={picked} lanes={checked.lanes} />
          <div className="rest"><b>What is left</b>{picked.rest.length ? picked.rest.map((r, i) => <span key={i} className={r.bad ? "bad" : ""}>{r.team}: {r.text}</span>) : <span>Nothing</span>}</div>
        </section>
      </div>}
      {work.taken.length > 0 && <section><h2>What to ask each team</h2>
        <p className="note">Each request comes with the fault that proves it is needed, written so a test in staging can repeat it.</p>
        {byOwner(work.taken).map(([o, list]) => <div key={o} className="team"><h3>{o}</h3><ul>{list.map((c) => <li key={c.ask}>{c.ask}<small>Without it: {c.why}.</small>{c.drill.map((d) => <small key={d}>Drill: {d}.</small>)}<small>Then check: {c.proof}.</small></li>)}</ul></div>)}
        <button onClick={() => copy(requests(checked.workflow, work.taken))}>{copied ? "Copied" : "Copy the requests"}</button>
      </section>}
      <section><h2>The workflow and its contracts</h2>
        <p className="note">Change a line, or bring your own file of up to 8 steps. It is played and not stored on the server.</p>
        <textarea aria-label="Workflow file" spellCheck={false} value={draft} onChange={(e) => type(e.target.value)} />
        {error && atFile && <p className="error" role="alert">{error}</p>}
        <div className="row"><button className={edited ? "main" : ""} disabled={busy || !edited} onClick={() => check(checked.faults, true)}>Check this workflow</button>
          <label className="file">Open a file <input type="file" accept=".yaml,.yml,.txt" onChange={(e) => { void upload(e.target.files?.[0]); e.target.value = ""; }} /></label>
          {work.taken.length > 0 && !edited && <button disabled={busy} onClick={() => show(kept, { text: work.before, before: work.before, taken: [] }, picked, true)}>Take the changes back</button>}</div>
      </section>
      <footer>Invented teams and numbers. This checks the design of the workflow, not the code of the services.</footer>
    </main>
  );
}
