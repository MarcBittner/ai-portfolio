import { useState } from "react";
import { load, type Inputs } from "./engine/load";
import type { Problem } from "./engine/types";
import { download } from "./download";
import { sampleInputs } from "./store";

const FILES: { key: keyof Inputs; title: string; help: string; file: string }[] = [
  {
    key: "contract",
    title: "Contract terms (YAML)",
    help: "Targets, credit tiers, accepted hold reasons, holidays and the dispute window for each provider.",
    file: "contract.yaml",
  },
  {
    key: "history",
    title: "Ticket history (CSV)",
    help: "One row per change: number, at (UTC), user, side, field, new_value. Side is caller, us or provider. The first rows of a ticket give its opening state and priority.",
    file: "ticket-history.csv",
  },
  {
    key: "report",
    title: "Provider reports (CSV)",
    help: "What the providers claim: provider, number, priority, clock_minutes, met.",
    file: "provider-reports.csv",
  },
];
const MAX_BYTES = 8_000_000;

export function Problems({ list }: { list: Problem[] }) {
  const shown = list.slice(0, 12);
  return (
    <ul className="problems" role="alert">
      {shown.map((p, i) => (
        <li key={i}>
          <strong>
            {FILES.find((f) => f.key === p.source)!.title}
            {p.line ? `, line ${p.line}` : ""}:
          </strong>{" "}
          {p.message}
        </li>
      ))}
      {list.length > shown.length && <li>And {list.length - shown.length} more.</li>}
    </ul>
  );
}

export function FilesPanel({ inputs, onApply, onClose }: { inputs: Inputs; onApply: (i: Inputs) => void; onClose: () => void }) {
  const [draft, setDraft] = useState(inputs);
  const [refused, setRefused] = useState<Problem[]>([]);

  const read = async (key: keyof Inputs, file: File | undefined) => {
    if (!file) return;
    if (file.size > MAX_BYTES) {
      setRefused([{ source: key, line: null, message: `${file.name} is larger than 8 MB. Export one month at a time.` }]);
      return;
    }
    const text = await file.text();
    setDraft((d) => ({ ...d, [key]: text }));
  };
  const check = () => {
    const result = load(draft);
    if (!result.contract) return setRefused(result.problems);
    onApply(draft);
  };

  return (
    <section className="card">
      <h2>Your own files</h2>
      <p>The files stay in this browser tab. Nothing is sent to the server. The boxes hold the current files, so you can also edit one line and check again.</p>
      <div className="files">
        {FILES.map((f) => (
          <div key={f.key}>
            <label htmlFor={`box-${f.key}`}>
              <strong>{f.title}</strong>
            </label>
            <p className="note">{f.help}</p>
            <textarea id={`box-${f.key}`} spellCheck={false} wrap="off" rows={12} value={draft[f.key]} onChange={(e) => setDraft({ ...draft, [f.key]: e.target.value })} />
            <div className="row">
              <input type="file" aria-label={`Open a file for ${f.title}`} accept=".csv,.txt,.yaml,.yml" onChange={(e) => void read(f.key, e.target.files?.[0])} />
              <button type="button" className="link" onClick={() => download(f.file, sampleInputs[f.key])}>
                Download the sample
              </button>
            </div>
          </div>
        ))}
      </div>
      {refused.length > 0 && (
        <>
          <p className="warn">These files cannot be reviewed yet. The review below still shows the previous ones.</p>
          <Problems list={refused} />
        </>
      )}
      <div className="row">
        <button type="button" className="primary" onClick={check}>
          Check these files
        </button>
        <button type="button" onClick={onClose}>
          Close
        </button>
      </div>
    </section>
  );
}
