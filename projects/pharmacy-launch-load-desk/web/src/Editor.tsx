import { useEffect, useState, type ReactNode } from "react";
import { Day } from "./Day";
import { fromText, toText } from "./csv";
import { Num } from "./Num";
import type { Item, Kind, Scenario } from "./types";

type Save = (s: Scenario) => void;
const fresh = (kind: Kind, s: Scenario): Item => {
  let n = 1;
  while (s.items.some((i) => i.id === `new-${n}` || i.name === `New ${kind} ${n}`)) n++;
  const base: Item = { id: `new-${n}`, name: `New ${kind} ${n}`, kind, effort: {}, max_people: 8, test_weeks: 1, after: [] };
  if (kind === "fix") return { ...base, step: s.steps[0].id, gain: 10000, upkeep_team: null, upkeep_cut: 0, tested_pct: null };
  if (kind === "legal") return { ...base, due: s.start };
  return { ...base, due: s.start, volume: 5000, ramp_weeks: 4, margin: 5, delay_cost: 0,
    shares: Object.fromEntries(s.steps.map((x) => [x.id, x.share_pct])) };
};

function WorkItem({ s, item, save }: { s: Scenario; item: Item; save: Save }) {
  const [name, setName] = useState(item.name);
  const set = (part: Partial<Item>) => save({ ...s, items: s.items.map((i) => (i.id === item.id ? { ...i, ...part } : i)) });
  const n = (key: keyof Item, label: string, blank = false) => (
    <label>{label}<Num label={`${label}, ${item.name}`} blank={blank} value={item[key] as number | null} onSave={(v) => set({ [key]: v })} /></label>);
  const drop = () => save({ ...s, items: s.items.filter((i) => i.id !== item.id)
    .map((i) => ({ ...i, after: (i.after ?? []).filter((a) => a !== item.id) })) });
  return (
    <details className="item">
      <summary><span className={`kind ${item.kind}`}>{item.kind}</span> {item.name}</summary>
      <div className="fields">
        <label className="wide">Name<input value={name} maxLength={60} onChange={(e) => setName(e.target.value)}
          onBlur={() => (name.trim() ? name.trim() !== item.name && set({ name: name.trim() }) : setName(item.name))} /></label>
        {item.kind !== "fix" && <label>{item.kind === "launch" ? "Promised start" : "Legal date"}
          <Day value={item.due ?? ""} onSave={(due) => set({ due })} /></label>}
        {item.kind === "launch" && <>{n("volume", "Prescriptions a week")}{n("ramp_weeks", "Weeks to full volume")}
          {n("margin", "Margin per prescription, $")}{n("delay_cost", "Cost per week late, $")}</>}
        {item.kind === "fix" && <>
          <label>Raises the limit of<select value={item.step ?? ""} onChange={(e) => set({ step: e.target.value || null })}>
            <option value="">no step</option>{s.steps.map((x) => <option key={x.id} value={x.id}>{x.name}</option>)}</select></label>
          {n("gain", "By, a week")}
          <label>Cuts the upkeep of<select value={item.upkeep_team ?? ""} onChange={(e) => set({ upkeep_team: e.target.value || null })}>
            <option value="">no team</option>{s.teams.map((x) => <option key={x.id} value={x.id}>{x.name}</option>)}</select></label>
          {n("upkeep_cut", "By, points")}{n("tested_pct", "Test result, % of expected", true)}</>}
        {n("max_people", "Most people per team")}{n("test_weeks", "Test weeks after the build")}
        <label>Starts after<select value={item.after?.[0] ?? ""} onChange={(e) => set({ after: e.target.value ? [e.target.value] : [] })}>
          <option value="">nothing</option>{s.items.filter((i) => i.id !== item.id).map((i) => <option key={i.id} value={i.id}>{i.name}</option>)}</select></label>
      </div>
      <h4>Engineer-weeks per team</h4>
      <div className="fields">{s.teams.map((t) => <label key={t.id}>{t.name}<Num label={`${t.name}, engineer-weeks, ${item.name}`}
        value={item.effort[t.id] ?? 0} onSave={(v) => set({ effort: { ...item.effort, [t.id]: v ?? 0 } })} /></label>)}</div>
      {item.kind === "launch" && <><h4>Share of its prescriptions that use each step, %</h4>
        <div className="fields">{s.steps.map((t) => <label key={t.id}>{t.name}<Num label={`${t.name}, share, ${item.name}`}
          value={item.shares?.[t.id] ?? 0} onSave={(v) => set({ shares: { ...item.shares, [t.id]: v ?? 0 } })} /></label>)}</div></>}
      {s.items.length > 1 && <button type="button" className="quiet" onClick={drop}>Remove this work</button>}
    </details>
  );
}

export function Editor({ s, save, refused }: { s: Scenario; save: Save; refused: ReactNode }) {
  const [text, setText] = useState("");
  const [said, setSaid] = useState("");
  const stuck = !!refused;
  useEffect(() => { if (stuck) setSaid(""); }, [stuck]);
  const top = (key: "weekly_volume" | "growth_pct" | "reserve_pct" | "untested_pct" | "late_cost", label: string) => (
    <label>{label}<Num label={label} value={s[key]} onSave={(v) => save({ ...s, [key]: v ?? 0 })} /></label>);
  const use = () => {
    try {
      const items = fromText(text, s);
      save({ ...s, items });
      setSaid(`Read ${items.length === 1 ? "1 line" : `${items.length} lines`} of work. The new plan is at the top of the page.`);
    } catch (e) {
      setSaid((e as Error).message);
    }
  };
  return (
    <>
      {refused && <div className="stuck">{refused}</div>}
      <h3>The pharmacy</h3>
      <div className="fields">
        <label>Plan starts on Monday<Day step={7} value={s.start} onSave={(start) => save({ ...s, start })} /></label>
        {top("weekly_volume", "Prescriptions a week today")}{top("growth_pct", "Growth a week, %")}
        {top("reserve_pct", "Keep free at each step, %")}{top("untested_pct", "Untested fixes count at, %")}
        {top("late_cost", "Cost per late prescription, $")}
      </div>
      <div className="two">
        <div><h3>Steps</h3><div className="scroll"><table><thead><tr><th>Step</th><th>Limit a week</th><th>Of today's prescriptions, %</th></tr></thead><tbody>
          {s.steps.map((x) => <tr key={x.id}><td>{x.name}</td>
            <td><Num label={`Limit, ${x.name}`} value={x.limit} onSave={(v) => save({ ...s, steps: s.steps.map((y) => (y.id === x.id ? { ...y, limit: v ?? 0 } : y)) })} /></td>
            <td><Num label={`Share, ${x.name}`} value={x.share_pct} onSave={(v) => save({ ...s, steps: s.steps.map((y) => (y.id === x.id ? { ...y, share_pct: v ?? 0 } : y)) })} /></td></tr>)}
        </tbody></table></div></div>
        <div><h3>Teams</h3><div className="scroll"><table><thead><tr><th>Team</th><th>Engineers</th><th>Upkeep, %</th></tr></thead><tbody>
          {s.teams.map((x) => <tr key={x.id}><td>{x.name}</td>
            <td><Num label={`Engineers, ${x.name}`} value={x.engineers} onSave={(v) => save({ ...s, teams: s.teams.map((y) => (y.id === x.id ? { ...y, engineers: v ?? 0 } : y)) })} /></td>
            <td><Num label={`Upkeep, ${x.name}`} value={x.upkeep_pct} onSave={(v) => save({ ...s, teams: s.teams.map((y) => (y.id === x.id ? { ...y, upkeep_pct: v ?? 0 } : y)) })} /></td></tr>)}
        </tbody></table></div></div>
      </div>
      <h3>Work</h3>
      {s.items.map((i) => <WorkItem key={`${i.id} ${i.name}`} s={s} item={i} save={save} />)}
      <p className="row">{(["launch", "fix", "legal"] as Kind[]).map((k) => (
        <button key={k} type="button" disabled={s.items.length >= 20} onClick={() => save({ ...s, items: [...s.items, fresh(k, s)] })}>
          {k === "launch" ? "Add a launch" : k === "fix" ? "Add a fix" : "Add legal work"}</button>))}</p>
      <h3>Paste a list from a spreadsheet</h3>
      <p>One line per launch, fix or legal item. Step and team names must match the tables above.</p>
      <textarea aria-label="Work list as text" rows={5} maxLength={60000} value={text} placeholder="Name, Kind, Date, ..." onChange={(e) => setText(e.target.value)} />
      <p className="row"><button type="button" onClick={() => { setText(toText(s)); setSaid("This is your list. Copy it into a spreadsheet, change it and paste it back."); }}>Show my list as text</button>
        <button type="button" onClick={use}>Use this list</button></p>
      {said && <p role="status" className="said">{said}</p>}
    </>
  );
}
