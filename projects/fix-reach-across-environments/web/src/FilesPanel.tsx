import { useEffect, useState } from "react";
import type { Files } from "./api";

const HINTS: [RegExp, string][] = [
  [/^scan\.json$/, "A Trivy JSON report. Paste your own: VulnerabilityID, PkgName, FixedVersion and Severity are read."],
  [/Dockerfile$/, "Read for the FROM chain of the final stage and its apt-get lines."],
  [/values\.yaml$/, "Helm values: the image git asks for. This alone does not prove what runs."],
  [/pods\.json$/, "What runs. Paste the output of: kubectl get pods -o json. Only phase, image and imageID are read."],
  [/build\.yml$/, "A new build counts as signed only if this file uses the shared workflow named in platform.yaml."],
  [/^registry\.json$/, "What each pushed digest contains: base digest, installed packages, signature."],
  [/^apt-index\.json$/, "The package versions a fresh apt-get install would pick up today."],
  [/^platform\.yaml$/, "Registry prefix, environments in promotion order, shared workflow."],
];

export function FilesPanel({ files, busy, onCheck }: { files: Files; busy: boolean; onCheck: (f: Files) => void }) {
  const paths = Object.keys(files).sort();
  const [path, setPath] = useState("scan.json");
  const [edits, setEdits] = useState<Files>({});
  const [added, setAdded] = useState("");
  const current = paths.includes(path) ? path : (paths[0] ?? "");

  const text = edits[current] ?? files[current] ?? "";
  const changed = Object.keys(edits).filter((p) => edits[p] !== files[p]);

  useEffect(() => setEdits({}), [files]);

  function setText(value: string) {
    setEdits((before) => ({ ...before, [current]: value }));
  }

  async function upload(file: File | undefined) {
    if (file) setText(await file.text());
  }

  function remove() {
    const { [current]: _, ...rest } = { ...files, ...edits };
    onCheck(rest);
  }

  function add() {
    const name = added.trim();
    if (!name) return;
    setAdded("");
    setPath(name);
    if (!(name in files)) onCheck({ ...files, ...edits, [name]: name.endsWith("Dockerfile") ? "FROM scratch\n" : "" });
  }

  return (
    <section className="panel files">
      <h2>Your files</h2>
      <p>Edit, paste or upload, then check. The server does not store what you send.</p>
      <div className="row">
        <select aria-label="File" value={current} onChange={(e) => setPath(e.target.value)}>
          {paths.map((p) => (
            <option key={p}>{p}</option>
          ))}
        </select>
        <label className="upload">
          Upload into this file
          <input type="file" onChange={(e) => upload(e.target.files?.[0]).finally(() => (e.target.value = ""))} />
        </label>
      </div>
      <p className="muted">{HINTS.find(([pattern]) => pattern.test(current))?.[1]}</p>
      <textarea aria-label="File contents" value={text} spellCheck={false} onChange={(e) => setText(e.target.value)} />
      {changed.length > 0 && <p className="warn">Edited, not checked yet: {changed.join(", ")}</p>}
      <div className="row">
        <button className="primary" disabled={busy} onClick={() => onCheck({ ...files, ...edits })}>
          Check these files
        </button>
        <button disabled={busy || !current} onClick={remove}>
          Remove this file
        </button>
        <input
          aria-label="New file path"
          placeholder="repos/my-service/Dockerfile"
          value={added}
          onChange={(e) => setAdded(e.target.value)}
        />
        <button disabled={busy || !added.trim()} onClick={add}>
          Add file
        </button>
      </div>
    </section>
  );
}
