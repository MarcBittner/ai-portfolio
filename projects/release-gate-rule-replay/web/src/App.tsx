import { useCallback, useEffect, useRef, useState } from "react";
import { findBest, getSample, Refused, replay } from "./api";
import { DataBox } from "./DataBox";
import { PlanBox } from "./PlanBox";
import { RulePanel } from "./RulePanel";
import { Detail, Timeline } from "./Timeline";
import type { Answer, Best, Rule, Work } from "./types";
import { headline, PATHS, plural, readSaved, signed } from "./view";

const KEY = "release-gate-rule-replay";
const said = (e: unknown) => (e instanceof Refused ? e.errors : ["Something went wrong on this page. Press Reset sample data."]);

export function App() {
  const [work, setWork] = useState<Work | null>(null);
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [best, setBest] = useState<Best | null>(null);
  const [errors, setErrors] = useState<string[]>([]);
  const [open, setOpen] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [copied, setCopied] = useState(false);
  const [version, setVersion] = useState(0);
  const asked = useRef(0);
  // The newest work asked for. A second quick change builds on it, not on the last answer.
  const newest = useRef<Work | null>(null);
  const accepted = useRef<Work | null>(null);
  // The server gave no answer, which says nothing about the data.
  const down = useRef(false);
  const detail = useRef<HTMLDivElement>(null);

  /** Work is taken over only when the server could read it, and only if nothing newer was asked since. */
  const run = useCallback(async (next: Work): Promise<string[]> => {
    const mine = ++asked.current;
    const before = accepted.current;
    newest.current = next;
    setBusy(true);
    try {
      const a = await replay(next);
      if (mine !== asked.current) return [];
      accepted.current = next;
      setWork(next);
      setAnswer(a);
      setErrors([]);
      setCopied(false);
      try {
        localStorage.setItem(KEY, JSON.stringify(next));
      } catch { /* private window or full storage: the page works, it only forgets */ }
      return [];
    } catch (e) {
      down.current = e instanceof Refused && e.down;
      if (mine === asked.current) {
        newest.current = before;
        setErrors(said(e));
      }
      return said(e);
    } finally {
      if (mine === asked.current) setBusy(false);
    }
  }, []);

  const reset = useCallback(async () => {
    try {
      const sample = await getSample();
      setBest(null);
      setOpen(null);
      await run(sample);
      setVersion((v) => v + 1);
    } catch (e) {
      setErrors(said(e));
    }
  }, [run]);

  const start = useCallback(() => {
    let saved: Work | null = null;
    try {
      saved = readSaved(localStorage.getItem(KEY));
    } catch { /* storage is closed to this page */ }
    if (saved) void run(saved).then((e) => { if (e.length && !down.current) void reset(); });
    else void reset();
  }, [run, reset]);
  useEffect(start, [start]);

  const show = (release: string) => {
    setOpen(release);
    requestAnimationFrame(() => detail.current?.scrollIntoView({ block: "nearest", behavior: "smooth" }));
  };

  if (!work || !answer) {
    return <main><h1>Release gate rule replay</h1><Errors list={errors} />
      {errors.length ? <button onClick={start}>Try again</button> : <p>Replaying last quarter…</p>}</main>;
  }

  const { rule } = work;
  const t = answer.totals;
  const latest = () => newest.current ?? work;
  const setRule = (change: Partial<Rule>) => {
    const hours = { ...latest().rule, ...change };
    if (best && (String(hours.done) !== String(best.rule.done) || hours.hold_hours !== best.rule.hold_hours || hours.sev1_hours !== best.rule.sev1_hours)) {
      setBest(null); // it was the best for other hours or for tests without these repairs
    }
    return run({ ...latest(), rule: { ...latest().rule, ...change } });
  };
  const off = answer.teams.filter((x) => !x.on).map((x) => x.team);
  const selected = [...answer.releases, ...answer.waiting].find((r) => r.release === open);
  const askBest = async () => {
    const mine = asked.current;
    try {
      const b = await findBest(work);
      if (mine === asked.current) {
        setBest(b);
        setErrors([]);
      }
    } catch (e) {
      setErrors(said(e));
    }
  };

  return (
    <main aria-busy={busy}>
      <header>
        <div>
          <h1>Which release gate would have stopped last quarter's escaped defects?</h1>
          <p className="lead">For the person who answers for quality across several product teams. A gate rule says which
            test results hold a release. Press one of the three rules below to replay it over last quarter, then press
            a red cross to see what the tests knew that day. The data is invented; you can paste your own.</p>
        </div>
        <button onClick={() => void reset()}>Reset sample data</button>
      </header>

      <Errors list={errors} />

      <section className="answer" aria-live="polite">
        <h2>{headline(t)}</h2>
        <p>
          Sev 1, where a patient can be harmed: <b>{t.sev1_stopped} of {t.sev1}</b> stopped.
          {" "}Clean-up saved: {t.saved} hours, counting {rule.sev1_hours} extra for each Sev 1.
          {" "}Spent on {plural(t.holds, "hold")}: {t.cost} hours. In all <b>{signed(t.net)} hours</b>.
        </p>
        {answer.plan.chosen.length > 0 && (
          <p>With {plural(answer.plan.days_used, rule.done.length ? "more engineer day" : "engineer day")} on the right tests, and the gate on only where it pays, it could
            be <b>{signed(answer.plan.value)} hours</b> at best.{" "}
            <a href="#days">See which tests</a></p>
        )}
        {off.length > 0 && (
          <p className="asif">The gate is off for {off.join(", ")}.{" "}
            <button className="link" onClick={() => void setRule({ teams_off: [] })}>Switch it on for all teams</button></p>
        )}
        {rule.done.length > 0 && (
          <p className="asif">Replayed as if {plural(rule.done.length, "repair")} had been in place all quarter.{" "}
            <button className="link" onClick={() => void setRule({ done: [], teams_off: [] })}>Undo the repairs</button></p>
        )}
      </section>

      <RulePanel key={`rule-${version}`} rule={rule} text={answer.rule_text} best={best}
        onChange={setRule} onBest={askBest} onUseBest={() => best && void setRule(best.rule)} />

      <Timeline answer={answer} open={open} onOpen={show}
        onTeam={(team, on) => void setRule({ teams_off: [...latest().rule.teams_off.filter((x) => x !== team), ...(on ? [] : [team])] })} />

      <div ref={detail}>{selected && <Detail release={selected} escapes={answer.escapes} onClose={() => setOpen(null)} />}</div>

      {answer.waiting.length > 0 && (
        <section>
          <h2>Waiting this week</h2>
          <ul className="waiting">
            {answer.waiting.map((w) => (
              <li key={w.release}>
                <span className={w.held ? "word hold" : "word go"}>{w.held ? "HOLD" : "GO"}</span>
                <button className="link" onClick={() => show(w.release)}>{w.release}</button> {w.team}: {w.flows.join(", ")}.{" "}
                {w.gate_off && w.reasons.length > 0 && <b>The gate is off for this team. If it were on: </b>}
                {w.reasons.map((r) => r.text).join(" ") || "Nothing in the rule stops it."}
                {w.unproven.length > 0 && <> <b>Not proven:</b> {w.unproven.join(" ")}</>}
              </li>
            ))}
          </ul>
        </section>
      )}

      <section>
        <h2>How each defect got past us</h2>
        <div className="wide">
          <table className="stack">
            <thead><tr><th>Sev</th><th>What members and clinics saw</th><th>Release</th><th>Got past because</th><th>With this rule</th></tr></thead>
            <tbody>
              {answer.escapes.map((e) => (
                <tr key={e.id}>
                  <td><span className={`sev s${e.severity}`}>{e.severity}</span></td>
                  <td>{e.what}<small>{e.id}, {e.flow}, {e.hours} hours to put right</small></td>
                  <td><button className="link" onClick={() => show(e.release)}>{e.release}</button><small>{e.team}</small></td>
                  <td data-label="Got past because">{PATHS[e.path]}</td>
                  <td data-label="With this rule"><b className={e.stopped ? "ok" : "bad"}>{e.stopped ? "Held" : "Missed"}</b><small>{e.why}</small></td>
                </tr>
              ))}
              {answer.escapes.length === 0 && <tr><td colSpan={5}>No escaped defect in these exports.</td></tr>}
            </tbody>
          </table>
        </div>
      </section>

      <PlanBox key={`plan-${version}`} plan={answer.plan} costs={work.costs}
        onCosts={(c) => run({ ...latest(), costs: { ...latest().costs, ...c } })}
        onReplay={() => {
          void setRule({
            done: [...rule.done, ...answer.plan.chosen.map((c) => c.id)],
            teams_off: answer.plan.all_teams.filter((x) => !answer.plan.teams_on.includes(x)),
          });
          window.scrollTo({ top: 0, behavior: "smooth" });
        }} />

      <section>
        <h2>Note for the teams and your boss</h2>
        <pre className="note">{answer.note}</pre>
        <button onClick={() => void navigator.clipboard.writeText(answer.note).then(() => setCopied(true),
          () => setErrors(["This browser did not allow copying. Select the note and copy it by hand."]))}>
          {copied ? "Copied" : "Copy the note"}</button>
      </section>

      <DataBox key={`data-${version}`} tables={work.tables} onApply={async (tables) => {
        const e = await run({ ...latest(), tables, rule: { ...latest().rule, done: [], teams_off: [] } });
        if (e.length) {
          setErrors([]); // the box says it, next to the button
        } else {
          setBest(null);
          setOpen(null);
          window.scrollTo({ top: 0, behavior: "smooth" });
        }
        return e;
      }} />
      <footer>All teams, releases and defects are invented. Nothing you enter is kept on the server.</footer>
    </main>
  );
}

function Errors({ list }: { list: string[] }) {
  return list.length ? <div className="errors" role="alert">{list.map((e) => <p key={e}>{e}</p>)}</div> : null;
}
