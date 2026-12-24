import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, type Ask, call, type Files, type Review, type Settings } from "./api";
import { Detail } from "./Detail";
import { FilesTab } from "./FilesTab";
import { PlanTab } from "./PlanTab";
import { ReturnTab } from "./ReturnTab";
import { cell, change, first, fromHash, headline, percent, plural, STATE, type Tab, TABS, toHash } from "./view";

const START: Settings = { goal: 50, hours: 60, days: 8, weeks: 12, licence: 30, hour_value: 60 };
const FRESH: Ask = { files: null, assume: {}, must: [], settings: START };
const NARROW = "(max-width: 1180px)";

export function App() {
  const [ask, setAsk] = useState<Ask>(FRESH);
  const [review, setReview] = useState<Review | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [tab, setTab] = useState<Tab>(() => fromHash(location.hash));
  const [picked, setPicked] = useState("");
  const [round, setRound] = useState(0);
  const latest = useRef(0);
  // What was asked for last. An edit made while an answer is on its way builds on this, not on the older answer.
  const wanted = useRef<Ask>(FRESH);
  const toDetail = useRef(false);
  const detail = useRef<HTMLDivElement>(null);

  const run = useCallback(async (next: Ask) => {
    const mine = ++latest.current;
    wanted.current = next;
    try {
      const r = await call<Review>("/api/review", next);
      if (mine !== latest.current) return;
      setAsk(next);
      setReview(r);
      setError(null);
    } catch (e) {
      if (mine !== latest.current) return;
      setError(e as ApiError);
      throw e;
    }
  }, []);
  const update = (part: (a: Ask) => Partial<Ask>) =>
    void run({ ...wanted.current, ...part(wanted.current) }).catch(() => undefined);

  useEffect(() => void run(FRESH).catch(() => undefined), [run]);
  useEffect(() => {
    const follow = () => setTab(fromHash(location.hash));
    window.addEventListener("hashchange", follow);
    return () => window.removeEventListener("hashchange", follow);
  }, []);
  useEffect(() => {
    if (toDetail.current && window.matchMedia(NARROW).matches) detail.current?.scrollIntoView();
    else window.scrollTo(0, 0);
    toDetail.current = false;
  }, [tab]);

  const go = (t: Tab) => { location.hash = toHash(t); };
  const reset = () => void run(FRESH).then(() => {
    setPicked("");
    setRound((n) => n + 1);
  }).catch(() => undefined);
  const upload = async (files: Files) => {
    const before = wanted.current;
    try {
      await run({ ...before, files, assume: {}, must: [] });
    } catch (e) {
      // The files tab shows what is wrong. The other screens keep the last files that worked.
      wanted.current = before;
      if (review) setError(null);
      throw e;
    }
    setPicked("");
    go("Monday review");
  };
  const settings = (part: Partial<Settings>) => update((a) => ({ settings: { ...a.settings, ...part } }));
  const assume = (id: string, link: string, on: boolean) => update((a) => ({
    assume: { ...a.assume, [id]: [...(a.assume[id] ?? []).filter((k) => k !== link), ...(on ? [link] : [])] } }));
  const insist = (id: string, on: boolean) => update((a) => ({
    must: [...a.must.filter((m) => m !== id), ...(on ? [id] : [])] }));
  const choose = (id: string) => {
    setPicked(id);
    if (window.matchMedia(NARROW).matches) detail.current?.scrollIntoView({ behavior: "smooth" });
  };

  const group = review?.groups.find((g) => g.id === picked) ?? review?.groups[0];
  const top = review && headline(review.headline);

  return (
    <>
      <header>
        <div className="bar">
          <strong>AI adoption stall finder</strong>
          <nav aria-label="Screens">
            {TABS.map((t) => (
              <button key={t} aria-current={t === tab ? "page" : undefined} onClick={() => go(t)}>{t}</button>
            ))}
          </nav>
          <button className="quiet" onClick={reset}>Reset sample data</button>
        </div>
      </header>
      <main>
        {error && tab !== "Your files" && (
          <p className="alert" role="alert">{error.message} {error.problems.join(" ")}{" "}
            <button onClick={() => void run(wanted.current).catch(() => undefined)}>Try again</button></p>
        )}
        {!review || !group || !top ? !error && <p className="muted">Reading the files…</p> : (
          <>
            {tab === "Monday review" && (
              <>
                <p className="for">For the person who leads AI training across sites: where use has stalled, what is in the way
                  and what to fix first. Press a group to see why.</p>
                <h1>{top.title}</h1>
                <p className="lead">{top.sub}</p>
                <p className="muted">
                  {review.sample ? "Invented manufacturer, " : "Your files, "}{plural(review.weeks, "week")} of use up to the week of{" "}
                  {new Date(`${review.latest}T12:00:00`).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric" })}.
                  {" "}Weekly use means active in three of the last four weeks. The goal is {review.settings.goal}% of each group.
                  {review.hidden.groups > 0 && ` Not shown, so that nobody can be singled out: ${
                    plural(review.hidden.groups, "group")} of fewer than five people.`}
                </p>
                {review.warnings.map((w) => <p key={w} className="warn">{w}</p>)}
                <div className="split">
                  <div className="scroll">
                    <table className="matrix">
                      <thead>
                        <tr>
                          <th>Group</th><th>Weekly use</th>
                          {Object.values(review.links).map((l) => <th key={l} className="mid wide">{l}</th>)}
                          <th className="mid">Workshop booked</th>
                        </tr>
                      </thead>
                      <tbody>
                        {review.groups.map((g) => (
                          <tr key={g.id} className={g.id === group.id ? "on" : ""} onClick={() => choose(g.id)}>
                            <th scope="row">
                              <button className="name" aria-pressed={g.id === group.id}>{g.name}</button>
                              <span className={`state ${g.state}`}>{STATE[g.state]}</span>
                              {first(g) && <span className="why">{first(g)}</span>}
                            </th>
                            <td className="use">
                              <b>{g.habit} of {g.people}</b>
                              <span className="meter" aria-hidden="true">
                                <i style={{ width: `${percent(g.habit, g.people)}%` }} />
                                <em style={{ left: `${review.settings.goal}%` }} />
                              </span>
                              <small>{change(g)}</small>
                            </td>
                            {g.links.map((l) => {
                              const c = cell(l, g);
                              return <td key={l.key} className="mid wide"><span className={`cell ${c.kind}`}>{c.text}</span></td>;
                            })}
                            <td className="mid">{g.workshop
                              ? <span className={`tag ${g.workshop.verdict}`}>{g.workshop.verdict === "hold" ? "Hold" : "Keep"}</span>
                              : <span className="muted">none</span>}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                    <p className="muted key wide">Read each row from left to right. A fix further right is wasted until the ones before it hold.</p>
                  </div>
                  <div ref={detail} className="detail">
                    <Detail key={`${round}${group.id}${JSON.stringify(ask.assume[group.id] ?? [])}${ask.settings.goal}`}
                      group={group} ask={ask} actions={review.actions}
                      assume={(link, on) => assume(group.id, link, on)} />
                  </div>
                </div>
              </>
            )}
            {tab === "Quarter plan" && (
              <PlanTab key={round} review={review} settings={settings} insist={insist}
                undo={() => update(() => ({ assume: {} }))}
                open={(id) => { setPicked(id); toDetail.current = true; go("Monday review"); }} />
            )}
            {tab === "Return" && <ReturnTab key={round} review={review} settings={settings} />}
          </>
        )}
        {tab === "Your files" && <FilesTab key={`f${round}`} current={ask.files} use={upload} />}
      </main>
    </>
  );
}
