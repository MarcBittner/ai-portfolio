import { bestMove, languagesOf, planLanguage, type LanguagePlan } from "./plan";
import { decisionsOf, LIMITS, setTemplate, type State } from "./store";
import { Chip, count, hours, num, NumberField, STAKES, streamLink } from "./parts";
import type { Verdict } from "./types";

const ORDER: Verdict[] = ["stopped", "hand", "read", "spot"];

function Language({ plan, state, act }: { plan: LanguagePlan; state: State; act: (s: State, said: string) => void }) {
  const { language, need, waiting } = plan;
  const move = bestMove(language, state);
  const top = Math.max(need, plan.hours, 0.1);
  const short = need - plan.hours;
  const late = plan.jobs.filter((j) => j.kind === "reread").reduce((n, j) => n + j.letters - j.done, 0);
  return (
    <li>
      <div className="lang-head">
        <h3>{language}</h3>
        <NumberField label={`${language} reviewer hours this week`} hideLabel value={plan.hours} low={LIMITS.hours[0]} high={LIMITS.hours[1]} decimals unit="hours to give"
          onChange={(n) => act({ ...state, settings: { ...state.settings, hours: { ...state.settings.hours, [language]: n } } }, "")} />
      </div>
      <div className="meter" aria-hidden="true"><i className={short > 0.05 ? "over" : "inside"} style={{ width: `${(100 * need) / top}%` }} /><b style={{ left: `${(100 * plan.hours) / top}%` }} /></div>
      <p>{hours(need)} of work. {waiting ? <strong className="bad">{count(waiting, "letter waits", "letters wait")}.</strong> : <span className="good">No letter waits.</span>}
        {late > 0 && <strong className="bad"> {count(late, "sent letter", "sent letters")} still to re-read.</strong>}</p>
      {move ? (
        <div className="move">
          <p>Best step: translate the fixed text of <a href={streamLink(move.stream.id)}>{move.stream.letter}</a> once ({hours(move.cost)}). {move.stream.fixed}% of these letters then need no AI.
            From next week {move.waitingAfter ? `${num(move.waitingAfter)} wait instead of ${num(move.waitingNow)}` : "none wait"}.</p>
          <button className="second" onClick={(e) => e.detail < 2 && act(setTemplate(state, move.stream.id, "planned"), `${move.stream.letter}, ${language}: a fixed text is planned. It takes ${hours(move.cost)} this week and saves ${hours(move.saves)} each week after.`)}>
            Plan the fixed text</button>
        </div>
      ) : (waiting > 0 || late > 0) && <p className="move">No fixed text would help here. Find {hours(Math.max(short, 0.1))} more, or the letters wait.</p>}
    </li>
  );
}

export function Board({ state, act }: { state: State; act: (s: State, said: string) => void }) {
  const decisions = decisionsOf(state);
  const plans = languagesOf(state.streams).map((l) => planLanguage(l, state));
  const waits = new Map<string, number>();
  for (const j of plans.flatMap((p) => p.jobs)) waits.set(j.stream.id, (waits.get(j.stream.id) ?? 0) + j.waiting);
  const n = (v: Verdict) => decisions.filter((d) => d.verdict === v).length;
  const off = n("hand") + n("stopped");
  const waiting = plans.reduce((sum, p) => sum + p.waiting, 0);
  const total = state.streams.reduce((sum, s) => sum + s.volume, 0);
  const rows = [...decisions].sort((a, b) => ORDER.indexOf(a.verdict) - ORDER.indexOf(b.verdict)
    || (waits.get(b.stream.id) ?? 0) - (waits.get(a.stream.id) ?? 0));
  const planned = plans.some((p) => bestMove(p.language, state));
  const { limits, stop } = state.settings;
  const set = (part: Partial<State["settings"]>) => act({ ...state, settings: { ...state.settings, ...part } }, "");
  return (
    <>
      <h1>Which AI-translated letters may go out this week, and who must read them first?</h1>
      <p className="lead">For the person who answers for AI in letters to residents. One wrong date can cost a family its benefits. This week:
        {" "}<b>{n("spot")}</b> of {decisions.length} kinds of letter may go out with a spot check, <b>{n("read")}</b> need a person to read each one, <b>{off}</b> must not use AI drafts.
        {waiting > 0 ? <> With the reviewer hours you have, <strong className="bad">{num(waiting)} of {num(total)} letters wait</strong>.</> : <> You have the reviewer hours for all {num(total)} letters.</>}</p>
      <p className="lead"><b>Start here:</b> {planned ? <>press <b>Plan the fixed text</b> to shorten the wait from next week, or open a letter to see why it needs a reader.</> : <>open a letter to see why it needs a reader or not.</>}</p>
      <div className="desk">
        <section>
          <h2>Letters</h2>
          <p className="note top">Open one to see its reads, report an error or log new reads. “At most”, “at least” and “up to” hold with 95% confidence for one look at the log.</p>
          <div className="scroll">
            <table className="stack">
              <thead><tr><th>Letter</th><th>This week</th><th>Why</th></tr></thead>
              <tbody>
                {rows.map((d) => {
                  const w = waits.get(d.stream.id) ?? 0;
                  return (
                    <tr key={d.stream.id}>
                      <td><a className="strong" href={streamLink(d.stream.id)}>{d.stream.letter}, {d.stream.language}</a><br />
                        <small>{d.stream.partner}. {num(d.stream.volume)} a week, {STAKES[d.stream.stakes]}</small></td>
                      <td><Chip verdict={d.verdict} />{w > 0 && <small className="bad block">{num(w)} wait</small>}
                        {state.templates[d.stream.id] && <small className="block">{d.stream.fixed}% use fixed text</small>}</td>
                      <td className="why">{d.reason}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </section>
        <section>
          <h2>Reviewer hours</h2>
          <p className="note top">All partners share these people. Re-reads come first, then spot checks, then letters that decide about benefits.</p>
          <ul className="languages">{plans.map((p) => <Language key={p.language} plan={p} state={state} act={act} />)}</ul>
        </section>
      </div>
      <details>
        <summary>Your limits</summary>
        <div className="bar">
          <NumberField label="Letters that ask the resident to act: wrong at most" value={+(limits.action * 100).toFixed(2)} low={LIMITS.action[0]} high={LIMITS.action[1]} decimals unit="%"
            onChange={(v) => set({ limits: { ...limits, action: v / 100 } })} />
          <NumberField label="Letters with information only: wrong at most" value={+(limits.information * 100).toFixed(2)} low={LIMITS.information[0]} high={LIMITS.information[1]} decimals unit="%"
            onChange={(v) => set({ limits: { ...limits, information: v / 100 } })} />
          <NumberField label="No AI drafts when more than this share is surely wrong" value={+(stop * 100).toFixed(2)} low={LIMITS.stop[0]} high={LIMITS.stop[1]} decimals unit="%"
            onChange={(v) => set({ stop: v / 100 })} />
          <p className="note">There is no limit to set for letters that decide about benefits. A person reads each of them. For federally funded health programs, 45 CFR 92.201(c)(3) asks for a qualified human translator to review machine translation of such text.</p>
        </div>
      </details>
    </>
  );
}
