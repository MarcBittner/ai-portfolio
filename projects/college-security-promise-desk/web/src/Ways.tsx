import { useEffect, useRef, useState } from "react";
import { type Choices, getOption, type Kind, type Option, type Plan, Refused, type Tables } from "./api";
import { dollars, hours } from "./words";

const KINDS: { kind: Kind; name: string }[] = [
  { kind: "team", name: "The team alone" }, { kind: "outside", name: "Buy outside help" },
  { kind: "extra", name: "Up to 5 extra hours each a week" },
];

export function Ways({ tables, choices, plan, busy, onChoose }: {
  tables: Tables; choices: Choices; plan: Plan; busy: boolean; onChoose: (next: Choices) => void;
}) {
  const [found, setFound] = useState<Partial<Record<Kind, Option>>>({});
  const [state, setState] = useState<"idle" | "working" | "done">("idle");
  const [problem, setProblem] = useState("");
  const run = useRef(0);
  // Budget and extra hours are what the rows vary, so only the other answers make them stale.
  const basis = JSON.stringify([tables, choices.dates, choices.people, choices.funding]);
  useEffect(() => { run.current++; setFound({}); setState("idle"); setProblem(""); }, [basis]);

  const compare = async () => {
    const mine = ++run.current;
    setState("working"); setProblem("");
    try {
      for (const { kind } of KINDS) {
        const option = await getOption(tables, choices, kind);
        if (mine !== run.current) return;
        setFound((f) => ({ ...f, [kind]: option }));
      }
      setState("done");
    } catch (e) {
      if (mine === run.current) { setProblem((e as Refused).message); setState("idle"); }
    }
  };
  const now: Kind = choices.budget ? "outside" : choices.extra_hours ? "extra" : "team";
  // Like the other rows, this counts promises to colleges and leaves out the team's own dates.
  const own = new Set(plan.work.filter((w) => w.set_by === "us").map((w) => w.id));
  const alone = plan.alone_missed.filter((id) => !own.has(id)).length;
  return (
    <section id="ways" aria-labelledby="ways-title">
      <h2 id="ways-title">Other ways out</h2>
      <p className="lead">The same dates and answers, with more hours to spend. Counts are promises to colleges.</p>
      <div className="scroll">
        <table className="ways">
          <thead><tr><th>Way</th><th>Broken</th><th>Moved</th><th>Handover</th><th>Extra hours</th><th>Cost</th><th /></tr></thead>
          <tbody>
            <tr><th scope="row">Nobody decides</th><td className={alone ? "bad" : "good"} data-label="Broken">{alone}</td><td data-label="Moved">0</td><td data-label="Handover">{hours(plan.alone_handover)}</td><td data-label="Extra hours">0 h</td><td data-label="Cost">$0</td><td /></tr>
            {KINDS.map(({ kind, name }) => {
              const o = found[kind];
              return (
                <tr key={kind}>
                  <th scope="row">{name}</th>
                  {o ? <>
                    <td className={o.missed ? "bad" : "good"} data-label="Broken">{o.missed}</td><td data-label="Moved">{o.moved}</td>
                    <td data-label="Handover">{hours(o.handover)}</td><td data-label="Extra hours">{hours(o.extra)}</td>
                    <td data-label="Cost">{dollars(o.spend)}</td>
                    <td>{kind === now ? "In use" :
                      <button disabled={busy} onClick={() => onChoose({ ...choices, ...o.choices })}>Use this</button>}</td>
                  </> : <td colSpan={6} className="wait">{state === "working" ? "Working it out" : "Press Compare"}</td>}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <button className="main" disabled={busy || state === "working"} onClick={compare}>Compare</button>
      {problem && <p className="problem" role="alert">{problem}</p>}
    </section>
  );
}
