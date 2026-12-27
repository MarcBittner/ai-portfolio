import { useCallback, useEffect, useState } from "react";
import { plan, SAMPLE, type Reply, type Setup } from "./api";
import { Data } from "./Data";
import { Matrix } from "./Matrix";
import { Tickets } from "./Tickets";
import { headline, language, number, toll } from "./words";

const KEY = "lesson-address-planner";

function load(): Setup {
  try {
    const old = JSON.parse(localStorage.getItem(KEY) ?? "");
    if (old && Object.entries(SAMPLE).every(([k, v]) => typeof old[k] === typeof v && Array.isArray(old[k]) === Array.isArray(v))) return old;
  } catch { /* first visit, or unreadable */ }
  return SAMPLE;
}

export function App() {
  const [setup, setSetup] = useState(load);
  const [lesson, setLesson] = useState("");
  const [reply, setReply] = useState<Reply | null>(null);
  const [problem, setProblem] = useState("");
  const [busy, setBusy] = useState(true);
  const [again, setAgain] = useState(0);

  useEffect(() => {
    try { localStorage.setItem(KEY, JSON.stringify(setup)); } catch { /* private window, or a crawl too big to keep */ }
  }, [setup]);

  useEffect(() => {
    const stop = new AbortController();
    setBusy(true);
    plan(setup, lesson, stop.signal)
      .then((r) => { setReply(r); setProblem(""); })
      .catch((err: Error) => { if (!stop.signal.aborted) setProblem(err.message); })
      .finally(() => { if (!stop.signal.aborted) setBusy(false); });
    return () => stop.abort();
  }, [setup, lesson, again]);

  const change = useCallback((part: Partial<Setup>) => setSetup((s) => ({ ...s, ...part })), []);
  const own = setup.csv !== "";

  return (
    <>
      <header>
        <div>
          <h1>Which address of each lesson should be found?</h1>
          <p>A learning site shows one lesson in many courses and languages. Search and answer engines then see copies, and pick one or none.
            This planner reads a crawl, picks the main addresses, and puts the tickets in the order that costs the fewest searches.</p>
        </div>
        <button className="plain" onClick={() => { setLesson(""); setSetup(SAMPLE); setAgain((n) => n + 1); }}>Reset sample data</button>
      </header>
      <main aria-busy={busy}>
        {problem && <section className="problem" role="alert"><p>{problem}</p>
          <button className="plain" onClick={() => setAgain((n) => n + 1)}>Try again</button></section>}
        {!reply && !problem && <section><p>Crawling the sample site…</p></section>}
        {reply && <>
          <section className={`answer ${reply.now.bad ? "bad" : reply.now.untidy ? "loose" : "good"}`} aria-live="polite">
            <p className="line">{headline(reply)}</p>
            <p>{toll(reply)}</p>
            <p className="quiet">{number(reply.pages)} addresses {own ? "from your crawl" : "crawled from the sample site"}{setup.shipped.length ? `, ${setup.shipped.length} of ${reply.order.steps.length} tickets shipped` : ", as the site is today"}.</p>
          </section>
          <Matrix reply={reply} setup={setup} onLesson={setLesson} onMain={(url, old) => {
            change({ main: [...setup.main.filter((u) => u !== old && u !== url), url] });
            // The lesson goes by its main address, so follow it.
            if (lesson === old || reply.open === old) setLesson(url);
          }} />
          <Tickets reply={reply} setup={setup} change={change} busy={busy} />
          {reply.missing.length > 0 && <section>
            <h2>Searches that need a translation</h2>
            <p>These pages stand in a language folder, but the lesson is not in that language yet. Only a translation can win their searches.</p>
            <ul>{reply.missing.map((m) => <li key={m.lang}><b>{language(m.lang)}</b>: {m.lessons} {m.lessons === 1 ? "lesson" : "lessons"}, {number(m.searches)} searches a month</li>)}</ul>
          </section>}
        </>}
        <Data setup={setup} change={(part) => { if (part.csv !== undefined) setLesson(""); change(part); }} />
      </main>
      <footer className="quiet">The sample site, its lessons and its search numbers are invented. The server builds its pages as HTML and reads them back like a crawler.
        No address that you enter is visited, and nothing is kept on the server.</footer>
    </>
  );
}
