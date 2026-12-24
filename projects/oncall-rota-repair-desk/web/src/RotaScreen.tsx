import { useEffect, useRef, useState } from "react";
import { ask } from "./api";
import { Absent } from "./Absent";
import { errorsOf, type DeskProps } from "./App";
import type { Candidate, Check, Option, Plan, Repair, Seat } from "./types";
import { count, holder, isEmpty, marks, money, num, place, put, range, roleNames, rotaCsv, seatKey, verdict } from "./view";

const goals = {
  LeastChange: ["Least change", "Puts as few people as it can on new shifts."],
  Fairest: ["Fairest load", "Evens out the load, last eight weeks included."],
  Cheapest: ["Lowest cost", "Spends least on standby and call hours."],
} as const;

export function RotaScreen({ plan, check, use, fail }: DeskProps) {
  const [repair, setRepair] = useState<Repair | null>(null);
  const [picked, setPicked] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  const [lit, setLit] = useState<number | null>(null);
  const [seat, setSeat] = useState<Seat | null>(null);
  const results = useRef<HTMLDivElement>(null);
  const alive = useRef(plan);
  alive.current = plan;

  // Advice belongs to one plan. When the plan changes, old advice goes.
  useEffect(() => { setRepair(null); setPicked(null); setLit(null); }, [plan]);

  const find = async (p: Plan) => {
    setBusy(true);
    try {
      const r = await ask<Repair>("repair", p);
      if (alive.current === p) { setRepair(r); setPicked(r.waysOut.length ? null : 0); setTimeout(() => results.current?.scrollIntoView({ behavior: "smooth", block: "nearest" }), 50); }
    } catch (e) { fail(e); } finally { setBusy(false); }
  };

  const option = picked === null ? null : repair?.options[picked] ?? null;
  const shown = option ? { ...plan, rota: option.rota } : plan;
  const shownCheck = option?.check ?? check;
  const seats = plan.weeks * 4;
  const over = check.cost > plan.budget;

  const download = () => {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([rotaCsv(plan)], { type: "text/csv" }));
    a.download = `on-call-rota-${plan.start}.csv`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  };

  return (
    <>
      <section className={`verdict ${check.findings.length ? "bad" : "good"}`}>
        <div>
          <h2>{verdict(plan, check)}</h2>
          <p>
            P1 and P2 cover, {range(plan.start, 0, plan.weeks * 7 - 1)} {plan.start.slice(0, 4)}. {seats - check.emptySeats} of {seats} seats filled.{" "}
            {count(check.holes, "client promise")} broken. On-call cost {money(check.cost)} of {money(plan.budget)}{over ? ", over budget" : ""}.
          </p>
        </div>
        <button className="main" disabled={busy} onClick={() => find(plan)}>
          {busy ? "Looking for a rota…" : check.findings.length ? "Find a rota that holds" : "Compare with other rotas"}
        </button>
      </section>

      <div className="desk">
        <section>
          <div className="row spread">
            <h2>{option ? `Preview: ${goals[option.goal][0].toLowerCase()}` : "The rota"}</h2>
            <span className="soft">Shifts change at {plan.handoverTime} and 12 hours later, held on {place(plan.handoverZone)} time</span>
          </div>
          <Grid plan={shown} check={shownCheck} before={option ? plan : null} lit={lit} open={option ? null : setSeat} />
          {!option && <div className="row soft"><label className="inline">Weeks already worked, keep as they are{" "}
            <select value={plan.lockedWeeks} onChange={(e) => { const n = Number(e.target.value); void use((p) => ({ ...p, lockedWeeks: n })); }}>
              {Array.from({ length: plan.weeks }, (_, i) => <option key={i} value={i}>{i === 0 ? "none" : i === 1 ? "week 1" : `weeks 1 to ${i}`}</option>)}
            </select></label></div>}
          {!option && <p className="soft">Press a name to see who else could take that seat. <button className="link" onClick={download}>Download the rota as CSV</button></p>}
        </section>
        <section>
          <h2>What breaks</h2>
          {isEmpty(plan, shownCheck) ? <p>Nobody is on call yet. Press Find a rota that holds and one is built from your team.</p> : shownCheck.findings.length === 0 ? <p className="ok-text">Nothing. Every shift has someone who can fix each application in time, inside their contract.</p> : (
            <ol className="breaks" onMouseLeave={() => setLit(null)}>
              {shownCheck.findings.map((f, i) => (
                <li key={f.title} className={f.code === "EMPTY" ? "minor" : ""}>
                  <button className="break" aria-pressed={lit === i + 1} onMouseEnter={() => setLit(i + 1)} onFocus={() => setLit(i + 1)} onClick={() => setLit(i + 1)}>
                    <span className="mark">{i + 1}</span><span><strong>{f.title}</strong><small>{f.detail}</small></span>
                  </button>
                </li>
              ))}
            </ol>
          )}
        </section>
      </div>

      <div ref={results} className="results">
        {repair && repair.waysOut.length > 0 && (
          <section className="ways">
            <h2>{repair.options[0].proven ? "No rota holds as things stand" : "No rota found that holds"}</h2>
            <p>The best rota found that keeps every contract still breaks {count(repair.options[0].check.holes, "client promise")} and leaves {count(repair.options[0].check.emptySeats, "seat")} empty. {repair.options[0].proven ? "Moving names around cannot fix this." : "The plan is too large to try every rota."} {repair.waysOut[0].holesLeft || repair.waysOut[0].emptyLeft ? "These come closest:" : "A change of terms can:"}</p>
            <WaysOut ways={repair.waysOut} budget={plan.budget} apply={(w) => use(w.plan, `Done: ${w.label}.`)} label="Do this" />
            <p className="soft">Doing one changes the terms, not the names. Then press Find a rota that holds again.</p>
          </section>
        )}
        {repair && repair.options.length > 0 && (
          <Options repair={repair} plan={plan} picked={picked} pick={setPicked}
            use={(o) => use({ ...plan, rota: o.rota }, o.changes.length ? "New rota in use." : "The rota stays as it is.", o.changes)} />
        )}
        {repair && repair.waysOut.length === 0 && repair.options[0].check.findings.length > 0 && <p>No single change to the handover, training or contracts that was tried closes the rest.{repair.options[0].proven ? " No rota does better under these terms." : ""}</p>}
      </div>

      <Absent plan={plan} use={use} />
      <Loads plan={plan} check={shownCheck} />
      {seat && <SeatDialog plan={plan} seat={seat} close={() => setSeat(null)} choose={(name) => { setSeat(null); void use((p) => ({ ...p, rota: put(p.rota, seat, name) })); }} />}
    </>
  );
}

export function WaysOut({ ways, budget, apply, label }: { ways: Repair["waysOut"]; budget: number; apply: (w: Repair["waysOut"][number]) => void; label: string }) {
  return (
    <ul className="waylist">
      {ways.map((w) => (
        <li key={w.label}>
          <div>
            <strong>{w.label}</strong>
            <small>{w.why}</small>
            <small className={w.holesLeft ? "bad-text" : "ok-text"}>
              {w.holesLeft ? `${count(w.holesLeft, "client promise")} still broken` : "Every client promise kept"}{w.emptyLeft ? `, ${count(w.emptyLeft, "seat")} empty` : ""}.{" "}
              On-call cost {money(w.onCallCost)}{w.onCallCost > budget ? `, ${money(w.onCallCost - budget)} over budget` : ""}{w.oneOffCost ? `, plus ${money(w.oneOffCost)} of training time` : ""}.
            </small>
          </div>
          <button onClick={() => apply(w)}>{label}</button>
        </li>
      ))}
    </ul>
  );
}

function Options({ repair, plan, picked, pick, use }: { repair: Repair; plan: Plan; picked: number | null; pick: (i: number) => void; use: (o: Option) => void }) {
  const chosen = picked === null ? null : repair.options[picked];
  return (
    <section>
      <h2>{repair.waysOut.length ? "Or take the best rota under today's terms" : "Three rotas to choose from"}</h2>
      <div className="scroll">
        <table className="options">
          <thead><tr><th>Rota</th><th>Seats changed</th><th>Promises broken</th><th>Heaviest load</th><th>Heaviest minus lightest</th><th>On-call cost</th></tr></thead>
          <tbody>
            {repair.options.map((o, i) => (
              <tr key={o.goal} className={i === picked ? "picked" : ""} onClick={() => pick(i)}>
                <th scope="row">
                  <label><input type="radio" name="option" checked={i === picked} onChange={() => pick(i)} /> {goals[o.goal][0]}</label>
                  <small>{goals[o.goal][1]}{o.proven ? "" : " Best found, not proven best: the plan is too large to try everything."}</small>
                </th>
                <td>{o.seatsChanged}</td><td>{o.check.holes}</td><td>{o.heaviest}, {num(o.heaviestLoad)} h</td><td>{num(o.loadSpread)} h</td>
                <td>{money(o.check.cost)}{o.check.cost > plan.budget && <small className="bad-text">{money(o.check.cost - plan.budget)} over budget</small>}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {chosen && (
        <div className="chosen">
          <div>
            <h3>{chosen.changes.length ? "What changes for people" : "Nobody has to move"}</h3>
            <ul>{chosen.changes.map((c) => <li key={c.name + c.text}><strong>{c.name}</strong> {c.text}</li>)}</ul>
          </div>
          <button className="main" onClick={() => use(chosen)}>Use this rota</button>
        </div>
      )}
    </section>
  );
}

const first = (name: string, plan: Plan) => {
  const given = name.split(" ")[0];
  return plan.team.filter((e) => e.name.split(" ")[0] === given).length > 1 ? name : given;
};

function Grid({ plan, check, before, lit, open }: { plan: Plan; check: Check; before: Plan | null; lit: number | null; open: ((s: Seat) => void) | null }) {
  const numbers = isEmpty(plan, check) ? new Map<string, number[]>() : marks(check);
  return (
    <div className="scroll">
      <table className="grid">
        <thead>
          <tr><th></th>{plan.rota.map((_, w) => <th key={w} scope="col">Week {w + 1}<small>{range(plan.start, 7 * w, 7 * w + 6, true)}</small></th>)}</tr>
        </thead>
        {[0, 1].map((band) => (
          <tbody key={band} className={band ? "night" : "day"}>
            {[0, 1].map((role) => (
              <tr key={role}>
                <th scope="row">{band ? "Night" : "Day"}<small>{roleNames[role].toLowerCase()}</small></th>
                {plan.rota.map((_, week) => {
                  const s = { week, band, role };
                  const name = holder(plan.rota, s);
                  const hit = numbers.get(seatKey(s)) ?? [];
                  const was = before ? holder(before.rota, s) : name;
                  const e = plan.team.find((x) => x.name === name);
                  return (
                    <td key={week} className={`${hit.length ? "hit" : ""} ${lit && hit.includes(lit) ? "lit" : ""} ${was !== name ? "moved" : ""}`}>
                      <button className="seat" disabled={!open} onClick={() => open?.(s)}>
                        <span>{name ? first(name, plan) : "Empty"} {hit.map((n) => <i key={n} className="mark">{n}</i>)}</span>
                        <small>{was !== name ? `was ${was ? first(was, plan) : "empty"}` : e ? `${e.employment}, ${place(e.zone)}` : ""}</small>
                      </button>
                    </td>
                  );
                })}
              </tr>
            ))}
            <tr className="cover">
              <th scope="row"><small>who can fix it</small></th>
              {plan.rota.map((_, week) => (
                <td key={week}>
                  {check.cover.filter((c) => c.week === week && c.band === band).map((c) => (
                    <span key={c.app} className={`app ${c.state}`}>
                      {c.app}<b>{c.state === "nobody" ? "nobody" : c.state === "late" ? "too late" : first(c.by!, plan)}</b>
                    </span>
                  ))}
                </td>
              ))}
            </tr>
          </tbody>
        ))}
      </table>
    </div>
  );
}

function Loads({ plan, check }: { plan: Plan; check: Check }) {
  const top = Math.max(1, ...check.people.map((p) => p.loadTotal));
  return (
    <section>
      <h2>Who carries it</h2>
      <p className="soft">Load is expected call hours plus 4 hours for each week on call, doubled when the shift is that person's night. The pale part is what they carried in the eight weeks before.</p>
      <div className="scroll">
        <table>
          <thead><tr><th>Engineer</th><th>Weeks on call</th><th>Expected call hours</th><th className="wide">Load, last eight weeks and this plan</th><th>Hours booked</th><th>Lent to projects</th><th>On-call cost</th></tr></thead>
          <tbody>
            {[...check.people].sort((a, b) => b.loadTotal - a.loadTotal).map((p) => {
              const e = plan.team.find((x) => x.name === p.name);
              return (
                <tr key={p.name}>
                  <th scope="row">{p.name}<small>{e?.employment}, {place(e?.zone ?? "")}</small></th>
                  <td>{p.weeks}{p.nightWeeks > 0 && <small>{count(p.nightWeeks, "night week")}</small>}</td>
                  <td>{num(p.callHours)}</td>
                  <td><div className="bar"><i style={{ width: `${((p.loadTotal - p.load) / top) * 80}%` }} /><b style={{ width: `${(p.load / top) * 80}%` }} /><span>{num(p.loadTotal)} h</span></div></td>
                  <td className={p.hoursUsed > p.hoursLimit ? "bad-text" : ""}>{num(p.hoursUsed)} of {num(p.hoursLimit)}</td>
                  <td>{num(e?.projectHours ?? 0)}</td><td>{money(p.cost)}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function SeatDialog({ plan, seat, close, choose }: { plan: Plan; seat: Seat; close: () => void; choose: (name: string | null) => void }) {
  const box = useRef<HTMLDialogElement>(null);
  const [list, setList] = useState<Candidate[] | null>(null);
  const [problem, setProblem] = useState("");
  useEffect(() => {
    box.current?.showModal();
    ask<Candidate[]>("candidates", { plan, seat }).then(setList, (e) => setProblem(errorsOf(e).join(" ")));
  }, [plan, seat]);
  return (
    <dialog ref={box} onClose={close} onClick={(e) => e.target === box.current && box.current?.close()}>
      <div className="row spread">
        <h2>{roleNames[seat.role]}, {seat.band ? "night" : "day"} shift, {range(plan.start, 7 * seat.week, 7 * seat.week + 6)}</h2>
        <button className="quiet" onClick={() => box.current?.close()}>Close</button>
      </div>
      <p className="soft">With the rest of the rota left as it is.</p>
      {problem && <p className="bad-text">{problem}</p>}
      {!list && !problem && <p>Checking everyone…</p>}
      <ul className="people">
        {list?.map((c) => (
          <li key={c.name}>
            <div>
              <strong>{c.name}</strong>{c.current && <em> on call now</em>}
              <small>{c.localHours}</small>
              {c.ok ? <small className="ok-text">Breaks nothing</small> : c.problems.map((p) => <small key={p} className="bad-text">{p}</small>)}
            </div>
            {!c.current && <button onClick={() => choose(c.name)}>Put on call</button>}
          </li>
        ))}
      </ul>
      {list && holder(plan.rota, seat) && <button className="quiet" onClick={() => choose(null)}>Leave the seat empty</button>}
    </dialog>
  );
}
