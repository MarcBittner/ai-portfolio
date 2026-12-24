import { useCallback, useEffect, useRef, useState, useSyncExternalStore } from "react";
import { call } from "./api";
import Detail from "./Detail";
import OwnCheck from "./OwnCheck";
import type { NightAnswer, Row } from "./types";
import { axis, dayName, headline, nextDay, nextStep, NIGHTS, placeQuery, position, readPlace, short, worstFirst } from "./view";

const oneColumn = window.matchMedia("(max-width: 960px)");
const watchWidth = (changed: () => void) => {
  oneColumn.addEventListener("change", changed);
  return () => oneColumn.removeEventListener("change", changed);
};

export default function App() {
  const [evening, setEvening] = useState(() => readPlace(location.search).evening);
  const [answer, setAnswer] = useState<NightAnswer & { evening: string }>();
  const [order, setOrder] = useState<string[]>([]);
  const [chosen, setChosen] = useState<string | undefined>(() => readPlace(location.search).thing);
  const narrow = useSyncExternalStore(watchWidth, () => oneColumn.matches);
  const scrollTo = useRef(chosen);
  const [error, setError] = useState<string>();
  const [offline, setOffline] = useState(false);
  const [busy, setBusy] = useState(false);
  const quickUntil = useRef(0);
  const shown = useRef("");
  const firstShown = useRef<string>();
  const wanted = useRef(evening);
  wanted.current = evening;

  const load = useCallback(async (sortAgain = false) => {
    try {
      const next = await call<NightAnswer>("GET", `/api/night?evening=${evening}`);
      // An answer for a night that is no longer selected may arrive last.
      if (wanted.current !== evening) return;
      setAnswer({ ...next, evening });
      setOffline(false);
      // The order stays as it was first shown: a row that jumps away after its repair is hard to follow.
      if (sortAgain || shown.current !== evening) {
        shown.current = evening;
        const sorted = worstFirst(next.night.rows);
        setOrder(sorted);
        setChosen((old) => next.night.rows.find((r) => r.thing === old)?.thing ?? next.night.rows.find((r) => r.state === "WRONG" && r.docVersion === r.heldVersion)?.thing ?? sorted[0]);
      }
    } catch {
      setOffline(true);
    }
  }, [evening]);

  useEffect(() => {
    let timer = 0;
    let stopped = false;
    const loop = async () => {
      if (!document.hidden) await load();
      if (!stopped) timer = window.setTimeout(loop, Date.now() < quickUntil.current ? 500 : 4000);
    };
    void loop();
    return () => {
      stopped = true;
      clearTimeout(timer);
    };
  }, [load]);

  useEffect(() => {
    const back = () => {
      const place = readPlace(location.search);
      setEvening(place.evening);
      setChosen(place.thing ?? firstShown.current);
    };
    window.addEventListener("popstate", back);
    return () => window.removeEventListener("popstate", back);
  }, []);

  // In one column the panel opens under its row. Closing the one above it would move the tapped row off the screen.
  useEffect(() => {
    if (!answer || scrollTo.current === undefined || scrollTo.current !== chosen) return;
    if (narrow) document.getElementById(scrollTo.current)?.scrollIntoView({ block: "start" });
    scrollTo.current = undefined;
  }, [answer, chosen, narrow]);

  const go = (place: { evening: string; thing?: string }) => {
    if (placeQuery(place) !== location.search) history.pushState(null, "", placeQuery(place));
    setEvening(place.evening);
    setChosen(place.thing);
  };

  const act = useCallback(async (work: () => Promise<unknown>, sortAgain = false): Promise<boolean> => {
    setBusy(true);
    setError(undefined);
    let ok = true;
    try {
      await work();
    } catch (e) {
      ok = false;
      setError((e as Error).message);
    }
    quickUntil.current = Date.now() + 9000;
    await load(sortAgain);
    setBusy(false);
    // The slow timer may still have seconds to run, so follow the device's answer from here.
    for (const wait of [400, 900, 1700, 3000, 5000]) window.setTimeout(() => void load(), wait);
    return ok;
  }, [load]);

  if (!answer) return <main><p className="lead">{offline ? "The server does not answer. Trying again." : "Reading the devices."}</p></main>;

  const { summary, rows } = answer.night;
  const morning = nextDay(answer.evening);
  firstShown.current ??= chosen;
  const byName = new Map(rows.map((r) => [r.thing, r]));
  const sorted = order.map((name) => byName.get(name)).filter((r): r is Row => r !== undefined);
  const due = sorted.filter((r) => r.state !== "NOTHING_DUE");
  const quiet = sorted.filter((r) => r.state === "NOTHING_DUE");
  const a = axis(due);
  const row = chosen ? byName.get(chosen) : undefined;
  const repairable = rows.filter((r) => r.state === "WRONG" && r.repair !== null).length;

  const detail = (r: Row) => <Detail key={r.thing} row={r} evening={answer.evening} bench={answer.bench[r.thing]} busy={busy} act={act} />;
  const step = nextStep(sorted, chosen);

  const line = (r: Row) => (
    <li key={r.thing} id={r.thing}>
      <button className={`row ${r.thing === chosen ? "chosen" : ""}`} aria-pressed={r.thing === chosen} onClick={() => { scrollTo.current = r.thing; go({ evening, thing: r.thing }); }}>
        <span className="who"><b>{r.place}</b><small>{r.thing}, {r.heldVersion === r.docVersion ? "in sync" : "behind"}{r.online ? "" : ", offline"}</small></span>
        <span className="track">
          {r.rings.map((x) => (
            <span key={x.alarmId}>
              {x.promised && x.actual && <i className={`gap ${x.verdict}`} style={{ left: `${Math.min(position(x.promised, a), position(x.actual, a))}%`, width: `${Math.abs(position(x.promised, a) - position(x.actual, a))}%` }} />}
              {x.actual && <i className={`mark real ${x.verdict}`} style={{ left: `${position(x.actual, a)}%` }} />}
              {x.promised && <i className="mark asked" style={{ left: `${position(x.promised, a)}%` }} />}
            </span>
          ))}
        </span>
        <span className={`verdict ${r.state}`}>
          {r.state === "NOTHING_DUE" ? "No wake-up" : r.rings.map((x) => <span key={x.alarmId}>{x.covered ? (x.verdict === "UNWANTED" ? "Customer warned" : "Phone rings") : short(x)}</span>)}
        </span>
      </button>
      {narrow && r.thing === chosen && detail(r)}
    </li>
  );

  return (
    <>
      <header>
        <div><strong>Wake-up ring check</strong><span>For the backend team of a bedside alarm: which devices will ring wrong tomorrow, why, and how to put them right tonight</span></div>
        <button onClick={() => { go({ evening }); void act(() => call("POST", "/api/reset"), true); }} disabled={busy}>Reset sample data</button>
      </header>
      <main>
        {offline && <p className="notice" role="alert">The server does not answer. The screen shows the last known state.</p>}
        {!answer.broker && <p className="notice" role="alert">The message broker is down. Nothing reaches a device until it is back.</p>}
        {error && <p className="notice error" role="alert">{error} <button onClick={() => setError(undefined)}>Close</button></p>}
        <section className="top">
          <label>Night
            <select value={evening} onChange={(e) => go({ evening: e.target.value, thing: chosen })}>
              {NIGHTS.map((n) => <option key={n.evening} value={n.evening}>{n.label}</option>)}
            </select>
          </label>
          <div className="lead">
            <h1>{headline(summary, dayName(morning))}</h1>
            <p>
              {summary.wrongButSynced > 0 && <>{summary.wrongButSynced} of them {summary.wrongButSynced === 1 ? "is on a device" : "are on devices"} in sync with the cloud, so a version check would not show {summary.wrongButSynced === 1 ? "it" : "them"}. </>}
              {summary.behindButRight > 0 && <>{summary.behindButRight} more {summary.behindButRight === 1 ? "is" : "are"} behind the cloud and still right that morning. </>}
              {summary.wrong > 0 && summary.covered > 0 && <>{summary.covered} {summary.covered === 1 ? "is" : "are"} covered by the customer's phone.</>}
            </p>
            {step && <p className="next">
              {step.kind === "press" && <>{step.place} is open. Press <b>{step.label}</b> and watch its row.</>}
              {step.kind === "open" && <>Next, open <b>{step.place}</b> in the list.</>}
              {step.kind === "call" && <>Nothing is left to send. {step.customers === 1 ? "One customer has" : `${step.customers} customers have`} to be called by a person.</>}
            </p>}
          </div>
          <button disabled={busy || repairable === 0} onClick={() => void act(() => call("POST", "/api/repairs", { evening: answer.evening }))}>
            {repairable === 0 ? "Nothing left to repair" : `Repair all ${repairable}`}
          </button>
        </section>
        <div className="desk">
          <section aria-label="Wake-ups" className="night">
            <p className="legend"><i className="mark asked" /> asked <i className="mark real LATE" /> will ring wrong <i className="mark real ON_TIME" /> will ring right. Times are local to the bedroom.</p>
            <div className="hours" aria-hidden="true"><span /><span className="scale">{Array.from({ length: a.to - a.from }, (_, i) => <em key={i} style={{ left: `${(i / (a.to - a.from)) * 100}%` }}>{String(a.from + i).padStart(2, "0")}:00</em>)}</span><span /></div>
            <ul>{due.map(line)}</ul>
            {quiet.length > 0 && <><h2>No wake-up due</h2><ul>{quiet.map(line)}</ul></>}
          </section>
          {!narrow && row && detail(row)}
        </div>
        <OwnCheck />
        <footer>All devices, places and customers are invented. Visitors share this data.</footer>
      </main>
    </>
  );
}
