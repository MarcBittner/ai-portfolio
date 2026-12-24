import { Fragment, useEffect, useState } from "react";
import { post, Refused } from "./api";
import { basis, todayBasis, byKind, MONTHS, move, signed, WORD, type Choice, type Inputs, type Plan, type Way } from "./plan";

function Months({ c }: { c: Choice }) {
  const text = c.start === null ? "" : `Work from month ${c.start}, ${c.kind === "stop" ? "gone" : "live"} from month ${c.live}`;
  return (
    <span className="months" role="img" aria-label={text || "Nothing planned"} title={text}>
      {MONTHS.map((m) => {
        const state = c.start === null || c.live === null || m < c.start ? "" : m < c.live ? "work" : "live";
        return <i key={m} className={`${state} ${c.due === m + 1 ? "due" : ""}`}>{state === "work" ? "work" : m === c.live ? (c.kind === "stop" ? "gone" : "live") : ""}</i>;
      })}
    </span>
  );
}

export function PlanTable({ plan, inputs, busy }: { plan: Plan; inputs: Inputs; busy: boolean }) {
  const [open, setOpen] = useState<string | null>(null);
  return (
    <section aria-labelledby="plan">
      <h2 id="plan">The plan, request by request</h2>
      <p className="dim">Press a request to see its other choices and what they would push out. Blue is work, green is live, and a red edge is a fixed date. Worth is staff time at ${inputs.staff_rate} an hour, less prices and less IT upkeep at ${inputs.it_rate} an hour. The team’s project hours are a limit, not a cost.</p>
      <div className={`scroll ${busy ? "busy" : ""}`}>
        <table className="plan">
          <thead><tr><th>Request</th><th>Decision</th><th><span className="months head">{MONTHS.map((m) => <i key={m}>{m === 1 ? "month 1" : m}</i>)}</span></th><th>Why</th></tr></thead>
          <tbody>
            {byKind(plan).map((c) => (
              <Fragment key={c.id}>
                <tr className={open === c.id ? "open" : ""}>
                  <td><button className="link" aria-expanded={open === c.id} onClick={() => setOpen(open === c.id ? null : c.id)}>{c.title}</button><small>{c.asked_by}{c.running && ", running today"}</small></td>
                  <td><span className={`chip ${c.kind}`}>{WORD[c.kind]}</span></td>
                  <td><Months c={c} /></td>
                  <td className="why">{c.reason}</td>
                </tr>
                {open === c.id && <tr className="open"><td colSpan={4}><Ways inputs={inputs} choice={c} /></td></tr>}
              </Fragment>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function Ways({ inputs, choice }: { inputs: Inputs; choice: Choice }) {
  const [ways, setWays] = useState<Way[] | null>(null);
  const [error, setError] = useState("");
  const [round, setRound] = useState(0);
  useEffect(() => {
    const stop = new AbortController();
    setWays(null);
    setError("");
    post<Way[]>("/api/compare", { inputs, item: choice.id }, stop.signal).then(setWays)
      .catch((e) => { if (!stop.signal.aborted) setError(e instanceof Refused ? e.message : "This could not be worked out."); });
    return () => stop.abort();
  }, [inputs, choice.id, round]);
  if (error) return <p className="bad">{error} <button className="quiet" onClick={() => setRound((r) => r + 1)}>Try again</button></p>;
  if (!ways) return <p>Working out the other choices…</p>;
  return (
    <div className="ways">
      {ways.map((w) => (
        <div key={w.kind} className={w.current ? "way now" : "way"}>
          <h3>{w.current ? `${WORD[w.kind]}: in the plan` : `If you ${w.kind === "wait" ? "leave it for later" : w.kind === "keep" ? "keep it as it is" : `${w.kind} it`}`}</h3>
          {w.blocked ? <p><b>Not possible.</b> {w.blocked}</p> : w.current ? <p>{choice.reason}</p> : (
            <>
              <p><b>{w.difference === 0 ? "No difference" : signed(w.difference)}</b> over twelve months for the whole plan.{w.live && ` ${w.kind === "stop" ? "Gone" : "Live"} in month ${w.live}.`}</p>
              {w.changes.length ? <><p>What else moves:</p><ul>{w.changes.map((x) => <li key={x.title}>{x.title}: {move(x.was, x.now)}</li>)}</ul></> : <p className="dim">Nothing else moves.</p>}
              {!w.proven_best && <p className="dim">The search stopped at its time limit, so this is an estimate.</p>}
            </>
          )}
          <Basis inputs={inputs} id={choice.id} kind={w.kind} />
        </div>
      ))}
    </div>
  );
}

function Basis({ inputs, id, kind }: { inputs: Inputs; id: string; kind: Way["kind"] }) {
  const item = inputs.items.find((i) => i.id === id);
  const option = item?.options.find((o) => o.kind === kind);
  const text = item && (option ? basis(item, option).join(" ") : todayBasis(item.today));
  return text ? <p className="basis">{text}</p> : null;
}
