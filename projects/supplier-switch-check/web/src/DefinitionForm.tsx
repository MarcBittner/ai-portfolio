import type { About, Edit } from "./api";
import { typed } from "./format";

const KINDS = { full_calendar_months: "Full calendar months", trailing_months: "Months up to the day before the fetch" };

export function DefinitionForm({ about, edit, onEdit, busy, compare }: { about: About; edit: Edit; onEdit: (e: Edit) => void; busy: boolean; compare: () => void }) {
  return (
    <form className="panel" onSubmit={(e) => { e.preventDefault(); compare(); }}>
      <p><strong>v1:</strong> {about.definitions.v1!.note} <strong>v2:</strong> {about.definitions.v2!.note} Both read the current supplier. You can edit the long window of v2:</p>
      <div className="row">
        <label>Kind of window <select value={edit.kind} disabled={busy} onChange={(e) => onEdit({ ...edit, kind: e.target.value })}>
          {Object.entries(KINDS).map(([k, text]) => <option key={k} value={k}>{text}</option>)}
        </select></label>
        <label>Length in months <input type="number" min={1} max={24} required value={typed(edit.months)} disabled={busy} onChange={(e) => onEdit({ ...edit, months: e.target.valueAsNumber })} /></label>
        <label>Days of history needed <input type="number" min={0} max={800} required value={typed(edit.min_history_days)} disabled={busy} onChange={(e) => onEdit({ ...edit, min_history_days: e.target.valueAsNumber })} /></label>
        <button disabled={busy}>Compare again</button>
      </div>
    </form>
  );
}
