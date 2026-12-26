import { useEffect, useRef, useState } from "react";
import { getPlan, getSample, Refused } from "./api";
import { OwnData } from "./OwnData";
import { Ports } from "./Ports";
import { Readings } from "./Readings";
import { Report } from "./Report";
import { changes, daysAtRest, doseNews, headline, news, type Change, type News, usd } from "./story";
import type { Answer, Fleet, Reading, Sample } from "./types";
import { MONTHS } from "./types";
import { Voyage } from "./Voyage";

const KEY = "fouling-desk-1";
interface View { fleet: Fleet; answer: Answer; news: News | null; changed: Change[]; last?: string; edition: number }

export function App() {
  const [sample, setSample] = useState<Sample | null>(null);
  const [view, setView] = useState<View | null>(null);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState("");
  const running = useRef(false);
  const refused = useRef(false);

  async function show(fleet: Fleet, tell: (before: Answer | null, after: Answer) => News | null, last?: string, fresh = false): Promise<string> {
    if (running.current) return "One moment, the plan before this one is still running.";
    running.current = true; setBusy(true); setError("");
    let problem = "";
    try {
      const answer = await getPlan(fleet);
      const before = fresh ? null : view?.answer ?? null;
      setView({ fleet, answer, news: tell(before, answer), changed: changes(before, answer), last, edition: (view?.edition ?? 0) + 1 });
      try { localStorage.setItem(KEY, JSON.stringify({ ports: fleet.ports, ships: fleet.ships, costs: fleet.costs, readings: fleet.readings })); } catch { /* private window: the page works without it */ }
    } catch (e) { problem = (e as Error).message; refused.current = e instanceof Refused; }
    running.current = false; setBusy(false);
    return problem;
  }

  async function open(reset = false) {
    setBusy(true); setError("");
    try {
      const s = sample ?? await getSample();
      setSample(s);
      let kept: Fleet | null = null;
      try { kept = reset ? null : JSON.parse(localStorage.getItem(KEY) ?? "null"); } catch { /* unreadable: start from the sample */ }
      const problem = kept ? await show(kept, () => null, undefined, true) : "";
      if (kept && !problem) return;
      // Without an answer the saved fleet stays saved. Only a fleet the server refuses gives way to the sample.
      if (kept && !refused.current) return setError(problem);
      setError(await show(s, () => null, undefined, true) || (kept ? `The fleet saved in this browser could not be used, so this is the sample. ${problem}` : ""));
    } catch (e) { setError((e as Error).message); setBusy(false); }
  }
  useEffect(() => { void open(); }, []);

  const add = async (r: Reading) => {
    const problem = await show({ ...view!.fleet, readings: [...view!.fleet.readings, r] }, (a, b) => news(a, b, b.readings[b.readings.length - 1]), r.port);
    setError(problem);
    if (!problem) document.getElementById("news")?.scrollIntoView({ behavior: "smooth", block: "start" });
  };
  const edit = async (fleet: Fleet, title: string) => {
    const problem = await show(fleet, (a, b) => {
      const moved = doseNews(changes(a, b));
      return { tone: "used", title, lines: moved.length ? ["Doses that changed. " + moved.join(" ")] : ["Every number on the page is worked out from what you entered."] };
    });
    if (!problem) document.getElementById("news")?.scrollIntoView({ behavior: "smooth", block: "start" });
    return problem;
  };

  if (!view || !sample) return <main><h1>Ship fouling forecast desk</h1>{error ? <p className="error" role="alert">{error} <button onClick={() => open()}>Try again</button> <button className="quiet" onClick={() => open(true)}>Reset sample data</button></p> : <p role="status">Loading the fleet…</p>}</main>;
  const { fleet, answer } = view;
  const had = (r: Reading) => fleet.readings.some((x) => x.ship === r.ship && x.port === r.port && x.month === r.month && x.slime === r.slime);
  const next = sample.next.filter((r) => r.source === "sensor").find((r) => !had(r));
  const held = [...answer.readings].reverse().find((r) => r.state === "held");
  return (
    <main>
      <header className="top">
        <div>
          <p className="kicker">Ship fouling forecast desk, for the team that runs hull treatment on board. Invented fleet and readings.</p>
          <h1>Which ports will foul the hulls, and where should each ship spend its treatment?</h1>
          <p className="lead">Slime grows while a ship lies still. The ship can treat its hull there, but it has only so many treatment units for a voyage. Every ship leaves a small test patch untreated. What grows on it teaches one shared forecast, and that forecast sets the doses.</p>
        </div>
        <button className="quiet" disabled={busy} onClick={() => open(true)}>Reset sample data</button>
      </header>

      <section id="news" className={`news ${view.news?.tone ?? "start"}`} aria-live="polite">
        <div>
          {view.news ? <><h2>{view.news.title}</h2>{view.news.lines.map((l) => <p key={l}>{l}</p>)}</> : (
            <><h2>{headline(answer.plans)}</h2>
              <p>Now see what one new reading does to {answer.plans.length === 1 ? "it" : "them"}.</p></>)}
        </div>
        <div className="act">
          {held ? <button className="go" onClick={() => document.getElementById("report")?.scrollIntoView({ behavior: "smooth" })}>Check it with a diver</button>
            : next ? <><button className="go" disabled={busy} onClick={() => add(next)}>Take the next reading</button><small>{next.ship} leaves {next.port} after {daysAtRest(next.days)} in {MONTHS[next.month - 1]}</small></>
            : <button className="go" onClick={() => { const d = document.querySelector<HTMLDetailsElement>("#own details"); if (d) d.open = true; document.getElementById("own")?.scrollIntoView({ behavior: "smooth" }); }}>Plan your own voyages</button>}
        </div>
      </section>
      {error && <p className="error" role="alert">{error}</p>}

      <div className="desk">
        <div className="left">
          <Ports ports={answer.ports} month={answer.month} last={view.last} />
          <Report key={held?.id ?? `r${view.edition}`} fleet={fleet} text={held && held.slime === sample.next[1].slime && held.port === sample.next[1].port ? sample.report : ""} about={held} model={sample.model} busy={busy} use={add} />
        </div>
        <section className="plans" aria-labelledby="plans-h">
          <h2 id="plans-h">Dose for each stay</h2>
          <p className="hint">Expected cost is extra fuel from drag plus the risk of barnacles, over 64 possible oceans that fit the forecast. In the slime bars, dark is with the plan, pale is untreated, and the line marks 20%. Press a dose to compare it with the others. "The same dose in every port" is the cheapest single dose the units allow, lowered where a port has a limit.</p>
          {answer.plans.map((p) => <Voyage key={p.ship} plan={p} changed={view.changed.filter((c) => c.ship === p.ship)} />)}
        </section>
      </div>
      <Readings list={answer.readings} />
      <OwnData key={view.edition} fleet={fleet} send={edit} busy={busy} />
      <footer>
        <p>How growth is computed: the share of clean hull shrinks each day at rest by a rate learned from the readings. A low, medium or high dose stops {fleet.costs.low}, {fleet.costs.medium} or {fleet.costs.high}% of that growth and takes 1, 2 or 4 units a day. A fully slimed hull burns 15% more fuel and loses 3% of its slime for each day at sea. Above 20% slime, barnacles take hold with a chance that rises to 12% a day on a fully slimed hull, and then cost {usd(fleet.costs.barnacles)}. These are assumptions, not measurements. You can change the prices and the effect of each dose under "Voyages, prices and lab results". The rest is fixed.</p>
        <p>Port names are real. Their water, the ships and all readings are invented.</p>
      </footer>
    </main>
  );
}
