import type { Ref } from "./App.js";

export const time = (iso: string) => new Date(iso).toLocaleString(undefined, { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });

export const NURSES = [
  { id: "nurse-us", label: "Dana Ruiz, nurse, Florida" },
  { id: "nurse-uk", label: "Priya Shah, nurse, England" },
];

export const Badge = ({ level }: { level: string }) => <span className={`badge ${level}`}>{level}</span>;

export function PatientSelect({ roster, value, onChange }: { roster: Ref[]; value: string; onChange: (id: string) => void }) {
  return (
    <label>
      Patient
      <select value={value} onChange={(e) => onChange(e.target.value)}>
        {roster.map((p) => (
          <option key={p.id} value={p.id}>{p.name} ({p.region})</option>
        ))}
      </select>
    </label>
  );
}
