import { clientNote, count, decide, hours, laneName, laneReason, money, percent, slowerApproval, unit } from "./advice";
import { addDays, addWorkdays, daysBetween, showDate } from "./dates";
import { costPer, daysLeft, MIN_WEEKLY_ACTIONS, options, proven } from "./engine";
import { CopyButton, DateField, NumberField } from "./Fields";
import type { Campaign, Lane, Option, Portfolio } from "./types";

interface Props {
  c: Campaign; o: Option; p: Portfolio; pin: string | undefined; changed: number; edited: boolean;
  edit: (change: Partial<Campaign>) => void; setPin: (key: string | null) => void;
}

function Timeline({ c, o, p }: { c: Campaign; o: Option; p: Portfolio }) {
  const total = daysLeft(c, p.callDate);
  const at = (iso: string) => `${Math.min(100, Math.max(0, (daysBetween(p.callDate, iso) / Math.max(1, total)) * 100))}%`;
  const approved = addWorkdays(p.callDate, c.approvalDays);
  return (
    <div className="scroll">
      <table className="lanes stack">
        <thead><tr><th>Lane</th><th className="time"><span>{showDate(p.callDate)}</span><span>{showDate(c.release)}</span></th><th>Decide by</th><th>This week</th></tr></thead>
        <tbody>
          {c.lanes.map((l) => {
            const why = laneReason(c, l.id, p, o);
            const open = why.liveDays >= p.rules.minLiveDays;
            return (
              <tr key={l.id} className={why.code}>
                <th scope="row">{laneName(l)}{l.mustKeep && <small>must stay</small>}</th>
                <td className="time" data-label={`${showDate(p.callDate)} to ${showDate(c.release)}`}>
                  {l.work === "Community" ? <div className="track plain"><i className="live" style={{ left: 0, right: 0 }} /></div> : (
                    <div className={`track ${open ? "" : "shut"}`} role="img" aria-label={`Approval until ${showDate(approved)}, live ${showDate(why.live)}`}>
                      <i className="wait" style={{ left: 0, width: at(approved) }} />
                      <i className="make" style={{ left: at(approved), right: `calc(100% - ${at(why.live)})` }} />
                      <i className="live" style={{ left: at(why.live), right: 0 }} />
                      {why.lastDay >= p.callDate && <b style={{ left: at(why.lastDay) }} />}
                    </div>
                  )}
                </td>
                <td className="nowrap" data-label="Decide by">{l.work === "Community" ? "any day" : why.lastDay < p.callDate ? "passed" : showDate(why.lastDay)}</td>
                <td data-label="This week">{why.text}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
      <p className="key"><i className="wait" /> client approves <i className="make" /> team makes it <i className="live" /> live <b /> last day to decide</p>
    </div>
  );
}

function Choices({ c, o, p, pin, setPin }: Pick<Props, "c" | "o" | "p" | "pin" | "setPin">) {
  const all = options(c, p.rules, p.callDate).sort((a, b) => b.score - a.score);
  const shown = all.filter((x, i) => i < 5 || x.key === "hold" || x.key === o.key || x.key === pin);
  const row = (key: string | null, text: string, x?: Option) => (
    <label key={key ?? "auto"} className={(pin ?? null) === key ? "on" : ""}>
      <input type="radio" name="choice" checked={(pin ?? null) === key} onChange={() => setPin(key)} />
      <span>{text}</span>
      {x && <span className="facts">{x.setupHours - x.freedHours < 0 ? `frees ${hours(x.freedHours - x.setupHours)}` : `takes ${hours(x.setupHours - x.freedHours)}`} · lands at {percent(x.after, c.target)}% · closes {money(x.value)}</span>}
    </label>
  );
  return (
    <fieldset className="choices">
      <legend>Overrule the sheet</legend>
      {row(null, "Let the sheet decide")}
      {shown.map((x) => row(x.key, x.key === "hold" ? "Change nothing" : decide(c, x, p).text.replace(/ Frees .*/, ""), x))}
    </fieldset>
  );
}

const laneFields: [keyof Lane & ("weeklySpend" | "weeklyActions" | "moneyOpen" | "moneyBooked" | "weeklyCeiling" | "weeklyHours"), string][] = [
  ["weeklySpend", "Spend a week"], ["weeklyActions", "Results a week"], ["moneyOpen", "Money left"], ["moneyBooked", "Already booked"], ["weeklyCeiling", "Most it can take a week"], ["weeklyHours", "Hours a week"],
];

export function Detail({ c, o, p, pin, changed, edited, edit, setPin }: Props) {
  const d = decide(c, o, p);
  const slower = slowerApproval(c, p.rules, p.callDate);
  const note = clientNote(c, o, p);
  const editLane = (id: string, change: Partial<Lane>) => edit({ lanes: c.lanes.map((l) => (l.id === id ? { ...l, ...change } : l)) });
  return (
    <section className="detail" id="detail" aria-labelledby="detail-name">
      <header>
        <div>
          <p className="eyebrow">{c.client} · {c.team} · {daysLeft(c, p.callDate)} days to {showDate(c.release)}</p>
          <h2 id="detail-name">{c.name}</h2>
          <p className="call">{d.text}</p>
        </div>
        <p className="land"><strong>{percent(o.forecast, c.target)}%{o.after !== o.forecast && <> → {percent(o.after, c.target)}%</>}</strong>{count(o.after)} of {count(c.target)} {c.goal}</p>
      </header>

      <h3>What can still be live in time</h3>
      <p className="hint">A lane is one platform and one kind of work.</p>
      <Timeline c={c} o={o} p={p} />

      <div className="two">
        <div>
          <h3>If the week goes differently</h3>
          <div className="buttons">
            <button onClick={() => edit({ approvalDays: Math.min(60, c.approvalDays + 3) })}>Client needs 3 more days to approve</button>
            <button onClick={() => edit({ release: addDays(c.release, -7) })}>Date moves up a week</button>
          </div>
          {changed > 0 && <p className="notice" role="status">That changes {changed} {changed === 1 ? "decision" : "decisions"} in the approved plan. <a href="#changes">See what changed</a></p>}
          {changed === 0 && edited && <p className="notice" role="status">The approved plan still holds with these numbers.</p>}
          <div className="fields">
            <DateField label="Release date" value={c.release} onChange={(release) => edit({ release })} />
            <NumberField label="Client approval" unit="working days" value={c.approvalDays} max={60} whole onChange={(approvalDays) => edit({ approvalDays })} />
            <NumberField label="Target" value={c.target} min={1} onChange={(target) => edit({ target })} />
            <NumberField label="Reached so far" value={c.toDate} onChange={(toDate) => edit({ toDate })} />
            <NumberField label="Annual fee" unit="$" value={c.annualFee} onChange={(annualFee) => edit({ annualFee })} />
            <NumberField label="Late lift" unit="× unpaid pace" value={c.lateLift} max={10} onChange={(lateLift) => edit({ lateLift })} />
          </div>
          <p className="hint">
            {slower[0].after < 100 && slower[0].after - slower[3].after >= 0.5
              ? <>Best possible finish if approval takes longer: {slower.map((s) => `${s.extra ? `+${s.extra} ${s.extra > 1 ? "days" : "day"}` : "as now"} ${Math.round(s.after)}%`).join(", ")}.</>
              : "Up to three more approval days would not change the best possible finish."} Late lift: how many times faster unpaid results come in from now to the date.
          </p>
        </div>
        <Choices c={c} o={o} p={p} pin={pin} setPin={setPin} />
      </div>

      <h3>The numbers behind it</h3>
      <div className="scroll">
        <table className="numbers stack">
          <thead><tr><th>Lane</th><th>Cost per result</th>{laneFields.map(([k, label]) => <th key={k}>{label}</th>)}</tr></thead>
          <tbody>
            {c.lanes.map((l) => (
              <tr key={l.id}>
                <th scope="row">{laneName(l)}</th>
                <td data-label="Cost per result">{l.work === "Community" ? "unpaid" : unit(costPer(c, l))}{l.work !== "Community" && !proven(l) && <small>under {MIN_WEEKLY_ACTIONS} results a week</small>}</td>
                {laneFields.map(([k, label]) => {
                  const applies = l.work === "Community" ? k === "weeklyActions" || k === "weeklyHours" : k !== "weeklyHours";
                  const min = k === "weeklySpend" && l.moneyOpen + l.moneyBooked > 0 ? 1 : 0;
                  return <td key={k} data-label={label} className={applies ? "" : "blank"}>{applies ? <NumberField bare label={`${laneName(l)}: ${label}`} value={l[k]} min={min} max={(k === "moneyOpen" || k === "moneyBooked") && !l.weeklySpend ? 0 : 1e9} onChange={(n) => editLane(l.id, { [k]: n })} /> : ""}</td>;
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="notehead"><h3>Note to the client</h3><CopyButton text={note} label="Copy note" /></div>
      <pre className="note">{note}</pre>
    </section>
  );
}
