import { useState } from "react";
import type { Pair, Tree } from "./types";
import { ENV, envText, MAX_BYTES, MAX_FILES, parseEnv, pathProblem } from "./view";

export type Side = "main" | "change";
type Props = { pair: Pair; open: { side: Side; file: string }; setOpen: (o: { side: Side; file: string }) => void; edit: (p: Pair) => void };

export default function Files({ pair, open, setOpen, edit }: Props) {
  const [path, setPath] = useState("");
  const [says, setSays] = useState("");
  const [draft, setDraft] = useState<string | null>(null);
  const tree = pair[open.side];
  const names = Object.keys(tree.files).sort();
  const file = open.file === ENV || open.file in tree.files ? open.file : "BUILD" in tree.files ? "BUILD" : names[0] ?? ENV;
  const put = (next: Tree) => edit({ ...pair, [open.side]: next });

  function write(text: string) {
    if (file === ENV) {
      setDraft(text);
      put({ ...tree, env: parseEnv(text) });
    } else put({ ...tree, files: { ...tree.files, [file]: text } });
  }

  function add() {
    const problem = pathProblem(path.trim(), tree);
    setSays(problem ?? "");
    if (problem) return;
    put({ ...tree, files: { ...tree.files, [path.trim()]: "" } });
    setOpen({ ...open, file: path.trim() });
    setPath("");
  }

  function remove() {
    const files = { ...tree.files };
    delete files[file];
    put({ ...tree, files });
    setSays(`${file} was deleted from ${open.side === "main" ? "main" : "this change"}.`);
  }

  async function load(list: FileList | null) {
    const all = Array.from(list ?? []).filter((f) => !/(^|\/)(\.git|node_modules|__pycache__)\//.test(f.webkitRelativePath));
    if (!all.length) return;
    if (all.length > MAX_FILES) return setSays(`This folder has ${all.length} files. At most ${MAX_FILES} fit here.`);
    if (all.reduce((n, f) => n + f.size, 0) > MAX_BYTES) return setSays(`This folder is larger than ${MAX_BYTES / 1000} kB.`);
    const files: Record<string, string> = {};
    for (const f of all) {
      const bytes = await f.arrayBuffer();
      try {
        files[f.webkitRelativePath.split("/").slice(1).join("/")] = new TextDecoder("utf-8", { fatal: true }).decode(bytes);
      } catch {
        return setSays(`${f.webkitRelativePath} is not a text file.`);
      }
    }
    put({ ...tree, files });
    setOpen({ ...open, file: "BUILD" });
    setSays(`${all.length} files loaded${"BUILD" in files ? "" : ". There is no file named BUILD yet; add one"}.`);
  }

  return (
    <>
      <h2>The files: edit them or bring your own</h2>
      <p>
        BUILD lists the targets. Each one runs a Python script with the standard library. Change a file here, then press <b>Run it for real</b>.
        To declare a whole folder, write <code>"routes/"</code> in inputs.
      </p>
      <div className="row">
        <label>Version{" "}
          <select value={open.side} onChange={(e) => { setDraft(null); setSays(""); setOpen({ side: e.target.value as Side, file }); }}>
            <option value="change">This change</option>
            <option value="main">Main, which filled the cache</option>
          </select>
        </label>
        <label>File{" "}
          <select value={file} onChange={(e) => { setDraft(null); setOpen({ ...open, file: e.target.value }); }}>
            {names.map((n) => <option key={n}>{n}</option>)}
            <option>{ENV}</option>
          </select>
        </label>
        {file !== ENV && <button className="quiet" onClick={remove}>Delete this file</button>}
      </div>
      <textarea
        aria-label={`Content of ${file}`} spellCheck={false} autoCapitalize="off" autoCorrect="off" wrap="off"
        value={file === ENV ? draft ?? envText(tree) : tree.files[file] ?? ""} onChange={(e) => write(e.target.value)}
      />
      {file === ENV && <p className="small">One NAME=value a line. A script sees these and no other variables.</p>}
      <div className="row">
        <form className="row" onSubmit={(e) => { e.preventDefault(); add(); }}>
          <label>New file <input value={path} placeholder="config/new.json" onChange={(e) => setPath(e.target.value)} /></label>
          <button className="quiet">Add file</button>
        </form>
        <label className="quiet pick">Load a folder as {open.side === "main" ? "main" : "this change"}
          <input type="file" {...{ webkitdirectory: "" }} multiple onChange={(e) => { load(e.target.files); e.target.value = ""; }} />
        </label>
      </div>
      {says && <p className="small" role="status">{says}</p>}
    </>
  );
}
