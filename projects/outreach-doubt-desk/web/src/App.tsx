import { useCallback, useEffect, useRef, useState } from "react";
import { getSample, onOtherTab, post, Problem, store, stored } from "./api";
import { Data } from "./Data";
import { Detail } from "./Detail";
import { Log } from "./Log";
import type { Sample, TableName, View, Workspace } from "./types";
import { age, BUTTON, clock, doubts, GROUPS, headline, inOrder, messageHash, next, place, PLAY, type Tab } from "./view";

export interface Notice { kind: "good" | "bad"; text: string; problems?: string[] }
const TABS: { id: Tab; label: string }[] = [
  { id: "queue", label: "This morning" }, { id: "data", label: "Data and rules" }, { id: "log", label: "Log" },
];

export function App() {
  const [view, setView] = useState<View | null>(null);
  const [ws, setWs] = useState<Workspace | null>(null);
  const [columns, setColumns] = useState<Record<TableName, string[]> | null>(null);
  const [open, setOpen] = useState(() => place(location.hash).message);
  const [tab, setTab] = useState<Tab>(() => place(location.hash).tab);
  const [notice, setNotice] = useState<Notice | null>(null);
  const [busy, setBusy] = useState(false);
  const running = useRef(false);
  const detail = useRef<HTMLElement>(null);

  const show = useCallback((w: Workspace, v: View) => {
    store(w);
    setWs(w);
    setView(v);
    setOpen((id) => (v.messages.some((m) => m.id === id) ? id : inOrder(v)[0]?.id ?? ""));
  }, []);

  /** One step at a time: a second press while the first is under way does nothing. */
  const run = useCallback(async (step: () => Promise<void>) => {
    if (running.current) return;
    running.current = true;
    setBusy(true);
    try {
      await step();
    } catch (e) {
      const p = e instanceof Problem ? e : new Problem("Something went wrong in this page. Press Reset sample data.");
      if (p.view) setView(p.view);
      setNotice({ kind: "bad", text: p.message, problems: p.problems });
    } finally {
      running.current = false;
      setBusy(false);
    }
  }, []);

  const start = useCallback(async () => {
    const sample: Sample = await getSample();
    setColumns(sample.columns);
    const kept = stored();
    if (kept) {
      try {
        show(kept, (await post<{ view: View }>("view", kept)).view);
        return;
      } catch (e) {
        if (!(e instanceof Problem) || !e.problems.length) throw e;
        setNotice({ kind: "bad", text: "The desk kept in this browser could not be read, so the sample is shown." });
      }
    }
    show(sample.workspace, sample.view);
  }, [show]);

  useEffect(() => {
    const moved = () => {
      const to = place(location.hash);
      setTab(to.tab);
      if (to.message) setOpen(to.message);
      setNotice(null);
    };
    window.addEventListener("hashchange", moved);
    return () => window.removeEventListener("hashchange", moved);
  }, []);

  /** Changes the screen and leaves a step for the browser's Back button. */
  const go = (hash: string) => {
    if (hash !== location.hash) history.pushState(null, "", hash || location.pathname);
    setTab(place(hash).tab);
  };

  useEffect(() => {
    void run(start);
    return onOtherTab(() => void run(start));
  }, [run, start]);

  const act = (action: object) => run(async () => {
    const got = await post<{ workspace: Workspace; view: View; note: string }>("act", stored() ?? ws!, { action });
    show(got.workspace, got.view);
    setNotice({ kind: "good", text: got.note });
  });

  const reset = () => run(async () => {
    const sample = await getSample();
    setColumns(sample.columns);
    setOpen("");
    show(sample.workspace, sample.view);
    go("");
    setNotice({ kind: "good", text: "The sample morning is back." });
  });

  /** Below 960 px the chosen message sits under the list, so bring it into sight. */
  const reveal = () => requestAnimationFrame(() => {
    if (window.innerWidth < 960) detail.current?.scrollIntoView({ behavior: "smooth", block: "start" });
  });

  const choose = (id: string) => {
    setOpen(id);
    setNotice(null);
    go(messageHash(id));
    reveal();
  };

  if (!view || !ws || !columns) {
    return (
      <main className="loading">
        <h1>Outreach doubt desk</h1>
        {notice ? <><p role="alert">{notice.text}</p><button onClick={() => void run(start)} disabled={busy}>Try again</button></>
          : <p>Loading the morning's messages.</p>}
      </main>
    );
  }
  const step = next(view);
  const message = view.messages.find((m) => m.id === open) ?? inOrder(view)[0];
  return (
    <>
      <header>
        <div className="bar">
          <strong>Outreach doubt desk</strong>
          <nav aria-label="Screens">
            {TABS.map((t) => (
              <button key={t.id} className="tab" aria-current={tab === t.id ? "page" : undefined}
                onClick={() => { go(t.id === "queue" ? "" : `#${t.id}`); setNotice(null); }}>{t.label}</button>
            ))}
          </nav>
          <button className="quiet" onClick={() => void reset()} disabled={busy}>Reset sample data</button>
        </div>
      </header>
      <main>
        {tab === "queue" && (
          <>
            <section className="lead">
              <p className="clock">{clock(view.now)}</p>
              <h1>{headline(view)}</h1>
              <p>
                For revenue teams whose AI agents write to customers. Each agent sees only its own system, so this desk checks
                each message against CRM, billing, product usage, support and the people list before it goes. Are two records
                one company? It works out the result both ways and asks you only when the results differ.
              </p>
              <p className="doubts">{doubts(view)}</p>
            </section>
            {step && (
              <p className="next">
                <span><b>Next:</b> {step.text}</span>
                {step.feed && <button className="main" onClick={() => void act({ do: "sync", feed: step.feed })} disabled={busy}>{BUTTON.sync(view.feeds.find((f) => f.name === step.feed)!.label)}</button>}
                {!step.feed && step.message && <button className={step.message === message?.id ? "far" : undefined} onClick={() => choose(step.message)}>Show it</button>}
              </p>
            )}
            <ul className="feeds" aria-label="Age of each feed">
              {view.feeds.map((f) => (
                <li key={f.name} className={f.late ? "late" : ""}>
                  {f.label}: {age(f.age_hours)} old{f.late ? `, limit ${age(f.limit_hours)}` : ""}
                  {f.late && f.name !== step?.feed && <button onClick={() => void act({ do: "sync", feed: f.name })} disabled={busy}>{BUTTON.sync(f.label)}</button>}
                </li>
              ))}
            </ul>
          </>
        )}
        {notice && (
          <div className={`notice ${notice.kind}`} role={notice.kind === "bad" ? "alert" : "status"}>
            <div className="said"><p>{notice.text}</p><button className="close" onClick={() => setNotice(null)}>Close</button></div>
            {!!notice.problems?.length && <ul>{notice.problems.map((p) => <li key={p}>{p}</li>)}</ul>}
          </div>
        )}
        {tab === "queue" && (
          <div className="desk">
            <section className="queue" aria-label="Messages">
              {GROUPS.map((g) => {
                const rows = view.messages.filter((m) => m.status === g.status);
                return rows.length > 0 && (
                  <div key={g.status}>
                    <h2 className={g.status}>{g.title} <span>{rows.length}</span></h2>
                    {rows.map((m) => (
                      <button key={m.id} className="row" aria-pressed={m.id === message?.id} onClick={() => choose(m.id)}>
                        <b>{m.company}</b>
                        <span className="wants">{m.agent}: {PLAY[m.play]}</span>
                        <span className="why">{m.why}</span>
                      </button>
                    ))}
                  </div>
                );
              })}
              {!view.messages.length && <p>No messages. Add some under Data and rules.</p>}
            </section>
            <section className="detail" ref={detail} aria-label="Chosen message">
              {message && <Detail key={`${message.id} ${message.seen} ${message.status}`} m={message} view={view} busy={busy}
                workspace={() => stored() ?? ws} act={(a) => act(a).then(() => { reveal(); })} run={(step) => run(step).then(() => { reveal(); })} show={show} say={setNotice} />}
            </section>
          </div>
        )}
        {tab === "data" && <Data ws={ws} columns={columns} busy={busy} run={run} say={setNotice}
          use={(w, v) => { setOpen(""); show(w, v); }} done={() => go("")} />}
        {tab === "log" && <Log ws={ws} view={view} busy={busy} act={act} />}
        <footer>Invented companies and people. No email leaves this page: Approve and send writes to the log. The desk is kept in this browser.</footer>
      </main>
    </>
  );
}
