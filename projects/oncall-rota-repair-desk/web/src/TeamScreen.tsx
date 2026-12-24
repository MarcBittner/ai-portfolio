import { useState } from "react";
import { ask } from "./api";
import { errorsOf, type DeskProps } from "./App";
import type { AppCare, Engineer, Plan } from "./types";
import { agreementSheet, days, nextSkill, num, place, removeApp, removePerson, setWeeks, skill, teamSheet } from "./view";

const zones = ["America/New_York", "America/Toronto", "America/Chicago", "America/Denver", "America/Los_Angeles", "America/Vancouver", "America/Sao_Paulo", "Europe/London", "Europe/Warsaw", "Asia/Kolkata", "Asia/Manila", "Australia/Sydney"];
const words = { fixes: "can fix", shadowing: "shadowing", from: "in training", no: "no" };

/** Sends the number when the reader leaves the field, so half-typed values are never checked. */
function Num({ value, set, label }: { value: number; set: (n: number) => Promise<boolean>; label: string }) {
  return <input key={value} type="number" min={0} step="any" aria-label={label} defaultValue={value} onKeyDown={(e) => e.key === "Enter" && e.currentTarget.blur()}
    onBlur={(e) => { const box = e.target, n = Number(box.value), back = () => { box.value = String(value); }; if (box.value !== "" && n !== value) void set(n).then((ok) => ok || back()); else back(); }} />;
}

export function TeamScreen({ plan, use }: DeskProps) {
  const person = (name: string, f: (e: Engineer) => Engineer) => use((p) => ({ ...p, team: p.team.map((e) => e.name === name ? f(e) : e) }));
  const app = (name: string, change: Partial<AppCare>) => use((p) => ({ ...p, apps: p.apps.map((a) => a.name === name ? { ...a, ...change } : a) }));
  const [added, setAdded] = useState({ name: "", zone: "America/Toronto", employment: "employee" as Engineer["employment"] });
  const add = () => {
    const contractor = added.employment === "contractor";
    void use((p) => ({
      ...p, team: [...p.team, {
        name: added.name.trim(), employment: added.employment, zone: added.zone, canFix: [], learning: [], readyFromWeek: {}, window: contractor ? "06:00-22:00" : "any",
        maxWeeks: 2, maxNightWeeks: contractor ? 0 : 1, hoursLimit: 160, supportHours: 0, projectHours: 0, standbyPerWeek: contractor ? 200 : 400,
        hourlyRate: contractor ? 45 : 75, loadBefore: 0, onCallWeekBefore: false, away: [],
      }],
    }));
    setAdded({ ...added, name: "" });
  };

  return (
    <>
      <section>
        <h2>Who can fix what</h2>
        <p>Press a skill to change it: no, shadowing, can fix. Each change is checked against the rota at once.</p>
        <div className="scroll">
          <table className="skills">
            <thead><tr><th>Engineer</th>{plan.apps.map((a) => <th key={a.name}>{a.name}</th>)}<th></th></tr></thead>
            <tbody>{plan.team.map((e) => (
              <tr key={e.name}>
                <th scope="row">{e.name}<small>{e.employment}, {place(e.zone)}</small></th>
                {plan.apps.map((a) => {
                  const s = skill(e, a.name);
                  return <td key={a.name}><button className={`skill ${s}`} aria-label={`${e.name}, ${a.name}: ${words[s]}`} onClick={() => person(e.name, (x) => nextSkill(x, a.name))}>{s === "from" ? `from week ${e.readyFromWeek[a.name]}` : words[s]}</button></td>;
                })}
                <td><button className="quiet" disabled={plan.team.length === 1} onClick={() => use((p) => removePerson(p, e.name), `${e.name} is removed from the team and the rota.`)}>Remove</button></td>
              </tr>
            ))}</tbody>
          </table>
        </div>
        <div className="fields across">
          <label>New engineer<input value={added.name} maxLength={60} onChange={(e) => setAdded({ ...added, name: e.target.value })} /></label>
          <label>Time zone<select value={added.zone} onChange={(e) => setAdded({ ...added, zone: e.target.value })}>{zones.map((z) => <option key={z}>{z}</option>)}</select></label>
          <label>Employment<select value={added.employment} onChange={(e) => setAdded({ ...added, employment: e.target.value as Engineer["employment"] })}><option>employee</option><option>contractor</option></select></label>
          <button disabled={!added.name.trim()} onClick={add}>Add engineer</button>
        </div>
      </section>

      <section>
        <h2>Contracts and hours</h2>
        <p>Hours are for the whole plan, not a week. Load before is what the person carried on call in the last eight weeks, in hours. Allowed hours are "any" or look like 06:00-22:00.</p>
        <div className="scroll">
          <table className="edit">
            <thead><tr><th>Engineer</th><th>Allowed hours, local</th><th>Weeks on call, most</th><th>Night weeks, most</th><th>Hours limit</th><th>Support hours</th><th>Lent to projects</th><th>Standby a week, $</th><th>Hourly rate, $</th><th>Load before</th><th>Leave</th></tr></thead>
            <tbody>{plan.team.map((e) => {
              const n = (label: string, key: "maxWeeks" | "maxNightWeeks" | "hoursLimit" | "supportHours" | "projectHours" | "standbyPerWeek" | "hourlyRate" | "loadBefore") =>
                <td><Num label={`${e.name}, ${label}`} value={e[key]} set={(v) => person(e.name, (x) => ({ ...x, [key]: key.startsWith("max") ? Math.round(v) : v }))} /></td>;
              return (
                <tr key={e.name}>
                  <th scope="row">{e.name}</th><td><input className="window" key={e.window} aria-label={`${e.name}, allowed hours`} defaultValue={e.window} onBlur={(v) => { const box = v.target, text = box.value.replace(/\s/g, ""), back = () => { box.value = e.window; }; if (text && text !== e.window) void person(e.name, (x) => ({ ...x, window: text })).then((ok) => ok || back()); else back(); }} /></td>
                  {n("weeks on call", "maxWeeks")}{n("night weeks", "maxNightWeeks")}{n("hours limit", "hoursLimit")}{n("support hours", "supportHours")}{n("project hours", "projectHours")}{n("standby", "standbyPerWeek")}{n("rate", "hourlyRate")}{n("load before", "loadBefore")}
                  <td>{e.away.length === 0 ? "none" : e.away.map((a, i) => (
                    <button key={i} className="quiet" title="Remove this leave" onClick={() => person(e.name, (x) => ({ ...x, away: x.away.filter((_, j) => j !== i) }))}>{days(a.from, a.to)}, remove</button>
                  ))}</td>
                </tr>
              );
            })}</tbody>
          </table>
        </div>
      </section>

      <section>
        <h2>Support agreements</h2>
        <p>At 15 minutes the primary must be able to fix it alone. At 60 minutes the backup may. Business hours are not on this rota.</p>
        <div className="scroll">
          <table className="edit">
            <thead><tr><th>Application</th><th>P1 response</th><th>Day calls a week</th><th>Night calls a week</th><th>Hours per call</th><th></th></tr></thead>
            <tbody>{plan.apps.map((a) => (
              <tr key={a.name}>
                <th scope="row">{a.name}<small>{a.client}{a.stack && `. ${a.stack}`}</small></th>
                <td><select aria-label={`${a.name}, response`} value={a.responseMinutes} onChange={(e) => app(a.name, { responseMinutes: Number(e.target.value) })}><option value={15}>24x7, 15 min</option><option value={60}>24x7, 60 min</option><option value={0}>Business hours</option></select></td>
                <td><Num label={`${a.name}, day calls`} value={a.dayCalls} set={(v) => app(a.name, { dayCalls: v })} /></td>
                <td><Num label={`${a.name}, night calls`} value={a.nightCalls} set={(v) => app(a.name, { nightCalls: v })} /></td>
                <td><Num label={`${a.name}, hours per call`} value={a.hoursPerCall} set={(v) => app(a.name, { hoursPerCall: v })} /></td>
                <td><button className="quiet" disabled={plan.apps.length === 1} onClick={() => use((p) => removeApp(p, a.name), `${a.name} is removed from the agreements.`)}>Remove</button></td>
              </tr>
            ))}</tbody>
          </table>
        </div>
      </section>

      <Terms plan={plan} use={use} />
      <Paste plan={plan} use={use} />
    </>
  );
}

function Terms({ plan, use }: Pick<DeskProps, "plan" | "use">) {
  return (
    <section>
      <h2>Plan and handover</h2>
      <div className="fields across">
        <label>Weeks<select value={plan.weeks} onChange={(e) => { const n = Number(e.target.value); void use((p) => setWeeks(p, n)); }}>{[1, 2, 3, 4, 5, 6].map((w) => <option key={w}>{w}</option>)}</select></label>
        <label>On-call budget, $<Num label="Budget" value={plan.budget} set={(budget) => use((p) => ({ ...p, budget }))} /></label>
        <label>Day shift starts at<input key={plan.handoverTime} type="time" defaultValue={plan.handoverTime} onBlur={(e) => { const t = e.target.value; if (t && t !== plan.handoverTime) void use((p) => ({ ...p, handoverTime: t })); }} /></label>
        <label>Held on the clock of
          <select value={plan.handoverZone} onChange={(e) => { const z = e.target.value; void use((p) => ({ ...p, handoverZone: z })); }}>
            {[...new Set([plan.handoverZone, plan.deskZone, ...plan.team.map((e) => e.zone)])].map((z) => <option key={z} value={z}>{place(z)}</option>)}
          </select>
        </label>
      </div>
    </section>
  );
}

function Paste({ plan, use }: { plan: Plan; use: DeskProps["use"] }) {
  const [team, setTeam] = useState(() => teamSheet(plan));
  const [agreements, setAgreements] = useState(() => agreementSheet(plan));
  const [start, setStart] = useState(plan.start);
  const [errors, setErrors] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const load = async () => {
    setBusy(true); setErrors([]);
    try {
      const next = await ask<Plan>("import", { team, agreements, start, weeks: plan.weeks, budget: plan.budget, like: plan });
      use(next, `Your team of ${num(next.team.length)} is loaded with an empty rota. Open Rota and press Find a rota that holds.`);
    } catch (e) { setErrors(errorsOf(e)); } finally { setBusy(false); }
  };
  return (
    <section>
      <h2>Load your own team</h2>
      <p>Copy the cells out of a spreadsheet, header row included, and paste them here. Tabs or commas both work. Lists inside a cell use semicolons, leave looks like 2027-03-08..2027-03-12.</p>
      <label>Team<textarea className="sheet" rows={8} wrap="off" value={team} onChange={(e) => setTeam(e.target.value)} /></label>
      <label>Agreements<textarea className="sheet" rows={6} wrap="off" value={agreements} onChange={(e) => setAgreements(e.target.value)} /></label>
      <div className="fields across">
        <label>First Monday<input type="date" value={start} onChange={(e) => setStart(e.target.value)} /></label>
        <button disabled={busy || !start} onClick={load}>{busy ? "Reading…" : "Load this team"}</button>
        <button className="quiet" onClick={() => { setTeam(teamSheet(plan)); setAgreements(agreementSheet(plan)); setStart(plan.start); setErrors([]); }}>Fill with the present team</button>
      </div>
      {errors.length > 0 && <ul className="bad-text" role="alert">{errors.map((e) => <li key={e}>{e}</li>)}</ul>}
    </section>
  );
}
