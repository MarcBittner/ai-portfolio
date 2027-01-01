import { useEffect, useState, type ReactNode } from "react";
import type { Plan } from "./types";
import { awayRows, list, newId, removeHandover, removeItem, renamePerson, withAway } from "./view";

type Props = { plan: Plan; busy: boolean; onUnsaved: (yes: boolean) => void; onSave: (p: Plan) => void };

function Num({ value, set, label }: { value: number; set: (n: number) => void; label: string }) {
  const [text, setText] = useState(String(value));
  useEffect(() => setText((t) => (Number(t.replace(",", ".")) === value ? t : String(value))), [value]);
  return <input className="n" inputMode="decimal" aria-label={label} value={text} onChange={(e) => {
    setText(e.target.value);
    const n = Number(e.target.value.replace(",", "."));
    if (e.target.value.trim() && Number.isFinite(n)) set(n);
  }} onBlur={() => setText(String(value))} />;
}

/** Keeps the comma the reader is typing; only the finished names reach the plan. */
function Names({ value, set, label }: { value: string[]; set: (v: string[]) => void; label: string }) {
  const [text, setText] = useState(value.join(", "));
  useEffect(() => setText((t) => (list(t).join() === value.join() ? t : value.join(", "))), [value.join()]);
  return <input aria-label={label} value={text} onChange={(e) => { setText(e.target.value); set(list(e.target.value)); }} />;
}

const Pick = ({ value, set, label, options }: { value: string; set: (v: string) => void; label: string; options: [string, string][] }) => (
  <select aria-label={label} value={value} onChange={(e) => set(e.target.value)}>
    {!options.some(([v]) => v === value) && <option value={value}>{value || "choose"}</option>}
    {options.map(([v, t]) => <option key={v} value={v}>{t}</option>)}
  </select>
);

const Table = ({ title, hint, head, children, add, addLabel }: { title: string; hint?: string; head: string[]; children: ReactNode; add: () => void; addLabel: string }) => (
  <section>
    <h2>{title}</h2>
    {hint && <p className="hint">{hint}</p>}
    <div className="scroll"><table className="edit"><thead><tr>{head.map((h) => <th key={h}>{h}</th>)}<th /></tr></thead><tbody>{children}</tbody></table></div>
    <button type="button" onClick={add}>{addLabel}</button>
  </section>
);

export default function Editor({ plan, busy, onUnsaved, onSave }: Props) {
  const [p, setP] = useState(plan);
  useEffect(() => setP(plan), [plan]);
  useEffect(() => onUnsaved(p !== plan), [p, plan]);
  const names: [string, string][] = p.people.map((x) => [x.name, x.name]);
  const promises: [string, string][] = p.promises.map((x) => [x.id, x.name]);
  const put = <K extends "promises" | "items" | "handovers" | "support" | "history" | "past_handovers" | "people">(key: K, i: number, more: Partial<Plan[K][number]>) =>
    setP({ ...p, [key]: (p[key] as Plan[K][number][]).map((x, n) => (n === i ? { ...x, ...more } : x)) });
  const drop = (key: "promises" | "support" | "history" | "past_handovers" | "people", i: number) => setP({ ...p, [key]: (p[key] as unknown[]).filter((_, n) => n !== i) });
  const swap = (i: number, j: number) => {
    const items = [...p.items];
    [items[i], items[j]] = [items[j], items[i]];
    setP({ ...p, items });
  };
  const gone = (label: string, f: () => void) => <td><button type="button" aria-label={`Remove ${label}`} onClick={f}>Remove</button></td>;
  const text = (label: string, value: string, set: (v: string) => void) => <input aria-label={label} value={value} onChange={(e) => set(e.target.value)} />;
  const date = (label: string, value: string, set: (v: string) => void) => <input type="date" aria-label={label} value={value} onChange={(e) => set(e.target.value)} />;
  const away = awayRows(p);
  const first = p.people[0]?.name ?? "", second = p.people[1]?.name ?? "";
  const bar = (
    <p className="row">
      <button className="main" disabled={busy} onClick={() => onSave(p)}>Save and forecast again</button>
      <button disabled={busy || p === plan} onClick={() => setP(plan)}>Discard my edits</button>
      {p !== plan && <span>Not saved yet.</span>}
    </p>
  );
  return (
    <>
      <h1>Edit the plan</h1>
      <p className="lead">Each Monday: set the days left, remove what is done, and change what you learned. Then forecast again.</p>
      {bar}
      <section>
        <h2>Rules</h2>
        <div className="row">
          <label>Today<input type="date" value={p.today} onChange={(e) => setP({ ...p, today: e.target.value })} /></label>
          <label>A date holds from (%)<Num label="A date holds from" value={p.hold_at} set={(n) => setP({ ...p, hold_at: Math.round(n) })} /></label>
          <label>Review takes (days)<Num label="Review takes" value={p.review_days} set={(n) => setP({ ...p, review_days: n })} /></label>
          <label>Support duty takes (% of a day)<Num label="Support duty takes" value={Math.round(p.support_share * 100)} set={(n) => setP({ ...p, support_share: n / 100 })} /></label>
          <label>A new area takes (times as long)<Num label="A new area takes" value={p.learning_factor} set={(n) => setP({ ...p, learning_factor: n })} /></label>
        </div>
      </section>
      <Table title="Promised dates" head={["Promise", "Promised to", "Date"]} addLabel="Add a promise"
        add={() => setP({ ...p, promises: [...p.promises, { id: newId(p.promises.map((x) => x.id), "p"), name: "New promise", to: "Stakeholder", due: p.promises[p.promises.length - 1]?.due ?? p.today }] })}>
        {p.promises.map((x, i) => <tr key={x.id}>
          <td>{text("Promise", x.name, (name) => put("promises", i, { name }))}</td>
          <td>{text("Promised to", x.to, (to) => put("promises", i, { to }))}</td>
          <td>{date("Date", x.due, (due) => put("promises", i, { due }))}</td>{gone(x.name, () => drop("promises", i))}</tr>)}
      </Table>
      <Table title="Work, in order" hint="Each person takes the topmost item that is ready. The part that can wait is what you would agree to ship later." addLabel="Add work"
        head={["Order", "ID", "Work", "Promise", "Area", "Owner", "Reviewer", "Days left", "Waits for (IDs)", "Waits for handover", "Part that can wait", "Its days"]}
        add={() => setP({ ...p, items: [...p.items, { id: newId(p.items.map((x) => x.id), "w"), title: "New work", promise: p.promises[0]?.id ?? "", area: p.people[0]?.knows[0] ?? "general", owner: first, reviewer: second, days: 3, after: [], handover: null, cut: null }] })}>
        {p.items.map((x, i) => <tr key={x.id}>
          <td className="nowrap"><button type="button" aria-label={`Move ${x.title} up`} disabled={i === 0} onClick={() => swap(i, i - 1)}>↑</button> <button type="button" aria-label={`Move ${x.title} down`} disabled={i === p.items.length - 1} onClick={() => swap(i, i + 1)}>↓</button></td>
          <td>{x.id}</td>
          <td>{text("Work", x.title, (title) => put("items", i, { title }))}</td>
          <td><Pick label="Promise" value={x.promise} set={(promise) => put("items", i, { promise })} options={promises} /></td>
          <td>{text("Area", x.area, (area) => put("items", i, { area }))}</td>
          <td><Pick label="Owner" value={x.owner} set={(owner) => put("items", i, { owner })} options={names} /></td>
          <td><Pick label="Reviewer" value={x.reviewer} set={(reviewer) => put("items", i, { reviewer })} options={names} /></td>
          <td><Num label="Days left" value={x.days} set={(days) => put("items", i, { days })} /></td>
          <td><Names label="Waits for" value={x.after} set={(after) => put("items", i, { after })} /></td>
          <td><Pick label="Waits for handover" value={x.handover ?? ""} set={(h) => put("items", i, { handover: h || null })} options={[["", "none"], ...p.handovers.map((h) => [h.id, h.what] as [string, string])]} /></td>
          <td>{text("Part that can wait", x.cut?.what ?? "", (what) => put("items", i, { cut: what ? { what, days: x.cut?.days ?? 1 } : null }))}</td>
          <td>{x.cut && <Num label="Its days" value={x.cut.days} set={(days) => put("items", i, { cut: { ...x.cut!, days } })} />}</td>
          {gone(x.title, () => setP(removeItem(p, i)))}</tr>)}
      </Table>
      <Table title="Handovers from other teams" hint="The workaround is what your squad could do instead of waiting, and the days it would add." head={["What", "Team", "Promised for", "Arrived", "Workaround", "Its days"]} addLabel="Add a handover"
        add={() => setP({ ...p, handovers: [...p.handovers, { id: newId(p.handovers.map((x) => x.id), "h"), what: "New handover", team: "Other team", due: p.today, arrived: false, workaround: null }] })}>
        {p.handovers.map((x, i) => <tr key={x.id}>
          <td>{text("What", x.what, (what) => put("handovers", i, { what }))}</td>
          <td>{text("Team", x.team, (team) => put("handovers", i, { team }))}</td>
          <td>{date("Promised for", x.due, (due) => put("handovers", i, { due }))}</td>
          <td><input type="checkbox" aria-label="Arrived" checked={x.arrived} onChange={(e) => put("handovers", i, { arrived: e.target.checked })} /></td>
          <td>{text("Workaround", x.workaround?.what ?? "", (what) => put("handovers", i, { workaround: what ? { what, days: x.workaround?.days ?? 2 } : null }))}</td>
          <td>{x.workaround && <Num label="Its days" value={x.workaround.days} set={(days) => put("handovers", i, { workaround: { ...x.workaround!, days } })} />}</td>
          {gone(x.what, () => setP(removeHandover(p, i)))}</tr>)}
      </Table>
      <Table title="The squad" hint="Areas are separated by commas. They must match the areas in the work table." head={["Name", "Knows these areas"]} addLabel="Add a person"
        add={() => setP({ ...p, people: [...p.people, { name: newId(p.people.map((x) => x.name), "Person "), knows: [], away: [] }] })}>
        {p.people.map((x, i) => <tr key={i}>
          <td>{text("Name", x.name, (name) => setP(renamePerson(p, i, name)))}</td>
          <td><Names label="Knows these areas" value={x.knows} set={(knows) => put("people", i, { knows })} /></td>{gone(x.name, () => drop("people", i))}</tr>)}
      </Table>
      <Table title="Days away" head={["Person", "From", "To", "Why"]} addLabel="Add days away"
        add={() => setP(withAway(p, [...away, { person: first, start: p.today, end: p.today, why: "leave" }]))}>
        {away.map((x, i) => {
          const set = (more: object) => setP(withAway(p, away.map((a, n) => (n === i ? { ...a, ...more } : a))));
          return <tr key={i}><td><Pick label="Person" value={x.person} set={(person) => set({ person })} options={names} /></td>
            <td>{date("From", x.start, (start) => set({ start }))}</td><td>{date("To", x.end, (end) => set({ end }))}</td>
            <td>{text("Why", x.why, (why) => set({ why }))}</td>{gone("days away", () => setP(withAway(p, away.filter((_, n) => n !== i))))}</tr>;
        })}
      </Table>
      <Table title="Support weeks" head={["Week from Monday", "Person"]} addLabel="Add a support week"
        add={() => {
          const last = p.support.map((s) => s.monday).sort().pop();
          const t = new Date((last ?? p.today) + "T00:00:00Z");
          t.setUTCDate(t.getUTCDate() + (last ? 7 : -((t.getUTCDay() + 6) % 7)));
          setP({ ...p, support: [...p.support, { monday: t.toISOString().slice(0, 10), person: first }] });
        }}>
        {p.support.map((x, i) => <tr key={i}><td>{date("Week from Monday", x.monday, (monday) => put("support", i, { monday }))}</td>
          <td><Pick label="Person" value={x.person} set={(person) => put("support", i, { person })} options={names} /></td>{gone("support week", () => drop("support", i))}</tr>)}
      </Table>
      <div className="two">
        <Table title="Finished work" hint="The overrun of the forecast comes from here. From 8 items on, the squad's own record is used." head={["Work", "Estimate", "Took"]} addLabel="Add finished work"
          add={() => setP({ ...p, history: [...p.history, { title: "", estimate: 1, actual: 1 }] })}>
          {p.history.map((x, i) => <tr key={i}><td>{text("Work", x.title, (title) => put("history", i, { title }))}</td>
            <td><Num label="Estimate" value={x.estimate} set={(estimate) => put("history", i, { estimate })} /></td>
            <td><Num label="Took" value={x.actual} set={(actual) => put("history", i, { actual })} /></td>{gone("finished work", () => drop("history", i))}</tr>)}
        </Table>
        <Table title="Past handovers" hint="From 4 handovers on, a team's own record is used." head={["Team", "Days late"]} addLabel="Add a past handover"
          add={() => setP({ ...p, past_handovers: [...p.past_handovers, { team: p.handovers[0]?.team ?? "Other team", days_late: 0 }] })}>
          {p.past_handovers.map((x, i) => <tr key={i}><td>{text("Team", x.team, (team) => put("past_handovers", i, { team }))}</td>
            <td><Num label="Days late" value={x.days_late} set={(n) => put("past_handovers", i, { days_late: Math.round(n) })} /></td>{gone("past handover", () => drop("past_handovers", i))}</tr>)}
        </Table>
      </div>
      {bar}
    </>
  );
}
