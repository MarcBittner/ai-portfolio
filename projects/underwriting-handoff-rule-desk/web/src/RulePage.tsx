import { useDeferredValue, useMemo, useRef, type ReactNode } from "react";
import { tally, type Replayed, type Tally } from "./engine";
import { RENEWALS, TRIAGE } from "./files";
import { NumberField, RouteTag } from "./parts";
import { CURRENT_RULE, effect, per10, smallestPassing, wavedThrough, type Switch } from "./rules";
import type { State } from "./state";
import type { Limits, Rule, Submission } from "./types";
import { ASK, SWITCH, askedText, changeSentence, changesTo, list, plural, rate, verdict } from "./words";

interface Props {
  state: State;
  rule: Rule;
  update: (change: Partial<State>) => void;
  setRule: (change: Partial<Rule>) => void;
  onOpen: () => void;
}

export function RulePage({ state, rule, update, setRule, onOpen }: Props) {
  const { set: name, limits, guardrails } = state;
  const files = name === "triage" ? TRIAGE : RENEWALS;
  const now = useMemo(() => tally(files, CURRENT_RULE, limits), [files, limits]);
  const mine = useMemo(() => tally(files, rule, limits), [files, rule, limits]);
  const said = useLastChange(files, mine, rule, limits);
  const v = verdict(mine, files.length, guardrails);
  const exceptions = Object.keys(state.exception).length;

  return (
    <main>
      <h1>When should the agent stop and ask the underwriter?</h1>
      <p className="lede">
        For the product or design lead of an AI underwriting team. An agent triaged these invented submissions and an audit found the right decision for each.
        Change the handoff rule and see <b>which wrong decisions get through</b> and <b>how often an underwriter is interrupted</b>.
      </p>

      <div className="sets" role="group" aria-label="Files to replay">
        <button aria-pressed={name === "triage"} onClick={() => update({ set: "triage" })}>New submissions ({TRIAGE.length})</button>
        <button aria-pressed={name === "renewals"} onClick={() => update({ set: "renewals" })}>Renewals ({RENEWALS.length})</button>
      </div>
      {name === "renewals" && (
        <p className="note">
          Does the rule hold on a second workflow? {exceptions
            ? "Renewals now have their own exception to the shared rule."
            : "Renewals follow the shared rule. A change you make here becomes an exception for renewals only."}
          {exceptions > 0 && <button className="link" onClick={() => update({ exception: {} })}>Drop the exception</button>}
        </p>
      )}

      <Score files={files.length} now={now} mine={mine} waved={wavedThrough(files, now).length} state={state} update={update} />
      <Verdict ok={v.ok} why={v.why} {...{ files, rule, state, setRule }} said={said} untouched={mine.untouched} />

      <div className="work">
        <RulePanel {...{ files, rule, setRule, limits, update }}>
          <span className={mine.wrong > guardrails.maxWrong ? "worse" : "better"}>{mine.wrong} wrong</span>, <span className={per10(mine.questions, files.length) > guardrails.maxPer10 ? "worse" : "better"}>{rate(per10(mine.questions, files.length))} questions per 10</span>
        </RulePanel>
        <Files files={files} mine={mine} onOpen={onOpen} />
      </div>
    </main>
  );
}

/** Says what the last change to the rule did, naming the files. Quiet when the files or the guidelines changed instead. */
function useLastChange(files: Submission[], mine: Tally, rule: Rule, limits: Limits) {
  const last = useRef({ files, mine, rule, limits, said: "" });
  if (last.current.mine !== mine) {
    const p = last.current;
    const comparable = p.files === files && p.limits === limits;
    last.current = { files, mine, rule, limits, said: comparable ? changeSentence(files, p.mine, mine) : "" };
  }
  return last.current.said;
}

function Score({ files, now, mine, waved, state, update }: { files: number; waved: number; now: Tally; mine: Tally; state: State; update: Props["update"] }) {
  const g = state.guardrails;
  const q = (t: Tally) => per10(t.questions, files);
  const over = (bad: boolean) => (bad ? "over" : "kept");
  return (
    <div className="scroll">
      <table className="score">
        <thead>
          <tr>
            <th scope="col">Replayed on {files} audited files</th>
            <th scope="col">Rule in use</th>
            <th scope="col">Your rule</th>
            <th scope="col">Your limit</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <th scope="row">Wrong decisions let through</th>
            <td>{now.wrong} {waved > 0 && <small>+{waved} waved through</small>}</td>
            <td className={over(mine.wrong > g.maxWrong)}>{mine.wrong}</td>
            <td><NumberField hidden label="Limit for wrong decisions" value={g.maxWrong} min={0} max={24} onChange={(maxWrong) => update({ guardrails: { ...g, maxWrong } })} /></td>
          </tr>
          <tr>
            <th scope="row">Questions per 10 files</th>
            <td>{rate(q(now))} <small>{now.questions} in all</small></td>
            <td className={over(q(mine) > g.maxPer10)}>{rate(q(mine))} <small>{mine.questions} in all</small></td>
            <td><NumberField hidden label="Limit for questions per 10 files" value={g.maxPer10} min={0} max={60} whole={false} onChange={(maxPer10) => update({ guardrails: { ...g, maxPer10 } })} /></td>
          </tr>
          <tr>
            <th scope="row">Questions that could not change the decision</th>
            <td>{now.idle}</td>
            <td>{mine.idle}</td>
            <td className="soft">none set</td>
          </tr>
        </tbody>
      </table>
    </div>
  );
}

interface VerdictProps {
  ok: boolean;
  why: string[];
  said: string;
  untouched: number;
  files: Submission[];
  rule: Rule;
  state: State;
  setRule: Props["setRule"];
}
function Verdict({ ok, why, said, untouched, files, rule, state, setRule }: VerdictProps) {
  const inputs = useDeferredValue(useMemo(() => ({ files, rule, l: state.limits, g: state.guardrails }), [files, rule, state.limits, state.guardrails]));
  const best = useMemo(() => smallestPassing(inputs.files, inputs.rule, inputs.l, inputs.g), [inputs]);
  const steps = changesTo(inputs.rule, best.rule);
  return (
    <section className={`verdict ${ok ? "ok" : "no"}`} aria-live="polite">
      {said && <p className="said">{said}</p>}
      {ok ? (
        <p>
          <strong>Both limits hold on these {files.length} files.</strong> {plural(untouched, "file")} went out with nobody asked. What a replay cannot show is
          whether underwriters read the question. <a href="#/brief">Open the pod brief</a>
        </p>
      ) : (
        <>
          {state.set === "triage" && JSON.stringify(rule) === JSON.stringify(CURRENT_RULE) && <p><b>Start here:</b> turn on "{SWITCH.disagree}" below and watch the two numbers.</p>}
          <p><strong>Not ready.</strong> {why.join(" ")}</p>
          <details>
            <summary>Find the smallest change that keeps both limits</summary>
            {best.passes ? (
              <p>
                {plural(steps.length, "change")}: {list(steps)}. That gives {best.wrong} wrong and {plural(best.questions, "question")}.{" "}
                <button onClick={() => setRule(best.rule)}>Use this rule</button>
              </p>
            ) : (
              <p>
                No mix of these switches keeps both limits. The closest lets {best.wrong} wrong through with {plural(best.questions, "question")} ({rate(per10(best.questions, files.length))} per 10).
                Raise a limit, or keep people on every file for now.
                {steps.length > 0 && <> To get there: {list(steps)}. <button onClick={() => setRule(best.rule)}>Use the closest rule</button></>}
              </p>
            )}
          </details>
        </>
      )}
    </section>
  );
}

function RulePanel({ children, files, rule, setRule, limits, update }: { children: ReactNode; files: Submission[]; rule: Rule; setRule: Props["setRule"]; limits: Limits; update: Props["update"] }) {
  const toggle = (key: Switch, hint: string, extra?: ReactNode) => (
    <div className="switch">
      <label>
        <input type="checkbox" checked={rule[key]} onChange={(e) => setRule({ [key]: e.target.checked })} />
        <span><b>{SWITCH[key]}</b><span className="hint">{hint}</span></span>
      </label>
      <Effect files={files} rule={rule} limits={limits} change={{ [key]: !rule[key] }} on={rule[key]} />
      {extra}
    </div>
  );
  const limit = (key: keyof Limits, label: string, max: number, before = "", after = "") => (
    <NumberField label={label} before={before} after={after} value={limits[key]} min={0} max={max} onChange={(n) => update({ limits: { ...limits, [key]: n } })} />
  );
  return (
    <section className="panel" aria-label="The handoff rule">
      <h2>The handoff rule <span className="live">{children}</span></h2>
      <fieldset>
        <legend>1. When is a fact open?</legend>
        <p className="hint">A fact that no document gives is always open.</p>
        {toggle("disagree", "The application says one thing, the website or a report another.")}
        {toggle("lowConfidence", "The agent's own score for the reading.", rule.lowConfidence && (
          <NumberField label="Unsure below" after="%" value={rule.threshold} min={1} max={100} onChange={(threshold) => setRule({ threshold })} />
        ))}
        {toggle("stale", "An old loss run misses the latest claim.", rule.stale && (
          <>
            <NumberField label="Loss runs older than" after="days" value={rule.lossDays} min={1} max={3650} onChange={(lossDays) => setRule({ lossDays })} />
            <NumberField label="Other papers older than" after="days" value={rule.otherDays} min={1} max={3650} onChange={(otherDays) => setRule({ otherDays })} />
          </>
        ))}
        {toggle("brokerOnly", "No loss run, report, website or own file backs it.")}
      </fieldset>
      <fieldset>
        <legend>2. When does the agent ask about an open fact?</legend>
        {(["every", "decisive"] as const).map((ask) => (
          <div className="switch" key={ask}>
            <label>
              <input type="radio" name="ask" checked={rule.ask === ask} onChange={() => setRule({ ask })} />
              <span>
                <b>{ASK[ask]}</b>
                {ask === "decisive" && <span className="hint">The agent tries every possible answer. If all lead to the same decision, it does not ask.</span>}
              </span>
            </label>
            {rule.ask !== ask && <Effect files={files} rule={rule} limits={limits} change={{ ask }} on={false} />}
          </div>
        ))}
      </fieldset>
      <fieldset>
        <legend>3. Before it acts</legend>
        {toggle("confirmDeclines", "Only when nobody was asked about the file. A decline cannot be taken back.")}
      </fieldset>
      <details className="guidelines">
        <summary>Underwriting guidelines behind the decisions</summary>
        <p className="hint">Change a limit and both the right decisions and the questions are worked out again.</p>
        {limit("authorityTiv", "Refer when insured for over", 1e10, "$")}
        {limit("coastTiv", "Near the coast, refer when insured for over", 1e10, "$")}
        {limit("coastMiles", "Near the coast means within", 500, "", "miles")}
        {limit("roofYears", "Near the coast, decline a roof over", 200, "", "years")}
        {limit("fireLoadTiv", "Fire load, no sprinklers: refer when insured for over", 1e10, "$")}
        {limit("lossesRefer", "Refer when five-year losses are over", 1e10, "$")}
        {limit("lossesDecline", "Decline when five-year losses are over", 1e10, "$")}
        <p className="hint">
          Decline: roofing contractors, fireworks, nightclubs. Refer: climbing gear, battery storage. Fire load: bakeries, restaurants, cabinet making, laundries, cold storage.
        </p>
      </details>
    </section>
  );
}

const signed = (n: number) => (n > 0 ? `+${n}` : n < 0 ? `−${-n}` : "0");

function Effect({ files, rule, limits, change, on }: { files: Submission[]; rule: Rule; limits: Limits; change: Partial<Rule>; on: boolean }) {
  const key = JSON.stringify(change);
  const e = useMemo(() => effect(files, rule, JSON.parse(key), limits), [files, rule, limits, key]);
  if (!e.wrong && !e.questions) return <p className="effect">{on ? "Off" : "On"}: no difference</p>;
  return (
    <p className="effect">
      {on ? "Off" : "On"}: <span className={e.wrong > 0 ? "worse" : e.wrong < 0 ? "better" : ""}>{signed(e.wrong)} wrong</span>, {signed(e.questions)} {Math.abs(e.questions) === 1 ? "question" : "questions"}
    </p>
  );
}

function Files({ files, mine, onOpen }: { files: Submission[]; mine: Tally; onOpen: () => void }) {
  const rows = files.map((s, i) => ({ s, r: mine.files[i] }));
  const groups: [string, string, typeof rows][] = [
    ["The agent alone gets these wrong", "Your rule should stop here.", rows.filter(({ r }) => r.alone && r.alone !== r.right)],
    ["The agent alone cannot decide these", "A fact that matters is missing.", rows.filter(({ r }) => !r.alone)],
    ["The agent alone gets these right", "A question here costs time and changes nothing.", rows.filter(({ r }) => r.alone === r.right)],
  ];
  return (
    <section className="files" aria-label="The files">
      <h2>What happens to each file <span className="soft">Open one to see the underwriter's screen</span></h2>
      {groups.filter(([, , g]) => g.length).map(([title, hint, group]) => (
        <table key={title}>
          <caption><b>{title}</b> ({group.length}). {hint}</caption>
          <thead>
            <tr><th scope="col">Business</th><th scope="col">Agent alone</th><th scope="col">Audit</th><th scope="col">Under your rule</th></tr>
          </thead>
          <tbody>
            {group.map(({ s, r }) => (
              <tr key={s.id} className={r.wrong ? "slip" : ""}>
                <th scope="row"><a href={`#/file/${s.id}`} onClick={onOpen}>{s.insured}</a><small>{s.place}</small></th>
                <td data-label="Agent alone"><RouteTag route={r.alone} /></td>
                <td data-label="Audit"><RouteTag route={r.right} /></td>
                <td className="result"><Result r={r} waved={s.waved?.seconds} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      ))}
    </section>
  );
}

function Result({ r, waved }: { r: Replayed; waved?: number }) {
  const idle = r.questions.filter((q) => !q.decisive).length;
  const asks = r.questions.length ? askedText(r.questions) : "";
  if (r.wrong) return <><b className="worse">Gets through wrong.</b> {asks ? `${asks}, not the fact that mattered.` : "Nobody is asked."}</>;
  if (r.saved && waved) return <><b className="better">Caught, if the question is read.</b> {asks}. Last time it was waved through in {waved} seconds.</>;
  if (r.saved) return <><b className="better">Caught.</b> {asks}.</>;
  if (!asks) return <>Goes out alone, right.</>;
  return <>{asks}.{idle > 0 && <span className="idle"> {idle === r.questions.length ? "Could not change the decision." : `${idle} of ${r.questions.length} could not change the decision.`}</span>}</>;
}
