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
  const [busy, setBusy] = useState(false);
  const [copied, setCopied] = useState(false);
  const turn = useRef(0);
  const live = useRef<HTMLHeadingElement>(null);

  /** Only the answer to the newest question may change the page. */
  const ask = useCallback(async <T,>(work: () => Promise<T>, then: (t: T) => void) => {
    const mine = ++turn.current;
    setBusy(true); setError("");
    try {
      const got = await work();
      if (mine === turn.current) then(got);
    } catch (e) {
      if (mine === turn.current) setError((e as Error).message);
    } finally {
      if (mine === turn.current) setBusy(false);
    }
  }, []);

  const show = useCallback((next: Kept, work: Work, keepPick?: Failure | null) => ask(() => api.check(work.text, next.faults), (c) => {
    const now = { ...next, work: { ...next.work, [next.set]: work } };
    setKept(now); setChecked(c); setDraft(work.text); setOffer(null); setCopied(false);
    setPicked((keepPick && c.failures.find((f) => same(f, keepPick))) || c.failures[0] || null);
    try { localStorage.setItem(KEEP, JSON.stringify(now)); } catch { /* the page works without a memory */ }
  }), [ask]);

  const fresh = (s: Sample, id: string): Work => { const t = (s.sets.find((x) => x.id === id) ?? s.sets[0]).text; return { text: t, before: t, taken: [] }; };

  const begin = useCallback(() => ask(api.sample, (s) => {
    const k = load();
    const set = s.sets.some((x) => x.id === k.set) ? k.set : s.sets[0].id;
    setSample(s);
    void show({ ...k, set }, k.work[set] ?? fresh(s, set));
  }), [ask, show]);
  useEffect(() => { void begin(); }, [begin]);

  if (!sample || !checked) return <main><h1>Campaign launch fault drill</h1>{error
    ? <><p className="error" role="alert">{error}</p><button onClick={() => { if (sample) { localStorage.removeItem(KEEP); } void begin(); }}>Start again</button></>
    : <p>Playing the faults…</p>}</main>;

  const work = kept.work[kept.set], v = verdict(checked), edited = draft !== work.text;
  const reset = () => { setChecked(checked); void show({ set: "launch", faults: 2, work: {} }, fresh(sample, "launch")); };
  const solve = (f?: Failure) => ask(() => api.solve(work.text, checked.faults, f), (got) => setOffer({ got, all: !f }));
  const take = () => {
    if (!offer) return;
    void show(kept, { ...work, text: offer.got.text, taken: [...work.taken, ...offer.got.changes] }, picked);
    live.current?.scrollIntoView({ block: "center" });
  };
  const upload = async (file?: File) => {
    if (!file) return;
    if (file.size > 80_000) return setError("That file is too large. A workflow file can have up to 20,000 characters.");
    setDraft(await file.text());
  };
  const copy = async (text: string) => { try { await navigator.clipboard.writeText(text); setCopied(true); } catch { setError("The browser did not allow copying. Select the text and copy it."); } };
  const lines = offer ? changedLines(work.text, offer.got.text) : [];
  const near = lines.map((_, i) => lines.slice(Math.max(0, i - 1), i + 2).some((l) => l.is !== "same"));

  const offered = offer && (offer.got.changes.length ? (
    <div className="offer">
      <h3>{offer.all ? `${times(offer.got.changes.length, "change")} close everything. None can be left out.` : offer.got.changes.length === 1 ? "One change closes this" : `${offer.got.changes.length} changes together close this. None can be left out.`}</h3>
      <Changes list={offer.got.changes} />
      <details><summary>Show the changed lines</summary>
        <pre tabIndex={0}>{lines.map((l, i) => near[i] && l.line.trim() ? <span key={i} className={l.is}>{l.is === "new" ? "+ " : l.is === "old" ? "- " : "  "}{l.line}{"\n"}</span> : null)}</pre></details>
      <p className="row"><button className="main" onClick={take} disabled={busy || edited}>{offer.got.changes.length === 1 ? "Put it in the workflow" : "Put them in the workflow"}</button><span className="note">Then {offer.got.left ? `${times(offer.got.left, "way")} to break ${offer.got.left === 1 ? "is" : "are"} left` : "no way to break is left"}.</span></p>
    </div>
  ) : <p className="error">No contract change this demo knows closes {offer.all ? "all of them" : "this"}. The order of the steps or the idea of the workflow has to change.</p>);

  return (
    <main aria-busy={busy}>
      <header>
        <div><h1>Campaign launch fault drill</h1>
          <p>One launch touches budget, audience, offer, delivery and billing, and each has its own API contract. This plays every lost reply, slow call, refusal and restart, and shows where money and offers stop matching.</p></div>
        <button onClick={reset} disabled={busy}>Reset sample data</button>
      </header>
      <div className="row bar">
        {sample.sets.map((s) => <button key={s.id} aria-pressed={s.id === kept.set} disabled={busy} onClick={() => show({ ...kept, set: s.id }, kept.work[s.id] ?? fresh(sample, s.id))}>{s.name}</button>)}
        <label>Faults allowed <select value={checked.faults} disabled={busy} onChange={(e) => show({ ...kept, faults: Number(e.target.value) }, work, picked)}><option value={1}>up to 1</option><option value={2}>up to 2</option><option value={3}>up to 3</option></select></label>
      </div>
      {error && <p className="error" role="alert">{error}</p>}
      <section className={`verdict ${v.broken ? "broken" : "holds"}`}>
        <h2 ref={live} aria-live="polite">{v.title}</h2><p>{v.detail}</p>
        {v.broken && <button className={picked ? "" : "main"} onClick={() => solve()} disabled={busy || edited}>Find the changes that close all</button>}
        {busy && <span className="note" role="status"> Playing the faults…</span>}
        {offer?.all && offered}
      </section>
      {picked && <div className="columns">
        <section className="list"><h2>What can go wrong</h2>
          <ul>{checked.failures.map((f) => <li key={f.rule + f.step}><button aria-pressed={same(f, picked)} onClick={() => { setPicked(f); if (!offer?.all) setOffer(null); }}><span>{f.title}</span><small>{times(f.faults, "fault")}</small></button></li>)}</ul>
        </section>
        <section><h2>{picked.title}</h2>
          <p className="note">The shortest way there.<span className="wide"> A number in a circle is what the team holds after the step.</span></p>
          <Path f={picked} lanes={checked.lanes} />
          <div className="rest"><b>What is left</b>{picked.rest.length ? picked.rest.map((r, i) => <span key={i} className={r.bad ? "bad" : ""}>{r.team}: {r.text}</span>) : <span>Nothing</span>}</div>
          <p className="row"><button className="main" onClick={() => solve(picked)} disabled={busy || edited}>What closes this?</button>{edited && <span className="note">Check your edited workflow first.</span>}</p>
          {offer && !offer.all && offered}
        </section>
      </div>}
      {work.taken.length > 0 && <section><h2>What to ask each team</h2>
        <p className="note">Each request comes with the fault that proves it is needed, written so a test in staging can repeat it.</p>
        {byOwner(work.taken).map(([o, list]) => <div key={o} className="team"><h3>{o}</h3><ul>{list.map((c) => <li key={c.ask}>{c.ask}<small>Without it: {c.why}.</small>{c.drill.map((d) => <small key={d}>Drill: {d}.</small>)}<small>Then check: {c.proof}.</small></li>)}</ul></div>)}
        <button onClick={() => copy(requests(checked.workflow, work.taken))}>{copied ? "Copied" : "Copy the requests"}</button>
      </section>}
      <section><h2>The workflow and its contracts</h2>
        <p className="note">Change a line, or bring your own file of up to 8 steps. It is played and not stored on the server.</p>
        <textarea aria-label="Workflow file" spellCheck={false} value={draft} onChange={(e) => setDraft(e.target.value)} />
        <div className="row"><button className={edited ? "main" : ""} disabled={busy || !edited} onClick={() => show(kept, { text: draft, before: draft, taken: [] }, picked)}>Check this workflow</button>
          <label className="file">Open a file <input type="file" accept=".yaml,.yml,.txt" onChange={(e) => { void upload(e.target.files?.[0]); e.target.value = ""; }} /></label>
          {work.taken.length > 0 && !edited && <button disabled={busy} onClick={() => show(kept, { text: work.before, before: work.before, taken: [] }, picked)}>Take the changes back</button>}</div>
      </section>
      <footer>Invented teams and numbers. This checks the design of the workflow, not the code of the services.</footer>
    </main>
  );
}
