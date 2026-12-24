import { Num } from "./Num";
import type { Form } from "./types";

export function FormFields({ form, onChange }: { form: Form; onChange: (f: Partial<Form>) => void }) {
  const pick = <K extends "audience" | "data" | "action">(key: K, label: string, options: [Form[K], string][]) => (
    <label>{label}<select value={form[key]} onChange={(e) => onChange({ [key]: e.target.value } as Partial<Form>)}>
      {options.map(([v, t]) => <option key={v} value={v}>{t}</option>)}</select></label>
  );
  const line = (key: "backup" | "covered_by", label: string) => (
    <label key={key + form[key]}>{label}<input defaultValue={form[key]} maxLength={200}
      onBlur={(e) => e.target.value.trim() !== form[key] && onChange({ [key]: e.target.value.trim() })}
      onKeyDown={(e) => e.key === "Enter" && e.currentTarget.blur()} /></label>
  );
  return (
    <div className="fields">
      <Num label="People who use it each week" value={form.people} min={1} max={1000000} onChange={(people) => onChange({ people })} />
      {pick("audience", "Who they are", [["builder", "Only the builder"], ["team", "One team"], ["company", "The whole company"], ["customers", "Customers or partners"]])}
      {pick("data", "Data it handles", [["none", "None"], ["internal", "Internal"], ["personal", "Personal"], ["regulated", "Regulated"]])}
      {pick("action", "What it does", [["reads", "Only reads"], ["drafts", "Drafts for a person"], ["writes", "Changes records or sends messages"]])}
      <Num label="Hours saved for each person a week" value={form.hours} max={60} step={0.25} onChange={(hours) => onChange({ hours })} />
      <Num label="Revenue a year ($)" value={form.revenue} max={1e10} onChange={(revenue) => onChange({ revenue })} />
      <Num label="Running cost a month ($)" value={form.run_cost} max={1e8} onChange={(run_cost) => onChange({ run_cost })} />
      {line("backup", "Second person who can look after it")}
      {line("covered_by", "Approved tool that already does this")}
      <label className="tick"><input type="checkbox" checked={form.measured} onChange={(e) => onChange({ measured: e.target.checked })} /> The saving was measured</label>
      <label className="tick"><input type="checkbox" checked={form.live} onChange={(e) => onChange({ live: e.target.checked })} /> People use it now</label>
    </div>
  );
}
