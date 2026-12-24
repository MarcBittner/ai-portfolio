import { Fragment, useState } from "react";
import { Num, Words } from "./RequestForm";
import { DISCIPLINES, type Coverage, type Discipline, type Evaluation, type Person, type Plan, type Skill } from "./types";
import { day, freshId, removePerson, setWeek, weekKind, type WeekKind } from "./view";

interface Props {
  plan: Plan; seen: Evaluation; coverage: Coverage | null; edit: (p: Plan) => void; toDecide: () => void;
}

const KINDS: [WeekKind, string][] = [["working", "Working"], ["oncall", "On call"], ["out", "Away"]];

export function Team({ plan, seen, coverage, edit, toDecide }: Props) {
  const [picked, setPicked] = useState<{ person: string; week: string } | null>(null);
  const result = seen.trial ?? seen.asked;
  const title = (id: string) => (id === "*coaching" ? "Coaching" : plan.items.find((i) => i.id === id)?.title ?? id);
  const name = (id: string) => plan.people.find((p) => p.id === id)?.name ?? id;
  const person = (id: string, change: (p: Person) => Person) =>
    edit({ ...plan, people: plan.people.map((p) => (p.id === id ? change(p) : p)) });
  const skill = (p: Person, d: Discipline, value: string) => person(p.id, () => {
    const skills = { ...p.skills };
    if (value) skills[d] = value as Skill;
    else delete skills[d];
    return { ...p, skills };
  });
  const weekList = Object.values(result.load)[0]?.map((w) => w.week) ?? [];
  const asked = plan.items.some((i) => i.state === "asked");
  const late = seen.verdict.tone === "no";

  return (
    <>
      <section className={`panel verdict slim ${seen.verdict.tone}`}>
        <p className="headline">{seen.verdict.headline}</p>
        {late && <button onClick={toDecide}>Go to the decision</button>}
      </section>

      <section className="panel">
        <h2>Who is full, week by week</h2>
        <p className="hint">{seen.trial ? "With the trade you are trying. " : asked ? "If you say yes as asked. " : ""}25/30 means 25 hours booked out of 30 focus hours in that week. Press a week to see what fills it or to change it.</p>
        <div className="scroll">
          <table className="load">
            <thead><tr><th>Person</th>{weekList.map((w) => <th key={w}>{day(w)}</th>)}</tr></thead>
            <tbody>
              {plan.people.map((p) => {
                const weeks = result.load[p.id] ?? [];
                const open = picked?.person === p.id ? weeks.find((w) => w.week === picked.week) : undefined;
                return (
                  <Fragment key={p.id}>
                    <tr>
                      <th scope="row">{p.name}<small>{p.role}</small></th>
                      {weeks.map((w) => {
                        const kind = weekKind(p, w.week);
                        const share = w.capacity ? w.used / w.capacity : 0;
                        const level = kind === "out" ? "away" : share >= 0.95 ? "full" : share >= 0.6 ? "busy" : share > 0 ? "some" : "free";
                        const on = open?.week === w.week;
                        return (
                          <td key={w.week}>
                            <button className={`cell ${level}`} aria-pressed={on}
                              aria-label={`${p.name}, week of ${day(w.week)}: ${kind === "out" ? "away" : `${w.used} of ${w.capacity} hours`}`}
                              onClick={() => setPicked(on ? null : { person: p.id, week: w.week })}>
                              {kind === "out" ? "away" : `${w.used}/${w.capacity}`}{kind === "oncall" && <small>on call</small>}
                            </button>
                          </td>
                        );
                      })}
                    </tr>
                    {open && (
                      <tr className="why"><td colSpan={weekList.length + 1}>
                        <div className="stay">
                          <b>{p.name}, week of {day(open.week)}</b>
                          <ul>
                            {Object.entries(open.parts).map(([id, h]) => <li key={id}>{h} h {title(id)}</li>)}
                            {!Object.keys(open.parts).length && <li>Nothing booked.</li>}
                          </ul>
                          <div className="row" role="group" aria-label="This week is">
                            {KINDS.map(([kind, label]) => (
                              <button key={kind} className={weekKind(p, open.week) === kind ? "" : "quiet"} aria-pressed={weekKind(p, open.week) === kind}
                                onClick={() => person(p.id, (x) => setWeek(x, open.week, kind))}>{label}</button>
                            ))}
                          </div>
                        </div>
                      </td></tr>
                    )}
                  </Fragment>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>

      <section className="panel">
        <h2>Who can do and approve what</h2>
        <p className="hint">Only qualified people do or approve work, and nobody approves their own. With one qualified person, a discipline can only ship if a partner does the work.</p>
        <div className="scroll">
          <table className="skills">
            <thead>
              <tr><th>Person</th><th>If away for the first two weeks{asked && ", without the ask"}</th><th>Focus h a day</th>{DISCIPLINES.map((d) => <th key={d}>{d}</th>)}<th /></tr>
            </thead>
            <tbody>
              {plan.people.map((p) => {
                const risk = coverage?.people.find((c) => c.id === p.id);
                return (
                  <tr key={p.id}>
                    <td><Words label="Name" value={p.name} onChange={(v) => person(p.id, (x) => ({ ...x, name: v }))} /></td>
                    <td className={risk?.fixed ? "bad risk" : "risk"}>
                      {risk ? (risk.breaks.length ? `Breaks ${risk.breaks.map(title).join(", ")}` : "No date breaks") : ""}
                    </td>
                    <td><Num label={`Focus hours, ${p.name}`} value={p.focus} min={0} max={10} onChange={(focus) => person(p.id, (x) => ({ ...x, focus }))} /></td>
                    {DISCIPLINES.map((d) => (
                      <td key={d}>
                        <select className={p.skills[d] ?? "none"} aria-label={`${p.name}, ${d}`} value={p.skills[d] ?? ""} onChange={(e) => skill(p, d, e.target.value)}>
                          <option value="">no</option><option value="learning">learning</option><option value="qualified">qualified</option>
                        </select>
                      </td>
                    ))}
                    <td><button className="quiet small" disabled={plan.people.length === 1} aria-label={`Remove ${p.name}`} onClick={() => edit(removePerson(plan, p.id))}>Remove</button></td>
                  </tr>
                );
              })}
            </tbody>
            <tfoot>
              <tr><th>Qualified</th><td /><td />
                {coverage?.disciplines.map((d) => <td key={d.discipline} className={d.qualified < 2 ? "bad" : ""}>{d.qualified}{d.qualified < 2 ? " (too few)" : ""}</td>)}
                <td /></tr>
            </tfoot>
          </table>
        </div>
        <button className="quiet small" disabled={plan.people.length >= 25} onClick={() => {
          const id = freshId(plan.people.map((p) => p.id), "person");
          edit({ ...plan, people: [...plan.people, { id, name: `New person ${plan.people.length + 1}`, role: "", focus: 6, skills: {}, out: [], oncall: [] }] });
        }}>Add person</button>
      </section>

      <section className="panel">
        <h2>Rules of this department</h2>
        <div className="rules">
          <label>Approval, percent of the work <Num label="Approval percent" value={plan.approval_percent} min={0} max={100} onChange={(v) => edit({ ...plan, approval_percent: v })} /></label>
          <label>Coaching to sign-off, h each <Num label="Coaching hours" value={plan.coaching_hours} min={1} max={200} onChange={(v) => edit({ ...plan, coaching_hours: v })} /></label>
          <label>Focus h a day when on call <Num label="On call focus" value={plan.oncall_focus} min={0} max={10} onChange={(v) => edit({ ...plan, oncall_focus: v })} /></label>
          <label>Partner budget, $ <Num label="Partner budget" value={plan.partner_budget} min={0} max={1000000} onChange={(v) => edit({ ...plan, partner_budget: v })} /></label>
          <label>Partner rate, $ an hour <Num label="Partner rate" value={plan.partner_rate} min={0} max={1000} onChange={(v) => edit({ ...plan, partner_rate: v })} /></label>
          <label>Partner onboarding, working days <Num label="Partner onboarding" value={plan.partner_onboarding_days} min={0} max={60} onChange={(v) => edit({ ...plan, partner_onboarding_days: v })} /></label>
        </div>
        <h3>How a ship date is worked out</h3>
        <p>Higher ranks book people first. One qualified person does the work in their free focus hours. A second qualified person
          approves it from the next working day. It ships on the working day after that, or after a freeze. A partner works 6 h a day
          once onboarded and never approves.</p>
        {plan.holidays.length > 0 && <p>Holidays, nobody works: {plan.holidays.map(day).join(", ")}.</p>}
        <h3>Release freezes</h3>
        <Freezes plan={plan} edit={edit} />
        {(plan.pairings.length > 0 || plan.partners.length > 0) && (
          <>
            <h3>Booked so far</h3>
            <ul>
              {plan.pairings.map((p, n) => (
                <li key={`c${n}`}>{name(p.mentor)} coaches {name(p.learner)} in {p.discipline}{" "}
                  <button className="quiet small" onClick={() => edit({ ...plan, pairings: plan.pairings.filter((_, k) => k !== n) })}>Cancel</button></li>
              ))}
              {plan.partners.map((p, n) => (
                <li key={`p${n}`}>Partner for {p.discipline} in {title(p.item)}{" "}
                  <button className="quiet small" onClick={() => edit({ ...plan, partners: plan.partners.filter((_, k) => k !== n) })}>Cancel</button></li>
              ))}
            </ul>
          </>
        )}
      </section>
    </>
  );
}

function Freezes({ plan, edit }: { plan: Plan; edit: (p: Plan) => void }) {
  const [draft, setDraft] = useState({ start: "", end: "", reason: "" });
  const ready = draft.start && draft.end >= draft.start && draft.reason.trim();
  return (
    <>
      <ul>
        {plan.freezes.map((f, n) => (
          <li key={n}>{day(f.start)} to {day(f.end)}, {f.reason}{" "}
            <button className="quiet small" onClick={() => edit({ ...plan, freezes: plan.freezes.filter((_, k) => k !== n) })}>Remove</button></li>
        ))}
      </ul>
      <div className="row">
        <label>From <input type="date" value={draft.start} onChange={(e) => setDraft({ ...draft, start: e.target.value })} /></label>
        <label>To <input type="date" value={draft.end} onChange={(e) => setDraft({ ...draft, end: e.target.value })} /></label>
        <label>Reason <input value={draft.reason} maxLength={80} onChange={(e) => setDraft({ ...draft, reason: e.target.value })} /></label>
        <button className="quiet" disabled={!ready || plan.freezes.length >= 20}
          onClick={() => { edit({ ...plan, freezes: [...plan.freezes, draft] }); setDraft({ start: "", end: "", reason: "" }); }}>Add freeze</button>
      </div>
    </>
  );
}
