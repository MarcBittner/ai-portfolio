import { useEffect, useState } from "react";
import type { FileKey, Files, Refused } from "./api";

const FILES: { key: FileKey; name: string; help: string }[] = [
  { key: "sql", name: "unity_catalog.sql", help: "Tables, views, tags, masks, policies and grants as SQL. A statement the app does not know stops the review." },
  { key: "groups", name: "groups.csv", help: "Group membership. A member can be a person, a service principal or another group." },
  { key: "lineage", name: "column_lineage.csv", help: "SELECT source_table_full_name, source_column_name, target_table_full_name, target_column_name FROM system.access.column_lineage" },
  { key: "columns", name: "catalog_columns.csv", help: "From Collibra or another catalog: product, column, category, and whether the steward accepted it. Several categories are split by a semicolon." },
  { key: "requests", name: "access_requests.csv", help: "From the catalog's request workflow. clear_categories lists what the group may read unmasked. Empty means masked values only." },
];

type Props = { files: Files; busy: boolean; error: Refused | null; onCheck: (files: Files) => Promise<boolean> };

export default function FilesPanel({ files, busy, error, onCheck }: Props) {
  const [tab, setTab] = useState<FileKey>("sql");
  const [draft, setDraft] = useState(files);
  const [said, setSaid] = useState("");
  const [failed, setFailed] = useState(false);
  useEffect(() => setDraft(files), [files]);
  useEffect(() => {
    const at = FILES.find((f) => f.name === error?.file);
    if (at) setTab(at.key);
  }, [error]);
  const file = FILES.find((f) => f.key === tab)!;
  const changed = FILES.filter((f) => draft[f.key] !== files[f.key]).map((f) => f.name);

  async function load(chosen: File | undefined) {
    if (!chosen) return;
    if (chosen.size > 200_000) return setSaid(`${chosen.name} is larger than 200 KB. Keep only the tables you want to decide on.`);
    const text = await chosen.text();
    setDraft((d) => ({ ...d, [tab]: text }));
    setSaid(`${chosen.name} is in the box. Press Check these files.`);
  }

  return (
    <section>
      <h2>The files under review</h2>
      <p className="hint">Edit or paste your own. The server reads them to answer and keeps nothing. They stay in this browser tab.</p>
      <div className="row files">
        {FILES.map((f) => (
          <button key={f.key} aria-pressed={f.key === tab} onClick={() => setTab(f.key)}>{f.name}{draft[f.key] !== files[f.key] && " (edited)"}</button>
        ))}
      </div>
      <p>{file.help}</p>
      <textarea aria-label={file.name} spellCheck={false} wrap="off" value={draft[tab]} onChange={(e) => setDraft({ ...draft, [tab]: e.target.value })} />
      <div className="row">
        <button className="main" disabled={busy} onClick={() => void onCheck(draft).then((ok) => {
          setFailed(!ok);
          setSaid(ok ? "Checked. The page above shows the result." : "");
        })}>
          Check these files
        </button>
        <label>
          Load a file into this box
          <input type="file" accept=".sql,.csv,.txt" onChange={(e) => { void load(e.target.files?.[0]); e.target.value = ""; }} />
        </label>
        {changed.length > 0 && <button onClick={() => setDraft(files)}>Undo my edits</button>}
      </div>
      {failed && error && <p className="alert">{error.file && `${error.file}, line ${error.line}: `}{error.message}</p>}
      {said && <p className="said" role="status">{said}</p>}
    </section>
  );
}
