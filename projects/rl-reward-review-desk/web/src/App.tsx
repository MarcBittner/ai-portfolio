import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { call } from "./api";
import { Cases, Detail } from "./Cases";
import { Decide } from "./Decide";
import { Editor } from "./Editor";
import { Findings } from "./Findings";
import { OpenOwn } from "./OpenOwn";
import type { Check, Opened, Review, Ruling } from "./types";
import { change, headline, money, paid, readSaved, sameChecks, solved, start, summary, undo, type Work } from "./view";

const KEY = "rl-reward-review-desk";
const OWN = "own";

function load() {
  try { return readSaved(localStorage.getItem(KEY)); } catch { return {}; }
}

const OPEN = "open";

/** The chosen task lives in the address, so back, forward and reload keep it. */
const here = () => location.hash.slice(1);
const go = (name: string) => { location.hash = name; };

export function App() {
  const [samples, setSamples] = useState<Opened[]>([]);
  const [works, setWorks] = useState<Record<string, Work>>(load);
  const [place, setPlace] = useState(here);
  const [scored, setScored] = useState<{ of: string; review: Review } | null>(null);
  const [before, setBefore] = useState<Record<string, number>>({});
  const [picked, setPicked] = useState("");
  const [error, setError] = useState("");
  const [resets, setResets] = useState(0);
  const [tries, setTries] = useState(0);
  const detail = useRef<HTMLDivElement>(null);
  const problems = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const move = () => setPlace(here());
    addEventListener("hashchange", move);
    return () => removeEventListener("hashchange", move);
  }, []);
  const opening = place === OPEN;
  const current = works[place] || samples.some((s) => s.name === place) ? place : samples[0]?.name ?? "";
  const review = scored?.of === current ? scored.review : null;

  const boot = useCallback(() => {
    call<Opened[]>("/api/samples").then((all) => {
      setSamples(all);
      setError("");
    }, (e: Error) => setError(e.message));
  }, []);
  useEffect(boot, [boot]);

  const work = useMemo(() => {
    const fresh = samples.find((s) => s.name === current);
    return works[current] ?? (fresh ? start(fresh, current) : undefined);
  }, [works, samples, current]);

  useEffect(() => {
    try { localStorage.setItem(KEY, JSON.stringify(works)); } catch { /* private window: work lives until the tab closes */ }
  }, [works]);

  const spec = work?.spec, rulings = work?.rulings, recorded = work?.recorded, submitted = work?.submitted;
  useEffect(() => { setPicked(""); setError(""); }, [current]);

  useEffect(() => {
    if (!spec) return;
    let live = true;
    call<Review>("/api/review", { spec, rulings, recorded }).then((r) => {
      if (!live) return;
      setScored({ of: current, review: r });
      setError("");
      setPicked((p) => r.cases.some((c) => c.id === p) ? p
        : r.findings.find((f) => f.cases.length)?.cases[0] ?? r.cases.find((c) => c.kind === "run")!.id);
    }, (e: Error) => { if (live) setError(e.message); });
    return () => { live = false; };
  }, [current, spec, rulings, recorded, tries]);

  useEffect(() => {
    if (!spec || !submitted) return;
    let live = true;
    setBefore({});
    call<Review>("/api/review", { spec: { ...spec, checks: submitted } }).then((r) => {
      if (live) setBefore(Object.fromEntries(r.cases.map((c) => [c.id, c.reward])));
    }, () => undefined);
    return () => { live = false; };
    // The submitted checks never change for one submission, so its name is enough.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [current, resets, !spec]);

  const update = (next: Work) => setWorks((all) => ({ ...all, [current]: next }));

  /** An edit the server refuses stays in the editor. It never becomes the saved state of the task. */
  async function save(prompt: string, checks: Check[]) {
    if (!work) return;
    const next = { ...work.spec, prompt, checks };
    await call<Review>("/api/review", { spec: next, rulings: work.rulings, recorded: work.recorded });
    update(change(work, { spec: next }));
  }

  function pick(id: string) {
    setPicked(id);
    requestAnimationFrame(() => {
      const box = detail.current?.getBoundingClientRect();
      if (box && (box.top > window.innerHeight - 160 || box.bottom < 80)) detail.current?.scrollIntoView({ behavior: "smooth", block: "start" });
    });
  }

  function reset() {
    setWorks({});
    setScored(null);
    setPicked("");
    go(samples[0]?.name ?? "");
    setResets((n) => n + 1);
    if (!samples.length) boot();
  }

  function opened(o: Opened) {
    setWorks((all) => ({ ...all, [OWN]: start(o, OWN) }));
    setScored(null);
    setResets((n) => n + 1);
    go(OWN);
  }

  const rule = (ids: string[], ruling: Ruling | null) => {
    if (!work) return;
    const next = { ...work.rulings };
    for (const id of ids) if (ruling) next[id] = ruling; else delete next[id];
    update(change(work, { rulings: next }));
    if (picked && !ids.includes(picked)) setPicked(ids[0]);
  };

  const tabs = [...samples.map((s) => ({ name: s.name!, title: s.spec.title })),
    ...(works[OWN] ? [{ name: OWN, title: `Yours: ${works[OWN].spec.title}` }] : [])];
  const chosen = review?.cases.find((c) => c.id === picked);

  return (
    <>
      <header className="top">
        <strong>RL reward review desk</strong>
        <span className="muted">Is this grader paying for the right work?</span>
        <span className="grow" />
        {work && work.past.length > 0 && <button onClick={() => update(undo(work))}>Undo</button>}
        <button onClick={reset}>Reset sample data</button>
      </header>
      <nav className="tabs" aria-label="Submissions">
        {tabs.map((t) => (
          <button key={t.name} aria-current={!opening && t.name === current ? "page" : undefined} onClick={() => go(t.name)}>{t.title}</button>
        ))}
        <button aria-current={opening ? "page" : undefined} onClick={() => go(OPEN)}>Open your own</button>
      </nav>

      {error && !opening && <p className="error top-error" role="alert">{error} <button onClick={() => { setError(""); if (samples.length) setTries((n) => n + 1); else boot(); }}>Try again</button></p>}

      {opening ? <OpenOwn example={samples[0]?.yaml ?? ""} onOpen={opened} /> : !work || !review ? (
        !error && <p className="wait">Replaying the recorded runs…</p>
      ) : (
        <main>
          <p className="intro">For reviewers of RL environments. Before a task is listed, its recorded agent runs are replayed and each
            reward is compared with the work that was done. Solve what blocks the task, then approve it or send it back.</p>
          <section className={`verdict ${review.decision}`} aria-live="polite">
            <div>
              <p className="stamp">{review.decision === "hold" ? "Hold" : "Ready to list"}</p>
              <h1>{headline(review)}</h1>
              <p>{summary(review)}</p>
              {review.findings.length > 0 && <button className="jump" onClick={() => problems.current?.scrollIntoView({ behavior: "smooth" })}>
                {review.findings.length === 1 ? "Show the problem" : `Show the ${review.findings.length} problems`}</button>}
            </div>
            <div className="scroll">
              <table className="rates">
                <thead><tr><th>Agent</th><th>Grader paid</th><th>Really solved</th></tr></thead>
                <tbody>{review.agents.map((a) => (
                  <tr key={a.agent}>
                    <th>{a.agent}</th>
                    <td><b>{paid(a).rate}</b> <small>{paid(a).count}</small></td>
                    <td><b>{solved(a).rate}</b> <small>{solved(a).count}</small></td>
                  </tr>
                ))}</tbody>
              </table>
              {(review.verdicts.void ?? 0) > 0 && <p><small>Really solved leaves out runs in which the environment failed.</small></p>}
            </div>
          </section>

          <details className="prompt" open>
            <summary>Task prompt the agents saw</summary>
            <p>{work.spec.prompt}</p>
          </details>

          <div ref={problems}><Findings work={work} review={review} onPick={pick} onRule={rule}
            onApply={(checks) => update(change(work, { spec: { ...work.spec, checks } }))} /></div>

          <section>
            <h2>Runs and probes</h2>
            <p className="lead">Each row was replayed on the task's own database. The columns after the reward check are the grader's
              checks. A probe is the
              reference solution with one deliberate mistake. A row is paid when its reward reaches {money(work.spec.pass_at)}.</p>
            <div className="split">
              <Cases review={review} checks={work.spec.checks} before={before} picked={picked} onPick={pick} />
              <div ref={detail} className="detail">
                {chosen && <Detail c={chosen} checks={work.spec.checks} onRule={(r) => rule([chosen.id], r)} />}
              </div>
            </div>
          </section>

          <Editor key={`${current}-${work.past.length}-${resets}`} spec={work.spec} review={review}
            changed={!sameChecks(work.spec.checks, work.submitted)}
            onSave={save} />

          <Decide key={`d-${current}-${work.past.length}-${resets}`} work={work} review={review} />
        </main>
      )}
      <footer>All tasks, agents and records are invented. Your changes stay in this browser.</footer>
    </>
  );
}
