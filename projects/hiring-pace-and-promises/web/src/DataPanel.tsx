import { useEffect, useState } from "react";
import { LIMITS, readPlan, writePlan, type Tables } from "./engine/csv";
import { DEFAULT_RULES, LAST_START, buddyFits, type Level, type Plan, type Rules, type Start } from "./engine/model";
import { PLACES, addWeeks, parseDate, weekOf } from "./engine/time";
import { RULE_FIELDS } from "./store";

type Change = (next: Plan, text: string) => void;
const TABS = ["Planned starts", "Rules", "Paste your own"] as const;

export function DataPanel({ plan, change }: { plan: Plan; change: Change }) {
  const [tab, setTab] = useState<(typeof TABS)[number]>("Planned starts");
  return (
    <section className="panel">
      <h2>Your data and rules</h2>
      <div className="tabs" role="group" aria-label="Data">
        {TABS.map((t) => (
          <button key={t} aria-pressed={t === tab} className={t === tab ? "on" : ""} onClick={() => setTab(t)}>{t}</button>
        ))}
      </div>
      {tab === "Planned starts" && <Starts plan={plan} change={change} />}
      {tab === "Rules" && <RuleForm plan={plan} change={change} />}
      {tab === "Paste your own" && <Paste plan={plan} change={change} />}
    </section>
  );
}

function Starts({ plan, change }: { plan: Plan; change: Change }) {
  const [error, setError] = useState("");
  const set = (s: Start, part: Partial<Start>, text: string) => {
    setError("");
    change({ ...plan, starts: plan.starts.map((x) => (x.id === s.id ? { ...x, ...part } : x)) }, `${s.id}: ${text}.`);
  };
  const setDate = (s: Start, value: string) => {
    const date = parseDate(value);
    const week = date === null ? -1 : weekOf(plan.monday, date);
    if (week === s.week) return;
    if (week < 0 || week > LAST_START) setError(`${s.id}: the start has to be from ${plan.monday} to ${addWeeks(plan.monday, LAST_START)}. It stays as it was.`);
    else set(s, { week }, `planned for the week of ${addWeeks(plan.monday, week)}`);
  };
  return (
    <>
      <p>Change a start and the three choices are worked out again. A date is moved to the Monday of its week.</p>
      {error && <p className="bad" role="alert">{error}</p>}
      <div className="scroll tall" tabIndex={0} role="region" aria-label="Planned starts">
        <table>
          <thead>
            <tr><th>Seat</th><th>Team</th><th>Role</th><th>Level</th><th>Place</th><th>Planned start</th><th>Cleared</th><th>Signed</th></tr>
          </thead>
          <tbody>
            {plan.starts.map((s) => (
              <tr key={s.id}>
                <td>{s.id}</td>
                <td>{s.team}</td>
                <td>{s.role}</td>
                <td>
                  <select aria-label={`Level of ${s.id}`} value={s.level} onChange={(e) => set(s, { level: e.target.value as Level }, `level is ${e.target.value}`)}>
                    {["senior", "mid", "junior"].map((x) => <option key={x}>{x}</option>)}
                  </select>
                </td>
                <td>
                  <select aria-label={`Place of ${s.id}`} value={s.place} onChange={(e) => set(s, { place: e.target.value }, `place is ${e.target.value}`)}>
                    {Object.keys(PLACES).map((x) => <option key={x}>{x}</option>)}
                  </select>
                </td>
                <td>
                  <DateBox label={`Planned start of ${s.id}`} value={addWeeks(plan.monday, s.week)} done={(v) => setDate(s, v)} />
                </td>
                <td><input type="checkbox" aria-label={`${s.id} is cleared`} checked={s.cleared} onChange={(e) => set(s, { cleared: e.target.checked }, e.target.checked ? "cleared" : "not cleared")} /></td>
                <td><input type="checkbox" aria-label={`${s.id} is signed`} checked={s.signed} onChange={(e) => set(s, { signed: e.target.checked }, e.target.checked ? "the offer is signed" : "the offer is not signed")} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}

/** Reports the date when the visitor leaves the field, because each keystroke in a date field is a date of its own. */
function DateBox({ label, value, done }: { label: string; value: string; done: (v: string) => void }) {
  const [text, setText] = useState(value);
  useEffect(() => setText(value), [value]);
  return (
    <input
      type="date" aria-label={label} value={text} onChange={(e) => setText(e.target.value)}
      onBlur={() => (done(text), setText(value))} onKeyDown={(e) => e.key === "Enter" && e.currentTarget.blur()}
    />
  );
}

function RuleForm({ plan, change }: { plan: Plan; change: Change }) {
  const asText = (r: Rules) => Object.fromEntries(RULE_FIELDS.map((f) => [f.key, String(r[f.key])])) as Record<keyof Rules, string>;
  const [text, setText] = useState(asText(plan.rules));
  useEffect(() => setText(asText(plan.rules)), [plan.rules]);
  const wrong = RULE_FIELDS.filter((f) => text[f.key].trim() === "" || !(Number(text[f.key]) >= f.min && Number(text[f.key]) <= f.max) || (f.step === 1 && !Number.isInteger(Number(text[f.key]))));
  const tooMuch = !wrong.length && !buddyFits({ perBuddy: Number(text.perBuddy), buddyShare: Number(text.buddyShare) });
  const same = RULE_FIELDS.every((f) => Number(text[f.key]) === plan.rules[f.key]);
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        if (!wrong.length && !tooMuch && !same) change({ ...plan, rules: Object.fromEntries(RULE_FIELDS.map((f) => [f.key, Number(text[f.key])])) as unknown as Rules }, "The rules have changed.");
      }}
    >
      <p>These are starting guesses, not measurements. Put in what your own last hires took.</p>
      <div className="rules">
        {RULE_FIELDS.map((f) => (
          <label key={f.key}>
            <span>{f.label}</span>
            <input type="number" min={f.min} max={f.max} step={f.step} value={text[f.key]} onChange={(e) => setText({ ...text, [f.key]: e.target.value })} />
          </label>
        ))}
      </div>
      {wrong.map((f) => <p className="bad" role="alert" key={f.key}>{f.label}: a {f.step === 1 ? "whole " : ""}number from {f.min} to {f.max}.</p>)}
      {tooMuch && <p className="bad" role="alert">That many new people would take more than a buddy's whole week. Lower the number of people or the part of the week.</p>}
      <button disabled={wrong.length > 0 || tooMuch || same}>Use these rules</button>{" "}
      <button type="button" onClick={() => setText(asText(DEFAULT_RULES))}>Fill in the first guesses</button>
    </form>
  );
}

const BOXES: { key: keyof Tables; label: string; help: string }[] = [
  { key: "teams", label: "Teams", help: "Upkeep is the engineer-weeks a week that on-call and maintenance take." },
  { key: "people", label: "People today", help: "Role is engineer or manager. Leave last_day empty for people who stay." },
  { key: "starts", label: "Planned starts", help: "Signed is yes when the offer is signed and the date cannot move." },
  { key: "dates", label: "Promised dates", help: "Engineer_weeks is the work still to do. Held is yes when the date must not slip." },
];

function Paste({ plan, change }: { plan: Plan; change: Change }) {
  const [tables, setTables] = useState(() => writePlan(plan));
  const [monday, setMonday] = useState(plan.monday);
  const [target, setTarget] = useState(addWeeks(plan.monday, plan.targetWeek));
  const [errors, setErrors] = useState<string[]>([]);
  useEffect(() => {
    setTables(writePlan(plan));
    setMonday(plan.monday);
    setTarget(addWeeks(plan.monday, plan.targetWeek));
    setErrors([]);
  }, [plan]);
  const use = () => {
    const date = parseDate(target);
    const week = date === null || parseDate(monday) === null ? 0 : weekOf(monday, date);
    if (week < 12 || week > LAST_START) return setErrors([`“Date to count the people” has to be 12 to ${LAST_START} weeks after the plan's Monday.`]);
    const { plan: next, errors: found } = readPlan(tables, monday, week, plan.rules);
    if (!next) return setErrors(found);
    setErrors([]);
    change(next, "Your own data is in use.");
  };
  return (
    <>
      <p>
        Rows from a spreadsheet or CSV text, with the column names in the first line. Nothing is sent: the planner runs in this browser. Places can be{" "}
        {Object.keys(PLACES).join(", ")}. At most {LIMITS.teams} teams and {LIMITS.starts} starts.
      </p>
      <div className="rules">
        <label><span>Plan begins on Monday</span><input type="date" value={monday} onChange={(e) => setMonday(e.target.value)} /></label>
        <label><span>Date to count the people</span><input type="date" value={target} onChange={(e) => setTarget(e.target.value)} /></label>
      </div>
      {BOXES.map((b) => (
        <label className="paste" key={b.key}>
          <b>{b.label}</b> <span>{b.help}</span>
          <textarea rows={6} spellCheck={false} wrap="off" value={tables[b.key]} onChange={(e) => setTables({ ...tables, [b.key]: e.target.value })} />
        </label>
      ))}
      {errors.length > 0 && (
        <div className="bad" role="alert">
          <p>{errors.length === 1 ? "One thing to correct. The plan on the page has not changed." : `${errors.length} things to correct. The plan on the page has not changed.`}</p>
          <ul>{errors.slice(0, 12).map((e, i) => <li key={i}>{e}</li>)}</ul>
          {errors.length > 12 && <p>And {errors.length - 12} more.</p>}
        </div>
      )}
      <button onClick={use}>Use this data</button>
    </>
  );
}
