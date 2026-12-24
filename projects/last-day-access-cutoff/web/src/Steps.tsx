import { clock, span } from "./engine/time";
import { lossText, stepReason, stepTitle } from "./engine/text";
import type { Plan, Run, Step, Way } from "./engine/types";

interface Props {
  ways: Way[]; plan: Plan; run: Run | null; target: number; leaves: number;
  onStart: () => void; onDone: (s: Step) => void; onFail: (s: Step) => void; onRest: () => void; onUndo: () => void; canUndo: boolean;
}

const WORD = { done: "Done", failed: "Failed", reopened: "Found open in the log" };

export function Steps({ ways, plan, run, target, leaves, onStart, onDone, onFail, onRest, onUndo, canUndo }: Props) {
  const way = (id: string) => ways.find((w) => w.id === id)!;
  const losses = [...plan.losses, ...(run?.late ?? [])];
  const forced = run?.forced ?? [];
  const later = ways.filter((w) => w.later);
  const next = run ? plan.steps[0] : undefined;
  return (
    <>
      {plan.overrun > 0 && !run?.forced.length && <Advice plan={plan} ways={ways} target={target} leaves={leaves} />}
      {plan.prep.length > 0 && !run && (
        <>
          <h3>Before leaving</h3>
          <ol className="steps">
            {plan.prep.map((s) => <Item key={s.id} s={s} w={way(s.wayId)} {...{ plan, ways, target, leaves, forced }} />)}
          </ol>
        </>
      )}
      {run && run.trail.length > 0 && (
        <>
          <h3>What happened</h3>
          <ul className="trail">
            {run.trail.map((t, i) => (
              <li key={i} className={t.outcome}>
                <time>{clock(leaves, t.at)}</time>
                <span>{WORD[t.outcome]}: {t.type === "cut" ? way(t.wayId).name : way(t.wayId).handover?.what}</span>
              </li>
            ))}
          </ul>
        </>
      )}
      <h3>{run ? "Still to do" : `From ${clock(leaves, 0)}`}</h3>
      {plan.steps.length === 0 && <p>Nothing left to do by hand. Check the log below before you call it closed.</p>}
      <ol className="steps">
        {plan.steps.map((s) => (
          <Item key={s.id} s={s} w={way(s.wayId)} {...{ plan, ways, target, leaves, forced }} retry={run?.retryAt[s.id] !== undefined}>
            {s === next && (
              <span className="row">
                <button onClick={() => onDone(s)}>Done</button>
                <button className="warn" onClick={() => onFail(s)}>It failed</button>
              </span>
            )}
          </Item>
        ))}
      </ol>
      <div className="row">
        {!run && <button onClick={onStart}>Start the cut-off</button>}
        {run && plan.steps.length > 1 && <button className="plain" onClick={onRest}>Do the rest as planned</button>}
        {canUndo && <button className="plain" onClick={onUndo}>Undo</button>}
      </div>
      {losses.length > 0 && (
        <>
          <h3>What breaks</h3>
          <ul className="losses">{losses.map((l, i) => <li key={i}>{lossText(l, leaves)}</li>)}</ul>
        </>
      )}
      {later.length > 0 && (
        <details>
          <summary>Not tonight: {later.length} things that destroy data if done too early</summary>
          <ul>{later.map((w) => <li key={w.id}><b>{w.name}.</b> {w.later}</li>)}</ul>
        </details>
      )}
    </>
  );
}

function Item({ s, w, plan, ways, target, leaves, forced, retry, children }: {
  s: Step; w: Way; plan: Plan; ways: Way[]; target: number; leaves: number; forced: string[]; retry?: boolean; children?: React.ReactNode;
}) {
  return (
    <li>
      <time>{clock(leaves, s.start)}</time>
      <div>
        <b>{stepTitle(s, w)}</b> <span className="dur">{span(s.finish - s.start)}</span>
        <small>{s.type === "cut" && `${w.name}. `}{retry && "Second try. "}{stepReason(s, w, plan, ways, target, leaves, forced)}</small>
        {children}
      </div>
    </li>
  );
}

function Advice({ plan, ways, target, leaves }: { plan: Plan; ways: Way[]; target: number; leaves: number }) {
  const name = (id: string) => ways.find((w) => w.id === id)!.name;
  return (
    <div className="advice">
      <h3>How to get inside {span(target)}</h3>
      {plan.floors.length > 0 && (
        <p>{plan.floors.map(name).join(", ")}: no step can close this in time. Shorten its session limit, or accept a limit of {span(plan.lastClose)}.</p>
      )}
      {plan.floors.length === 0 && plan.helper && (
        <p>Give {plan.helper.length === 1 ? "this step" : "these steps"} to a second person at {clock(leaves, 0)}: <b>{plan.helper.map(name).join(", ")}</b>. Then you both finish by {clock(leaves, target)}.</p>
      )}
      {plan.floors.length === 0 && !plan.helper && <p>There is too much work left for one person inside the limit. The order below still protects most members first.</p>}
    </div>
  );
}
