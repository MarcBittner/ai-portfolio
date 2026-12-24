import { Chart } from "./Chart";
import type { Desk, Lang, Lever, PlanEdit } from "./types";
import { applied, changes, useful } from "./view";
import { exact, money, num, pc, say, share, WORDS } from "./words";

type Props = { desk: Desk; plan: PlanEdit; seen: PlanEdit; lang: Lang; onPlan: (p: PlanEdit) => void; onCase: (answers: number[]) => void };

export function Decide({ desk, plan, seen, lang, onPlan, onCase }: Props) {
  const t = WORDS[lang], { bid, advice } = desk;
  const answer = (fact: string, i: number) => say(bid.facts[fact].answers[i], "label", lang);
  const either = (xs: string[]) => xs.length === 1 ? xs[0] : `${xs.slice(0, -1).join(", ")} ${lang === "fr" ? "ou" : "or"} ${xs[xs.length - 1]}`;
  const days = (n: number) => t.days(num(n, lang), n === 1);
  const dollars = (n: number) => money(n, lang);
  const name = (x: Lever) => x.kind === "design" ? say(bid.designs[x.target], "label", lang) : x.kind === "cut" ? say(bid.tasks[x.target], "label", lang)
    : x.target ? say(bid.roles[x.target], "label", lang) : "";
  const colon = lang === "fr" ? " :" : ":";
  const told = Object.entries(desk.plan.known);
  const moves = useful(desk.levers);
  const mine = changes(seen);
  const undo = (key: string) => { const c = changes(plan).find((x) => x.key === key); if (c) onPlan(c.undo); };
  const changeName = (key: string) => {
    const [kind, id] = key.split(":");
    if (kind === "known") return `${say(bid.facts[id], "label", lang)}${colon} ${answer(id, desk.plan.known[id] ?? 0)}`;
    if (kind === "people") return `${say(bid.roles[id], "label", lang)}${colon} ${desk.plan.people[id]}`;
    if (kind === "cut") return t.move({ kind: "cut" } as Lever, say(bid.tasks[id], "label", lang), dollars);
    return say(bid.designs[desk.plan.design], "label", lang);
  };
  const askFirst = advice.discovery?.facts ?? [];

  return (
    <>
      <section className={`verdict ${advice.verdict}`} aria-live="polite">
        <div className="odds"><b>{share(desk.holds, lang)}</b><span>{t.holds}</span></div>
        <div>
          <h2>{t.verdict[advice.verdict]}</h2>
          {advice.verdict === "fixed" && <p>{t.fixedText}</p>}
          {advice.verdict === "limits" && <p>{t.limitsText(pc(advice.holds_with_limits), pc(advice.limits_broken))}</p>}
          {advice.verdict === "discovery" && advice.discovery && <p>{t.discoveryText(days(advice.discovery.days), pc(advice.discovery.sure), exact(advice.discovery.cost, lang))}</p>}
          {advice.verdict === "decline" && <p>{t.declineText}</p>}
          {(advice.verdict === "limits" || (advice.verdict === "fixed" && told.length > 0)) && (
            <ul className="limits">{advice.limits.map((l) => <li key={l.fact}><b>{t.covers}</b> {say(bid.facts[l.fact], "label", lang)}{colon} {either(l.allowed.map((i) => answer(l.fact, i)))}</li>)}
              {told.map(([f, i]) => <li key={f}><b>{t.told}</b> {say(bid.facts[f], "label", lang)}{colon} {answer(f, i)}</li>)}</ul>
          )}
          {askFirst.length > 0 && <ol className="limits">{askFirst.map((f) => <li key={f}>{say(bid.facts[f], "question", lang)}</li>)}</ol>}
          <p className="small">{advice.verdict !== "fixed" && `${t.bar} `}{t.why(desk.cases, pc(desk.on_time), pc(desk.on_budget))}
            {desk.overrun >= 100 && ` ${t.overrun(dollars(desk.overrun))}`}
            {advice.verdict === "discovery" && advice.limits.length > 0 && ` ${t.noLimits(pc(advice.limits_broken))}`}</p>
        </div>
      </section>

      {mine.length > 0 && (
        <div className="changes"><b>{t.changed}</b>
          {mine.map((c) => <span key={c.key}>{changeName(c.key)} <button onClick={() => undo(c.key)} aria-label={`${t.undo}: ${changeName(c.key)}`}>{t.undo}</button></span>)}
        </div>
      )}

      <div className="split">
        <section>
          <h2>{t.chart}</h2>
          <Chart desk={desk} lang={lang} onCase={onCase} />
          <p className="small">{t.chartNote(num(bid.least_margin, lang))}</p>
        </section>
        <section>
          <h2>{t.moves}</h2>
          {moves.length === 0 ? <p>{t.noMoves}</p> : (
            <ul className="moves">
              {moves.map((x) => (
                <li key={x.kind + x.target}>
                  <span><b>{t.move(x, name(x), dollars)}</b><br />
                    <small>{t.holdsIn} {share(x.holds, lang)} · {Math.abs(x.cost) < 100 ? t.sameCost : `${dollars(Math.abs(x.cost))} ${x.cost < 0 ? t.cheaper : t.dearer}`}
                      {Math.abs(x.weeks) >= 0.1 && ` · ${num(Math.abs(x.weeks), lang)} ${t.weeks} ${x.weeks < 0 ? t.sooner : t.later}`}
                      {x.kind === "cut" && <><br />{say(bid.tasks[x.target], "loses", lang)}</>}</small></span>
                  <button onClick={() => onPlan(applied(plan, x))} aria-label={`${t.apply}: ${t.move(x, name(x), dollars)}`}>{t.apply}</button>
                </li>
              ))}
            </ul>
          )}
          <p className="small">{t.movesNote}</p>
        </section>
      </div>

      <section>
        <h2>{t.questions}</h2>
        <p className="small">{t.questionsNote}</p>
        <div className="questions">
          {[...desk.questions.map((q) => q.fact), ...told.map(([f]) => f)].map((f) => {
            const q = desk.questions.find((x) => x.fact === f), fact = bid.facts[f];
            return (
              <fieldset key={f} className={q ? "" : "known"}>
                <legend>{say(fact, "question", lang)}{askFirst.includes(f) && <mark>{t.ask}</mark>}</legend>
                <div className="answers">
                  {fact.answers.map((a, i) => (
                    <button key={a.label} aria-pressed={desk.plan.known[f] === i} onClick={() => onPlan({ ...plan, known: { ...plan.known, [f]: i } })}>
                      <b>{say(a, "label", lang)}</b>
                      {q && <small>{t.chance} {share(q.answers[i].chance, lang)}{q.answers[i].holds !== null && <><br />{t.holdsIn} {share(q.answers[i].holds!, lang)}</>}</small>}
                    </button>
                  ))}
                  {!q && <button onClick={() => onPlan({ ...plan, known: Object.fromEntries(Object.entries(plan.known ?? {}).filter(([k]) => k !== f)) })}>{t.unknown}</button>}
                </div>
                {q && <p className="small">{q.swing < 0.005 ? t.neverMind : `${days(fact.ask_days)} ${t.toAsk}`}</p>}
              </fieldset>
            );
          })}
        </div>
      </section>
    </>
  );
}
