"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { FindingCard, type Code } from "../components/finding";
import { Live } from "../components/live";
import { PlanBox } from "../components/plan";
import { PeopleKey, Result } from "../components/result";
import { active, follow, send, type Run, type RunRequest } from "../lib/run";
import { number } from "../lib/text";
import { FIRST_RULE, RACE_RULE, RIGHT_FIX, TOUR, WRONG_FIX } from "../lib/tour";
import type { Catalog, Fix, Plan } from "../lib/types";

/** Scrolls to a part of the page as soon as it is there. */
function scrollTo(id: string, tries = 40) {
  const part = document.getElementById(id);
  if (part) part.scrollIntoView({ behavior: "smooth", block: "start" });
  else if (tries > 0) setTimeout(() => scrollTo(id, tries - 1), 250);
}

export default function Page() {
  const [catalog, setCatalog] = useState<Catalog | null>(null);
  const [plan, setPlan] = useState<Plan | null>(null);
  const [calls, setCalls] = useState<Record<string, string>>({});
  const [api, setApi] = useState("");
  const [attack, setAttack] = useState<Run | null>(null);
  const [replays, setReplays] = useState<Record<string, Run>>({});
  const [fixes, setFixes] = useState<Record<string, Run>>({});
  const [open, setOpen] = useState<string | null>(null);
  const [code, setCode] = useState<Record<string, Code>>({});
  const [plant, setPlant] = useState<string[]>([]);
  const [tour, setTour] = useState<number | null>(null);
  const [error, setError] = useState("");
  const [resets, setResets] = useState(0);
  const turn = useRef(0);
  const started = useRef<string[]>([]);
  // A second press before the first answer must not start a second run.
  const starting = useRef(new Set<string>());

  const load = useCallback(async () => {
    try {
      const answer = await fetch("/api/catalog");
      const c = (await answer.json()) as Catalog;
      setCatalog(c);
      return c;
    } catch {
      setError("The server does not answer. Load the page again.");
      return null;
    }
  }, []);

  const start = useCallback(async () => {
    const c = await load();
    if (!c) return;
    setApi(c.example_api);
    try {
      const p = (await send("/api/plan", c.example_api)) as unknown as Plan;
      setPlan(p);
      setCalls(Object.fromEntries(p.ops.map((o) => [o.id, o.summary])));
    } catch {
      setError("The example could not be read.");
    }
  }, [load]);

  useEffect(() => { void start(); }, [start]);

  // A reload or a closed tab stops its runs at once, so that they do not stand in front of the next one.
  useEffect(() => {
    const leave = (e: PageTransitionEvent) => {
      if (!e.persisted && started.current.length) navigator.sendBeacon("/api/reset", JSON.stringify({ runs: started.current }));
    };
    window.addEventListener("pagehide", leave);
    return () => window.removeEventListener("pagehide", leave);
  }, []);

  const name = useCallback((call: string) => calls[call] ?? call, [calls]);
  const busy = [...Object.values(replays), ...Object.values(fixes)].some(active);

  const go = async (request: RunRequest, show: (r: Run) => void) => {
    const mine = turn.current;
    const left = () => turn.current !== mine;
    const key = `${mine} ${JSON.stringify(request)}`;
    if (starting.current.has(key)) return;
    starting.current.add(key);
    setError("");
    try {
      await follow(request, (r) => {
        if (left()) {
          void send("/api/reset", { runs: [r.id] }).catch(() => undefined);
          return;
        }
        if (!started.current.includes(r.id)) started.current.push(r.id);
        show(r);
      }, left);
    } catch (e) {
      if (!left()) setError(e instanceof Error ? e.message : "The run could not be started.");
    } finally {
      starting.current.delete(key);
    }
  };

  const clear = async () => {
    turn.current++;
    const runs = started.current;
    started.current = [];
    setAttack(null);
    setReplays({});
    setFixes({});
    setCode({});
    setOpen(null);
    if (runs.length) await send("/api/reset", { runs }).catch(() => undefined);
  };

  const launching = useRef(false);
  const attackNow = async (release: string, holes?: string[]) => {
    if (launching.current) return;
    launching.current = true;
    setTimeout(() => (launching.current = false), 800);
    await clear();
    scrollTo("attack");
    let first = true;
    await go({ kind: "attack", release, plant: holes }, (r) => {
      setAttack(r);
      if (first && r.findings.length) {
        first = false;
        setOpen(r.findings[0].rule.id);
      }
    });
    void load();
  };

  const reset = async () => {
    await clear();
    setPlant([]);
    setTour(null);
    setError("");
    setResets((n) => n + 1);
    await start();
  };

  const replay = (rule: string) => {
    if (!attack) return;
    void go({ kind: "steps", from: attack.id, rule }, (r) => setReplays((all) => ({ ...all, [rule]: r })));
  };

  const held = useMemo(() => Object.entries(fixes).filter(([, r]) => r.fix?.holds).map(([id]) => id), [fixes]);

  const applyFix = (fix: Fix) => {
    if (!attack) return;
    const hole = (id: string) => id.split(".")[0];
    const fixed = held.filter((id) => hole(id) !== fix.hole);
    void go({ kind: "fix", from: attack.id, rule: fix.rule, fix: fix.id, fixed }, (r) => setFixes((all) => ({ ...all, [fix.id]: r })));
  };

  const showCode = (rule: string, c: Code) => setCode((all) => ({ ...all, [rule]: c }));

  const has = (rule: string) => attack?.findings.some((f) => f.rule.id === rule) ?? false;
  const needs = [null, FIRST_RULE, FIRST_RULE, RACE_RULE, RACE_RULE, null, null];

  const goTo = (n: number | null) => {
    setTour(n);
    if (n === null) return;
    const rule = needs[n];
    if (rule && has(rule)) setOpen(rule);
    setTimeout(() => scrollTo(TOUR[n].place, 0), 50);
  };

  const press = (n: number) => {
    const fix = (id: string) => catalog?.fixes.find((f) => f.id === id);
    const act = [
      () => void attackNow("2.7"),
      () => replay(FIRST_RULE),
      () => showCode(FIRST_RULE, "go"),
      () => { const f = fix(WRONG_FIX); if (f) applyFix(f); },
      () => { const f = fix(RIGHT_FIX); if (f) applyFix(f); },
      () => undefined,
      () => void attackNow("2.6"),
    ][n];
    const rule = needs[n];
    if (rule) setOpen(rule);
    act();
    if (n > 0) setTimeout(() => scrollTo(TOUR[n].shows), 50);
  };

  const missing = tour !== null && needs[tour] !== null && !has(needs[tour] as string);
  const release = attack?.request.release === "planted" ? "your release" : `release ${attack?.request.release}`;

  return (
    <main className={tour === null ? "" : "touring"}>
      <header>
        <h1>Can a child get past the parent?</h1>
        <p className="lead">
          A release test for teams that ship a consent API. Here it attacks a new release of a running service, knowing only its API and its
          rules. Press <strong>Attack release 2.7</strong> and watch it look for a way through.
        </p>
        <div className="actions">
          <button type="button" className="main" disabled={active(attack)} onClick={() => void attackNow("2.7")}>Attack release 2.7</button>
          <button type="button" onClick={() => goTo(0)}>3-minute tour</button>
          <button type="button" disabled={active(attack)} onClick={() => void attackNow("2.6")}>Attack release 2.6</button>
          <button type="button" className="quiet" onClick={() => void reset()}>Reset sample data</button>
        </div>
        <p className="small">
          The service, the customers and the children are invented.
          {catalog?.clean && ` False alarms in the last run on release 2.6: ${catalog.clean.false_alarms}, in ${number(catalog.clean.calls)} calls.`}
        </p>
        {error && <p className="error" role="alert">{error}</p>}
      </header>

      <section id="attack" className={attack ? "card" : "card idle"}>
        {attack ? (
          <>
            <h2>{active(attack) ? `Attacking ${release}` : `Attack on ${release}`}</h2>
            <Live run={attack} name={name} />
            {active(attack) && attack.phase === "search" && !attack.findings.length && <p className="small">No rule is broken so far.</p>}
            {active(attack) && attack.findings.length > 0 && <p className="small">Rules broken so far: {attack.findings.length}. You can open the cards while the search goes on.</p>}
            {attack.done && <p>{attack.findings.length ? `Done. Rules broken: ${attack.findings.length}.` : "Done. Nothing found in this budget."} <a href="#result">What was covered and what was not</a></p>}
          </>
        ) : (
          <>
            <h2>What the attacker does</h2>
            <p>It reads which call gives which id to which later call. Then it sends thousands of short sequences as different people. After each one, a separate judge reads the service&apos;s own event list and asks: is a rule broken?</p>
          </>
        )}
        <PeopleKey />
      </section>

      {attack?.findings.map((f) => (
        <FindingCard
          key={`${attack.id} ${f.rule.id}`}
          finding={f}
          open={open === f.rule.id}
          fixes={catalog?.fixes.filter((x) => x.rule === f.rule.id) ?? []}
          replay={replays[f.rule.id]}
          tried={fixes}
          held={held.filter((id) => catalog?.fixes.find((x) => x.id === id)?.rule !== f.rule.id).map((id) => catalog?.fixes.find((x) => x.id === id)?.label ?? id)}
          busy={busy}
          code={code[f.rule.id] ?? null}
          name={name}
          onOpen={() => setOpen(open === f.rule.id ? null : f.rule.id)}
          onReplay={() => replay(f.rule.id)}
          onFix={applyFix}
          onCode={(c) => showCode(f.rule.id, c)}
        />
      ))}

      {attack && <Result run={attack} name={name} model={catalog?.model} />}

      <section className="card" id="plant">
        <h2>Plant a hole yourself</h2>
        <p>Tick any of the eight. A new release is started with them. The attacker is not told which.</p>
        <fieldset>
          <legend className="hidden">Holes</legend>
          {catalog?.holes.map((h) => (
            <label key={h.id} className="hole">
              <input type="checkbox" checked={plant.includes(h.id)}
                onChange={(e) => setPlant((all) => (e.target.checked ? [...all, h.id] : all.filter((x) => x !== h.id)))} />
              <span><strong>{h.title}</strong> {h.what}</span>
            </label>
          ))}
        </fieldset>
        <div className="actions">
          <button type="button" className="main" disabled={!plant.length || active(attack)} onClick={() => void attackNow("planted", plant)}>Attack</button>
        </div>
      </section>

      <PlanBox key={resets} text={api} setText={setApi} plan={plan} setPlan={setPlan} />

      <section className="card">
        <h2>What it cannot find</h2>
        <p>A hole that no rule describes. A hole that needs more than six calls. It is made for a staging copy with test customers, never for production.</p>
      </section>

      {tour !== null && (
        <aside className="tour" aria-label="3-minute tour">
          <div className="line">
            <strong>{tour + 1} of {TOUR.length}. {TOUR[tour].title}</strong>
            <button type="button" className="quiet" onClick={() => goTo(null)}>Leave the tour</button>
          </div>
          <p>{missing ? (active(attack) ? "The attacker has not found this one yet. Wait a few seconds." : "This step needs the result of release 2.7. Go back to step 1 and press the button.") : TOUR[tour].text}</p>
          <div className="actions">
            {TOUR[tour].button && (
              <button type="button" className="main" onClick={() => press(tour)}
                disabled={missing || (needs[tour] ? tour !== 2 && busy : active(attack))}>{TOUR[tour].button}</button>
            )}
            <button type="button" disabled={tour === 0} onClick={() => goTo(tour - 1)}>Back</button>
            {tour < TOUR.length - 1
              ? <button type="button" onClick={() => goTo(tour + 1)}>Next</button>
              : <button type="button" onClick={() => goTo(null)}>End</button>}
          </div>
        </aside>
      )}
    </main>
  );
}
