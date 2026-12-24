import { useState } from "react";
import type { Coverage, Files } from "./types";
import { addUploads } from "./view";

const HOW: Files = {
  "argocd/application.yaml": "kubectl -n argocd get application NAME -o yaml",
  "k8s/previous.yaml": "argocd app manifests NAME --revision OLD_REVISION",
  "k8s/current.yaml": "argocd app manifests NAME",
  "ecs/worker.previous.json": "aws ecs describe-task-definition --task-definition FAMILY:OLD",
  "ecs/worker.current.json": "aws ecs describe-task-definition --task-definition FAMILY",
  "ecr/images.json": "aws ecr describe-images --repository-name NAME",
  "db/schema.before.sql": "mysqldump --no-data, taken before the migration",
  "db/migration.up.sql": "The SQL the migration ran. Name its file in a comment: /*migration='FILE'*/",
  "db/migration.down.sql": "The SQL of the down migration, if there is one",
  "db/table_sizes.csv": "SELECT table_name, table_rows, ROUND(data_length / 1048576) AS size_mb FROM information_schema.tables",
  "db/queries.previous.sql": "Statements from an integration test run, with sqlcommenter tags: service, route, flag",
  "db/queries.current.sql": "The same for the new release",
  "api/openapi.previous.yaml": "The OpenAPI file of the old release. Only the paths are read",
  "mobile/calls.csv": "Access log grouped by app version and route: app_version,route,calls_24h",
  "flags.json": "Flag key, on or off, and which programs read it",
  "terraform/plan.json": "terragrunt show -json PLAN. Deleted resources are read, replaced ones are only named",
  "settings.yaml": "Your own time estimates",
};

export default function FilesPane({ files, layers, coverage, busy, onChange, onCheck }: {
  files: Files; layers: Record<string, string>; coverage: Coverage[]; busy: boolean;
  onChange: (f: Files) => void; onCheck: () => void;
}) {
  const paths = Object.keys(layers);
  const [open, setOpen] = useState("db/migration.up.sql");
  const [note, setNote] = useState("");
  const state = (p: string) => (files[p]?.trim() ? coverage.find((c) => c.path === p)?.state ?? "" : "empty");
  const upload = async (list: FileList | null) => {
    if (!list?.length) return;
    const given = await Promise.all(Array.from(list).map(async (f) => ({ name: f.name, text: await f.text() })));
    const got = addUploads(files, given, paths);
    onChange(got.files);
    if (got.placed.length) setOpen(got.placed[0]);
    setNote([got.placed.length && `Placed: ${got.placed.join(", ")}.`,
      got.strangers.length && `Not expected here, left out: ${got.strangers.join(", ")}.`].filter(Boolean).join(" "));
  };
  return (
    <section className="files">
      <div className="row">
        <button className="main" onClick={onCheck} disabled={busy}>Check again</button>
        <label className="upload">Upload files
          <input type="file" multiple onChange={(e) => { void upload(e.target.files); e.target.value = ""; }} />
        </label>
        <span>Paste your own release over the sample, or upload files with these names. {note}</span>
      </div>
      <div className="editor">
        <ul>
          {paths.map((p) => (
            <li key={p}><button className={p === open ? "on" : ""} onClick={() => setOpen(p)}>
              <span>{layers[p]}</span><code>{p}</code>{state(p) !== "read" && <em>{state(p)}</em>}
            </button></li>
          ))}
        </ul>
        <div>
          <p><b>{layers[open]}</b><br /><code>{HOW[open]}</code></p>
          <textarea aria-label={open} spellCheck={false} value={files[open] ?? ""} rows={26}
            onChange={(e) => onChange({ ...files, [open]: e.target.value })} />
          <button onClick={() => onChange({ ...files, [open]: "" })}>Empty this file</button>
        </div>
      </div>
    </section>
  );
}
