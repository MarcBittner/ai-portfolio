import { type Hit, type Part, type Plan, type Question, type Result, type Team, type Tip } from "./api";
import { action, KEEP, NAME, plural, reading, VALUE } from "./words";

type Props = {
  r: Result; plan: Plan; open: string | null; setOpen: (t: string | null) => void; show: (t: string) => void;
  setPart: (p: Part, c: Plan[Part]) => void; ask: (team: string, tip: Tip) => void; withdraw: (team: string, p: Part) => void;
};

export function Teams({ r, open, setOpen, show, ...rest }: Props) {
  const team = r.teams.find((t) => t.team === open);
  return (
    <section>
      <h2>2. What it does to each team's answers</h2>
      <p className="hint">Each team's own test questions are run twice: with its lookup of today and with this plan.</p>
      <div className="scroll"><table className="cards">
        <thead><tr><th>Team</th><th className="n">Right today</th><th className="n">With this plan</th><th className="n">Gained</th>
          <th className="n">Lost</th><th>What follows</th><th></th></tr></thead>
        <tbody>{r.teams.map((t) => {
          const a = action(t);
          return (
            <tr key={t.team} className={t.team === open ? "on" : ""}>
              <td><b>{t.team}</b></td><td className="n" data-l="Right today">{t.ownRight} of {t.total}</td><td className="n" data-l="With this plan">{t.planRight} of {t.total}</td>
              <td className="n" data-l="Gained">{t.fixed}</td><td className={t.broken ? "n bad" : "n"} data-l="Lost">{t.broken}</td>
              <td className="wide"><b className={a.rank > 4 ? "bad" : ""}>{a.title}.</b> {a.why}</td>
              <td><button onClick={() => (t.team === open ? setOpen(null) : show(t.team))} aria-expanded={t.team === open}>
                {t.team === open ? "Hide answers" : "Show answers"}</button></td>
            </tr>);
        })}</tbody>
      </table></div>
      <div id="answers">{team && <Answers t={team} {...rest} />}</div>
    </section>
  );
}

const ORDER = { broken: 0, wrong: 1, fixed: 2, right: 3 };
const LABEL = { broken: "Lost", wrong: "Wrong before and after", fixed: "Gained", right: "Right before and after" };

function Answers({ t, plan, setPart, ask, withdraw }: { t: Team } & Pick<Props, "plan" | "setPart" | "ask" | "withdraw">) {
  const sorted = [...t.questions].sort((a, b) => ORDER[a.state] - ORDER[b.state] || +b.must - +a.must || a.n - b.n);
  const changed = sorted.filter((q) => q.state !== "right");
  const quiet = sorted.filter((q) => q.state === "right");
  const asked = Object.entries(plan.changes[t.team] ?? {}).filter(([p]) => plan[p as Part].mode === "team") as [Part, string][];
  const causes = [...new Set(changed.flatMap((q) => (q.state === "broken" ? q.cause : [])))].filter((p) => plan[p].mode === "same");
  return (
    <div className="answers">
      <h3>{t.team}: {plural(t.broken, "answer")} lost, {t.fixed} gained</h3>
      {causes.length > 0 && <div className="row">{causes.map((p) =>
        <button key={p} className="main" onClick={() => setPart(p, { mode: "team" })}>{KEEP[p]}</button>)}</div>}
      {asked.map(([p, v]) => <p key={p} className="asked">You ask {t.team} to set {NAME[p].toLowerCase()} to “{VALUE[p][v]}”.
        <button onClick={() => withdraw(t.team, p)}>Take back</button></p>)}
      {t.tip && <div className="tip"><p><b>Worth asking in the 1:1.</b> {NAME[t.tip.part]} is the team's own choice, now “{VALUE[t.tip.part][t.tip.from]}”.
        With “{VALUE[t.tip.part][t.tip.to]}”, {plural(t.tip.fixed, "more answer is", "more answers are")} right and none is lost.</p>
        <button className={causes.length ? "" : "main"} onClick={() => ask(t.team, t.tip!)}>Ask the team to change it</button></div>}
      {changed.length === 0 && <p>No answer changes, and none is wrong.</p>}
      {changed.map((q) => <Row key={q.n} q={q} />)}
      {quiet.length > 0 && <details><summary>{plural(quiet.length, "question")} right before and after</summary>
        {quiet.map((q) => <Row key={q.n} q={q} />)}</details>}
    </div>
  );
}

function Row({ q }: { q: Question }) {
  return (
    <article className={`q ${q.state}`}>
      <h4><span className="state">{LABEL[q.state]}</span>{q.must && <span className="must">Must pass</span>} {q.question} <small>asked by: {q.reader}</small></h4>
      <div className="pair"><Side title="Today" q={q} h={q.own} /><Side title="With this plan" q={q} h={q.plan} /></div>
      {q.state === "broken" && <p className="cause">{q.cause.length
        ? `Comes from: ${q.cause.map((p) => NAME[p].toLowerCase()).join(", ")}. With the team's own value there, the answer is right again.`
        : "Several parts cause this together. No single one brings the answer back."}</p>}
    </article>
  );
}

function Side({ title, q, h }: { title: string; q: Question; h: Hit }) {
  return (
    <div className={h.right ? "side ok" : "side no"}>
      <b>{title}: {h.right ? "right" : "wrong"}</b>
      {h.doc && <p className="quote">{h.doc}, {h.title}: “{h.passage}” <small>match {h.match} percent</small></p>}
      <p>{reading(q, h)}</p>
    </div>
  );
}
