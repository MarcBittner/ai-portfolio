import { useEffect, useState } from "react";
import Board from "./Board";
import type { Move, Option, Plan, Review } from "./types";
import { axis, day, days, percent, record } from "./view";

type Props = { plan: Plan; review: Review; busy: boolean; news: string; onChange: (m: Move[]) => void; onPick: (id: string) => void };

const State = ({ holds }: { holds: boolean }) => <span className={holds ? "state ok" : "state bad"}>{holds ? "✓ Holds" : "✕ At risk"}</span>;

export default function Monday({ plan, review, busy, news, onChange, onPick }: Props) {
  const me = review.promises.find((p) => p.id === review.promise)!;
  const weak = review.promises.filter((p) => !p.holds).length;
  const at = axis(review, plan.today);
  const made = plan.decisions;
  return (
    <>
      <h1>Which promised date breaks first, and what do you change this Monday?</h1>
      <p className="lead">
        For the manager of a small risk monitoring squad. The plan starts on {day(plan.today)}. {weak === 0
          ? `All ${review.promises.length} promised dates hold.`
          : `${weak} of ${review.promises.length} promised dates ${weak === 1 ? "is" : "are"} at risk.`}
        {" "}The plan is played forward {review.basis.runs} times. A date holds when at least {plan.hold_at} of 100 runs finish in time.
      </p>
      {!me.holds && <p className="jump"><button className="main" onClick={() => document.getElementById("advice")?.scrollIntoView({ behavior: "smooth" })}>See what to change</button></p>}
      {news && <p className="news" id="news" role="status">{news}</p>}

      <section id="promises">
        <h2>Promised dates</h2>
        {review.promises.map((p) => (
          <button key={p.id} className={p.id === review.promise ? "promise on" : "promise"} aria-pressed={p.id === review.promise} disabled={busy} onClick={() => onPick(p.id)}>
            <span className="chance"><b>{percent(p.chance)}</b><State holds={p.holds} /></span>
            <span className="what"><b>{p.name}</b><small>Promised to {p.to} for <b>{day(p.due)}</b>. {p.safe_date && p.safe_date > p.due ? <>First date that holds: <b>{day(p.safe_date)}</b></> : <>Likely done by {day(p.safe_date)}</>}</small></span>
            <span className="strip" title={`Most runs finish between ${day(p.early)} and ${day(p.late)}`}>
              <i className="range" style={{ left: `${at(p.early)}%`, width: `${Math.max(1.5, at(p.late) - at(p.early))}%` }} />
              <i className="mark" style={{ left: `${at(p.due)}%` }} />
            </span>
          </button>
        ))}
        <p className="key"><span><i className="k range" /> where 80 of 100 runs finish</span> <span><i className="k mark" /> promised date</span> <span>Press a promise to see its advice.</span></p>
      </section>

      <div className="two">
        <section id="advice" className={me.holds ? "advice good" : "advice"}>
          <h2>{me.holds ? "This date holds" : review.recommended?.moves[0].kind === "date" ? "No change inside the squad saves this date" : "Change this"}</h2>
          <Advice plan={plan} review={review} busy={busy} onChange={onChange} />
        </section>
        <section>
          <h2>{me.holds ? "What would make it safer" : "What holds it back"}</h2>
          <p className="hint">One burden taken away at a time. Now: {percent(review.chance)}.</p>
          <ul className="causes">
            {review.causes.map((c) => (
              <li key={c.kind + c.en}>
                <b>{c.en}</b>
                <span className="track"><i style={{ width: `${c.chance}%` }} /><em style={{ left: `${plan.hold_at}%` }} /></span>
                <small>{c.if}: {percent(c.chance)}{c.gain < 3 && ", so this is not the problem"}</small>
              </li>
            ))}
          </ul>
          {review.causes.length === 0 && <p>Nothing stands out.</p>}
        </section>
      </div>

      {review.handovers.length > 0 && (
        <section>
          <h2>What you wait for from other teams</h2>
          <div className="scroll"><table className="cards">
            <thead><tr><th>Handover</th><th>Promised for</th><th>Needed by</th><th>Their record</th><th>Chance it comes in time</th></tr></thead>
            <tbody>{review.handovers.map((h) => (
              <tr key={h.id}>
                <td className="first"><b>{h.team}</b><br />{h.what}</td>
                <td data-label="Promised for">{day(h.due)}</td>
                <td data-label="Needed by">{h.needed_by ? <><b>{day(h.needed_by)}</b><br /><small>{h.spare_days! < 0 ? `${days(-h.spare_days!)} before their date` : h.spare_days === 0 ? "no day to spare" : `${days(h.spare_days!)} to spare`}</small></> : "Even today would not be enough"}</td>
                <td data-label="Their record">{record(h.record, h.record_source)}</td>
                <td data-label="Chance it comes in time">{h.needed_by ? percent(h.in_time) : "–"}</td>
              </tr>
            ))}</tbody>
          </table></div>
          <p className="hint">"Needed by" is the last working day it may come with the promise still holding. Give that day to the other team, not your own deadline.</p>
        </section>
      )}

      <section>
        <h2>Something changed this week?</h2>
        <Events plan={plan} review={review} busy={busy} onChange={onChange} />
      </section>

      <section>
        <h2>Changes compared for {me.name}</h2>
        {review.options.length === 0 ? <p>No single change makes a difference here.</p> : (
          <div className="scroll"><table className="cards">
            <thead><tr><th>Change</th>{review.promises.map((p) => <th key={p.id}>{p.name}</th>)}<th>Result</th><th /></tr></thead>
            <tbody>{review.options.map((o) => (
              <tr key={JSON.stringify(o.moves)}>
                <td className="first">{o.steps_en.join(", and ")}<br /><small>{o.price_words}</small></td>
                {review.promises.map((p) => <td key={p.id} className="num" data-label={p.name}>{percent(p.chance)} → <b>{percent(o.chances[p.id])}</b></td>)}
                <td data-label="Result"><Verdict o={o} /></td>
                <td className="nowrap"><button disabled={busy} onClick={() => onChange(o.moves)}>Use this</button></td>
              </tr>
            ))}</tbody>
          </table></div>
        )}
        <p className="hint">Overtime, cancelled leave and extra people are never tried. {review.tried} single changes were tried. Those that win less than 3 points and no day are left out, and at most 12 are shown.</p>
      </section>

      <section>
        <h2>The plan, when things go as they usually do</h2>
        <Board review={review} plan={plan} />
      </section>

      <div className="two">
        <section>
          <h2>The squad</h2>
          <div className="scroll"><table>
            <thead><tr><th>Person</th><th>Days of work</th><th>Knows</th></tr></thead>
            <tbody>{review.people.map((p) => (
              <tr key={p.name}><td><b>{p.name}</b></td>
                <td>{p.need} of {p.has} free days{p.until && <><br /><small>until {day(p.until)}</small></>}{p.need > p.has && <><br /><b className="badtext">✕ More than fits</b></>}</td>
                <td>{p.knows.join(", ") || "none of the areas"}{p.only_one_for.length > 0 && <><br /><small className="badtext">The only one who knows {p.only_one_for.join(", ")}</small></>}</td></tr>
            ))}</tbody>
          </table></div>
          <p className="hint">Free days leave out days away and the part that support duty takes.</p>
        </section>
        <section>
          <h2>Note for the stakeholder</h2>
          <p className="hint">To: {me.to}</p>
          <Note note={review.note} />
        </section>
      </div>

      <section>
        <h2>Changes so far</h2>
        {made.length === 0 ? <p>None yet.</p> : <ol>{made.map((d, i) => <li key={i}>{d.event ? "Happened: " : "Decided: "}{d.en}</li>)}</ol>}
      </section>

      <p className="hint basis">
        {review.basis.source === "own"
          ? `How sure is this? The plan is played ${review.basis.runs} times. Each time the work overruns like one of the ${review.basis.finished} items the squad finished: the middle one took ${review.basis.middle} times its estimate, the worst ${review.basis.worst} times.`
          : `How sure is this? The plan is played ${review.basis.runs} times. The squad has ${review.basis.finished} finished items, fewer than 8, so a stated default is used: from 0.8 to ${review.basis.worst} times the estimate.`}
        {" "}Differences below 3 points are noise.
      </p>
    </>
  );
}

function Verdict({ o }: { o: Option }) {
  if (o.verdict === "breaks") return <b className="badtext">✕ Costs you: {o.breaks.join(", ")}</b>;
  if (o.verdict === "holds") return <b className="oktext">✓ Holds</b>;
  return <span>Not enough alone{o.days_earlier > 0 && `, ${days(o.days_earlier)} earlier`}</span>;
}

function Advice({ plan, review, busy, onChange }: Omit<Props, "news" | "onPick">) {
  const me = review.promises.find((p) => p.id === review.promise)!;
  const r = review.recommended;
  if (me.holds) {
    const first = [...review.handovers].filter((h) => h.needed_by).sort((a, b) => a.needed_by!.localeCompare(b.needed_by!))[0];
    return (
      <>
        <p>{me.name} has a chance of <b>{percent(me.chance)}</b> for {day(me.due)}. Nothing needs to change today.</p>
        {first ? <p>Watch one thing: {first.team} has to hand over by <b>{day(first.needed_by)}</b>. Later than that, this date no longer holds.</p> : <p>No open handover from another team decides this date.</p>}
        {first && <p>Does the plan survive bad news? Report a delay under "Something changed this week?".</p>}
      </>
    );
  }
  if (!r) return <p>Nothing that was tried helps, and no date within the next 180 working days holds. The work is too large for this squad: take work out of the plan.</p>;
  const date = r.moves[0].kind === "date";
  const tempting = review.options.find((o) => o.verdict === "breaks" && o.chances[review.promise] >= plan.hold_at);
  return (
    <>
      <p className="move">{r.steps_en.map((s) => <span key={s}>{s}</span>)}</p>
      {review.why.map((w) => <p key={w}>{w}</p>)}
      <ul className="effect">{review.promises.map((p) => (
        <li key={p.id}><b>{percent(p.chance)} → {percent(r.chances[p.id])}</b> {p.name}</li>
      ))}</ul>
      {!date && review.decide_by && <p className="by">Decide by <b>{day(review.decide_by)}</b>. {r.moves.some((m) => m.kind === "support" && m.monday === review.decide_by) ? "That support week starts then." : "Later than that, this change is no longer enough."}</p>}
      {tempting && <p>Why not "{tempting.steps_en[0]}"? It would cost you: {tempting.breaks.join(", ")}.</p>}
      <button className="main" disabled={busy} onClick={() => onChange(r.moves)}>{date ? "Move the date" : "Make this change"}</button>
      {!date && me.safe_date && <p className="hint">Or keep the plan and promise {day(me.safe_date)} instead.</p>}
    </>
  );
}

function Events({ plan, review, busy, onChange }: Omit<Props, "news" | "onPick">) {
  const open = plan.handovers.filter((h) => !h.arrived && plan.items.some((i) => i.handover === h.id));
  const [hand, setHand] = useState("");
  const [person, setPerson] = useState("");
  const [item, setItem] = useState("");
  const [late, setLate] = useState("5");
  const [out, setOut] = useState("5");
  const [more, setMore] = useState("3");
  const handId = open.some((h) => h.id === hand) ? hand : open[0]?.id;
  const who = plan.people.some((p) => p.name === person) ? person : plan.people[0].name;
  const mine = plan.items.filter((i) => i.promise === review.promise);
  const itemId = plan.items.some((i) => i.id === item) ? item : mine[0].id;
  const ok = (n: string) => /^\d+$/.test(n) && +n >= 1 && +n <= 60;
  const Days = ({ value, set, label }: { value: string; set: (v: string) => void; label: string }) => (
    <label>{label}<input inputMode="numeric" value={value} onChange={(e) => set(e.target.value)} aria-invalid={!ok(value)} /></label>
  );
  return (
    <div className="events">
      {open.length > 0 && <div>
        <label>Handover<select value={handId} onChange={(e) => setHand(e.target.value)}>{open.map((h) => <option key={h.id} value={h.id}>{h.team}: {h.what}</option>)}</select></label>
        {Days({ value: late, set: setLate, label: "Working days later" })}
        <button disabled={busy || !ok(late)} onClick={() => onChange([{ kind: "slip", handover: handId, days: +late }])}>Report the delay</button>
        <button disabled={busy} onClick={() => onChange([{ kind: "arrived", handover: handId }])}>It has arrived</button>
      </div>}
      <div>
        <label>Person<select value={who} onChange={(e) => setPerson(e.target.value)}>{plan.people.map((p) => <option key={p.name}>{p.name}</option>)}</select></label>
        {Days({ value: out, set: setOut, label: "Working days out, from today" })}
        <button disabled={busy || !ok(out)} onClick={() => onChange([{ kind: "away", person: who, days: +out }])}>Take them out</button>
      </div>
      <div>
        <label>Work item<select value={itemId} onChange={(e) => setItem(e.target.value)}>{plan.items.map((i) => <option key={i.id} value={i.id}>{i.title}</option>)}</select></label>
        {Days({ value: more, set: setMore, label: "Days bigger than thought" })}
        <button disabled={busy || !ok(more)} onClick={() => onChange([{ kind: "grow", item: itemId, days: +more }])}>Add the days</button>
      </div>
      {![late, out, more].every(ok) && <p className="badtext">Days must be a whole number from 1 to 60.</p>}
    </div>
  );
}

function Note({ note }: { note: Review["note"] }) {
  const [lang, setLang] = useState<"en" | "fr">("en");
  const [said, setSaid] = useState("");
  useEffect(() => setSaid(""), [note, lang]);
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(note[lang]);
      setSaid("Copied.");
    } catch {
      setSaid("This browser does not allow copying. Select the text instead.");
    }
  };
  return (
    <>
      <p className="row">
        <button aria-pressed={lang === "en"} className={lang === "en" ? "on" : ""} onClick={() => setLang("en")}>English</button>
        <button aria-pressed={lang === "fr"} className={lang === "fr" ? "on" : ""} onClick={() => setLang("fr")}>Français</button>
        <button onClick={copy}>Copy the note</button> <span role="status">{said}</span>
      </p>
      <pre lang={lang}>{note[lang]}</pre>
      <p className="hint">Written from the forecast by fixed sentences, without a language model. Titles stay in the language of your plan.</p>
    </>
  );
}
