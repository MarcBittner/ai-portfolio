import { useEffect, useRef, useState } from "react";
import { flywayOrder } from "./core/sql.ts";
import type { Bundle, FileKey } from "./core/types.ts";
import type { Problem } from "./engine.ts";

const TABS: { id: FileKey; label: string; hint: string }[] = [
  { id: "candidate", label: "New manifests", hint: "helm template of the release to promote, with the values of this destination." },
  { id: "running", label: "Running manifests", hint: "helm template of the release that runs there now." },
  { id: "destination", label: "Destination", hint: "What the destination holds: images, secrets, models, outbound hosts. Each list names the command that prints it." },
  { id: "migrations", label: "Migrations", hint: "Flyway files that have not run there yet, each under a line such as -- file: V42__name.sql. You can load several files at once." },
  { id: "schema", label: "Tables", hint: "pg_dump --schema-only of the destination, plus a few made-up rows as INSERT." },
  { id: "runningQueries", label: "Old SQL", hint: "SQL the running release sends. Put a line such as -- intel-api: list indicators above each statement." },
  { id: "candidateQueries", label: "New SQL", hint: "SQL the new release sends, written the same way." },
];
const LIMIT = 2_000_000;

interface Props {
  text: Bundle;
  tab: FileKey;
  problem: Problem | null;
  busy: boolean;
  onTab: (k: FileKey) => void;
  onText: (k: FileKey, v: string) => void;
  onRun: () => void;
}

export function Files({ text, tab, problem, busy, onTab, onText, onRun }: Props) {
  const [note, setNote] = useState("");
  const area = useRef<HTMLTextAreaElement>(null);
  const t = TABS.find((x) => x.id === tab)!;

  useEffect(() => {
    if (!problem?.file || problem.file !== tab || !problem.line || !area.current) return;
    const lines = area.current.value.split("\n");
    const from = lines.slice(0, problem.line - 1).join("\n").length + (problem.line > 1 ? 1 : 0);
    area.current.setSelectionRange(from, from + (lines[problem.line - 1]?.length ?? 0));
    area.current.scrollTop = Math.max(0, (problem.line - 4) * 20);
  }, [problem, tab]);

  const read = async (list: FileList | null) => {
    const files = [...(list ?? [])].sort((a, b) => flywayOrder(a.name, b.name) || a.name.localeCompare(b.name));
    if (!files.length) return;
    if (files.reduce((n, f) => n + f.size, 0) > LIMIT) return setNote("These files are larger than 2 MB together. Nothing was loaded.");
    if (tab !== "migrations" && files.length > 1) return setNote("Load one file here. Only Migrations takes several.");
    const parts = await Promise.all(files.map(async (f) => (tab === "migrations" ? `-- file: ${f.name.replace(/\s+/g, "_")}\n` : "") + (await f.text())));
    if (parts.some((p) => p.includes("\0"))) return setNote("This is not a text file. Nothing was loaded.");
    onText(tab, parts.join("\n"));
    setNote(`Loaded ${files.map((f) => f.name).join(", ")}. It stays in this browser.`);
  };

  return (
    <section id="files">
      <h2>Use your own release</h2>
      <p className="lead">
        Edit, paste or load any of the seven files, then rehearse again. They are read in this browser and not uploaded.
        One exception: <b>Ask a model for its version</b> sends the table definitions, the migrations and both SQL lists to this server, and on to a model if one is connected.
      </p>
      <div className="tabs" role="tablist">
        {TABS.map((x) => (
          <button type="button" role="tab" key={x.id} aria-selected={x.id === tab} className={`${x.id === tab ? "on" : ""} ${problem?.file === x.id ? "wrong" : ""}`} onClick={() => { onTab(x.id); setNote(""); }}>{x.label}</button>
        ))}
      </div>
      <p className="small" id="hint">{t.hint}</p>
      <textarea ref={area} aria-label={t.label} aria-describedby="hint" spellCheck={false} wrap="off" value={text[tab]} onChange={(e) => onText(tab, e.target.value)} />
      <div className="actions">
        <button type="button" className="main" disabled={busy} onClick={onRun}>Rehearse these files</button>
        <label className="file">
          Load into "{t.label}"
          <input key={tab} type="file" multiple={tab === "migrations"} accept=".yaml,.yml,.sql,.txt,.json" onChange={(e) => { void read(e.target.files); e.target.value = ""; }} />
        </label>
      </div>
      {note && <p className="small" role="status">{note}</p>}
    </section>
  );
}
