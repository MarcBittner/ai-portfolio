import { Fragment, useEffect, useRef, useState, type RefObject } from "react";
import { RequestForm } from "./RequestForm";
import type { Decision, Evaluation, Move, Options, Plan, Row } from "./types";
import { day, freshId, outcome, shift, spot, weeks } from "./view";

interface Props {
  plan: Plan; seen: Evaluation; moves: Move[]; options: Options | null; decision: Decision | null; busy: boolean;
  fresh: boolean;
  edit: (p: Plan) => void; search: () => void; setMoves: (m: Move[]) => void; toTeam: () => void;
  decide: (b: { accepted_by?: string; decline?: boolean }) => void;
}

function save(name: string, type: string, text: string) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([text], { type }));
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

const same = (a: Move[], b: Move[]) => JSON.stringify(a) === JSON.stringify(b);

/** Brings a new result into view. Coming back to this screen is not a new result. */
function useShow(result: unknown, at: RefObject<HTMLElement | null>) {
  const last = useRef(result);
  useEffect(() => {
    if (result && result !== last.current) at.current?.scrollIntoView({ block: "start" });
    last.current = result;
  }, [result, at]);
}

export function Decide(props: Props) {
  const { plan, seen, moves, options, decision, busy, fresh, edit, search, setMoves, decide, toTeam } = props;
  const [open, setOpen] = useState<string | null>(null);
  const [acceptedBy, setAcceptedBy] = useState("");
  const [copied, setCopied] = useState("");
  const trades = useRef<HTMLElement>(null);
  const dates = useRef<HTMLElement>(null);
  const noteRef = useRef<HTMLElement>(null);
  useShow(options, trades);
  useShow(decision, noteRef);
  useShow(moves.length ? moves : null, dates);
  const request = plan.items.find((i) => i.state === "asked");
  const shown = seen.trial ?? seen.asked;
  const trying = seen.trial !== null;
  const before = new Map(seen.before.items.map((i) => [i.id, i]));
  const anyMissed = seen.asked.items.some((i) => i.status === "late" || i.status === "blocked");
  const compare = trying || !!request;
  const fixedMissed = shown.summary.fixed_missed > 0;

  const askSomethingElse = () => {
    const ids = plan.items.flatMap((i) => [i.id, ...i.tasks.map((t) => t.id)]);
    const id = freshId(ids, "ask");
    const rest = plan.items.filter((i) => i.state !== "asked");
    const due = weeks(plan.start, 5)[4];
    edit({
      ...plan, partners: plan.partners.filter((p) => p.item !== request?.id),
      items: [{ id, title: "New request", due, fixed: false, asked_by: "", why: "", state: "asked",
        tasks: [{ id: `${id}-1`, title: "First piece of work", discipline: "Security", hours: 20, after: [] }] }, ...rest],
    });
  };

  return (
    <>
      {decision && (
        <section className="panel note" ref={noteRef}>
          <h2>Decision made. The plan below is the new one.</h2>
          <pre>{decision.note}</pre>
          <div className="row">
            <button onClick={async () => {
              try {
                await navigator.clipboard.writeText(decision.note);
                setCopied("Copied");
              } catch {
                setCopied("Copy failed, use Download note");
              }
            }}>
              {copied || "Copy note"}
            </button>
            <button className="quiet" onClick={() => save("decision-note.md", "text/markdown", decision.note)}>Download note</button>
            {decision.changed > 0 && (
              <button className="quiet" onClick={() => save("date-changes.csv", "text/csv", decision.csv)}>
                Download {decision.changed} date {decision.changed === 1 ? "change" : "changes"} for Azure Boards
              </button>
            )}
            <button className="quiet" onClick={toTeam}>Check who the plan leans on</button>
          </div>
        </section>
      )}

      <div className={request ? "split" : ""}>
        {request && (
          <section className="panel">
            <h2>The ask this week</h2>
            <RequestForm item={request} onChange={(item) =>
              edit({ ...plan, items: plan.items.map((i) => (i.id === item.id ? item : i)) })} />
          </section>
        )}
        <section className={`panel verdict ${seen.verdict.tone}`}>
          <h2>{request ? "Can we say yes?" : "Does the plan hold?"}</h2>
          {request && <p className="ask"><b>{request.title}</b>{request.asked_by && `, for ${request.asked_by}`}, by {day(request.due)}</p>}
          <p className="headline">{seen.verdict.headline}</p>
          {request && seen.sheet && (
            <>
              <div className="compare">
                <div>
                  <h3>What an hours sheet says</h3>
                  <p><b>{seen.sheet.free} h</b> free across the department up to {day(request.due)},{" "}
                    {seen.sheet.needed} h needed. {seen.sheet.fits ? "It fits." : "It does not fit."}</p>
                </div>
                <div>
                  <h3>Hours of people who can do it</h3>
                  <ul>
                    {seen.sheet.disciplines.map((d) => (
                      <li key={d.discipline} className={d.free < d.needed || d.people < 2 ? "short" : ""}>
                        {d.discipline}: <b>{d.free} h</b> free, {d.needed} h needed,{" "}
                        {d.people === 1 ? "1 person" : `${d.people} people`}
                        {d.free < d.needed ? " (short)" : d.people < 2 ? " (nobody to approve)" : ""}
                      </li>
                    ))}
                  </ul>
                </div>
              </div>
              <p className="hint">Hours needed include approval by a second qualified person. Someone with two skills counts in both rows.</p>
            </>
          )}
          <div className="row">
            {anyMissed && <button onClick={search} disabled={busy}>{busy ? "Trying trades" : "Find trades that keep the dates"}</button>}
            {!request && <button className="quiet" onClick={askSomethingElse}>Add a request</button>}
            {request && <button className="quiet" onClick={askSomethingElse}>Write a different request</button>}
          </div>
        </section>
      </div>

      {options && (
        <section className="panel" ref={trades}>
          <h2>{options.options.length ? "Trades, best first" : "None of the trades tried helps"}</h2>
          <p className="hint">
            {options.tried} trades of one or two moves were run on the team&#39;s calendar.{" "}
            {options.options.length
              ? "You see the best of each kind. Order: fixed dates kept, then other promises kept, then days late, then money, then coaching hours."
              : request ? "What is left: agree a later date, cut the hours, or say no." : "What is left: agree later dates, or pause work by hand under Your backlog."}
          </p>
          <ol className="options">
            {options.options.map((o, n) => {
              const on = same(o.moves, moves);
              return (
                <li key={n} className={on ? "on" : ""}>
                  <div>
                    <ul className="steps">{o.steps.map((s) => <li key={s}>{s}</li>)}</ul>
                    <p className={o.left ? "bad" : "good"}>
                      {o.left ? `Still open: ${o.left}.` : o.summary.paused ? "Every date that is not paused holds." : "Every promised date holds."}
                      {" "}{o.extra_cost < 0 ? "Saves" : "Cost:"} ${Math.abs(o.extra_cost).toLocaleString("en-US")}{o.extra_coaching ? `, needs ${o.extra_coaching} h of coaching` : ""}.
                    </p>
                    {o.rescues.map((r) => (
                      <p className="hint" key={r.id}>{r.title} ships {day(r.to)}, not {day(r.from)}. {r.because}</p>
                    ))}
                  </div>
                  <button className={on ? "" : "quiet"} aria-pressed={on} onClick={() => setMoves(on ? [] : o.moves)}>
                    {on ? "Drop this trade" : "Try this trade"}
                  </button>
                </li>
              );
            })}
          </ol>
          {options.rejected.length > 0 && (
            <>
              <h3>The obvious answers, and why they are not enough</h3>
              <ul className="rejected">
                {options.rejected.map((r) => <li key={r.steps[0]}><b>{r.steps[0]}.</b> {r.reason}</li>)}
              </ul>
            </>
          )}
        </section>
      )}

      <section className="panel" ref={dates}>
        <h2>{trying ? "Promised dates with this trade" : request ? "Promised dates if you just say yes" : "Promised dates"}</h2>
        <p className="legend">
          <span className="key due" /> promised date {compare && <><span className="key was" /> ships in today&#39;s plan </>}
          <span className="key now" /> {trying ? "ships with this trade" : request ? "ships after a yes" : "ships"}{" "}
          <span className="key late" /> ships late. Higher rows get people first.
        </p>
        <div className="scroll">
          <table className="cards dates">
            <thead>
              <tr><th>Rank</th><th>Commitment</th><th>Promised</th><th>{day(seen.horizon.start)} to {day(seen.horizon.end)}</th>
                {compare && <th>Today&#39;s plan</th>}<th>{trying ? "With trade" : request ? "After a yes" : "Ships"}</th><th>Result</th><th /></tr>
            </thead>
            <tbody>
              {shown.items.map((r, n) => (
                <Fragment key={r.id}>
                  <tr className={`${r.status} ${r.state === "asked" ? "asked" : ""}`}>
                    <td className="rank">
                      <button className="arrow" disabled={trying || n === 0} aria-label={`Move ${r.title} up`}
                        onClick={() => edit({ ...plan, items: shift(plan.items, r.id, -1) })}>▲</button>
                      <button className="arrow" disabled={trying || n === shown.items.length - 1} aria-label={`Move ${r.title} down`}
                        onClick={() => edit({ ...plan, items: shift(plan.items, r.id, 1) })}>▼</button>
                    </td>
                    <td className="title">{r.title}{r.state === "asked" && <span className="tag ask">the ask</span>}</td>
                    <td className="nowrap" data-label="Promised">{day(r.due)}{r.fixed && <span className="tag">fixed</span>}</td>
                    <td className="line"><Track row={r} was={compare ? before.get(r.id)?.ship ?? null : null} seen={seen} /></td>
                    {compare && <td className="nowrap" data-label="Today's plan">{before.has(r.id) ? day(before.get(r.id)!.ship) : "not in it"}</td>}
                    <td className="nowrap" data-label={trying ? "With trade" : request ? "After a yes" : "Ships"}>{r.status === "beyond" ? "later" : day(r.ship)}</td>
                    <td className="result">{outcome(r)}</td>
                    <td className="ask-why"><button className="quiet small" aria-expanded={open === r.id} aria-label={`Why, ${r.title}`}
                      onClick={() => setOpen(open === r.id ? null : r.id)}>Why</button></td>
                  </tr>
                  {open === r.id && (
                    <tr className="why"><td /><td colSpan={7}><ol className="stay">{r.why.map((w) => <li key={w}>{w}</li>)}</ol></td></tr>
                  )}
                </Fragment>
              ))}
            </tbody>
          </table>
        </div>
        {trying && <p className="hint">Rank is part of the trade you are trying. Press Drop this trade to change it by hand.</p>}
        {(request || trying) && (
          <div className="row commit">
            {fixedMissed && (
              <label>A fixed date is missed. Who accepts that?
                <input value={acceptedBy} maxLength={80} placeholder="Name or role" onChange={(e) => setAcceptedBy(e.target.value)} />
              </label>
            )}
            <button className={trying ? "" : "quiet"} disabled={!fresh} onClick={() => { setCopied(""); decide({ accepted_by: acceptedBy }); }}>
              {trying ? "Commit this trade" : "Say yes as asked"}
            </button>
            {trying && <button className="quiet" onClick={() => setMoves([])}>Drop this trade</button>}
            {request && <button className="quiet" disabled={!fresh} onClick={() => { setCopied(""); decide({ decline: true }); }}>Say no</button>}
          </div>
        )}
      </section>
    </>
  );
}

function Track({ row, was, seen }: { row: Row; was: string | null; seen: Evaluation }) {
  const at = (iso: string) => spot(iso, seen.horizon.start, seen.horizon.end);
  const due = at(row.due);
  const ship = row.ship ? at(row.ship) : null;
  const late = row.status === "late" || row.status === "blocked";
  const end = ship ?? 100;
  return (
    <div className="track" role="img"
      aria-label={`Promised ${day(row.due)}, ships ${day(row.ship)}${was ? `, in today's plan ${day(was)}` : ""}`}>
      {late && <i className="slip" style={{ left: `${due}%`, width: `${Math.max(0, end - due)}%` }} />}
      <i className="due" style={{ left: `${due}%` }} />
      {was && <i className="was" style={{ left: `${at(was)}%` }} />}
      {ship !== null && <i className={late ? "now late" : "now"} style={{ left: `${ship}%` }} />}
    </div>
  );
}
