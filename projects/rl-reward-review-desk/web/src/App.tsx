import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { call } from "./api";
import { Cases, Detail } from "./Cases";
import { Decide } from "./Decide";
import { Editor } from "./Editor";
import { Findings } from "./Findings";
import { OpenOwn } from "./OpenOwn";
import type { Opened, Review, Ruling } from "./types";
import { change, headline, paid, readSaved, sameChecks, solved, start, summary, undo, type Work } from "./view";

const KEY = "rl-reward-review-desk";
const OWN = "own";

function load() {
  try { return readSaved(localStorage.getItem(KEY)); } catch { return {}; }
}

export function App() {
  const [samples, setSamples] = useState<Opened[]>([]);
  const [works, setWorks] = useState<Record<string, Work>>(load);
  const [current, setCurrent] = useState("");
  const [opening, setOpening] = useState(false);
  const [review, setReview] = useState<Review | null>(null);
  const [before, setBefore] = useState<Record<string, number>>({});
  const [picked, setPicked] = useState("");
  const [error, setError] = useState("");
  const [resets, setResets] = useState(0);
  const detail = useRef<HTMLDivElement>(null);

  const boot = useCallback(() => {
    call<Opened[]>("/api/samples").then((all) => {
      setSamples(all);
      setCurrent((c) => c || all[0].name!);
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
  useEffect(() => {
    if (!spec) return;
    let live = true;
    call<Review>("/api/review", { spec, rulings, recorded }).then((r) => {
      if (!live) return;
      setReview(r);
      setError("");
      setPicked((p) => r.cases.some((c) => c.id === p) ? p
        : r.findings.find((f) => f.cases.length)?.cases[0] ?? r.cases.find((c) => c.kind === "run")!.id);
    }, (e: Error) => { if (live) setError(e.message); });
    return () => { live = false; };
  }, [spec, rulings, recorded]);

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
  const show = (name: string) => { setOpening(false); if (name !== current) { setCurrent(name); setReview(null); setPicked(""); } };

  function pick(id: string) {
    setPicked(id);
    requestAnimationFrame(() => {
      const box = detail.current?.getBoundingClientRect();
      if (box && (box.top > window.innerHeight - 160 || box.bottom < 80)) detail.current?.scrollIntoView({ behavior: "smooth", block: "start" });
    });
  }

  function reset() {
    setWorks({});
    setReview(null);
    setPicked("");
    setOpening(false);
    setCurrent(samples[0]?.name ?? "");
    setResets((n) => n + 1);
    if (!samples.length) boot();
  }

  function opened(o: Opened) {
    setWorks((all) => ({ ...all, [OWN]: start(o, OWN) }));
    setCurrent(OWN);
    setReview(null);
    setPicked("");
    setResets((n) => n + 1);
    setOpening(false);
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
        <strong>Reward review desk</strong>
        <span className="muted">Is this grader paying for the right work?</span>
        <span className="grow" />
        {work && work.past.length > 0 && <button onClick={() => update(undo(work))}>Undo</button>}
        <button onClick={reset}>Reset sample data</button>
      </header>
      <nav className="tabs" aria-label="Submissions">
        {tabs.map((t) => (
          <button key={t.name} aria-current={!opening && t.name === current ? "page" : undefined} onClick={() => show(t.name)}>{t.title}</button>
        ))}
        <button aria-current={opening ? "page" : undefined} onClick={() => setOpening(true)}>Open your own</button>
      </nav>

      {error && <p className="error" role="alert">{error} {!samples.length && <button onClick={boot}>Try again</button>}</p>}

      {opening ? <OpenOwn example={samples[0]?.yaml ?? ""} onOpen={opened} /> : !work || !review ? (
        !error && <p className="wait">Replaying the recorded runs…</p>
      ) : (
        <main>
          <section className={`verdict ${review.decision}`} aria-live="polite">
            <div>
              <p className="stamp">{review.decision === "hold" ? "Hold" : "Ready to list"}</p>
              <h1>{headline(review)}</h1>
              <p>{summary(review)}</p>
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
            </div>
          </section>

          <details className="prompt" open>
            <summary>Task prompt the agents saw</summary>
            <p>{work.spec.prompt}</p>
          </details>

          <Findings work={work} review={review} onPick={pick} onRule={rule}
            onApply={(checks) => update(change(work, { spec: { ...work.spec, checks } }))} />

          <section>
            <h2>Runs and probes</h2>
            <p className="lead">Each row was replayed on the task's own database. Columns are the grader's checks. A probe is the
              reference solution with one deliberate mistake.</p>
            <div className="split">
              <Cases review={review} checks={work.spec.checks} before={before} picked={picked} onPick={pick} />
              <div ref={detail} className="detail">
                {chosen && <Detail c={chosen} checks={work.spec.checks} onRule={(r) => rule([chosen.id], r)} />}
              </div>
            </div>
          </section>

          <Editor key={`${current}-${work.past.length}-${resets}`} spec={work.spec} review={review}
            changed={!sameChecks(work.spec.checks, work.submitted)}
            onSave={(prompt, checks) => update(change(work, { spec: { ...work.spec, prompt, checks } }))} />

          <Decide key={`d-${current}-${work.past.length}-${resets}`} work={work} review={review} />
        </main>
      )}
      <footer>All tasks, agents and records are invented. Your changes stay in this browser.</footer>
    </>
  );
}
