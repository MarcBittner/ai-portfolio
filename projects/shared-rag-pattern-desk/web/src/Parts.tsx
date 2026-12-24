import { PARTS, type Part, type Plan, type Result } from "./api";
import { ABOUT, choiceText, hours, join, KEEP, NAME, OPTIONS, plural, VALUE } from "./words";

export function Parts({ r, plan, setPart }: { r: Result; plan: Plan; setPart: (p: Part, c: Plan[Part]) => void }) {
  return (
    <section id="parts">
      <h2>1. What is shared, and what stays with the team</h2>
      <p className="hint">A shared part has one value and one owner. A part a team keeps can be changed by that team without asking.
        The answers lost and gained compare your choice with each team's own value, for this one part.</p>
      {PARTS.map((p) => {
        const a = r.advice.find((x) => x.part === p)!;
        const now = plan[p];
        const advised: Plan[Part] = a.mode === "same" ? { mode: "same", value: a.value } : { mode: "team" };
        const follows = now.mode === advised.mode && (now.mode === "team" || now.value === advised.value);
        const mine = a.options.find((o) => now.mode === "same" && o.value === now.value);
        return (
          <article key={p} className="part">
            <div><h3>{NAME[p]}</h3><p>{ABOUT[p]}</p></div>
            <div className="choices" role="group" aria-label={NAME[p]}>
              {OPTIONS[p].map((v) => (
                <button key={v} aria-pressed={now.mode === "same" && now.value === v}
                  onClick={() => setPart(p, { mode: "same", value: v })}><small>Same for all</small>{VALUE[p][v]}</button>))}
              <button aria-pressed={now.mode === "team"} onClick={() => setPart(p, { mode: "team" })}>
                <small>Not shared</small>Each team keeps its own</button>
            </div>
            <div className="effect">
              {mine && <p>{mine.broken > 0 && <b className="bad">Loses {plural(mine.broken, "answer")} in {join(mine.brokenTeams)}. </b>}
                {mine.broken === 0 && "Loses no answer. "}{mine.fixed > 0 && `Gains ${mine.fixed}.`}</p>}
              <p className={follows ? "" : "advice"}><b>{follows ? "As advised." : `Advice: ${choiceText(p, advised)}.`}</b> {a.why}</p>
              {!follows && <button className="main" onClick={() => setPart(p, advised)}>
                {a.mode === "team" ? KEEP[p] : `Share ${NAME[p].toLowerCase()}`}</button>}
              <details><summary>{plural(a.log.length, "fix", "fixes")} last quarter, {hours(a.log.reduce((s, x) => s + x.hours, 0))}</summary>
                <ul>{a.log.map((x, i) => <li key={i}>Week {x.week}, {x.team}: {x.fault} ({hours(x.hours)})</li>)}</ul></details>
            </div>
          </article>);
      })}
    </section>
  );
}
