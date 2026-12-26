import { useEffect, useMemo, useRef, useState } from "react";
import { DataPanel } from "./DataPanel";
import { TeamBoard } from "./TeamBoard";
import type { Plan } from "./engine/model";
import { writeNote } from "./engine/note";
import { applyLever, findLevers, forecastOf, makeOption, mondayList, type Lever, type Option, type OptionKey, type StartLine } from "./engine/options";
import type { TeamPlan } from "./engine/planner";
import { samplePlan } from "./engine/sample";
import { slip } from "./engine/team";
import { mondayOf } from "./engine/time";
import { dropUnfinished, solve } from "./solver";
import { forget, restore, save } from "./store";

const NAMES: Record<OptionKey, string> = { written: "Plan as written", dates: "Keep the held dates", number: "Reach the number" };
const count = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;

async function solveAll(plan: Plan, key: "dates" | "number"): Promise<Option> {
  const found = await Promise.all(plan.teams.map((t) => solve(plan, t.name, key === "dates")));
  const ready: Record<string, TeamPlan> = Object.fromEntries(plan.teams.map((t, i) => [t.name, found[i]]));
  return makeOption(plan, key, ready);
}

interface Change {
  text: string;
  before: Plan;
  people: number | null;
}

export function App() {
  const [plan, setPlan] = useState(restore);
  const [choice, setChoice] = useState<OptionKey>("written");
  const [team, setTeam] = useState(plan.teams[0].name);
  const [open, setOpen] = useState<string | null>(null);
  const [solved, setSolved] = useState<{ plan: Plan; dates?: Option; number?: Option; levers?: Lever[]; price?: Record<string, number>; failed?: string }>({ plan });
  const [changes, setChanges] = useState<Change[]>([]);
  const [version, setVersion] = useState(0);

  useEffect(() => {
    let live = true;
    const put = (part: object) => live && setSolved((s) => (s.plan === plan ? { ...s, ...part } : { plan, ...part }));
    setSolved({ plan });
    const run = async () => {
      const [dates] = await Promise.all([
        solveAll(plan, "dates").then((o) => (put({ dates: o }), o)),
        solveAll(plan, "number").then((o) => put({ number: o })),
      ]);
      if (live) put(await findLevers(plan, dates, solve));
    };
    run().catch((e: Error) => put({ failed: e.message }));
    return () => {
      live = false;
      dropUnfinished();
    };
  }, [plan]);

  const written = useMemo(() => makeOption(plan, "written"), [plan]);
  const now = solved.plan === plan ? solved : { plan };
  const options: Record<OptionKey, Option | undefined> = { written, dates: now.dates, number: now.number };
  const shown = options[choice];
  const target = mondayOf(plan.monday, plan.targetWeek);

  const change = (next: Plan, text: string) => {
    setChanges((c) => [...c.slice(-19), { text, before: plan, people: now.dates?.peopleAtTarget ?? null }]);
    setPlan(next);
    save(next);
    if (!next.teams.some((t) => t.name === team)) setTeam(next.teams[0].name);
  };
  const undo = () => {
    const last = changes[changes.length - 1];
    setChanges(changes.slice(0, -1));
    setPlan(last.before);
    save(last.before);
    setVersion(version + 1);
    if (!last.before.teams.some((t) => t.name === team)) setTeam(last.before.teams[0].name);
  };
  const reset = () => {
    forget();
    const fresh = samplePlan();
    if (JSON.stringify(plan) !== JSON.stringify(fresh)) {
      setChanges((c) => [...c.slice(-19), { text: "The sample data is back.", before: plan, people: null }]);
      setPlan(fresh);
    }
    setChoice("written");
    setTeam(fresh.teams[0].name);
    setOpen(null);
    setVersion(version + 1);
  };
  const show = (line: StartLine) => {
    setTeam(line.start.team);
    setOpen(line.start.id);
    requestAnimationFrame(() => document.getElementById(`row-${line.start.id}`)?.scrollIntoView({ block: "center", behavior: "smooth" }));
  };
  const last = changes[changes.length - 1];

  return (
    <main>
      <header>
        <div>
          <h1>Can engineering grow this fast and still keep the dates we promised?</h1>
          <p>
            For the head of engineering. Each new start takes interview time, a buddy and a manager's attention from the same people who
            owe the promised work. This page finds which starts to move, and what each choice costs. A held date is a promise that must not slip.
          </p>
          <p className="quiet">The teams, seats and dates in the sample are invented. What you change stays in this browser.</p>
        </div>
        <button onClick={reset}>Reset sample data</button>
      </header>

      <section className="cards" aria-label="Three ways to run the plan">
        {(Object.keys(NAMES) as OptionKey[]).map((key) => (
          <OptionCard key={key} name={NAMES[key]} option={options[key]} target={target} active={choice === key} failed={now.failed} pick={() => setChoice(key)} />
        ))}
      </section>

      {last && (
        <div className="changed" role="status">
          <span>
            {last.text}{" "}
            {last.people !== null && now.dates && last.people !== now.dates.peopleAtTarget && (
              <b>
                With the held dates kept, {last.people} people become {now.dates.peopleAtTarget}.
              </b>
            )}
          </span>
          <button onClick={undo}>Undo</button>
        </div>
      )}

      {shown ? (
        <>
          <p className="verdict" role="status">
            {verdict(plan, shown, options)}
          </p>
          <div className="pair">
            <Monday plan={plan} option={shown} show={show} />
            <Levers plan={plan} option={now.dates} levers={now.levers} failed={now.failed} apply={(l) => (setChoice("dates"), change(applyLever(plan, l.change), `${l.text}: done.`))} />
          </div>
          <TeamBoard
            plan={plan} option={shown} team={team} setTeam={setTeam} open={open} setOpen={setOpen} price={now.price}
            hold={(c, held) => change({ ...plan, commitments: plan.commitments.map((x) => (x.id === c.id ? { ...x, held } : x)) }, `“${c.name}” is ${held ? "held" : "free to move"} now.`)}
          />
          <Note text={writeNote(plan, shown, choice === "dates" ? (now.number ?? null) : choice === "number" ? (now.dates ?? null) : null)} />
        </>
      ) : now.failed ? (
        <p className="verdict bad">The planner stopped: {now.failed} Change the plan or reload the page. The plan as written still works.</p>
      ) : (
        <p className="verdict" role="status">Trying start weeks for {count(plan.starts.filter((s) => !s.signed).length, "open seat")}…</p>
      )}
      <DataPanel key={version} plan={plan} change={change} />
    </main>
  );
}

function OptionCard(props: { name: string; option?: Option; target: string; active: boolean; failed?: string; pick: () => void }) {
  const { option: o } = props;
  return (
    <button className={`card${props.active ? " on" : ""}`} aria-pressed={props.active} onClick={props.pick}>
      <span className="name">{props.name}</span>
      {o ? (
        <>
          <span className="big">
            {o.peopleAtTarget} <small>of {o.peopleWanted} people by {props.target}</small>
          </span>
          <Line bad={o.heldMissed.length > 0} text={o.heldTotal === 0 ? "No date is held" : o.heldMissed.length ? `${o.heldMissed.length} of ${count(o.heldTotal, "held date")} missed` : o.heldTotal === 1 ? "The held date is kept" : `All ${o.heldTotal} held dates kept`} />
          <Line bad={o.noBuddy > 0} text={o.noBuddy ? `${count(o.noBuddy, "start")} without a buddy` : "Each start has a buddy"} />
          <Line bad={o.overLimit > 0} text={o.overLimit ? `${count(o.overLimit, "team")} over the manager limit` : "Managers within their limit"} />
        </>
      ) : (
        <span className="quiet">{props.failed ? "No answer" : "Working it out…"}</span>
      )}
    </button>
  );
}

const Line = ({ bad, text }: { bad: boolean; text: string }) => (
  <span className={bad ? "line bad" : "line good"}>
    <i aria-hidden="true">{bad ? "!" : "✓"}</i> {text}
  </span>
);

function verdict(plan: Plan, o: Option, all: Record<OptionKey, Option | undefined>): string {
  const target = mondayOf(plan.monday, plan.targetWeek);
  const lateness = (x: Option) => plan.commitments.filter((c) => c.held).map((c) => ({ c, late: slip(forecastOf(x.teams, c)) })).filter((x) => x.late > 0);
  const lateText = (x: Option) =>
    lateness(x).map(({ c, late }) => `“${c.name}” ${late === Infinity ? "does not end within three years" : `slips ${count(late, "week")}`}`).join(", ");
  if (o.key === "written") {
    const broken = o.lines.filter((l) => l.reasons.length).length;
    if (!broken && !o.heldMissed.length) return "The plan works as written. Each start has a buddy and a manager with room, and the held dates are kept.";
    const parts = [broken ? `${count(broken, "start")} of ${o.lines.length} break${broken === 1 ? "s" : ""} a rule` : "", lateText(o)].filter(Boolean);
    return `The plan does not work as written: ${parts.join("; ")}. Press “${NAMES.dates}” to see which starts have to move.`;
  }
  const end = o.allInWeek === null ? "Some seats find no workable week at all." : o.allInWeek > plan.targetWeek ? `The last planned start is ${mondayOf(plan.monday, o.allInWeek)}.` : "";
  const rival = all[o.key === "dates" ? "number" : "dates"];
  const gap = rival ? rival.peopleAtTarget - o.peopleAtTarget : 0;
  if (o.key === "dates") {
    const missed = lateText(o);
    const kept = missed ? `These cannot be kept even so: ${missed}.` : "";
    const price = rival && gap > 0 ? `${gap} more people by then would cost this: ${lateText(rival)}.` : "";
    return [`Tell the board ${o.peopleAtTarget} people by ${target}, not ${o.peopleWanted}.`.replace(/, not (\d+)\.$/, (m, n) => (Number(n) === o.peopleAtTarget ? "." : m)), kept, end, price].filter(Boolean).join(" ");
  }
  const cost = lateText(o);
  return [`${o.peopleAtTarget} people by ${target}.`, cost ? `The price: ${cost}.` : "No held date slips.", gap < 0 ? `Keeping the dates means ${-gap} fewer people by then.` : "", end].filter(Boolean).join(" ");
}

function Monday({ plan, option, show }: { plan: Plan; option: Option; show: (l: StartLine) => void }) {
  if (option.key === "written") {
    return (
      <section className="panel">
        <h2>Where it breaks</h2>
        {plan.teams.map((t) => {
          const lines = option.lines.filter((l) => l.start.team === t.name && l.reasons.length);
          const kinds = (k: string) => lines.filter((l) => l.reasons.some((r) => r.kind === k)).length;
          const parts = [
            kinds("buddy") ? `${kinds("buddy")} without a buddy` : "",
            kinds("reports") ? `${kinds("reports")} with no manager who has room` : "",
            kinds("lead") ? `${kinds("lead")} sooner than a hire can be made` : "",
          ].filter(Boolean);
          return (
            <div className="item" key={t.name}>
              <span>
                <b>{t.name}</b>: {parts.length ? `${parts.join(", ")}.` : "no start breaks a rule."}
              </span>
              {lines[0] && <button className="link" onClick={() => show(lines[0])}>Show the first</button>}
            </div>
          );
        })}
      </section>
    );
  }
  const m = mondayList(plan, option);
  const seat = (l: StartLine) => `${l.start.id}, ${l.start.role === "manager" ? "manager" : `${l.start.level} engineer`}, ${l.start.team}`;
  const group = (title: string, lines: StartLine[], text: (l: StartLine) => string) =>
    lines.length > 0 && (
      <>
        <h3>{title}</h3>
        {lines.map((l) => (
          <div className="item" key={l.start.id}>
            <span>
              <b>{seat(l)}</b>: {text(l)}
            </span>
            <button className="link" aria-label={`Show why, ${l.start.id}`} onClick={() => show(l)}>Show why</button>
          </div>
        ))}
      </>
    );
  const starts = (l: StartLine) => `to start ${mondayOf(plan.monday, l.week!)}.`;
  const nothing = !m.openNow.length && !m.openSoon.length && !m.wait.length && !m.signedNoBuddy.length;
  return (
    <section className="panel">
      <h2>What to do on Monday, {mondayOf(plan.monday, 0)}</h2>
      {nothing && <p>No seat has to be opened or held back in the next four weeks.</p>}
      {group("Open this week", m.openNow, starts)}
      {group("Open in the four weeks after", m.openSoon, starts)}
      {group("Do not open yet", m.wait, (l) => (l.week === null ? "no workable week found." : `start moves from ${mondayOf(plan.monday, l.start.week)} to ${mondayOf(plan.monday, l.week)}.`))}
      {group("Signed, still without a buddy", m.signedNoBuddy, () => "find someone in another team before the first day.")}
    </section>
  );
}

function Levers({ plan, option, levers, failed, apply }: { plan: Plan; option?: Option; levers?: Lever[]; failed?: string; apply: (l: Lever) => void }) {
  const short = option ? option.peopleWanted - option.peopleAtTarget : 0;
  return (
    <section className="panel">
      <h2>{!option || short > 0 ? "What would let more people start" : "Nobody is left out"}</h2>
      {option && short > 0 && (
        <p>
          With the held dates kept, the plan is {count(short, "person", "people")} short on {mondayOf(plan.monday, plan.targetWeek)}. One change at a time:
        </p>
      )}
      {option && short <= 0 && <p>With the held dates kept, each planned start fits by {mondayOf(plan.monday, plan.targetWeek)}.</p>}
      {failed && !levers && <p className="bad">The planner stopped: {failed} Reload the page to try again.</p>}
      {short > 0 && !levers && !failed && <p className="quiet">Planning again for each change… With a hundred starts this can take a minute or more. The rest of the page is ready.</p>}
      {!option && !failed && <p className="quiet">Working it out…</p>}
      {short > 0 && levers?.length === 0 && <p>None of the single changes tried here helps. Open more senior seats, or change a rule under “Your data and rules”.</p>}
      {short > 0 &&
        levers?.map((l) => (
          <div className="item" key={l.id}>
            <span>
              <b className="gain">+{l.gain}</b> <b>{l.text}.</b> {l.cost}
            </span>
            <button onClick={() => apply(l)} aria-label={`${l.button}: ${l.text}`}>{l.button}</button>
          </div>
        ))}
    </section>
  );
}

function Note({ text }: { text: string }) {
  const [state, setState] = useState<"" | "Copied." | "Select the text and copy it.">("");
  const box = useRef<HTMLTextAreaElement>(null);
  useEffect(() => setState(""), [text]);
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text);
      setState("Copied.");
    } catch {
      box.current?.select();
      setState("Select the text and copy it.");
    }
  };
  return (
    <section className="panel">
      <h2>Note for the leadership meeting</h2>
      <p>Built from the numbers above. It changes with the choice you pick.</p>
      <textarea ref={box} readOnly value={text} rows={12} aria-label="Note for the leadership meeting" />
      <button onClick={copy}>Copy note</button> <span role="status">{state}</span>
    </section>
  );
}
