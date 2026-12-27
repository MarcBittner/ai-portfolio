import { useCallback, useEffect, useRef, useState } from "react";
import { plan, SAMPLE, type Reply, type Setup } from "./api";
import { Data } from "./Data";
import { Matrix } from "./Matrix";
import { Tickets } from "./Tickets";
import { headline, language, number, TICKETS, toll } from "./words";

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
  // The settings stay with the answer they led to, so that a failed request does not relabel an old answer.
  const [shown, setShown] = useState<{ setup: Setup; reply: Reply } | null>(null);
  const [problem, setProblem] = useState("");
  const [busy, setBusy] = useState(true);
  const [again, setAgain] = useState(0);
  // The answer for a crawl that was tried before it became the setup.
  const tried = useRef<{ setup: Setup; reply: Reply } | null>(null);

  useEffect(() => {
    try { localStorage.setItem(KEY, JSON.stringify(setup)); } catch {
      // A private window, or a crawl too big to keep: better the sample after a reload than an older crawl.
      try { localStorage.removeItem(KEY); } catch { /* nothing is stored at all */ }
    }
  }, [setup]);

  useEffect(() => {
    if (tried.current?.setup === setup) {
      setShown(tried.current); setProblem(""); setBusy(false);
      tried.current = null;
      return;
    }
    const stop = new AbortController();
    setBusy(true);
    plan(setup, lesson, stop.signal)
      .then((r) => { setShown({ setup, reply: r }); setProblem(""); })
      .catch((err: Error) => { if (!stop.signal.aborted) setProblem(err.message); })
      .finally(() => { if (!stop.signal.aborted) setBusy(false); });
    return () => stop.abort();
  }, [setup, lesson, again]);

  const change = useCallback((part: Partial<Setup>) => setSetup((s) => ({ ...s, ...part })), []);
  // A crawl with a mistake in it leaves the plan on the screen as it is.
  const tryCrawl = useCallback(async (csv: string) => {
    const next: Setup = { ...setup, csv, main: [], shipped: [], broken: false };
    const answer = await plan(next, "");
    tried.current = { setup: next, reply: answer };
    setLesson(""); setSetup(next);
    window.scrollTo({ top: 0 });
  }, [setup]);
  const reply = shown?.reply;
  const at = shown?.setup ?? setup;
  const own = at.csv !== "";
  const next = reply?.order.steps.find((s) => !at.shipped.includes(s.ticket));

  return (
    <>
      <header>
        <div>
          <h1>Which address of each lesson should be found?</h1>
          <p>For the person who looks after search on a learning site. The same lesson stands in many courses and languages, so search engines and
            AI answers see copies and may pick the wrong one or none. This planner reads a crawl, picks one main address per lesson and language, and puts the fixes in order.</p>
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
            <p className="quiet">{number(reply.pages)} addresses {own ? "from your crawl" : "crawled from the sample site"}{at.shipped.length ? `, ${at.shipped.length} of ${reply.order.steps.length} tickets shipped` : ", as the site is today"}.<span className="wait"> Working…</span></p>
            {reply.differ > 0 ? <p className="next"><b>The release check stopped it.</b> <a href="#check">See why</a></p>
              : next ? <div className="next"><p>Next fix: <b>{TICKETS[next.ticket].name}</b>. <a href="#tickets">See the tickets</a></p>
                <button className="main" disabled={busy} onClick={(e) => { if (e.detail < 2) change({ shipped: [...at.shipped, next.ticket], broken: false }); }}>Ship next ticket</button></div>
                : at.shipped.length > 0 && <p className="next">All tickets are shipped. <a href="#check">See the release check</a></p>}
          </section>
          <Matrix reply={reply} setup={at} onLesson={setLesson} onMain={(url, old) => {
            change({ main: [...at.main.filter((u) => u !== old && u !== url), url] });
            // The lesson goes by its main address, so follow it.
            if (lesson === old || reply.open === old) setLesson(url);
          }} />
          <Tickets reply={reply} setup={at} change={change} busy={busy} />
          {reply.missing.length > 0 && <section>
            <h2>Searches that need a translation</h2>
            <p>These pages stand in a language folder, but the lesson is not in that language yet. The tickets do not help here. These lessons have to be translated.</p>
            <ul>{reply.missing.map((m) => <li key={m.lang}><b>{language(m.lang)}</b>: {m.lessons} {m.lessons === 1 ? "lesson" : "lessons"}, {number(m.searches)} searches a month</li>)}</ul>
          </section>}
        </>}
        <Data setup={setup} change={change} tryCrawl={tryCrawl} />
      </main>
      <footer className="quiet">The sample site, its lessons and its search numbers are invented. The server builds its pages as HTML and reads them back like a crawler.
        No address that you enter is visited, and nothing is kept on the server.</footer>
    </>
  );
}
