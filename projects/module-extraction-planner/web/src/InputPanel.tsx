import { useState } from "react";
import type { Input } from "./api";

export function InputPanel({ input, error, busy, onRun }: {
  input: Input; error: { where: string; message: string } | null; busy: boolean; onRun: (i: Input) => void;
}) {
  const [draft, setDraft] = useState(input);
  const changed = draft.log !== input.log || draft.plan !== input.plan;
  const field = (key: keyof Input, title: string, help: string, accept: string) => (
    <div className="field">
      <label htmlFor={key}><strong>{title}</strong></label>
      <p className="hint">{help}</p>
      <textarea id={key} spellCheck={false} rows={14} value={draft[key]} aria-invalid={error?.where === key}
        onChange={(e) => setDraft({ ...draft, [key]: e.target.value })} />
      <input type="file" aria-label={`Load ${title} from a file`} accept={accept}
        onChange={async (e) => { const f = e.target.files?.[0]; if (f) { const text = await f.text(); setDraft((d) => ({ ...d, [key]: text })); } }} />
      {error?.where === key && <p className="alert" role="alert">{error.message}</p>}
    </div>
  );
  return (
    <section className="input" aria-label="Your own log and plan">
      <div className="fields">
        {field("log", "Statement log", "PostgreSQL log with log_statement = 'all' and Rails query log tags: controller and action or job, pack, and request_id if you have it. The pack is the module that owns the controller or job.", ".log,.txt")}
        {field("plan", "Plan", "Modules with their tables, the team, the roadmap, last quarter's incidents and your own rates, as YAML. Start from the sample and change it.", ".yml,.yaml")}
      </div>
      <div className="row"><button type="button" className="primary" disabled={busy} onClick={() => onRun(draft)}>Analyse</button>
        {changed && <span className="hint">Changed. The advice below is still for the earlier input.</span>}
        <span className="hint">The server keeps nothing, and values in the SQL are replaced by ? when it is read. This browser tab keeps the text until you close it or reset.</span></div>
    </section>
  );
}
