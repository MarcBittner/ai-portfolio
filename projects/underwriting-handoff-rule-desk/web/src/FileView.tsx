import { useRef, useState } from "react";
import { doubts, nextStep, pick, readingsOf, replay, type AskStep } from "./engine";
import { CLASSES, FACTS, FACT_NAME, QUESTION, routeOf, show } from "./guidelines";
import { NumberField, RouteTag } from "./parts";
import { CURRENT_RULE, catchers } from "./rules";
import type { Work } from "./state";
import type { FactId, Limits, Reading, Route, Rule, Submission, Value } from "./types";
import { ROUTE_SAYS, SWITCH, askedText, doubtsText, list } from "./words";

interface Props {
  s: Submission;
  rule: Rule;
  limits: Limits;
  work: Work;
  setWork: (w: Work) => void;
  setRule?: (change: Partial<Rule>) => void;
}

export function FileView({ s, rule, limits, work, setWork, setRule }: Props) {
  const [editing, setEditing] = useState<FactId | null>(null);
  const step = nextStep(s, rule, limits, work.answers, work.confirmed);
  // The second press of a double click would land on the next question and answer that too.
  const lastPress = useRef(0);
  const tooSoon = () => {
    const now = performance.now();
    const soon = now - lastPress.current < 500;
    if (!soon) lastPress.current = now;
    return soon;
  };
  const answer = (fact: FactId, value: Value) => {
    if (tooSoon()) return;
    setEditing(null);
    setWork({ answers: { ...work.answers, [fact]: value }, order: [...work.order.filter((f) => f !== fact), fact], confirmed: false });
  };
  const undo = () => {
    if (tooSoon()) return;
    if (work.confirmed) return setWork({ ...work, confirmed: false });
    const last = work.order.at(-1)!;
    const { [last]: _, ...answers } = work.answers;
    setWork({ ...work, answers, order: work.order.slice(0, -1) });
  };
  const touched = work.order.length > 0 || work.confirmed;
  const inQuestion = editing ?? (step.kind === "ask" ? step.fact : step.hits[0]?.fact);

  return (
    <div className={`fileview ${step.kind === "done" ? "decided" : ""}`}>
      <section className="uw" aria-label="What the underwriter sees">
        <p className="frame">What the underwriter sees</p>
        {step.kind === "ask" ? (
          <Ask key={step.fact} s={s} step={step} rule={rule} answer={answer} />
        ) : (
          <section className={`decision ${step.route.toLowerCase()}`} aria-live="polite">
            <p className="kicker">{step.kind === "confirm" ? "The agent has stopped. It wants to:" : touched ? "Decided with your answer" : "The agent decided this alone"}</p>
            <h2>{ROUTE_SAYS[step.route]}</h2>
            <ul>{step.hits.length ? step.hits.map((h) => <li key={h.text}>{h.text}.</li>) : <li>{step.route === "Quote" ? "No guideline stands in the way." : "Every possible value of the open facts leads here."}</li>}</ul>
            {step.kind === "confirm" && (
              <p className="row">
                <button className="main" onClick={() => !tooSoon() && setWork({ ...work, confirmed: true })}>Confirm the decline</button>
                <button onClick={() => setEditing(step.hits[0]?.fact ?? "ops")}>Something is wrong</button>
              </p>
            )}
          </section>
        )}
        {touched && <p className="row"><button onClick={undo}>Undo the last answer</button></p>}
        <Settled {...{ s, rule, limits, work, step, editing, setEditing, answer }} />
      </section>
      <div className="side">
        {s.truth && <Behind {...{ s, rule, limits, setRule }} done={step.kind === "done"} route={step.kind === "done" ? step.route : null} />}
        <Documents s={s} fact={inQuestion} />
      </div>
    </div>
  );
}

const leads = (routes: Route[]) => (routes.length === 1 ? <>leads to <RouteTag route={routes[0]} /></> : <>leaves {list(routes, "or")} open</>);

function Source({ s, r }: { s: Submission; r: Reading }) {
  const d = s.docs[r.doc];
  return (
    <span className="source">
      <q>{r.quote}</q>
      <span>{d.title}{d.date ? `, ${d.date}` : ""}{r.conf !== null ? `, agent ${r.conf}% sure` : ""}</span>
    </span>
  );
}

function Ask({ s, step, rule, answer }: { s: Submission; step: AskStep; rule: Rule; answer: (f: FactId, v: Value) => void }) {
  const read = step.options.filter((o) => o.readings.length);
  const ranges = step.options.filter((o) => !o.readings.length);
  const direct = step.fact === "sprinklers";
  return (
    <section className="ask" aria-live="polite">
      <p className="kicker">The agent has stopped. It needs one answer.</p>
      <h2>{QUESTION[step.fact]}</h2>
      <p>
        {doubtsText(s, step.fact, rule)}{" "}
        {step.decisive ? "The answer could change the decision." : <strong className="idle">Every possible answer leads to the same decision. This question wastes the underwriter's time.</strong>}
      </p>
      <div className="options">
        {read.map((o) => (
          <button key={String(o.value)} className="option" onClick={() => answer(step.fact, o.value)}>
            <span className="use">{show(step.fact, o.value)}</span>
            {o.readings.map((r, i) => <Source key={i} s={s} r={r} />)}
            <span className="leads">{leads(o.routes)}</span>
          </button>
        ))}
        {direct && ranges.map((o) => (
          <button key={String(o.value)} className="option" onClick={() => answer(step.fact, o.value)}>
            <span className="use">{o.label}</span>
            <span className="source"><span>No document says so. Check with the broker.</span></span>
            <span className="leads">{leads(o.routes)}</span>
          </button>
        ))}
      </div>
      {!direct && (
        <>
          <Enter fact={step.fact} label={read.length ? "Or enter another answer" : "Enter the answer from the broker"} answer={answer} />
          {ranges.length > 0 && (
            <ul className="ranges">{ranges.map((o) => <li key={o.label}>{o.label}: {leads(o.routes)}</li>)}</ul>
          )}
        </>
      )}
    </section>
  );
}

const MAX: Record<Exclude<FactId, "ops" | "sprinklers">, number> = { tiv: 1e10, losses: 1e10, coast: 5000, roof: 300 };

function Enter({ fact, label, value, answer }: { fact: FactId; label: string; value?: Value; answer: (f: FactId, v: Value) => void }) {
  const [draft, setDraft] = useState<Value | undefined>(value);
  const choices = fact === "ops" ? CLASSES.map((c) => c.name) : fact === "sprinklers" ? ["yes", "no"] : null;
  return (
    <form className="enter" onSubmit={(e) => { e.preventDefault(); if (draft !== undefined && draft !== "") answer(fact, draft); }}>
      {choices ? (
        <label>{label}
          <select value={String(draft ?? "")} onChange={(e) => setDraft(e.target.value)} required>
            <option value="" disabled>Choose</option>
            {choices.map((c) => <option key={c} value={c}>{show(fact, c)}</option>)}
          </select>
        </label>
      ) : (
        <NumberField label={label} before={fact === "tiv" || fact === "losses" ? "$" : ""} after={fact === "coast" ? "miles" : fact === "roof" ? "years" : ""}
          value={draft === undefined ? undefined : Number(draft)} min={0} max={MAX[fact as keyof typeof MAX]} whole={fact !== "coast"} onChange={setDraft} />
      )}
      <button type="submit" disabled={draft === undefined}>Save answer</button>
    </form>
  );
}

interface SettledProps extends Pick<Props, "s" | "rule" | "limits" | "work"> {
  step: ReturnType<typeof nextStep>;
  editing: FactId | null;
  setEditing: (f: FactId | null) => void;
  answer: (f: FactId, v: Value) => void;
}
function Settled({ s, rule, work, step, editing, setEditing, answer }: SettledProps) {
  const rows = FACTS.filter((f) => !(step.kind === "ask" && step.fact === f));
  const why = (f: FactId) => {
    if (work.answers[f] !== undefined) return "You gave this answer.";
    if (!doubts(s, f, rule).length) return "";
    const reason = doubtsText(s, f, rule);
    return step.kind === "ask" ? `${reason} Not needed yet.` : `${reason} Not asked: it could not change the decision.`;
  };
  // One source is enough when they agree. When they differ, the reader needs to see each.
  const sources = (f: FactId) => {
    const reads = readingsOf(s, f);
    return new Set(reads.map((r) => r.value)).size > 1 ? reads : reads.filter((r) => r === pick(s, f));
  };
  return (
    <section className="settled">
      <h3>{step.kind === "ask" ? "The other facts" : "The facts"}, and where each came from</h3>
      <ul>
        {rows.map((f) => {
          const r = pick(s, f);
          const value = work.answers[f] ?? r?.value;
          return (
            <li key={f}>
              <span className="fact"><span className="soft">{FACT_NAME[f]}</span> <b>{value === undefined ? "Not known" : show(f, value)}</b></span>
              <span className="why">{sources(f).map((x, i) => <Source key={i} s={s} r={x} />)}{why(f) && <span className="open">{why(f)}</span>}</span>
              {editing === f ? (
                <span className="edit"><Enter fact={f} label={`Correct: ${FACT_NAME[f].toLowerCase()}`} value={value} answer={answer} /><button className="link" onClick={() => setEditing(null)}>Cancel</button></span>
              ) : (
                <button className="link" aria-label={`Correct ${FACT_NAME[f].toLowerCase()}`} onClick={() => setEditing(f)}>Correct</button>
              )}
            </li>
          );
        })}
      </ul>
    </section>
  );
}

function Behind({ s, rule, limits, setRule, done, route }: Pick<Props, "s" | "rule" | "limits" | "setRule"> & { done: boolean; route: Route | null }) {
  const now = replay(s, CURRENT_RULE, limits);
  const mine = replay(s, rule, limits);
  const right = routeOf(s.truth!, limits);
  const fixes = mine.wrong ? catchers(s, rule, limits) : [];
  return (
    <section className="behind">
      <h3>Only you see this</h3>
      <p><b>Rule in use:</b> {now.questions.length ? askedText(now.questions) : "Asks nothing"}{now.wrong ? ", and the wrong decision gets through." : "."}{s.waved && now.saved && ` The underwriter confirmed the wrong value in ${s.waved.seconds} seconds.`}</p>
      {done ? (
        <>
          <p><b>Audit:</b> {s.audit}</p>
          <p className={route === right ? "better" : "worse"}><b>{route === right ? "This decision is right." : <>This decision is wrong. The right one is {right}.</>}</b></p>
          {mine.wrong && (
            <>
              <p>{fixes.length ? "Your rule lets this file through. A switch that would catch it:" : "Your rule lets this file through, and no single switch would catch it."}</p>
              {setRule && fixes.map((k) => <p key={k}><button onClick={() => setRule({ [k]: true })}>Turn on: {SWITCH[k]}</button></p>)}
            </>
          )}
        </>
      ) : (
        <p className="soft">The audit result shows once the file is decided.</p>
      )}
    </section>
  );
}

function Documents({ s, fact }: { s: Submission; fact?: FactId }) {
  const marked = new Set(fact ? readingsOf(s, fact).map((r) => `${r.doc}|${r.quote}`) : []);
  return (
    <section className="docs">
      <h3>The documents{fact && marked.size > 0 && <span className="soft"> Marked: {FACT_NAME[fact].toLowerCase()}</span>}</h3>
      {s.docs.map((d, i) => (
        <article key={i}>
          <h4>{d.title} <span className="soft">{d.date ?? (d.title === "Hazard lookup" ? "does not age" : "no date")}, from {d.from === "own file" ? "our own file" : d.from === "outside" ? "an outside source" : `the ${d.from}`}</span></h4>
          {d.lines.map((l, j) => <p key={j}>{marked.has(`${i}|${l}`) ? <mark>{l}</mark> : l}</p>)}
        </article>
      ))}
    </section>
  );
}
