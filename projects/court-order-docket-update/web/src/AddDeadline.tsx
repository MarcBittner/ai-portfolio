import { type FormEvent, useState } from "react";
import type { Kind, Workspace } from "./types";
import { KIND } from "./view";

interface Props { work: Workspace; busy: boolean; onAdd: (body: object) => void }

export function AddDeadline({ work, busy, onAdd }: Props) {
  const [kind, setKind] = useState<Kind>("order");

  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    const get = (k: string) => String(f.get(k) ?? "");
    const body = { name: get("name"), kind };
    if (kind === "rule") onAdd({ ...body, anchor: get("anchor"), days: Number(get("days")), direction: get("direction") });
    else if (kind === "service") onAdd({ ...body, trigger: get("date"), days: Number(get("days")), mail: f.has("mail") });
    else onAdd({ ...body, date: get("date") });
  }

  return (
    <details className="add">
      <summary>Add a deadline</summary>
      <form key={work.entries.length} onSubmit={submit}>
        <label>Name <input name="name" required minLength={3} maxLength={80} placeholder="Exhibit list" /></label>
        <label>Where the date comes from <select value={kind} onChange={(e) => setKind(e.target.value as Kind)}>
          {Object.entries(KIND).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label>
        {(kind === "rule" || kind === "service") && <label>Days <input name="days" type="number" min={1} max={730} defaultValue={30} required /></label>}
        {kind === "rule" && <>
          <label>Before or after <select name="direction"><option value="before">before</option><option value="after">after</option></select></label>
          <label>Counted from <select name="anchor" defaultValue={work.entries.some((e) => e.id === "trial") ? "trial" : undefined}>
            {work.entries.map((e) => <option key={e.id} value={e.id}>{e.name}</option>)}</select></label>
        </>}
        {kind !== "rule" && <label>{kind === "service" ? "Day of service" : "Date"} <input name="date" type="date" required min="1990-01-01" max="2100-12-31" /></label>}
        {kind === "service" && <label className="tick"><input name="mail" type="checkbox" /> Served by mail (3 more days)</label>}
        <button disabled={busy}>Add to the calendar</button>
      </form>
    </details>
  );
}
