import { useEffect } from "react";
import { sampleFiles } from "./api";
import type { Files } from "./types";

const PARTS: { id: keyof Files; name: string; how: string }[] = [
  { id: "plan", name: "Terraform plan", how: "terraform show -json release.tfplan > plan.json" },
  { id: "runs", name: "Open runs", how: "python -m parkedrun.export_runs STATE_MACHINE_ARN > runs.json" },
  { id: "contracts", name: "Contracts", how: "per image tag, the input it accepts and an example of what it returns" },
];

interface Props {
  files: Files | null;
  onChange: (files: Files) => void;
  onCheck: (files: Files) => void;
  onError: (text: string) => void;
}

export function OwnFiles({ files, onChange, onCheck, onError }: Props) {
  useEffect(() => {
    if (!files) sampleFiles().then(onChange, (problem: Error) => onError(problem.message));
  }, [files, onChange, onError]);
  if (!files) return <p className="loading">Loading the production files as a start…</p>;
  return (
    <section className="own">
      <h2>Check your own release</h2>
      <p>The boxes hold the production sample. Edit them, or choose your own files. Nothing you put here is kept on the server.</p>
      <div className="three">
        {PARTS.map(({ id, name, how }) => (
          <div key={id}>
            <label htmlFor={id}>{name}</label>
            <small><code>{how}</code></small>
            <textarea id={id} spellCheck={false} value={files[id]} onChange={(e) => onChange({ ...files, [id]: e.target.value })} />
            <input type="file" accept=".json,application/json" aria-label={`Choose a file for ${name}`}
              onChange={async (e) => {
                const file = e.target.files?.[0];
                if (file) onChange({ ...files, [id]: await file.text() });
              }} />
          </div>
        ))}
      </div>
      <button className="main" onClick={() => onCheck(files)}>Check these files</button>
    </section>
  );
}
