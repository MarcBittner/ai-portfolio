import type { Desk, Lang, PlanEdit } from "./types";
import { ticks } from "./view";
import { exact, money, num, say, WORDS } from "./words";

type Props = { desk: Desk; plan: PlanEdit; lang: Lang; onPlan: (p: PlanEdit) => void; onLikely: () => void };

export function PlanTab({ desk, plan, lang, onPlan, onLikely }: Props) {
  const t = WORDS[lang], { bid } = desk, c = desk.case;
  const optional = Object.entries(bid.tasks).filter(([, x]) => x.optional);
  const end = Math.max(c.weeks * 5, desk.plan.deadline_weeks * 5, 1);
  const at = (d: number) => `${(d / end) * 100}%`;
  const colon = lang === "fr" ? " :" : ":";
  const people = (r: string, n: number) => onPlan({ ...plan, people: { ...plan.people, [r]: n } });
  const rows = [...(c.tasks.some((x) => x.role === desk.client) ? [desk.client] : []), ...Object.keys(bid.roles)];

  return (
    <>
      <section>
        <h2>{t.schedule}{colon} {c.likely ? t.likely : t.picked}</h2>
        <p>{t.takes(num(c.weeks, lang), money(c.cost, lang))} <b className={c.ok ? "good" : "bad"}>{c.ok ? t.caseHolds : c.possible ? t.caseFails : t.notAllowed}</b>{" "}
          {!c.likely && <button onClick={onLikely}>{t.showLikely}</button>}</p>
        <p className="small">{Object.values(bid.facts).map((f, i) => `${say(f, "label", lang)}${colon} ${say(f.answers[c.answers[i]], "label", lang)}`).join(" · ")}</p>
        <div className="scroll">
          <div className="gantt">
            <div className="weeks">{ticks(0, end / 5, 8).map((w) => <span key={w} style={{ left: at(w * 5) }}>{num(w, lang)}</span>)}<i>{t.weeks}</i></div>
            {rows.map((r) => {
              const mine = c.tasks.filter((x) => x.role === r);
              const role = bid.roles[r], wait = c.waiting[r];
              const from = Math.min(...mine.map((x) => x.start)), to = Math.max(...mine.map((x) => x.end));
              return (
                <div className="lane" key={r}>
                  <div className="who"><b>{role ? say(role, "label", lang) : t.clientRole}</b>{role && role.people !== undefined && desk.plan.people[r] > 1 && ` × ${desk.plan.people[r]}`}
                    {wait ? <small>{t.waiting(num(wait, lang))}</small> : null}</div>
                  <div className="track">
                    <i className="due" style={{ left: at(desk.plan.deadline_weeks * 5) }} />
                    {role?.whole_project && <span className="bar lead" style={{ left: 0, width: at(c.weeks * 5) }} />}
                    {wait ? <span className="bar wait" style={{ left: at(from), width: at(to - from) }} /> : null}
                    {mine.map((x) => (
                      <span key={x.task} className={`bar ${r === desk.client ? "client" : ""}`} style={{ left: at(x.start), width: at(x.end - x.start) }}
                        title={`${say(bid.tasks[x.task], "label", lang)}${colon} ${num((x.end - x.start) / 5, lang)} ${t.weeks}`}>{say(bid.tasks[x.task], "label", lang)}</span>
                    ))}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
        <p className="small note">{t.ganttNote}</p>
        <details><summary>{t.taskList}</summary>
          <ul className="tasks">{rows.flatMap((r) => c.tasks.filter((x) => x.role === r)).map((x) => (
            <li key={x.task}><b>{say(bid.tasks[x.task], "label", lang)}</b><br />
              <small>{bid.roles[x.role] ? say(bid.roles[x.role], "label", lang) : t.clientRole} · {t.span(num(x.start / 5, lang), num(x.end / 5, lang))}</small></li>))}</ul>
        </details>
      </section>
      <div className="split">
        <section>
          <h2>{t.team}</h2>
          <ul className="team">
            {Object.entries(bid.roles).map(([r, x]) => {
              const n = desk.plan.people[r];
              return (
                <li key={r}><span><b>{say(x, "label", lang)}</b><br /><small>{exact(x.day_cost, lang)} {t.dayRate}</small></span>
                  <span className="step"><button disabled={n <= 1} aria-label={`${t.less}: ${say(x, "label", lang)}`} onClick={() => people(r, n - 1)}>−</button>
                    <output>{n}</output><button disabled={n >= 9} aria-label={`${t.more}: ${say(x, "label", lang)}`} onClick={() => people(r, n + 1)}>+</button></span></li>
              );
            })}
          </ul>
          <h2>{t.scope}</h2>
          {optional.length === 0 ? <p>{t.noOptional}</p> : <p className="small">{t.scopeNote}</p>}
          {optional.map(([k, x]) => {
            const kept = !desk.plan.cut.includes(k);
            return (
              <label key={k} className="pick"><input type="checkbox" checked={kept}
                onChange={() => onPlan({ ...plan, cut: kept ? [...(plan.cut ?? []), k] : (plan.cut ?? []).filter((y) => y !== k) })} />
                <span><b>{say(x, "label", lang)}</b><br /><small>{say(x, "loses", lang)}</small></span></label>
            );
          })}
        </section>
        <section>
          <h2>{t.design}</h2>
          {Object.entries(bid.designs).map(([k, x]) => {
            const out = Object.entries(x.not_if).some(([f, bad]) => desk.plan.known[f] !== undefined && bad.includes(desk.plan.known[f]));
            const cond = Object.entries(x.not_if).map(([f, bad]) => `${say(bid.facts[f], "label", lang)}${colon} ${bad.map((i) => say(bid.facts[f].answers[i], "label", lang)).join(", ")}`);
            return (
              <label key={k} className={`pick ${out ? "out" : ""}`}><input type="radio" name="design" checked={desk.plan.design === k} onChange={() => onPlan({ ...plan, design: k })} />
                <span><b>{say(x, "label", lang)}</b>{out && <mark>{t.ruledOut}</mark>}<br /><small>{say(x, "about", lang)}{cond.length > 0 && ` ${t.onlyIf}${colon} ${cond.join("; ")}.`}</small></span></label>
            );
          })}
        </section>
      </div>
    </>
  );
}
