import { MOVES, STRESS, WINDOWS } from "./find.ts";
import type { Search, StepProof, Stress } from "./find.ts";
import { planExpiry, planName } from "./note.ts";
import { count, hours, pct, shiftCost, usd, Week, zoneName } from "./plan.ts";
import type { Result } from "./plan.ts";
import { clock, sayDate } from "./time.ts";
import { NO_CHANGE } from "./types.ts";
import type { Plan } from "./types.ts";

interface Props {
  week: Week;
  weeks: string[];
  result: Result;
  /** Late alerts when nothing changes. */
  before: number;
  proofs: StepProof[];
  searching: number | null;
  /** Set when the plan on the page is the one the last search found. */
  found: boolean;
  onWeek: (monday: string) => void;
  onPlan: (plan: Plan) => void;
  onFind: () => void;
}

/** The hash picks the page, so this scrolls instead of following the link. */
const toResult = (e: React.MouseEvent) => {
  e.preventDefault();
  document.getElementById("result")?.scrollIntoView({ block: "start" });
};
const weeksText = (n: number) => (n ? `${count(n, "week")} notice` : "can start now");

export function PlanPanel({ week, weeks, result, before, proofs, searching, found, onWeek, onPlan, onFind }: Props) {
  const { plan } = result;
  const { shifts, clients } = week.book;
  const priced = (p: Partial<Plan>) => {
    const step = week.steps({ ...NO_CHANGE, ...p })[0];
    return `${usd(step.cost)} a month, ${weeksText(step.lead)}`;
  };
  const staffed = shifts.map((s, i) => ({ s, i })).filter(({ s }) => s.heads > 0);
  const groups = week.noisy.flatMap(({ client, rule }) => WINDOWS.map((window) => ({ client, rule, window })));
  const groupKey = (g: Plan["group"]) => (g ? JSON.stringify([g.client, g.rule, g.window]) : "");
  const why = (key: string, name?: string) => {
    const proof = proofs.find((p) => p.step.key === key && (!name || p.step.text.endsWith(name)));
    return proof && (
      <p className={`why ${proof.loses.startsWith("Without") ? "" : "spare"}`}>
        {proof.step.text}. {usd(proof.step.cost)} a month, {weeksText(proof.step.lead)}. <b>{proof.loses}</b>
      </p>
    );
  };
  const night = week.night && `${clock(week.night.start)} to ${clock(week.night.start + week.night.hours * 60)} ET`;

  return (
    <section className="panel" aria-labelledby="plan-title">
      <h2 id="plan-title">The plan</h2>
      <label>
        Week to plan for
        <select value={week.monday} onChange={(e) => onWeek(e.target.value)}>
          {weeks.map((w, i) => <option key={w} value={w}>Mon {sayDate(w, true)}{i ? `, ${count(i, "week")} away` : ", starts now"}</option>)}
        </select>
      </label>
      <button type="button" className="primary" onClick={onFind} disabled={searching !== null}>
        {searching === null ? "Find the cheapest fix" : `Replaying plan ${searching}...`}
      </button>
      {found && (
        <p className={`found ${result.passes ? "hit" : "miss"}`} role="status">
          {!result.passes ? <>No plan passes in time. The nearest one is filled in below. <a href="#result" onClick={toResult}>See why</a></>
            : week.steps(plan).length ? <>Every contract is met for {usd(result.cost)} a month, {result.late} late instead of {before}. <a href="#result" onClick={toResult}>See how firm it is</a></>
              : "The week passes as rostered. No change is needed."}
        </p>
      )}

      <label>
        Move a shift
        <select
          value={plan.move ? `${plan.move.shift}|${plan.move.minutes}` : ""}
          onChange={(e) => {
            const [shift, minutes] = e.target.value.split("|").map(Number);
            onPlan({ ...plan, move: e.target.value ? { shift, minutes } : null });
          }}
        >
          <option value="">No change</option>
          {staffed.flatMap(({ s, i }) => MOVES.map((minutes) => (
            <option key={`${i}|${minutes}`} value={`${i}|${minutes}`}>
              {s.name}: start {clock(s.start + minutes)} {zoneName(s.zone, week.monday)}, not {clock(s.start)}. {priced({ move: { shift: i, minutes } })}
            </option>
          )))}
        </select>
      </label>
      {why("move")}

      {groups.length > 0 && (
        <>
          <label>
            Group repeats of a noisy rule
            <select
              value={groupKey(plan.group)}
              onChange={(e) => {
                if (!e.target.value) return onPlan({ ...plan, group: null });
                const [client, rule, window] = JSON.parse(e.target.value) as [string, string, number];
                onPlan({ ...plan, group: { client, rule, window } });
              }}
            >
              <option value="">No change</option>
              {groups.map((g) => (
                <option key={groupKey(g)} value={groupKey(g)}>{hours(g.window)}: {g.rule}, {g.client}. {priced({ group: g })}</option>
              ))}
            </select>
          </label>
          {why("group")}
        </>
      )}

      {week.night && (
        <>
          <label>
            US cover from {night}
            <select value={plan.night} onChange={(e) => onPlan({ ...plan, night: e.target.value as Plan["night"] })}>
              <option value="none">None</option>
              <option value="on-call">On call, Critical and High. {priced({ night: "on-call" })}</option>
              <option value="staffed">At the desk. {priced({ night: "staffed" })}</option>
            </select>
          </label>
          {why("night")}
        </>
      )}

      <label>
        Hire one more analyst
        <select value={plan.hire ?? ""} onChange={(e) => onPlan({ ...plan, hire: e.target.value === "" ? null : Number(e.target.value) })}>
          <option value="">No change</option>
          {staffed.map(({ s, i }) => <option key={i} value={i}>{s.name}. {usd(shiftCost(s, 1))} a month, {weeksText(s.us ? week.settings.leadUsHire : week.settings.leadOtherHire)}</option>)}
        </select>
      </label>
      {why("hire")}

      {clients.filter((c) => c.planned).map((c) => (
        <div key={c.name}>
          <label>
            Cutover of {c.name}
            <select
              value={plan.hold.includes(c.name) ? "hold" : "go"}
              onChange={(e) => onPlan({ ...plan, hold: e.target.value === "hold" ? [...plan.hold, c.name] : plan.hold.filter((n) => n !== c.name) })}
            >
              <option value="go">Go live this week</option>
              <option value="hold">Hold. {priced({ hold: [c.name] })}</option>
            </select>
          </label>
          {why("hold", c.name)}
        </div>
      ))}
    </section>
  );
}

interface OutcomeProps {
  week: Week;
  result: Result;
  stress: Stress | null;
  search: Search | null;
  onPlan: (plan: Plan) => void;
  onLater: (plan: Plan, weeks: number) => void;
}

/** What the chosen plan does, how firm that is, and what the search left behind. */
export function Outcome({ week, result, stress, search, onPlan, onLater }: OutcomeProps) {
  const changed = week.steps(result.plan).length > 0;
  const expiry = changed ? planExpiry(week, result) : null;
  if (!changed && !search) return null;
  return (
    <div className="after" id="result">
      {changed && (
        <div className={`outcome ${result.passes ? "ok" : "bad"}`}>
          <p>
            <b>{result.passes ? "Every contract is met." : "This plan does not pass."}</b>{" "}
            Costs {usd(result.cost)} a month. Margin after credits: {pct(result.marginPct)}.
          </p>
          {!result.passes && <ul>{result.problems.map((p) => <li key={p.text}>{p.text}</li>)}</ul>}
          <p>
            {stress
              ? `Held in ${stress.holds} of ${stress.runs} replays with alerts moved by up to ${STRESS.minutes} minutes and handling times by up to ${STRESS.handling * 100}%.` +
                (stress.hidden ? ` In ${stress.hidden} of them a confirmed incident was hidden.` : "") +
                (stress.margin ? ` In ${stress.margin} of them the margin was below the floor.` : "") +
                (stress.critical ? ` In ${stress.critical} of them a Critical alert was late.` : "") +
                (stress.clients.length ? ` In ${stress.clients[0][1]} of them ${stress.clients[0][0]} fell below contract.` : "")
              : `Replaying ${STRESS.runs} varied weeks...`}
          </p>
          {result.grouped > 0 && (
            <p>
              {count(result.grouped, "repeat")} joined to an earlier alert no longer {result.grouped === 1 ? "counts" : "count"} as{" "}
              {result.grouped === 1 ? "an alert" : "alerts"} and {result.grouped === 1 ? "takes" : "take"} no extra analyst time.{" "}
              {result.lateRepeats ? `${result.lateRepeats} of them waited past the contract time.` : "None of them waited past the contract time."}
            </p>
          )}
          {expiry && <p>{expiry.text}</p>}
          <button type="button" onClick={() => onPlan(NO_CHANGE)}>Clear the plan</button>
        </div>
      )}

      {search && <SearchReport week={week} search={search} onLater={onLater} />}
    </div>
  );
}

function SearchReport({ week, search, onLater }: { week: Week; search: Search; onLater: (p: Plan, weeks: number) => void }) {
  const { best, runnerUp, later } = search;
  const nothing = !week.steps(best.plan).length;
  return (
    <div className="report" aria-live="polite">
      <h3>How the search went</h3>
      <p>
        {best.passes
          ? nothing ? "The week passes as rostered. No change is needed." : `${count(search.tried, "plan")} replayed, cheapest first. This is the cheapest that passes.`
          : `${count(search.tried, "plan")} replayed. None that can be ready in time passes. The nearest one is shown.`}
      </p>
      {search.hiding > 0 && <p>{search.hiding} plans left out: they group repeats so long that a confirmed incident would be hidden.</p>}
      {search.notReady > 0 && <p>{search.notReady} plans left out: a hire or a notice period is longer than the time left.</p>}
      {runnerUp && (
        <p>
          Closest cheaper plan, {usd(runnerUp.cost)} a month: {week.steps(runnerUp.plan).length ? planName(week, runnerUp.plan) : "no change"}.
          It fails: {runnerUp.problems.map((p) => p.text).slice(0, 2).join("; ")}.
        </p>
      )}
      {later && (
        <p>
          With {count(later.weeks, "week")} notice this would pass, for {usd(later.result.cost)} a month: {planName(week, later.result.plan)}.{" "}
          <button type="button" onClick={() => onLater(later.result.plan, later.weeks)}>Show that plan in its first possible week</button>
        </p>
      )}
      {!best.passes && !later && <p>No plan of this kind passes at any notice. The problems listed above say what is in the way: the roster, a contract term or the margin floor.</p>}
    </div>
  );
}
