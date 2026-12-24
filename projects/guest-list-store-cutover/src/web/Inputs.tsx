import { useState } from "react";
import { FIXES } from "../shared/fixes.ts";
import type { Area, Engineer, FixId, Settings } from "../shared/types.ts";

const AREAS: Area[] = ["Sync worker", "Guest API", "Firebase"];
const MAX_TEAM = 8;

interface NumberProps { value: number; min: number; max: number; step?: number; label: string; onChange: (n: number) => void }

/** Keeps what is typed, and passes it on only when it is a number in range. */
export function NumberField({ value, min, max, step = 1, label, onChange }: NumberProps) {
  const [draft, setDraft] = useState<string | null>(null);
  const valid = (text: string): boolean => {
    const n = Number(text);
    return text.trim() !== "" && n >= min && n <= max && Number.isInteger(n / step);
  };
  const text = draft ?? String(value);
  return <input type="number" inputMode="decimal" aria-label={label} aria-invalid={!valid(text)} title={`${min} to ${max}`}
    value={text} min={min} max={max} step={step}
    onChange={(e) => { setDraft(e.target.value); if (valid(e.target.value)) onChange(Number(e.target.value)); }}
    onBlur={() => setDraft(null)} />;
}

export function Team({ team, sole, onChange }: { team: Engineer[]; sole: { area: string; name: string }[]; onChange: (t: Engineer[]) => void }) {
  const set = (i: number, patch: Partial<Engineer>) => onChange(team.map((p, j) => (j === i ? { ...p, ...patch } : p)));
  return (
    <section>
      <h2>Team this week</h2>
      {sole.map((s) => <p key={s.area} className="small"><b>Only {s.name || "one person"} knows {s.area}.</b> Turn on pairing below to spread it, and see what that costs.</p>)}
      <div className="scroll">
        <table>
          <thead><tr><th>Name</th><th>Free days</th><th>Knows</th><th>Working on</th><th /></tr></thead>
          <tbody>
            {team.map((p, i) => (
              <tr key={i}>
                <td><input className="name" aria-label="Name" maxLength={30} value={p.name} onChange={(e) => set(i, { name: e.target.value })} /></td>
                <td><NumberField label={`Free days of ${p.name}`} value={p.freeDays} min={0} max={5} step={0.5} onChange={(freeDays) => set(i, { freeDays })} /></td>
                <td className="nowrap">{AREAS.map((area) => (
                  <label key={area} className="check"><input type="checkbox" checked={p.knows.includes(area)}
                    onChange={(e) => set(i, { knows: AREAS.filter((a) => (a === area ? e.target.checked : p.knows.includes(a))) })} />{area}</label>
                ))}</td>
                <td><select aria-label={`${p.name} is working on`} value={p.busyOn ?? ""} onChange={(e) => set(i, { busyOn: (e.target.value || null) as FixId | null })}>
                  <option value="">Nothing here</option>
                  {FIXES.map((f) => <option key={f.id} value={f.id}>{f.name}</option>)}
                </select></td>
                <td><button className="link" onClick={() => onChange(team.filter((_, j) => j !== i))}>Remove</button></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <button disabled={team.length >= MAX_TEAM} onClick={() => onChange([...team, { name: `Person ${team.length + 1}`, freeDays: 3, knows: ["Firebase"], busyOn: null }])}>Add a person</button>
    </section>
  );
}

export function Rules({ settings, onChange }: { settings: Settings; onChange: (s: Settings) => void }) {
  return (
    <section>
      <h2>Rules</h2>
      <div className="field"><NumberField label="Freeze days" value={settings.freezeDays} min={0} max={90} onChange={(freezeDays) => onChange({ ...settings, freezeDays })} />
        <span><b>Freeze days.</b> No move this close to a wedding, because the caterer already has the headcount.</span></div>
      <div className="field"><NumberField label="Old phone window" value={settings.phoneWindow} min={0} max={365} onChange={(phoneWindow) => onChange({ ...settings, phoneWindow })} />
        <span><b>Old phone window.</b> An app below 6.0 writes straight to Firebase. If one was online in this many days, the wedding waits. A longer window means fewer moves and fewer surprises.</span></div>
      <label className="field"><input type="checkbox" checked={settings.pair} onChange={(e) => onChange({ ...settings, pair: e.target.checked })} />
        <span><b>Pair where only one person knows the area.</b> A second person spends the same days, so the knowledge stays in the team.</span></label>
    </section>
  );
}
