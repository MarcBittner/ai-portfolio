import { useState } from "react";
import { check, type Problem } from "./api";
import type { Files } from "./types";
import { FILE_NAMES } from "./view";

const ABOUT: Record<string, string> = {
  "kickoffs.csv": "One row for each group of games that starts together.",
  "workloads.yaml": "Deployments with their autoscalers and priority classes. The surge.plan annotations say what a pod can carry.",
  "platform.tf": "The node group, the vCPU quota and the databases.",
  "policy.yaml": "Freeze, headroom, prices, error budget rules, and how long each kind of change takes.",
};

const MAX_BYTES = 60_000; // the server refuses more

export function FileDesk({ files, turnout, onUse }: { files: Files; turnout: number; onUse: (f: Files) => void }) {
  const [draft, setDraft] = useState(files);
  const [open, setOpen] = useState(FILE_NAMES[0]);
  const [problem, setProblem] = useState<Problem | null>(null);
  const [busy, setBusy] = useState(false);

  const use = async () => {
    setBusy(true);
    setProblem(null);
    try {
      await check(draft, turnout);
      onUse(draft);
    } catch (e) {
      const p = e as Problem;
      setProblem(p);
      if (p.file && FILE_NAMES.includes(p.file)) setOpen(p.file);
      setBusy(false);
    }
  };

  return (
    <section className="desk">
      <div className="tabs">{FILE_NAMES.map((n) => <button key={n} aria-pressed={n === open} onClick={() => setOpen(n)}>{n}</button>)}</div>
      <p>{ABOUT[open]}</p>
      <textarea aria-label={open} spellCheck={false} value={draft[open]} onChange={(e) => setDraft({ ...draft, [open]: e.target.value })} />
      {problem && <div className="problem" role="alert"><p>{problem.file && <b>{problem.file}{problem.line && `, line ${problem.line}`}: </b>}{problem.message}</p></div>}
      <div className="actions">
        <button className="go" disabled={busy} onClick={use}>Check these files</button>
        <label className="upload">Load {open} from disk
          <input type="file" onChange={async (e) => {
            const f = e.target.files?.[0];
            e.target.value = "";
            if (!f) return;
            if (f.size > MAX_BYTES) return setProblem({ file: open, line: null, message: `${f.name} is larger than 60 kB` });
            const text = await f.text();
            setProblem(null);
            setDraft((d) => ({ ...d, [open]: text }));
          }} />
        </label>
      </div>
    </section>
  );
}
