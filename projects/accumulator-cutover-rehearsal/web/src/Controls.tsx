import { useEffect, useState } from "react";
import type { Day, Plan } from "./types";

type Props = { plan: Plan; days: Day[]; change: (p: Partial<Plan>) => void };

function Num({ label, value, min, max, unit, onChange }: { label: string; value: number; min: number; max: number; unit: string; onChange: (v: number) => void }) {
  const [text, setText] = useState(String(value));
  const [fault, setFault] = useState("");
  useEffect(() => { setText(String(value)); setFault(""); }, [value]);
  const take = () => {
    const v = Number(text.replace(/[,\s]/g, ""));
    if (!text.trim() || !Number.isInteger(v) || v < min || v > max) return setFault(`A whole number from ${min} to ${max.toLocaleString("en-US")}`);
    setFault("");
    if (v !== value) onChange(v);
  };
  return <label><span>{label}</span><span className="unit"><input inputMode="numeric" maxLength={8} value={text} aria-invalid={!!fault} onChange={(e) => setText(e.target.value)}
    onBlur={take} onKeyDown={(e) => e.key === "Enter" && take()} /> {unit}</span>{fault && <em role="alert">{fault}</em>}</label>;
}

export function Controls({ plan, days, change }: Props) {
  const day = (k: "dual" | "copy" | "first" | "all" | "stop" | "back", label: string, none?: string) => (
    <label><span>{label}</span>
      <select value={plan[k] ?? ""} onChange={(e) => {
        const v = e.target.value ? Number(e.target.value) : null;
        // the first group cannot move after everyone, so the other date follows
        change(k === "first" && v! > plan.all ? { first: v!, all: v! } : k === "all" && v! < plan.first ? { all: v!, first: v! } : { [k]: v });
      }}>
        {none && <option value="">{none}</option>}
        {days.map((d) => <option key={d.day} value={d.day}>{d.name}</option>)}
      </select></label>
  );
  return (
    <section className="controls" aria-label="Cutover plan">
      <h2>The plan</h2>
      <p className="hint">Each step happens at 06:00.</p>
      {day("dual", "Write claims to both")}
      {day("copy", "Start copying the history")}
      <label><span>What is copied</span><select value={plan.source} onChange={(e) => change({ source: e.target.value as Plan["source"] })}>
        <option value="claims">every claim</option><option value="balances">the old balances</option></select></label>
      <Num label="Copy speed" value={plan.rate} min={10} max={5000} unit="rows an hour" onChange={(rate) => change({ rate })} />
      <label><span>The new service knows a claim by</span><select value={plan.key} onChange={(e) => change({ key: e.target.value as Plan["key"] })}>
        <option value="none">nothing</option><option value="number">its number</option><option value="version">number, version</option></select></label>
      {day("first", "First families move")}
      <Num label="Size of that group" value={plan.share} min={1} max={99} unit="% of families" onChange={(share) => change({ share })} />
      {day("all", "Everyone moves")}
      {day("stop", "Stop writing to the old service", "not in these weeks")}
      <h3>Break it</h3>
      <label className="check"><input type="checkbox" checked={plan.dies} onChange={(e) => change({ dies: e.target.checked })} />
        <span>The copy job is killed at 60% and starts again from the top</span></label>
      {day("back", "Go back to the old service", "no")}
    </section>
  );
}
